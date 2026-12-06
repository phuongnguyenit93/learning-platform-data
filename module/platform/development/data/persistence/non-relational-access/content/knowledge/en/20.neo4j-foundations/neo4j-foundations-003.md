# Path Query Patterns and Selecting Indexed Starting Points

## 1. The Problem: Traversing a Graph Requires Knowing Where to Start

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn to work with NoSQL storage models: MongoDB for documents, Redis for key-value, Cassandra for wide-column, and **Neo4j for graphs**. This lesson in the **Neo4j Foundations** chapter focuses on two closely linked skills:

1. Writing **path patterns** in Cypher that match business semantics.
2. Selecting a **highly selective, index-backed starting point** before expanding relationships across the graph.

Suppose a content platform has millions of users, articles, and topics. An API needs to answer:

- "Which authors does user `u-42` follow?"
- "What articles tagged `java` were published by people I follow?"
- "Which users are within at most three `FOLLOWS` relationships of me?"
- "Is there a shortest referral path between two accounts?"

A Cypher statement can look deceptively short:

```cypher
MATCH p = (a:User)-[:FOLLOWS*1..3]->(b:User)
RETURN p;
```

However, without specifying who `a` is, the query can start from **vast numbers of User nodes** and expand paths across degrees. Appending `LIMIT 10` at the end **does not guarantee** the engine traverses only ten paths. A better query starts from a specific user:

```cypher
MATCH (a:User {tenantId: $tenantId, userId: $userId})
MATCH p = (a)-[:FOLLOWS*1..3]->(b:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN b.userId AS reachableUser, min(length(p)) AS hopCount
ORDER BY hopCount ASC, reachableUser ASC
LIMIT $limit;
```

If a **composite index/uniqueness constraint** exists on `User(tenantId, userId)`, Neo4j can use it to quickly locate the single root node and expand edges along the pattern. Still, **the planner chooses the execution plan**; confirming index usage requires inspecting `EXPLAIN`/`PROFILE`.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Read and write `(node)-[:TYPE]->(node)` patterns, multi-hop chains, path variables, and filters.
2. Distinguish fixed-length paths, variable-length paths, shortest path searches, and distinct-endpoint queries.
3. Understand **node index seek**, **anchor selectivity**, and **graph traversal** expansion cost.
4. Design constraints/indexes that support `MATCH` by business key instead of scanning the graph.
5. Bound depth, direction, relationship types, tenant scope, and output size to prevent path explosion.
6. Use `EXPLAIN` and `PROFILE` to examine plans, cardinality, DB hits, and costly operators.
7. Execute parameterized queries with the Neo4j Java Driver, consume results, manage transactions, and write tests.
8. Choose graph traversal when appropriate instead of trying to turn Redis, Cassandra, or MongoDB into a graph engine.

## 2. Practice Graph Model

A graph consists of **nodes** with labels/properties and **relationships** with types, directions, and properties. Example:

```mermaid
flowchart LR
    U42["User u-42"] -->|FOLLOWS| U51["User u-51"]
    U51 -->|FOLLOWS| U90["User u-90"]
    U42 -->|FOLLOWS| U73["User u-73"]
    U51 -->|AUTHORED| P1["Article a-1"]
    U73 -->|AUTHORED| P2["Article a-2"]
    P1 -->|TAGGED_WITH| T["Topic java"]
    P2 -->|TAGGED_WITH| T
```

Assumed schema:

| Element | Illustrative Properties | Meaning |
|---|---|---|
| `(:User)` | `tenantId`, `userId`, `displayName`, `status` | Tenant-scoped user |
| `(:Article)` | `tenantId`, `articleId`, `title`, `publishedAt` | Published article |
| `(:Topic)` | `tenantId`, `slug` | Identified topic |
| `[:FOLLOWS]` | `since`, `active` | User follows another User |
| `[:AUTHORED]` | `createdAt` | User authored Article |
| `[:TAGGED_WITH]` | Properties optional | Article belongs to Topic |

One User can have many `FOLLOWS` relationships; one Article can belong to many Topics. Direction conventions must be stated explicitly: `(follower)-[:FOLLOWS]->(followed)`; never reverse direction in a query merely because results came back empty.

### 2.1. Creating Constraints for Business Keys

Neo4j provides uniqueness constraints and range/text/point/full-text/vector indexes depending on capabilities and versions. For deterministic key lookups, a composite uniqueness constraint is typically the foundation:

```cypher
CREATE CONSTRAINT user_identity IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;

CREATE CONSTRAINT article_identity IF NOT EXISTS
FOR (a:Article)
REQUIRE (a.tenantId, a.articleId) IS UNIQUE;

CREATE CONSTRAINT topic_identity IF NOT EXISTS
FOR (t:Topic)
REQUIRE (t.tenantId, t.slug) IS UNIQUE;
```

In Neo4j 5.x and supported configurations, a uniqueness constraint creates an underlying backing index suitable for looking up nodes by key properties. **Uniqueness does not imply every property must be present**: if business rules require properties on all nodes, validate in the application and consider key/existence constraints where supported by your edition and version.

Do not create an additional index duplicating a constraint's backing index without an operational reason. Verify capabilities, edition, data volume, and index build procedures for your actual deployment.

### 2.2. Seeding a Small Dataset for Examples

The queries below illustrate single-tenant sample data. Run them in a learning database, never repeatedly against production:

```cypher
MERGE (u42:User {tenantId: 't-7', userId: 'u-42'})
SET u42.displayName = 'An', u42.status = 'ACTIVE'
MERGE (u51:User {tenantId: 't-7', userId: 'u-51'})
SET u51.displayName = 'Binh', u51.status = 'ACTIVE'
MERGE (u73:User {tenantId: 't-7', userId: 'u-73'})
SET u73.displayName = 'Chi', u73.status = 'ACTIVE'
MERGE (u90:User {tenantId: 't-7', userId: 'u-90'})
SET u90.displayName = 'Dung', u90.status = 'ACTIVE'

MERGE (u42)-[:FOLLOWS]->(u51)
MERGE (u42)-[:FOLLOWS]->(u73)
MERGE (u51)-[:FOLLOWS]->(u90);
```

Next, add Articles and Topic:

```cypher
MATCH (u51:User {tenantId: 't-7', userId: 'u-51'})
MATCH (u73:User {tenantId: 't-7', userId: 'u-73'})
MERGE (p1:Article {tenantId: 't-7', articleId: 'a-1'})
SET p1.title = 'Neo4j for Java', p1.publishedAt = datetime('2026-11-28T09:00:00Z')
MERGE (p2:Article {tenantId: 't-7', articleId: 'a-2'})
SET p2.title = 'Redis in Practice', p2.publishedAt = datetime('2026-11-29T09:00:00Z')
MERGE (topic:Topic {tenantId: 't-7', slug: 'java'})
MERGE (u51)-[:AUTHORED]->(p1)
MERGE (u73)-[:AUTHORED]->(p2)
MERGE (p1)-[:TAGGED_WITH]->(topic)
MERGE (p2)-[:TAGGED_WITH]->(topic);
```

These `MERGE` statements demonstrate **seeding data in a learning graph**. In production, without proper uniqueness constraints, `MERGE` can still produce duplicate nodes under concurrency. If a relationship has its own identity or properties, define relationship uniqueness per business rules; never treat a complex `MERGE` pattern as an automatic system-wide key.

## 3. Path Pattern Syntax in Cypher

Cypher describes **node and relationship patterns**. The query engine finds graph values matching the pattern, then filters, groups, sorts, and returns results.

### 3.1. One Hop: Reading Directed Relationships

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(author:User)
WHERE author.tenantId = $tenantId
RETURN author.userId AS authorId, author.displayName AS name
ORDER BY authorId;
```

The pattern `(me)-[:FOLLOWS]->(author)` means **me follows author**, not author follows me.

Reversed direction:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (follower:User)-[:FOLLOWS]->(me)
WHERE follower.tenantId = $tenantId
RETURN follower.userId AS followerId;
```

### 3.2. Direction-Agnostic Matching

```cypher
MATCH (a:User {tenantId: $tenantId, userId: $userId})
MATCH (a)-[:FOLLOWS]-(neighbor:User)
WHERE neighbor.tenantId = $tenantId
RETURN DISTINCT neighbor.userId AS neighborId;
```

Without `->` or `<-`, the query matches `FOLLOWS` in both directions. This **does not make the stored relationship undirected**; it only relaxes the query's match requirement. If multiple relationships or both directions exist, multiple rows may match one neighbor; `DISTINCT` removes duplicates in the selected projection.

### 3.3. Two or More Fixed Hops

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(friend:User)-[:FOLLOWS]->(candidate:User)
WHERE friend.tenantId = $tenantId
  AND candidate.tenantId = $tenantId
  AND candidate.userId <> $userId
RETURN DISTINCT candidate.userId AS candidateId;
```

This is a **two-hop traversal**, not symmetric "friends"; it finds users followed by the people I follow. If a candidate is reached via two friends, the raw query generates **two path matches**. `DISTINCT` returns each ID once.

### 3.4. Multi-Type Relationship Patterns

Traversing from User through Article to Topic:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(author:User)
      -[:AUTHORED]->(article:Article)
      -[:TAGGED_WITH]->(topic:Topic)
WHERE author.tenantId = $tenantId
  AND article.tenantId = $tenantId
  AND topic.tenantId = $tenantId
  AND topic.slug = $slug
RETURN DISTINCT article.articleId AS id, article.title AS title
ORDER BY id;
```

Relationships are matched in **the specified order and direction**. This is the canonical graph pattern that SQL joins or ID lookups can simulate, while Neo4j provides a direct syntax for paths connecting nodes.

### 3.5. Naming a Path

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH path = (me)-[:FOLLOWS*1..3]->(candidate:User)
WHERE all(n IN nodes(path) WHERE n.tenantId = $tenantId)
RETURN candidate.userId AS candidateId,
       length(path) AS hops,
       [n IN nodes(path) | n.userId] AS userSequence
ORDER BY hops, candidateId
LIMIT $limit;
```

`path` is a path value containing the matched nodes and relationships. Related functions:

| Expression | Returns | Notes |
|---|---|---|
| `length(path)` | Number of relationships in path | **Not** node count; a 3-hop path has 4 nodes |
| `nodes(path)` | List of nodes along path | Nodes may repeat in certain path forms |
| `relationships(path)` | List of relationships along path | Depends on pattern/traversal |
| `[n IN nodes(path) \| n.userId]` | List of node business IDs | Do not return full nodes if the API only needs IDs |
| `all(n IN nodes(path) WHERE ...)` | Condition on every node in path | Important for tenant/security, though early pushdown is not guaranteed |
| `none(r IN relationships(path) WHERE ...)` | Condition that no relationship satisfies predicate | Useful for excluding inactive relationships |

Path queries return **path matches**, not automatically one row per unique endpoint. One endpoint can have many distinct paths, even of different lengths.

## 4. Choosing an Indexed Starting Point

On the same graph, major performance differences often come from **the initial node set**. If Neo4j must examine 10 million User nodes and expand each one, candidate paths grow huge. If the query locates a single User via a unique key first, traversal starts from **a tiny anchor**.

### 4.1. Anti-Pattern: Unconstrained Starting Node

```cypher
// Anti-pattern for a single-user recommendation API.
MATCH p = (u:User)-[:FOLLOWS*1..3]->(candidate:User)
WHERE candidate.status = 'ACTIVE'
RETURN candidate.userId
LIMIT 20;
```

The query above leaves `u` unconstrained; it describes **every User as a starting node**. If the API's goal is recommendations for user `u-42`, add predicates to **the anchor**.

```cypher
MATCH (source:User {tenantId: $tenantId, userId: $userId})
MATCH p = (source)-[:FOLLOWS*1..3]->(candidate:User)
WHERE candidate.tenantId = $tenantId
  AND candidate.status = 'ACTIVE'
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN candidate.userId AS candidateId,
       min(length(p)) AS minHops
ORDER BY minHops ASC, candidateId ASC
LIMIT $limit;
```

Neo4j can use the unique backing index of `User(tenantId, userId)` to locate a single source. **There is no absolute guarantee the planner always starts in textual statement order.** Cypher is declarative; the query planner selects join orders, access methods, and traversal operators based on metadata, statistics, expressions, and optimizer capabilities.

### 4.2. How Indexes Serve Node Lookups

Constraint example:

```cypher
CREATE CONSTRAINT user_identity IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;
```

Lookup using **all key components**:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
RETURN u.displayName;
```

An appropriate plan may include an operator like `NodeUniqueIndexSeek` or equivalent index seek. Confirm by running `EXPLAIN`/`PROFILE` on your target server, as operator names and access path choices vary across versions.

If you filter only by `u.status = 'ACTIVE'`, current statistics and indexes may lead the planner to choose `NodeByLabelScan` or a different index. When most users are `ACTIVE`, status filtering has **low selectivity**; it does not substitute for exact ID lookups.

### 4.3. Selectivity Matters More Than Merely "Having an Index"

| Predicate | Potential Selectivity | How to Think About Indexing |
|---|---|---|
| `tenantId = 't-7' AND userId = 'u-42'` | Very high when pair is unique | Strong anchor for per-user requests |
| `tenantId = 't-7'` | Depends on tenant User count | Large tenants still yield many nodes |
| `status = 'ACTIVE'` | Usually low if 95% active | Having an index does not guarantee it helps |
| `articleId = 'a-1'` with tenant | Very high when unique | Strong anchor for a specific article |
| `topic.slug = 'java'` with tenant | High at Topic node level | Finding Topic is fast, yet `TAGGED_WITH` edges may be huge |
| `publishedAt >= $from` | Depends on time window | Index/range seek helpful for recent queries |
| `displayName CONTAINS 'an'` | Depends on index and predicate type | Cannot assume equality/range indexes apply as expected |

**A cheap index lookup does not make the whole query cheap**. For example, there is only one `Topic('java')`, yet it connects to five million articles. Starting at Topic via index is fast; **expanding five million `TAGGED_WITH` relationships** remains costly. In that case, starting from a User with 10 articles and then filtering by Topic can be far better.

### 4.4. Which End Should Anchor the Query?

"Java articles written by people I follow" has at least two natural anchor choices:

**Option A — starting from the specific user:**

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(author:User)
      -[:AUTHORED]->(article:Article)
      -[:TAGGED_WITH]->(topic:Topic)
WHERE author.tenantId = $tenantId
  AND article.tenantId = $tenantId
  AND topic.tenantId = $tenantId
  AND topic.slug = $topicSlug
RETURN DISTINCT article.articleId AS articleId;
```

**Option B — starting from the specific topic:**

```cypher
MATCH (topic:Topic {tenantId: $tenantId, slug: $topicSlug})
MATCH (topic)<-[:TAGGED_WITH]-(article:Article)
      <-[:AUTHORED]-(author:User)
      <-[:FOLLOWS]-(me:User)
WHERE me.tenantId = $tenantId
  AND me.userId = $userId
  AND author.tenantId = $tenantId
  AND article.tenantId = $tenantId
RETURN DISTINCT article.articleId AS articleId;
```

Both patterns share the same logical intent, yet selectivity differs:

- User follows 5 authors, each with 10 articles → expanding from User is small.
- User follows 200,000 authors while Topic has only 20 articles → expanding from Topic may be better.
- Topic `'java'` has millions of articles → a Topic index alone does not make Topic traversal cheap.
- When both sides are highly selective, you can anchor **both ends** and let the planner choose the join strategy.

Do not conclude which option is optimal solely from `MATCH` clause order. **The Cypher planner can reorder patterns**. Compare plans, cardinalities, query parameters, and realistic load before reaching for query hints.

### 4.5. Index Hints Should Be a Last Resort

Cypher provides index-hint syntax per version capability, for example:

```cypher
MATCH (u:User)
USING INDEX u:User(tenantId, userId)
WHERE u.tenantId = $tenantId
  AND u.userId = $userId
RETURN u.userId;
```

A hint asks the planner to consider a specific index usage conditionally; **it does not create an index**, does not make data more selective, and can cause errors or bad plans if the index is absent or changes. Fix schema, indexes, statistics, and predicates first; use hints only after `EXPLAIN`/`PROFILE` proves the planner needs guidance and test against your specific Neo4j version.

## 5. Which Predicates Actually Use Indexes?

Node property indexes help **locate starting nodes** or narrow candidate sets. There is no automatic "three-hop path index" guaranteeing O(1) cost for arbitrary three-hop traversals.

### 5.1. Equality and Composite Predicates

```cypher
MATCH (u:User)
WHERE u.tenantId = $tenantId
  AND u.userId = $userId
RETURN u;
```

With a unique backing index on both properties, this is a clear lookup pattern. A query supplying only `userId` without tenant may fail to exploit the composite index similarly, while also violating authorization if `userId` is unique only within a tenant.

Never hardcode `tenantId` as a String in Java; pass it as a parameter and verify it comes from the authenticated principal.

### 5.2. Date or Numeric Ranges

```cypher
CREATE INDEX article_published IF NOT EXISTS
FOR (a:Article)
ON (a.tenantId, a.publishedAt);
```

Query:

```cypher
MATCH (a:Article)
WHERE a.tenantId = $tenantId
  AND a.publishedAt >= datetime($fromIso)
  AND a.publishedAt < datetime($toIso)
RETURN a.articleId, a.publishedAt
ORDER BY a.publishedAt DESC
LIMIT $limit;
```

A range index can support matching predicates per version. Still, if the query also traverses `AUTHORED`/`TAGGED_WITH`, the planner must connect indexed nodes with traversal. Inspect the plan for `NodeIndexSeekByRange`/equivalent operators and costly sorting steps.

### 5.3. Keep Computed Functions Off Indexed Properties When Possible

Example:

```cypher
// Harder to leverage an index on a.publishedAt directly.
MATCH (a:Article)
WHERE date(a.publishedAt) = date($day)
RETURN a.articleId;
```

To fetch articles within one day, rewrite the condition as a **time interval** computed beforehand in the application:

```cypher
MATCH (a:Article)
WHERE a.tenantId = $tenantId
  AND a.publishedAt >= $startDateTime
  AND a.publishedAt < $endDateTime
RETURN a.articleId;
```

Here `$startDateTime`/`$endDateTime` must be passed via the driver as Neo4j-compatible temporal types (e.g., `ZonedDateTime`), not converted to Strings with differing lexicographic order. This keeps the predicate directly on the indexed property; **check the execution plan**, as not every function prevents index use in every version.

### 5.4. Indexes Do Not Automatically Prevent Cross-Tenant Relationships

The `User(tenantId, userId)` constraint secures tenant-scoped lookups, yet the graph could still contain:

```text
(:User {tenantId:'t-7'})-[:FOLLOWS]->(:User {tenantId:'t-8'})
```

If policy forbids cross-tenant relationships, write paths must reject creating them. Read queries must also enforce tenant checks on intermediate and target nodes when needed; **indexing the start node does not make the whole path single-tenant**.

## 6. Fixed-Length and Variable-Length Paths

### 6.1. One Hop Has More Predictable Cardinality

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.userId AS followedId
ORDER BY followedId
LIMIT $limit;
```

If `u` has 50 `FOLLOWS` edges, the initial expansion produces rows proportional to matching edges before filtering/deduplication. Bounded one-hop queries are generally far easier to tune and observe than unbounded multi-hop queries.

### 6.2. Two or Three Fixed Hops

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS]->(a:User)
      -[:FOLLOWS]->(b:User)
WHERE a.tenantId = $tenantId AND b.tenantId = $tenantId
RETURN b.userId AS id, count(*) AS pathCount
ORDER BY pathCount DESC, id
LIMIT $limit;
```

`pathCount` measures **the number of two-hop paths** from the root user to b within matched data, not the count of "unique friends" or an absolute trust score. Parallel edges or multiple routes increase this count.

### 6.3. Variable-Length Paths with Bounds

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*1..3]->(target:User)
WHERE target.tenantId = $tenantId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN target.userId AS id, length(p) AS hops
ORDER BY hops ASC, id ASC
LIMIT $limit;
```

In Cypher variable-length syntax `*1..3`:

- `1` is the minimum hop count, `3` is the maximum.
- `*0..3` includes length-0 paths (source equals target) if other predicates allow.
- `*1..` has **no explicit upper bound**, dangerous in large graphs or graphs with cycles.
- Direction `->` applies to every relationship along the pattern.
- Multiple paths can reach the same endpoint, including paths of length 2 and 3.

Neo4j/Cypher enforces relationship-level path uniqueness within a pattern match; in basic variable-length patterns, **it does not forbid revisiting a node** in the same path. Depending on version and quantified path patterns, uniqueness details may differ; if business rules forbid revisiting nodes, add explicit constraints rather than assuming `*1..3` prevents it.

### 6.4. Cycles and Path Explosion Risk

A graph with cycles:

```text
u-42 -> u-51 -> u-90 -> u-42
```

A `*1..3` query can return to the root node after three hops without repeating any relationship. To exclude the source:

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT other.userId AS id;
```

An endpoint filter **does not prevent** a path from passing through a node and returning to it mid-path. If every node may appear at most once, apply constraints across all `nodes(p)`, or use a supported pattern/path-selection mode with those semantics.

An example expressing node-uniqueness checking:

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
  AND all(n IN nodes(p)
          WHERE single(m IN nodes(p) WHERE m = n))
RETURN p
LIMIT $limit;
```

This is a **post-filter** on already-generated paths and can consume substantial CPU and memory; it does not prune paths during expansion in all plans. For deeper traversals, evaluate quantified path patterns, inline predicates, or graph algorithms supported by your Neo4j version to prune **during expansion** rather than generating millions of paths first.

### 6.5. LIMIT Does Not Replace a Maximum Depth Bound

```cypher
MATCH p = (u:User)-[:FOLLOWS*]->(v:User)
RETURN p
LIMIT 10;
```

This is a classic anti-pattern: no anchor, no upper bound, no User/tenant filtering, and potentially a huge search space just to return 10 paths. Even with a good anchor, **average branching degree** causes path counts to grow rapidly with hop count.

Rough estimate: if each node averages 50 outgoing edges, candidate walks after 3 hops reach roughly `50³ = 125,000` before deduplication/filtering; after 5 hops, `50⁵ = 312,500,000`. This illustrates **growth order**, not an exact path formula, since graphs have cycles, degree skew, predicates, and uniqueness rules.

**API rule:** always bound hops and resources, anchor via unique indexes, authorize paths, return minimal projections, and enforce explicit timeout/retry budgets.

## 7. Shortest Path Search: Correct Results Do Not Guarantee Low Cost

Not every path query has the same objective:

- **List matching paths:** inspect specific relationship chains.
- **Find reachable endpoints:** determine which target nodes can be reached.
- **Minimum hops:** find a path with the fewest relationships.
- **Minimum cost:** edges have varying weights; fewest hops does not equal minimum total weight.

### 7.1. shortestPath by Hop Count

Suppose you need the shortest connection between two Users in the same tenant:

```cypher
MATCH (source:User {tenantId: $tenantId, userId: $fromUserId})
MATCH (target:User {tenantId: $tenantId, userId: $toUserId})
MATCH p = shortestPath((source)-[:FOLLOWS*..6]-(target))
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN length(p) AS hops,
       [n IN nodes(p) | n.userId] AS route;
```

The undirected pattern `-[:FOLLOWS]-` treats `FOLLOWS` in **either direction**. If business rules require a directed following chain, use `-[:FOLLOWS]->`. `*..6` caps hops at 6.

With `shortestPath`, the result is one hop-shortest path found by the engine matching the valid pattern. When multiple shortest paths share the same length, do not promise the exact same path will always be returned across data changes, plans, or versions. APIs needing strict determinism must define a tie-breaker or supported selection mechanism.

### 7.2. Both Endpoints Should Be Indexed

In the query above, both source and target specify `tenantId + userId` backed by unique indexes. This lets the planner locate **two specific endpoints** and search between them.

Conversely:

```cypher
// Anti-pattern when looking for a path between TWO specific users.
MATCH p = shortestPath((a:User)-[:FOLLOWS*]-(b:User))
RETURN p
LIMIT 1;
```

This query fails to constrain either endpoint; its search space can be massive and its semantics mismatch the API. Always bound depth and specify endpoints.

### 7.3. Whole-Path Predicates Can Complicate Shortest Path Search

When adding conditions like:

```cypher
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
  AND all(r IN relationships(p) WHERE r.active = true)
```

the planner must evaluate which predicates can be checked **during path search** versus only after a path is constructed. Certain shortest-path configurations may fall back to costlier strategies when predicates cannot be pushed down effectively.

**Security point:** never remove tenant/authorization checks to "make shortest path fast". If cost is too high, adjust the storage/relationship model, use version-appropriate inline predicates/path-search syntax, or bound/reject the search. Never traverse across tenants and merely hide IDs in the response; the traversal itself still leaks connectivity.

### 7.4. One Shortest Path vs. All Shortest Paths

Cypher offers mechanisms such as `shortestPath` and `allShortestPaths` (along with newer path-selection syntax in respective versions). If a thousand shortest paths of equal length exist between two nodes, returning **all** of them can consume significant memory and network bandwidth. Match the requirement accurately:

| Requirement | Candidate Approach |
|---|---|
| Need one fewest-hop route | Single shortest path with upper bound |
| Need only minimum distance | Return `length(p)`, not necessarily the entire path |
| Need all fewest-hop routes | All-shortest-path query with bounded resources/output |
| Need **lowest total weight** route | Weighted shortest path algorithm, not hop-based `shortestPath` |
| Need top-k routes with complex constraints | Explicitly specify algorithm, path uniqueness, bounds, and cost |

### 7.5. "Fewest Hops" Is Not "Cheapest"

Shipping graph example:

```text
A --cost:100--> B
A --cost:10--> C --cost:10--> B
```

The fewest hops from A to B is one edge, costing 100. The two-edge route via C has a total cost of 20. If **lowest-cost path** is required, use a weighted algorithm, such as appropriate capabilities of **Neo4j Graph Data Science (GDS)**/Dijkstra when installed and authorized, or an equivalent mechanism with weighted semantics.

**GDS cannot be assumed present in every Neo4j deployment.** It requires its own configuration, graph projections, version compatibility, memory, and permissions. Never run hop-based `shortestPath` and label the result "cheapest route".

## 8. Bounding Path Sets and Deduplicating at the Right Place

Traversal queries can generate **multiple rows for the same destination node**, affecting both correctness and cost.

### 8.1. DISTINCT Endpoints vs. DISTINCT Paths

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT other.userId AS id;
```

Returns one row per distinct ID, even when many paths reach the same endpoint.

Whereas:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT p;
```

returns **distinct path values**, not unique endpoints. Do not use `DISTINCT p` when the API only needs suggested IDs; it retains large path structures in memory.

### 8.2. Computing Minimum Hops per Endpoint

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN other.userId AS id,
       min(length(p)) AS hops
ORDER BY hops ASC, id ASC
LIMIT $limit;
```

`min(length(p))` aggregates paths reaching the same endpoint to the minimum hop count **among matched paths**. Even though the output is compact, the engine may still discover and group **many paths** before `LIMIT`; do not treat aggregation as an optimal BFS algorithm on every graph.

### 8.3. Counting Paths or Counting Nodes?

```cypher
MATCH (start:User {tenantId: $tenantId, userId: $userId})
MATCH p = (start)-[:FOLLOWS*2..2]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN count(p) AS numberOfPaths,
       count(DISTINCT other) AS uniqueEndpoints;
```

These two counts can differ sharply: two friends following the same person create two paths yet one endpoint.

### 8.4. Placing Selective Filters Near Expansion

If a relationship is valid only when `active = true`, a two-hop pattern can constrain relationship properties directly:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[r1:FOLLOWS {active: true}]->(a:User)
      -[r2:FOLLOWS {active: true}]->(b:User)
WHERE a.tenantId = $tenantId
  AND b.tenantId = $tenantId
RETURN DISTINCT b.userId;
```

Compared to matching every relationship and filtering later, this expresses business intent clearly. **Do not assume Neo4j always pushes filters down early**; inspect `PROFILE` to observe candidate relationships and rows before and after filtering.

### 8.5. Relationship Properties and Tenant Isolation

If relationships carry `active/since/weight`, queries can filter them:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[r:FOLLOWS]->(author:User)
WHERE author.tenantId = $tenantId
  AND coalesce(r.active, false) = true
  AND r.since >= datetime($sinceIso)
RETURN author.userId AS authorId, r.since AS followedSince;
```

Do not assume a relationship property index will be used **when expanding from a known node**; the plan may traverse adjacency lists and filter relationships inline. When a workload searches across all relationships by a highly selective property, Neo4j supports relationship property indexes depending on version, though actual plans and query directions must be verified.

## 9. Reading Execution Plans with EXPLAIN and PROFILE

For graph queries, **a good index on the root node** and **bounded expansion breadth** are two separate concerns. The Cypher query planner produces an execution plan made of pipelined/composed operators.

### 9.1. EXPLAIN Does Not Execute the Query

```cypher
EXPLAIN
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.userId;
```

`EXPLAIN` shows the planned execution (operators, estimated rows, access paths) **without running the query against data**. It is suitable for comparing how Neo4j plans patterns and index usage.

### 9.2. PROFILE Executes and Collects Metrics

```cypher
PROFILE
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:FOLLOWS*1..3]->(v:User)
WHERE v.tenantId = $tenantId
RETURN DISTINCT v.userId
LIMIT $limit;
```

`PROFILE` **executes the query** and adds actual metrics such as DB hits, actual rows/cardinality, and operators depending on runtime/version. Running `PROFILE` on a `CREATE`/`DELETE` statement modifies data; run it only on authorized read queries in safe environments with bounded resources.

### 9.3. Operators to Recognize

| Operator / Group (names vary by version) | Likely Meaning | Diagnostic Question |
|---|---|---|
| `NodeUniqueIndexSeek` | Lookup via unique-backed index | Did it locate the exact unique anchor? |
| `NodeIndexSeek`/`NodeIndexSeekByRange` | Index lookup or range scan | Can predicates exploit the right index? |
| `NodeByLabelScan`/`AllNodesScan` | Scan nodes by label or all nodes | Why scan many nodes instead of an index seek? |
| `Expand(All)` | Traverse relationships to new nodes | How many output rows per input row? |
| `Expand(Into)` | Check relationships between already-bound nodes | Can both ends be anchored first to test edges? |
| `VarLengthExpand(...)` | Variable-length relationship expansion | Are upper bound and branching factor small enough? |
| `Filter` | Drop rows failing predicates | Is filtering happening late after many rows? |
| `CartesianProduct` | Combine sets without join predicates | Was an unintended cross product introduced? |
| `Sort`/`Top` | Sort or keep top results | Is it sorting an excessively large set? |
| `Eager`/`Aggregation` | Materialize/group rows in some plans | Is it consuming high memory or blocking upstream? |
| `ProduceResults` | Return results to client | Does a small output hide huge intermediate rows? |

Different Neo4j runtimes display different operators, such as parallel runtimes or pipelined variants. The goal is **reading row flow**, not memorizing a fixed set of names.

### 9.4. Qualitative Plan Review Example

A healthy plan might resemble:

```text
ProduceResults
  Top / Sort
    Distinct / Aggregation
      Filter tenant/status
        VarLengthExpand(FOLLOWS, 1..3)
          NodeUniqueIndexSeek(User tenantId+userId)
```

Seeing `NodeUniqueIndexSeek` is encouraging, yet if `VarLengthExpand` generates 5 million rows before `Distinct` reduces them to 20, the query can still be slow. Examine **DB hits**, per-step row counts, memory, and total time.

Conversely, a query over a few hundred nodes may perform fine with `NodeByLabelScan`; indexing every property will not necessarily lower overall latency. Optimization decisions must rest on **real workloads and data**, not a dogma that "any scan in a plan is wrong".

### 9.5. How to Reduce Cardinality

Prioritize in practical order:

1. **Anchor:** look up nodes using unique business keys or highly selective predicates.
2. **Direction:** traverse only the relationship direction required by business rules.
3. **Relationship type:** specify `:FOLLOWS` instead of matching any relationship.
4. **Hop bound:** enforce `*1..3` rather than unbounded `*`.
5. **Filter:** constrain tenant, status, time, and relationship properties with predicates eligible for early evaluation.
6. **Projection:** return only needed IDs/fields; avoid returning full `p` when UI needs only endpoints.
7. **Aggregation:** avoid unbounded `collect(p)` or returning entire subgraphs as JSON.
8. **Rethink the query:** if 8–10 hops on a large graph are genuinely needed, consider precomputation, caches/read models, or dedicated graph algorithms.

**Never drop authorization filters for performance.** If security filters cannot be pushed down early, redesign the graph model and access paths rather than returning cross-tenant data and filtering in the frontend.

## 10. Sorting, Pagination, and Stability of Path Results

APIs should rarely return millions of path values. Even when returning only endpoints, define **ordering** and **what happens when the graph mutates between pages**.

### 10.1. ORDER BY on a Stable Key

For "recommended users ordered by ascending hop count":

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN other.userId AS candidateId,
       min(length(p)) AS minHops
ORDER BY minHops ASC, candidateId ASC
LIMIT $limit;
```

`candidateId` serves as a **tie-breaker** when multiple candidates share the same hop distance. Even though `userId` is unique only per tenant, the query pins a single tenant; in multi-tenant result sets, sorting and uniqueness must include the tenant key.

Do not write only `ORDER BY minHops` and assume tied rows will always appear in the same order. Different plans, indexes, or new data can alter tie order.

### 10.2. SKIP/LIMIT Is Bounded Yet Prone to Page Drift

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH (me)-[:FOLLOWS]->(other:User)
WHERE other.tenantId = $tenantId
RETURN other.userId AS id
ORDER BY id
SKIP $offset
LIMIT $limit;
```

`SKIP`/`LIMIT` suits small datasets or simple interactive views, yet:

- Deep offsets force the engine to process and discard many rows.
- Between a client reading page 1 and page 2, `FOLLOWS` edges can be added or removed.
- A new candidate inserted before the page boundary can cause the next page to **duplicate** or **skip** items.

**Stable `ORDER BY` makes ordering deterministic for one query snapshot**, not a frozen graph version across multiple HTTP requests.

### 10.3. Keyset Pagination for Sorted Outputs

When endpoints are ordered by a stable key, one strategy tracks the last tuple of the previous page:

```cypher
MATCH (me:User {tenantId: $tenantId, userId: $userId})
MATCH p = (me)-[:FOLLOWS*1..3]->(other:User)
WHERE other.userId <> $userId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
WITH other.userId AS id, min(length(p)) AS hops
WHERE $afterHops IS NULL
   OR hops > $afterHops
   OR (hops = $afterHops AND id > $afterId)
RETURN id, hops
ORDER BY hops ASC, id ASC
LIMIT $pageSize;
```

On the first page, `afterHops` can be null; subsequent pages pass the last returned `(hops, id)` tuple. Validate that the cursor belongs to **the same tenant/source/filter**, bound `pageSize`, and protect the cursor from tampering. Even then:

- A new relationship can alter a candidate's `hops` between pages.
- Deleted nodes/relationships can make an endpoint disappear.
- The query may still generate and aggregate many paths before applying the keyset filter.
- Keysets mark position by **sort order**, not an immutable snapshot across requests.

If a product requires a fixed result set for exports/reports, consider **materializing the list/cursor server-side with an appropriate TTL**, or an explicit snapshot/versioning mechanism. Never hold a Neo4j transaction open for minutes just to serve an HTTP pagination session.

### 10.4. Path Values Are Not Ideal API Contracts

Returning:

```cypher
RETURN p
```

may serialize numerous node and relationship properties, including internal or sensitive fields. Public APIs should normally return:

```cypher
RETURN [n IN nodes(p) | n.userId] AS userIds,
       length(p) AS hopCount
```

or simply `candidateId/hopCount`. Smaller projections reduce network transfer and Java deserialization overhead. However, a small projection **cannot rescue** a traversal creating millions of intermediate rows; optimize the query plan as well.

## 11. Using the Neo4j Java Driver to Query from Indexed Anchors

The Neo4j Java Driver (e.g., 5.x series) provides `Driver`, `Session`, transaction functions, and parameterized Cypher. The driver communicates over **Bolt** with configured routing; applications typically maintain **one long-lived Driver** and create short-lived Sessions per unit of work.

### 11.1. Setup and Lifecycle

In Spring Boot, the framework can manage the Driver bean, while in plain Java Driver usage the lifecycle pattern is:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

// URI, username, and secret must come from secure configuration,
// never hardcoded in source or printed in logs.
Driver driver = GraphDatabase.driver(
    neo4jUri, AuthTokens.basic(neo4jUsername, neo4jSecret));

// On application shutdown:
driver.close();
```

Configuration values should be injected from authorized environments. Never create a new `Driver` per query. `Driver` provides pooling and thread-safety per driver contract; `Session` is a work context that **must not be used concurrently across threads**.

### 11.2. Java Record for Compact Results

```java
record ReachableUser(String userId, long hops) {}
```

A service returning users within at most three hops, anchored by index:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class UserGraphQueries {
    private static final String REACHABLE_USERS = """
        MATCH (start:User {
            tenantId: $tenantId,
            userId: $userId
        })
        MATCH p = (start)-[:FOLLOWS*1..3]->(other:User)
        WHERE other.userId <> $userId
          AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
        RETURN other.userId AS id,
               min(length(p)) AS hops
        ORDER BY hops ASC, id ASC
        LIMIT $limit
        """;

    private final Driver driver;
    private final String databaseName;

    UserGraphQueries(Driver driver, String databaseName) {
        this.driver = Objects.requireNonNull(driver);
        this.databaseName = Objects.requireNonNull(databaseName);
    }

    List<ReachableUser> findReachable(
            String tenantId, String userId, int limit) {
        if (tenantId == null || tenantId.isBlank()
                || userId == null || userId.isBlank()
                || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid graph query");
        }

        try (Session session = driver.session(
                SessionConfig.forDatabase(databaseName))) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    REACHABLE_USERS,
                    Map.of(
                        "tenantId", tenantId,
                        "userId", userId,
                        "limit", limit));

                // Consume Result inside the transaction callback.
                return result.list(record ->
                    new ReachableUser(
                        record.get("id").asString(),
                        record.get("hops").asLong()));
            });
        }
    }
}
```

**Why is this approach sound?**

- `SessionConfig.forDatabase(databaseName)` targets the database explicitly rather than relying on defaults when multiple databases exist.
- `executeRead` uses a read transaction function; the driver can retry the callback on transient errors per its retry policy.
- `tx.run(query, Map.of(...))` passes **parameters** instead of concatenating user input into Cypher.
- Results are **consumed inside the transaction callback** via `result.list(...)`, avoiding returning a lazy `Result` after closing the Session.
- Returns a two-field DTO rather than raw nodes/paths exposing uncontracted properties.
- Enforces a three-hop upper bound, tenant filter, row limit, and tie-breaker.

This is a **read** example. Tenant/user authorization must still be checked at the service layer before calling, because a tenant parameter in a query does not prove the caller is authorized to view that data.

### 11.3. Reading Paths When Routes Are Needed

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.types.Path;
import org.neo4j.driver.types.Node;
import java.util.ArrayList;
import java.util.List;

static List<String> userSequence(Record record) {
    Path path = record.get("path").asPath();
    List<String> ids = new ArrayList<>();
    for (Node node : path.nodes()) {
        ids.add(node.get("userId").asString());
    }
    return ids;
}
```

This assumes the query runs `RETURN p AS path` and every node along the path carries `userId`. **Do not apply blindly** to paths containing Articles or Topics; if mixed node labels appear, inspect labels/properties or build the projection directly in Cypher.

### 11.4. Transaction Callbacks Can Be Re-Executed

Read transaction functions may be retried by the driver on eligible transient errors. Therefore:

- Keep callbacks **purely read-oriented**; do not send emails, write non-idempotent analytics, or trigger external side effects.
- Do not invoke `executeRead` and run `CREATE`/`DELETE` just because the code compiles; pick read vs. write transaction functions to match the operation.
- When using streaming, reactive, or async APIs, manage result/session lifecycles according to **the chosen API model**, without mixing blocking and reactive patterns haphazardly.
- Do not treat an HTTP timeout as proof the server never ran the query or that a write transaction rolled back.

### 11.5. Limiting Transaction Duration

When queries risk costly traversals, the Java driver accepts transaction timeouts through supported APIs:

```java
import java.time.Duration;
import org.neo4j.driver.TransactionConfig;

TransactionConfig config = TransactionConfig.builder()
    .withTimeout(Duration.ofSeconds(3))
    .build();

// Example invoking a transaction function with a transaction-level timeout:
// session.executeRead(tx -> { ... }, config);
```

Timeouts are **resource guardrails**, not a license to run unbounded queries. Also constrain hop counts, output size, overall request budgets, concurrency, and rate limits. An overly complex query can still burn significant resources before the timeout takes effect.

## 12. Parameterization, Cypher Plan Cache, and Dynamic Queries

Neo4j uses a query planner and can reuse cached plans effectively. Parameterized queries generally provide clear benefits:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
RETURN u.displayName;
```

Java passes `tenantId/userId` via parameters. **Do not** concatenate strings:

```java
// ANTI-PATTERN: userId could contain Cypher syntax.
String query = "MATCH (u:User {userId: '" + userId +
    "'}) RETURN u";
```

String concatenation creates injection risks, undermines plan reuse, and complicates input validation.

### 12.1. Do Not Parameterize Labels/Types Like Ordinary Property Values

Dynamic label and relationship type representations depend on Cypher/Neo4j versions. Do not assume:

```cypher
// Not a standard value-parameter substitution pattern.
MATCH (n:$label)-[:$type]->(m)
RETURN m;
```

works like `$userId`. For an API supporting a few permitted path shapes, a simple and safe approach is **selecting from a controlled set of query templates**:

```java
enum TraversalKind {
    FOLLOWING,
    AUTHORED_ARTICLES
}

static String queryFor(TraversalKind kind) {
    return switch (kind) {
        case FOLLOWING -> """
            MATCH (u:User {tenantId:$tenantId,userId:$userId})
            MATCH (u)-[:FOLLOWS]->(v:User)
            WHERE v.tenantId=$tenantId
            RETURN v.userId AS id
            """;
        case AUTHORED_ARTICLES -> """
            MATCH (u:User {tenantId:$tenantId,userId:$userId})
            MATCH (u)-[:AUTHORED]->(a:Article)
            WHERE a.tenantId=$tenantId
            RETURN a.articleId AS id
            """;
    };
}
```

If your Neo4j version supports specialized dynamic label/type syntax, consult that version's documentation and verify its plans. Even with dynamic syntax, **allowlist values** against caller permissions; the query engine does not enforce business authorization automatically.

### 12.2. User-Supplied Hop Counts

Never splice a user-supplied `maxHops` directly into raw Cypher syntax:

```java
// DO NOT do this when maxHops comes from untrusted input.
String query = "MATCH p=(u)-[:FOLLOWS*1.." +
    maxHops + "]->(v) RETURN p";
```

Cypher versions differ in expressing variable-length/quantified patterns. In a foundational API, select from a few query templates with fixed bounds such as `1..2` or `1..3`; allowlist `maxHops` to 1–3 or 1–4 and bound query timeouts. Never accept `500` to "search up to 500 hops" merely because Java parses the integer.

### 12.3. Database Names, URIs, and ACLs Are Not Cypher Parameters

Session database routing, Bolt URIs, credentials, and tenant authorization live **outside** the Cypher parameter map. Never accept an arbitrary database name from an HTTP query parameter if doing so lets users access unauthorized databases. Use connection identity, roles/privileges, and application authorization to block cross-tenant access.

## 13. Supernodes, Degree Skew, and Modeling Traversal Direction

Not all nodes of the same label have similar degrees. An ordinary user may have 20 followers, while a prominent account has 10 million followers. This property is called **degree skew** and heavily affects traversal.

### 13.1. From an Indexed Anchor to a Supernode

```cypher
MATCH (celebrity:User {tenantId: $tenantId, userId: $celebrityId})
MATCH (follower:User)-[:FOLLOWS]->(celebrity)
WHERE follower.tenantId = $tenantId
RETURN follower.userId
LIMIT 20;
```

A constraint/index finds the celebrity quickly, yet listing followers can touch **vast numbers of inbound relationships**. `LIMIT` may bound output in some execution plans, yet does not guarantee low total cost if sorting/filtering is needed or the planner chooses another path.

If the API wants "20 most recent followers", timestamps and sorting are needed:

```cypher
MATCH (celebrity:User {tenantId: $tenantId, userId: $celebrityId})
MATCH (follower:User)-[follow:FOLLOWS]->(celebrity)
WHERE follower.tenantId = $tenantId
  AND follow.since IS NOT NULL
RETURN follower.userId AS followerId, follow.since AS since
ORDER BY since DESC, followerId ASC
LIMIT $limit;
```

If the celebrity has millions of inbound relationships, sorting expanded edges becomes expensive. **An index on `User.tenantId/userId` does not sort adjacency lists by `follow.since`.** Depending on the workload, you may need a dedicated recent-followers read model, time-bucketed nodes, or a query starting from a different anchor.

### 13.2. Relationship Direction Is Part of the Design

With `(:User)-[:FOLLOWS]->(:User)`:

- "Whom am I following?" → expand **outgoing** from me.
- "Who follows me?" → expand **incoming** into me.
- "Connected in either direction?" → undirected pattern, potentially expanding much more.

Do not drop direction to make a "more general query" if business logic needs only one direction. Using `-[:FOLLOWS]-` can widen the match space substantially and alter semantics.

### 13.3. Does Splitting Relationships into Buckets Actually Help?

High-fan-out links can be modeled through intermediate nodes or buckets:

```text
(:User)-[:OWNS_FOLLOW_BUCKET]->(:FollowBucket)
(:FollowBucket)-[:CONTAINS]->(:User)
```

However, this **increases hop count** and complicates queries. Do not add buckets reflexively on every supernode. Measure first:

1. Which queries are actually slow (inbound, outbound, time-filtered?).
2. How degrees are distributed (p50, p95, p99, max).
3. Whether stable sorting/pagination is required.
4. Whether a separate read model/materialized view works better than changing the core graph model.
5. How much freshness lag is acceptable for derived data.

An indexed anchor **is necessary in many queries**, yet for supernodes you must also manage **how many relationships are expanded**.

### 13.4. Unintended Cartesian Products

A query:

```cypher
MATCH (u:User {tenantId: $tenantId})
MATCH (t:Topic {tenantId: $tenantId})
RETURN u.userId, t.slug
LIMIT 20;
```

Without a connecting relationship or join predicate, this logically forms a **Cartesian product** of Users and Topics within the tenant. With 100,000 Users and 1,000 Topics, the candidate space reaches 100 million pairs before downstream steps.

If the intent is articles written by a user tagged with a topic, write the explicit relationship pattern:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (u)-[:AUTHORED]->(a:Article)
      -[:TAGGED_WITH]->(t:Topic)
WHERE a.tenantId = $tenantId AND t.tenantId = $tenantId
RETURN a.articleId AS articleId, t.slug AS topic;
```

Some queries intentionally use Cartesian products (e.g., combining two tiny sets), yet in traversal APIs they usually signal **a missing join condition**.

### 13.5. OPTIONAL MATCH Is Not INNER JOIN

A user with no articles may still need to appear in a profile API:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
OPTIONAL MATCH (u)-[:AUTHORED]->(a:Article)
WHERE a.tenantId = $tenantId
RETURN u.userId AS userId,
       count(a) AS articleCount;
```

`OPTIONAL MATCH` preserves u's row when no matching Article exists, leaving optional variables null. If you add `a.publishedAt > ...` in a later `WHERE` clause after `OPTIONAL MATCH` in a way that discards null rows, you accidentally turn the optional match into an inner join.

With `OPTIONAL MATCH`, track **which `MATCH` a `WHERE` binds to**, null behavior, and aggregation. Use it when you genuinely want to preserve root entities lacking links.

## 14. Protecting Tenants, Personal Data, and Query Load

Graph queries can traverse multi-hop relationships, so security boundaries cannot live only as a filter on the starting node.

### 14.1. Tenant-Safe Traversal Requires Multiple Layers

A multi-tenant design should:

1. **Authenticate** the caller and derive the tenant from trusted identity.
2. **Authorize** the traversal type and root resource.
3. **Restrict nodes/relationships** allowed to appear in paths.
4. **Guard write paths** so forbidden cross-tenant edges are never created.
5. **Protect resources** with hop bounds, limits, timeouts, and concurrency/rate limits.
6. **Project minimally** to avoid returning properties outside the API contract.

Example:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH p = (u)-[:FOLLOWS*1..3]->(other:User)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT other.userId AS id
LIMIT $limit;
```

The `all(...)` predicate is a logical barrier, **not a guarantee the engine expands only intra-tenant nodes** before filtering. A graph polluted with cross-tenant edges creates both performance and security problems. Enforce the invariant when creating relationships rather than relying purely on post-filters.

### 14.2. Relationships Can Leak Information Even When Nodes Are Masked

Suppose a tenant A User has an edge to a sensitive node in tenant B. If an API lets callers ask "is there a connection to user X?" without checking endpoint permissions, returning true/false—or even response timing—can reveal graph structure. **Do not merely hide `displayName` and call it safe**.

Queries must constrain valid nodes/edges, paired with API/business-layer authorization. Neo4j offers role/privilege access control depending on edition; configure it properly without replacing application-level business authorization.

### 14.3. Blocking Arbitrary Client-Requested Depth and Output Size

An API like:

```text
GET /graph/reachable?userId=u-42&maxHops=1000&limit=1000000
```

must never execute unchecked. Guardrails should include:

- `maxHops` restricted to a small benchmarked set, e.g., 1–3.
- Hard cap on `limit`, e.g., at most 100 candidates in the relevant API.
- Transaction/request timeouts and concurrent query limits.
- Rate limits per principal/tenant, especially near supernodes.
- Circuit breaking when the Neo4j cluster is overloaded, avoiding retry storms.
- Auditing logical query types without logging full properties, raw paths, or tokens.

These numbers are **illustrative**; real budgets must be measured against graph size, p95/p99 degree, and SLAs. If deep graph analysis is required, use dedicated batch/analytics workflows rather than allowing 1,000-hop synchronous HTTP requests.

### 14.4. Do Not Create Indexes Indiscriminately

Indexes consume disk/memory and must be maintained on property writes. If a workload accesses Articles exclusively via `AUTHORED` from uniquely indexed Users, a secondary index on `Article.title` may not help. Identify **predicates used as anchors or heavy filters** first, then add targeted indexes/constraints.

Adding a composite index can change plans for unrelated queries; check `EXPLAIN`/`PROFILE` before and after on representative data. On large datasets, index population carries operational cost and requires tracking population time and online status.

## 15. When to Choose Neo4j Traversal Over Other Stores

In the module's polyglot architecture, each store excels at a different access group:

| Query / Use Case | Store Worth Considering | Why |
|---|---|---|
| Find Users within at most 3 `FOLLOWS` hops | **Neo4j** | Relationship traversal and path patterns fit directly |
| Find shortest connection path between two accounts | **Neo4j** | Graph traversal; weigh depth and algorithm |
| Fetch Product profile by ID and filter document attributes | **MongoDB** | Document model and rich indexes/filters fit well |
| Cache precomputed recommendations per user | **Redis** | Key-value/read model with TTL and invalidation |
| Store high-volume events by customer and time range | **Cassandra** | Partition/clustering keys fit high-throughput access |
| Multi-hop user–order links and cohort analysis | **Neo4j** | Purpose-built path matching and graph model |

This does not mean a graph database beats MongoDB for every join, nor that Redis cannot hold friend lists. Choose based on **actual queries, data volume, consistency, update frequency, and operational cost**.

### 15.1. Graph Projections and Sources of Truth

Suppose authoritative Orders live in MongoDB while Neo4j stores only:

```text
(:User)-[:PLACED]->(:Order)-[:CONTAINS]->(:Product)
```

A MongoDB transaction stores the Order and an outbox event. Consumers read events and update Neo4j. In this setup:

- Neo4j is a **projection/read model** and can lag behind MongoDB commits.
- Anchoring on `Order(tenantId,orderId)` requires an appropriate constraint/index.
- Events carry event IDs/revisions; consumers must tolerate duplicate and out-of-order delivery.
- When the graph lacks an edge due to lag, the API must not silently treat that as proof "Order does not exist".
- You must support **rebuilding/reconciling** the projection from the authoritative source.

No automatic ACID transaction spans MongoDB, Redis, Cassandra, and Neo4j merely because a Java service holds all four drivers in one method.

### 15.2. Idempotent Edge Updates

An edge-creation pattern:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
MATCH (a:Article {tenantId: $tenantId, articleId: $articleId})
MERGE (u)-[r:BOOKMARKED]->(a)
ON CREATE SET r.createdAt = datetime()
RETURN r.createdAt AS createdAt;
```

`MERGE` helps avoid duplicate edges when **the same pattern executes sequentially under proper conditions**, yet is not an exactly-once guarantee across arbitrary concurrency and side effects. When concurrent redelivery can occur, pair appropriate identity/transaction strategies—such as a dedicated bookmark identity or version-supported constraints—with application idempotency.

### 15.3. Mutating Graphs Mean Shifting Results

Users add/remove `FOLLOWS` while recommendation jobs run; a path seen in Neo4j can vanish before the API calls another service. This follows from a **mutable** graph. When business decisions have legal or financial weight, never validate solely against a stale traversal snapshot; verify invariants at the authoritative source within proper transaction boundaries.

For recommendations/feeds, eventual consistency is often fine. For permissions, authentication, or payments, specify consistency guarantees and refresh/revocation policies explicitly.

## 16. Testing Cypher Path Patterns and Indexed Anchors

An integration test should do more than assert the number of rows Java returns. It must verify **path direction, depth, tenant isolation**, active indexes, cycle/duplicate-path behavior, and stability under high cardinality.

### 16.1. Functional Tests on a Small Graph

Using the seed data from Section 2:

```text
u-42 -> u-51 -> u-90
  |
  +----> u-73
```

Query:

```cypher
MATCH (start:User {tenantId: 't-7', userId: 'u-42'})
MATCH p = (start)-[:FOLLOWS*1..3]->(target:User)
WHERE target.userId <> 'u-42'
  AND all(n IN nodes(p) WHERE n.tenantId = 't-7')
RETURN target.userId AS id, min(length(p)) AS hops
ORDER BY hops ASC, id ASC;
```

Expected output on the seeded graph before adding edges:

| ID | Minimum Hops |
|---|---:|
| `u-51` | 1 |
| `u-73` | 1 |
| `u-90` | 2 |

If the query returns `u-90` at 1 hop, test data may contain an extra direct edge. If it returns `u-42`, inspect source-exclusion and cycle filters. **Never assert fixed graph outputs against a shared, mutating database**.

### 16.2. Introducing a Cycle to Test Path Semantics

In an isolated test database:

```cypher
MATCH (u90:User {tenantId: 't-7', userId: 'u-90'})
MATCH (u42:User {tenantId: 't-7', userId: 'u-42'})
MERGE (u90)-[:FOLLOWS]->(u42);
```

Now the path `u-42 → u-51 → u-90 → u-42` exists. Check:

1. Can `*1..3` match a path returning to the source?
2. Does `target.userId <> 'u-42'` exclude the source from output?
3. How does a node-uniqueness condition (if added) change results?
4. Do `count(p)` and `count(DISTINCT target)` still match?
5. If `->` is replaced with an undirected relationship, do extra paths and costs appear?

Do not seed cycles into production. When cleaning up tests in a shared test database, isolate by tenant/test IDs or reset a dedicated test database/fixture.

### 16.3. Verifying Indexes Are Actually Online

After creating constraints:

```cypher
SHOW CONSTRAINTS;
SHOW INDEXES;
```

Verify the constraint backing index is ready per your version, then run:

```cypher
EXPLAIN
MATCH (u:User {tenantId: $tenantId, userId: $userId})
RETURN u;
```

A healthy plan typically shows an index seek for this key. If you see a `LabelScan` on a large dataset despite having created the index, check:

- Do label and property names match exactly (including case)?
- Are parameter types aligned with indexed values?
- Does the predicate cover the required composite key?
- Has the index finished populating and come online?
- Are statistics, cardinality, or engine/version behaviors affecting plan choice?

Plans on tiny datasets can differ from production. Never declare an index "ineffective" based on a test database containing 4 Users.

### 16.4. Advanced Test Matrix

| Scenario | What to Verify |
|---|---|
| Valid composite-key source user | Looks up exactly one node in the tenant |
| Missing source user | Returns empty without scanning/guessing other Users |
| Two tenants sharing `userId = 'u-42'` | Tenant lookup never mixes data |
| Corrupt cross-tenant relationship in data | API never returns paths traversing another tenant |
| Reversed follow relationship | One-hop query does not return reverse followers |
| Multiple paths to one endpoint | `DISTINCT endpoint` / `min(length(p))` returns right counts |
| Three-hop cycle | No infinite loop; node-uniqueness policy upheld |
| Zero-hop path | `*0..3` matches contract without self-recommending source |
| Raising `maxHops` from 2 to 3 | Measure cardinality/DB hits growth and enforce bounds |
| Supernode source | Query stays within timeout/memory or is safely rejected |
| Popular topic, user follows few | Compare planner anchoring at User vs. Topic |
| Niche topic, user follows many | Compare plans/costs under flipped cardinalities |
| Both endpoints uniquely indexed | Shortest path avoids full-label scans |
| Multiple equal-length shortest paths | Code does not rely on arbitrary tie choice unless defined |
| `FOLLOWS` added/removed between pages 1 and 2 | Understand and test duplicate/skip drift |
| Reader encounters transient DB failure | Java transaction function retries safely without side effects |
| Large query result | Driver consumes/streams boundedly; session lifecycle intact |
| Adding an index under write load | Measure write latency, disk, and plan impact |
| Injection attempt in `userId`/`slug` | Parameters keep input as data, never Cypher syntax |

### 16.5. Testing the Java Driver at the Service Layer

Using JUnit 5, a dedicated Neo4j instance, and `UserGraphQueries` from Section 11:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class UserGraphQueriesTest {
    private final UserGraphQueries queries;

    // Fixture initializes Neo4j Driver, database, and isolated seed graph
    // in actual integration test setup.
    UserGraphQueriesTest(UserGraphQueries queries) {
        this.queries = queries;
    }

    @Test
    void traversesFromIndexedUserAndReturnsMinHops() {
        List<ReachableUser> found =
            queries.findReachable("t-7", "u-42", 10);
        assertEquals(List.of(
            new ReachableUser("u-51", 1),
            new ReachableUser("u-73", 1),
            new ReachableUser("u-90", 2)
        ), found);
    }
}
```

This is an **illustrative test skeleton**, not a standalone runnable test: the `UserGraphQueries` constructor dependency must be supplied by a fixture or test framework, and seed data must exist in a clean test database. Standard JUnit 5 without registered parameter resolvers will not instantiate a test class taking a constructor argument automatically. Set up via `@BeforeEach`/factories or Spring Boot integration test injection; **do not copy this skeleton verbatim without its fixture**.

A production-grade test setup should include:

- A version-matched Neo4j test instance, Neo4j Test Harness, or Testcontainers.
- Constraint/index creation in migration setup.
- Transactional seeding and cleanup keeping tests independent.
- Assertions on *business keys and ordering* where deterministic output is required.
- `EXPLAIN/PROFILE` checks on representative large datasets rather than brittle assertions on minor operator names across versions.

### 16.6. Realistic Benchmarks Must Vary Degree Distributions

Test at least three datasets:

1. **Sparse graph:** 100,000 Users, each following 2–5 people.
2. **Medium graph:** 100,000 Users, averaging 30–50 follows, with cycles.
3. **Skewed graph:** most Users have a few follows, while 0.1% have hundreds of thousands of inbound links.

For each dataset, compare:

- Unanchored queries vs. queries anchored by indexed `tenantId + userId`.
- One hop, two hops, three hops.
- With and without `status`/`tenant` filters.
- `RETURN p` vs. `RETURN candidateId, min(hops)`.
- Anchoring from User vs. Topic across popularity distributions.
- Shortest path between two indexed endpoints vs. varying degrees.

Measure **p50/p95/p99 latency, DB hits, intermediate rows, heap/page cache, CPU, and bytes returned**. Never benchmark only a second cache-warmed query; test concurrent workloads and cold page cache scenarios where relevant.

## 17. Common Design Mistakes

| Mistake or Misconception | Consequence | Remedy |
|---|---|---|
| "Users are indexed, so all 3-hop queries are fast" | Expansions can still generate millions of paths | Measure degree, bound hops, `PROFILE` cardinality |
| "Writing `MATCH` first forces Neo4j to start there" | Planner can reorder access paths | Inspect `EXPLAIN/PROFILE`, refine predicates/indexes |
| "Source has `tenantId`, so the whole path is single-tenant" | Can traverse cross-tenant edges | Filter nodes/edges on path and enforce on write side |
| "`LIMIT 10` means the engine inspects only 10 paths" | Sort/aggregation/filters can process huge intermediate rows | Bound traversal early, optimize plan |
| "Unbounded `*` is safe on cyclic graphs" | Path explosion, timeouts, memory pressure | Bound hops and relationship types |
| "`DISTINCT p` returns each endpoint once" | Multiple distinct paths reach the same endpoint | `DISTINCT endpointId` or `min(length(p))` as needed |
| "`ORDER BY hops` guarantees total stability" | Arbitrary tie order among equal-hop nodes | Add business-key tie-breaker |
| "`SKIP/LIMIT` gives a consistent snapshot across HTTP requests" | Graph mutations duplicate/skip items | Scoped keyset/cursor or materialized snapshot |
| "`shortestPath` always minimizes total edge weight" | Fewest hops differs from lowest cost | Use an appropriate weighted path algorithm |
| "Topic is indexed, so expanding from Topic is always best" | Popular topics link millions of articles | Compare anchor selectivity and fan-out |
| "Omitting direction gives the same result as directed" | Traverses relationships in both directions | Specify the business-required direction |
| "`OPTIONAL MATCH` behaves just like `MATCH`" | Can drop users without articles | Understand null semantics/`WHERE` placement |
| "Concatenating user input into Cypher strings is easier" | Injection risk and poor plan caching | Parameterize values; allowlist labels/types |
| "Returning lazy `Result` after closing `Session` works" | Unconsumed lazy result fails | Materialize or stream within lifecycle |
| "One `Session` can be shared across all HTTP threads" | Violates driver concurrency contract | Short-lived `Session` per unit of work |
| "`executeRead` callbacks run only once" | Driver retries on transient errors | Keep callbacks pure with no side effects |
| "A regular index guarantees tenant uniqueness" | Duplicate business IDs can arise | Tenant+ID uniqueness constraint |
| "`MERGE` blocks duplicate edges under all races" | Concurrency and pattern identity can create duplicates | Proper constraints/transactions/idempotency |
| "Returning raw nodes/paths is safe if frontend filters" | Leaks unauthorized properties/links | Authorize and project on the backend |
| "Neo4j transactions atomically update Redis/Cassandra/MongoDB" | Cross-store inconsistency | Source of truth, outbox, idempotent consumers |

## 18. Path Query Design Checklist

Before shipping a traversal query to production:

1. **Business question:** do you need endpoints, one path, all paths, shortest hops, or minimum weighted cost?
2. **Anchor:** are source/target located via indexed business keys?
3. **Indexes:** are unique constraints/range indexes defined on the right label/property tuples and online?
4. **Direction and type:** are you traversing only valid relationship semantics rather than overly broad patterns?
5. **Hop bound:** is an upper bound defined and benchmarked?
6. **Tenant/authorization:** do all intermediate nodes and endpoints satisfy security policies?
7. **Cardinality:** are supernodes, cycles, degree skew, and duplicate paths accounted for?
8. **Projection:** do results return only needed fields, omitting raw paths and sensitive properties?
9. **Ordering/pagination:** are tie-breakers present and concurrent-mutation semantics clear?
10. **Plan:** have `EXPLAIN`/`PROFILE` been inspected on representative data for rows, DB hits, and Sort/Expand?
11. **Java lifecycle:** long-lived Driver, short-lived Session, consumed Result, retry-safe callbacks?
12. **Resource budget:** limits, timeouts, concurrency caps, and p95/p99 monitoring in place?
13. **Read model:** if traversals are too deep or heavy, is precomputation, caching, or GDS appropriate?
14. **Consistency:** is the graph authoritative or a potentially lagging projection from MongoDB/Cassandra?
15. **Tests:** are missing sources, cross-tenant links, cycles, duplicate paths, supernodes, and injection tested?

## 19. Hands-On Exercises

### Exercise 1 — Writing an Indexed-Anchor Query Pattern

Given the graph:

```text
(:User {tenantId, userId})
  -[:FOLLOWS]->
(:User)
  -[:AUTHORED]->
(:Article {tenantId, articleId, publishedAt})
  -[:TAGGED_WITH]->
(:Topic {tenantId, slug})
```

Return at most 20 articles written by people `u-42` follows, tagged with Topic `java`.

1. Write a query anchored at `User(tenantId,userId)`.
2. Specify explicit directions for `FOLLOWS`, `AUTHORED`, and `TAGGED_WITH`.
3. Enforce tenant scope on intermediate nodes and endpoints.
4. Return `articleId`, `title`, and `publishedAt`, avoiding raw paths.
5. Sort by `publishedAt DESC` with `articleId` as tie-breaker.
6. Identify minimum constraints/indexes for the anchor; explain why a Topic index might not outperform a User anchor.

### Exercise 2 — Two Competing Anchor Candidates

Dataset:

```text
Tenant A:
  User u-42 follows 10 authors.
  Topic java is attached to 2,000,000 Articles.

Tenant B:
  User u-99 follows 200,000 authors.
  Topic niche is attached to 12 Articles.
```

Tasks:

1. Propose two semantically equivalent Cypher queries—one written from User, one from Topic.
2. Predict which anchor wins for each tenant and state your assumptions.
3. Run `EXPLAIN` to see which index the planner selects.
4. Run `PROFILE` on representative data to measure DB hits/rows/latency.
5. Explain why `MATCH` statement order does not force Neo4j to pick your preferred anchor.

### Exercise 3 — Path Explosion and Cycles

The graph has an average outgoing `FOLLOWS` degree of 40 and some Users have 100,000 followers.

1. Roughly estimate candidate walks at 2, 3, and 4 hops ignoring overlaps.
2. Compare `[:FOLLOWS*1..3]` with `[:FOLLOWS*]`.
3. Add a cycle returning to the root User; make the query exclude the source from output.
4. Distinguish **node repetition** from **relationship repetition** in pattern semantics.
5. Write `RETURN count(p), count(DISTINCT endpoint)` and explain the difference.
6. Propose resource limits when the root User is a supernode.

### Exercise 4 — Shortest Path and Path Length

Users `u-42` and `u-90` have a 2-hop path and also a 3-hop path.

1. Write a query finding one shortest path with an upper bound of 6.
2. Explain why `length(p)` returns relationship count.
3. What happens if two 2-hop shortest paths exist?
4. If relationships have a positive `cost` weight, why might fewest hops not equal lowest cost?
5. When should you consider GDS or a weighted shortest-path algorithm?
6. If a cross-tenant path is shorter, may the API return it? Propose policy and tests.

### Exercise 5 — Index Selection and Reading Plans

Your team has the constraint:

```cypher
CREATE CONSTRAINT user_identity IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.userId) IS UNIQUE;
```

Tasks:

1. Write a query looking up one user by both properties.
2. Write a query filtering only `status = 'ACTIVE'`; explain why it may scan many Users.
3. Identify index seek and expand operators in a sample plan.
4. Distinguish `EXPLAIN` estimated rows from `PROFILE` actual rows/DB hits.
5. If a query returns 20 candidates yet `VarLengthExpand` generates 500,000 rows, state three ways to reduce cost.

### Exercise 6 — Java Service with the Neo4j Driver

Implement `GET /users/{id}/reachable?maxHops=3&limit=30`:

1. Maintain one long-lived `Driver` and per-request short-lived Sessions.
2. Restrict `maxHops` to a benchmarked allowlist (e.g., 1, 2, 3).
3. Use a parameter map; never concatenate raw user IDs into Cypher.
4. Enforce tenant scope and authorization from authenticated identity.
5. Return `{userId, minHops}` DTOs with stable ordering.
6. Consume `Result` inside the transaction callback and never share a Session across threads.
7. Handle timeouts/transient errors without side effects.
8. Write tests for missing source, cross-tenant paths, cycles, and duplicate results.

### Exercise 7 — Neo4j as a Read Model for MongoDB Orders

MongoDB is the source of truth for Orders; Neo4j stores a User–Order–Product graph for product recommendations.

1. Define uniqueness constraints for `Order(tenantId, orderId)` and User keys.
2. Design event IDs/revisions from an outbox.
3. Write Cypher to create/update `PLACED` or `CONTAINS` relationships when consumers receive events.
4. Describe how to handle duplicate/reordered events without duplicating relationships.
5. When the Neo4j projection lags by 30 seconds, what should the API return for a newly placed order?
6. If Neo4j must be rebuilt, what data is pulled from MongoDB and in what order?

### Exercise 8 — Testing Two Pages of Results

An API returns reachable Users ordered by `(minHops ASC, userId ASC)`.

1. Write the page-1 query with limit 10.
2. Insert a candidate with the same `minHops` yet a smaller `userId` than the last item on page 1.
3. Check whether `SKIP/LIMIT` on page 2 produces duplicates or skips.
4. Write a keyset cursor based on `(minHops, userId)`.
5. State the limitation of keyset pagination when a new relationship changes `minHops`.
6. Propose how to materialize lists when reports require a fixed snapshot.

### Self-Check Questions

1. At which step does an indexed anchor reduce query cost?
2. Why can looking up a Topic via a unique index still cause a very expensive traversal?
3. How does `(a)-[:FOLLOWS]->(b)` differ in meaning from `(a)<-[:FOLLOWS]-(b)`?
4. Does `(a)-[:FOLLOWS]-(b)` alter the stored direction of an edge?
5. How does `*1..3` differ from `*0..3` and `*1..`?
6. Does `length(p)` count nodes or relationships?
7. Why can the same endpoint appear multiple times when returning path matches?
8. How does `DISTINCT p` differ from `DISTINCT endpointId`?
9. Why is `min(length(p))` not automatically the optimal shortest-path algorithm for every graph?
10. Does hop-based `shortestPath` minimize total edge cost?
11. When should you anchor both source and target?
12. Why can't you rely on `MATCH` statement order to guarantee the planner picks a specific index?
13. What is the key difference between `EXPLAIN` and `PROFILE`?
14. What do `NodeByLabelScan` and `NodeUniqueIndexSeek` indicate?
15. If `VarLengthExpand` emits millions of rows despite `LIMIT 10`, where is the bottleneck?
16. If a tenant A User has an edge to a tenant B User, is filtering only the source by tenant secure?
17. Why doesn't query parameterization automatically enforce tenant access control?
18. Why shouldn't you return a lazy `Result` after closing a Session?
19. Can a Java `executeRead` callback run more than once, and what must stay out of it?
20. When should a graph be a potentially lagging projection rather than the primary transactional source?

## 20. Conclusion and Key Principles

**Path patterns determine which relationships Neo4j must traverse; indexed starting points determine how many candidate nodes Neo4j starts from.** A well-designed graph query generally:

- Anchors on **constrained/indexed business keys** such as `User(tenantId,userId)` or `Topic(tenantId,slug)`.
- Specifies the exact **direction and relationship type**.
- **Bounds hops** and selects an algorithm matching the goal: endpoints, concrete paths, shortest hops, or weighted shortest path.
- Enforces tenant/authorization across **the entire traversed scope**, while blocking cross-tenant edges on writes.
- Returns small projections with tie-breakers and clear pagination contracts.
- Verifies **EXPLAIN/PROFILE**, especially DB hits and rows after `Expand`/`VarLengthExpand`.
- Measures the impact of **supernodes, cycles, degree skew**, and graph mutations over time.
- In Java, uses a **long-lived Driver**, short-lived Sessions, parameterized queries, retry-safe transaction callbacks, and minimal DTOs.

In systems combining MongoDB, Redis, Cassandra, and Neo4j, keep consistency boundaries clear: Neo4j excels at **relationship traversal** and graph queries, yet never replaces transactions at an authoritative store elsewhere. A **fast index lookup does not make a deep traversal cheap**; solid optimization combines anchors, path bounds, query plans, security, and resource limits.
