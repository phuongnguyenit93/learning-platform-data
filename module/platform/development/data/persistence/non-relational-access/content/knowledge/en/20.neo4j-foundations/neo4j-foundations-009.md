# Query Plans and Relationship Expansion Cost

A Java application uses Neo4j to recommend prerequisite skills in a learning path. The Cypher query looks tiny:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES*1..5]->(dep:Skill)
RETURN DISTINCT dep.skillId;
```

Yet if each skill leads to dozens of others, traversed edges and paths grow rapidly with depth. `DISTINCT` deduplicates records only **after they are generated in an earlier stage of the plan**; it does not stop the database from traversing expensive paths. Moreover, if starting node `s` lacks an index lookup, the query scans nodes even before touching the first edge.

This lesson belongs to the **Neo4j Foundations** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`: learning how Java applications access NoSQL models including MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), while evaluating drivers, reads/writes, indexes, consistency, transactions, scaling, and error handling. Here we focus on **Cypher execution plans and relationship expansion cost**: reading `EXPLAIN`/`PROFILE`, indexing starting nodes, cardinality/fan-out, `Expand(All)`/`Expand(Into)`, variable-length paths, supernodes, filtering, limiting results, and integrating **Neo4j Java Driver 5.x**.

> **Key idea:** Graph queries are never evaluated by Cypher line count or returned node count alone. Ask: **which node do we start at, how is it located, how many edges fan out at each step, how deep does it go, how many intermediate rows are produced, and when are filters applied?**

## 1. Graph Traversal Excels, Yet Is Never Free

Neo4j models data as **nodes**, **relationships**, and **properties**. Once a starting node is known, following its direct relationships is natural—making Neo4j well suited for recommendations, skill dependencies, routing, relationship-based access control, and interaction networks.

However, "fast relationship traversal" does not mean "arbitrary traversal is always fast". A graph with millions of nodes and hundreds of millions of edges can serve **one-hop queries from a selective node** smoothly, while **five- or six-hop expansions from a massive hub** explode past endpoint budgets.

```mermaid
flowchart LR
  U["Skill: spring"] -->|REQUIRES| J["Skill: java"]
  U -->|REQUIRES| H["Skill: http"]
  J -->|REQUIRES| O["Skill: oop"]
  J -->|REQUIRES| C["Skill: collections"]
  O -->|REQUIRES| T["Skill: types"]
  C -->|REQUIRES| T
```

In this graph, **multiple paths** connect `spring` to `types`. When the goal is "a unique list of skills", do not confuse *path count* with *skill count*. When the goal is "every dependency explanation route", path count itself must be governed by depth and cost limits.

### 1.1. Five Common Cost Drivers

| Cost Driver | Manifestation | How to Observe |
| --- | --- | --- |
| **Locating starting nodes** | Label scan vs. index seek | Operators `NodeByLabelScan`, `NodeIndexSeek`… |
| **Relationship expansion** | Reading edges by direction/type and emitting neighbors | `Expand(All)`, `Expand(Into)`, variable-length operators |
| **Intermediate cardinality** | One input row fanning out into many rows | `Rows`, `Estimated Rows` at each operator |
| **Post-processing / sorting** | `DISTINCT`, `ORDER BY`, `collect`, joins | `Distinct`, `Sort`, `Aggregation`, memory |
| **I/O and resource usage** | CPU, page cache, disk, memory, time, connections | `DB Hits`, page cache, allocated memory, latency |

There is no universal "each relationship costs X ms" constant. Real cost depends on data, degree distributions, indexes, storage layout, cache warmth, query runtime, hardware, and concurrent load.

## 2. Illustrative Dataset: Skills and Prerequisites

Suppose a learning platform stores:

- `(:Skill {tenantId, skillId, name, active})`: a tenant-scoped skill.
- `(:Course {tenantId, courseId, title})`: a course.
- `(:User {tenantId, userId})`: a learner.
- `(Skill)-[:REQUIRES]->(Skill)`: left skill **requires** right skill.
- `(User)-[:ENROLLED_IN]->(Course)` and `(Course)-[:TEACHES]->(Skill)`: relationships powering recommendations.

First create an index for looking up nodes by `(tenantId, skillId)`:

```cypher
CREATE RANGE INDEX skill_identity_lookup IF NOT EXISTS
FOR (s:Skill)
ON (s.tenantId, s.skillId);
```

A composite index supports lookups matching that pair. If business rules also require **uniqueness**, a plain range index **is not** a unique constraint; declare a uniqueness constraint supported by your Neo4j edition/version after cleaning duplicates. Never create redundant indexes overlapping a constraint's backing index needlessly.

Sample seed data (strictly for practice environments):

```cypher
UNWIND [
  {id: 'spring', name: 'Spring'},
  {id: 'java', name: 'Java'},
  {id: 'http', name: 'HTTP'},
  {id: 'oop', name: 'OOP'},
  {id: 'collections', name: 'Collections'},
  {id: 'types', name: 'Type systems'}
] AS item
MERGE (s:Skill {tenantId: 't1', skillId: item.id})
SET s.name = item.name, s.active = true;

MATCH (spring:Skill {tenantId: 't1', skillId: 'spring'})
MATCH (java:Skill {tenantId: 't1', skillId: 'java'})
MATCH (http:Skill {tenantId: 't1', skillId: 'http'})
MATCH (oop:Skill {tenantId: 't1', skillId: 'oop'})
MATCH (coll:Skill {tenantId: 't1', skillId: 'collections'})
MATCH (types:Skill {tenantId: 't1', skillId: 'types'})
MERGE (spring)-[:REQUIRES]->(java)
MERGE (spring)-[:REQUIRES]->(http)
MERGE (java)-[:REQUIRES]->(oop)
MERGE (java)-[:REQUIRES]->(coll)
MERGE (oop)-[:REQUIRES]->(types)
MERGE (coll)-[:REQUIRES]->(types);
```

**Note:** `MERGE` alone does not guarantee concurrency safety against duplicate writes without constraints and safe write protocols. Production requires appropriate uniqueness constraints, authorization, and controlled updates. This dataset illustrates traversal behavior only.

### 2.1. Read Requirements

1. Look up skill `spring` in tenant `t1`.
2. Fetch **direct** prerequisites of `spring`.
3. Fetch all reachable skills within three hops.
4. Find dependency paths reaching `types`.
5. Explain why a path-enumerating query can be slower than a destination-only query.

These queries share one schema yet produce **different execution plans**, because their output goals differ.

## 3. From Cypher to a Physical Execution Plan

Cypher states **the pattern to match**, not an imperative order "read node A then edge B" in textual sequence. The Neo4j planner chooses starting points, join orders, indexes, and operators; the runtime executes those operators.

```mermaid
flowchart TD
  Q["Cypher MATCH + WHERE + RETURN"] --> P["Planner: statistics, indexes, cost estimates"]
  P --> E["Execution plan: seek/scan, expand, join, filter"]
  E --> R["Runtime processes each operator"]
  R --> O["Rows, DB hits, memory, response"]
```

Two nearly identical Cypher queries can have dramatically different speeds if one starts from an indexed selective node while the other scans millions of nodes of a label. Even a strong plan on sample data can degrade once degree distributions skew.

### 3.1. `EXPLAIN` vs. `PROFILE`

```cypher
EXPLAIN
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES]->(dep:Skill)
RETURN dep.skillId;

PROFILE
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES]->(dep:Skill)
RETURN dep.skillId;
```

- **`EXPLAIN`** prints the planned operators **without executing the query**. Great for checking index seeks, scans, expansions, and joins.
- **`PROFILE`** **executes the query** and records actual statistics like `Rows` and `DB Hits`, depending on runtime and version. Run only on workloads and datasets that can safely handle execution.
- **Severe warning:** `PROFILE` on **write** queries actually modifies data. Never run `PROFILE CREATE`, `PROFILE MERGE`, or `PROFILE DELETE` in production merely to inspect plans. Use `EXPLAIN` and proper staging/test migrations instead.

A good `EXPLAIN` estimate does not guarantee production p99 meets SLOs; a single `PROFILE` run does not replace load testing under realistic skew.

### 3.2. Plan Fields to Inspect

| Plan Field | Question to Ask |
| --- | --- |
| Operator | Is Neo4j seeking, scanning, expanding, joining, sorting, aggregating, or materializing? |
| `Estimated Rows` | How many rows did the planner expect here? |
| `Rows` | How many actual rows passed through during profiling? |
| `DB Hits` | How many logical storage accesses occurred per runtime metrics? |
| Page cache hits/misses (if shown) | How much hit RAM cache vs. disk I/O? |
| Time / memory (if supported) | Which stage dominates CPU or memory? |
| Details / variables | Which label, relationship type, property, or variable does the operator touch? |

Operator names, available metrics, and formatting **vary across Neo4j 4.x/5.x, runtimes, and editions**. Never build monitoring alerts tightly coupled to unpinned operator names.

## 4. Core Operators: Locating Starting Nodes Before Expanding Edges

Plans normally find **initial nodes** first, then expand relationships. Common operators:

| Operator / Family | General Meaning | Signal |
| --- | --- | --- |
| `NodeIndexSeek` (or variants) | Locate nodes via indexed predicates | Generally strong for selective keys |
| `NodeIndexScan` | Scan index entries | May read many index entries |
| `NodeByLabelScan` | Scan all nodes with a label | Risky when a label holds millions of nodes |
| `AllNodesScan` | Scan every node in the database | Unsuitable for unscoped hot APIs |
| `Filter` | Discard rows failing predicates | Filtering after expansion still pays traversal cost |
| `Expand(All)` | Traverse edges from a bound node to unbound neighbors | Output rows scale with matching edges |
| `Expand(Into)` | Check edges between **two already-bound nodes** | Avoids enumerating all neighbors when both ends are bound |
| `VarLengthExpand` / variants | Expand variable-length patterns | Can explode path counts with depth |
| `CartesianProduct` | Combine unrelated row sets | Cardinality multiplies aggressively |
| `Sort`, `Distinct`, `Aggregation` | Sort, deduplicate, group | Can buffer large intermediate sets in memory |

`NodeIndexSeek` does not guarantee the entire query is fast. If an index finds one node and `Expand(All)` walks millions of edges, **expansion** remains the bottleneck.

### 4.1. Cypher May Execute in a Different Order Than Written

```cypher
MATCH (user:User)-[:ENROLLED_IN]->(course:Course)
      -[:TEACHES]->(skill:Skill)
WHERE user.tenantId = $tenantId
  AND user.userId = $userId
RETURN skill.skillId;
```

The planner may start at `User` via the `(tenantId,userId)` index, or pick another strategy if statistics favor it. Never assume "MATCH reads left to right so Neo4j runs left to right"—**read the actual plan**.

### 4.2. Label Scans Are Not Always Bugs

If a label has only ten nodes, scanning may beat an index lookup. With millions of `:User` nodes, however, `NodeByLabelScan` on a user-ID lookup API warrants investigation. Avoid forcing index hints before checking selectivity, patterns, and planner configuration.

## 5. Using Indexes and Selective Predicates to Anchor Queries

An ideal **anchor** matches a unique or highly selective business key, such as `tenantId` and `skillId`:

```cypher
MATCH (s:Skill)
WHERE s.tenantId = $tenantId
  AND s.skillId = $skillId
RETURN s.name;
```

With an index and accurate statistics, Neo4j can select `NodeIndexSeek` or an equivalent indexed operator. Expected cardinality nears 1 for unique key pairs, whereas filtering solely on `active=true` matches huge node sets.

### 5.1. Index the Anchors—Not "Every Property"

```cypher
CREATE RANGE INDEX skill_identity_lookup IF NOT EXISTS
FOR (s:Skill)
ON (s.tenantId, s.skillId);

CREATE RANGE INDEX active_courses_by_tenant IF NOT EXISTS
FOR (c:Course)
ON (c.tenantId, c.active);
```

Create indexes only when query shapes and measurements justify them. Indexes consume memory/disk and slow writes. Indexing `Skill.name` won't speed up `Skill.skillId` lookups. Evaluate composite indexes against **actual predicates** rather than assuming every filter, sort, or prefix automatically accelerates like a generic relational index.

### 5.2. Node Indexes and Relationship Indexes Do Not Replace Each Other

Neo4j provides node indexes and, in respective versions, **relationship property indexes**. Still:

- Traversing `(s)-[:REQUIRES]->(dep)` once `s` is bound relies on adjacency lists on `s`, not automatically an index on `dep.name`.
- Queries starting directly from a selective `relationship property` may leverage relationship indexes depending on version.
- Indexes help **find starting nodes or candidate sets**, never reducing the edge degree of a supernode.
- Relationship type, direction, and join predicates remain essential to access patterns.

### 5.3. Uniqueness Constraints Beat Hoping "MERGE Is Enough"

In multi-tenant systems, `skillId` may repeat across tenants, making `(tenantId,skillId)` the business key. A range index speeds lookups yet never stops duplicate writes. To prevent duplicates under concurrent transactions, add an **appropriate uniqueness constraint** for your Neo4j edition/version and verified migration workflow.

For critical writes, combine transactions and constraints rather than treating `MERGE` alone as an absolute concurrency lock.

## 6. Cardinality: Rows Multiply by Graph Degree

Suppose each node averages `b` outgoing `REQUIRES` edges and traversal goes up to `d` hops. In a roughly cycle-free tree, expansions scale near:

\[
b+b^2+\cdots+b^d
\]

| Average Fan-Out `b` | Depth `d` | Expansions Across Levels 1..d (Tree Model) |
| ---: | ---: | ---: |
| 3 | 2 | 3 + 9 = 12 |
| 5 | 3 | 5 + 25 + 125 = 155 |
| 10 | 4 | 10 + 100 + 1,000 + 10,000 = 11,110 |
| 20 | 4 | 20 + 400 + 8,000 + 160,000 = 168,420 |
| 50 | 3 | 50 + 2,500 + 125,000 = 127,550 |

This gives **intuition for path explosion**, not an exact prediction formula for every Neo4j query. Real graphs have merging paths, cycles, parallel edges, varying edge types/directions, filters, and runtime optimizations; distinct endpoints can be far fewer than **paths** explored. Yet the table illustrates why increasing depth from 3 to 4 at high fan-out spikes cost exponentially.

### 6.1. Returning 1,000 Target Nodes Does Not Mean Only 1,000 Rows Were Processed

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId;
```

1,000 distinct `dep` nodes may be reached by tens of thousands of paths `p`. `DISTINCT` deduplicates outputs without necessarily preventing upstream operators from expanding all those paths.

**When the goal is reachability**, avoid binding full `p` objects unnecessarily. When concrete explanation routes are required, **bound** route counts and accept potentially larger output sizes.

### 6.2. Skewed Cardinality Estimates Lead to Poor Plans

The planner uses statistics and selectivity to estimate row counts. If most nodes have degree 2 while 1% have degree 100,000, averages hide **supernode** risk. A plan ideal for average nodes can struggle on popular nodes or large tenants.

When profiling, compare **Estimated Rows vs. Rows** at the exact operator where divergence starts rather than staring solely at total runtime.

## 7. `Expand(All)` vs. `Expand(Into)`: Knowing One End vs. Both Ends

Given skill `spring`, fetch direct dependencies:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES]->(dep:Skill)
RETURN dep.skillId;
```

After seeking `s` via index, the plan typically uses **`Expand(All)`**: traversing outgoing `REQUIRES` edges to target nodes. At degree 20, roughly 20 candidates emerge. At degree 500,000, that same short query generates massive rows.

When **both specific nodes** are known:

```cypher
MATCH (a:Skill {tenantId: $tenantId, skillId: $fromId})
MATCH (b:Skill {tenantId: $tenantId, skillId: $toId})
MATCH (a)-[:REQUIRES]->(b)
RETURN count(*) AS edgeCount;
```

The plan may pick **`Expand(Into)`** to test for edges between two already-bound nodes without materializing every neighbor. Still, **never assume** Neo4j always picks `Expand(Into)`: planner choices depend on statistics, indexes, and versions.

### 7.1. Comparing Two Business Questions

| Question | Result Set | Query Shape |
| --- | --- | --- |
| "Which skills does X require?" | All neighbors along `REQUIRES` | One-hop expansion from X |
| "Does X directly require Y?" | Boolean or edge count between two known nodes | Anchor both X and Y and test edge |
| "Does X indirectly depend on Y within 4 hops?" | Reachability within depth bound | Bounded path / existence check |
| "Return every route from X to Y" | Potentially large path set | Bound depth and cardinality |

Never return **every path** when an endpoint needs only a boolean "does a path exist?". Define output goals before tuning Cypher.

## 8. Filtering Before vs. After Expand and Access Control Boundaries

A potentially expensive pattern:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
      -[:REQUIRES*1..4]->(dep:Skill)
WHERE dep.active = true
RETURN DISTINCT dep.skillId;
```

If many intermediate nodes have `active=false`, filtering only the **destination** does not stop traversal from stepping through inactive intermediates. Likewise, in multi-tenant graphs, filtering `s.tenantId` **does not prove** intermediate or target `dep` nodes belong to that tenant.

### 8.1. Filter Pushdown Depends on Variables

Predicates referencing only `s.tenantId` and `s.skillId` help locate the indexed root early. Predicates on `dep` can evaluate once `dep` is reached (or if the planner anchors at `dep`); predicates on **every intermediate node** must be expressed explicitly in the traversal logic.

Never write `WHERE` after `MATCH` assuming "Cypher filters everything before expanding". Inspect the **physical plan**, `Filter` placement, and row counts.

### 8.2. Tenant Isolation Does Not Come from Indexes

In multi-tenant systems:

1. Derive `tenantId` from the **authenticated security context**, never trusting arbitrary query parameters.
2. Authorize access to the starting node and allowed relationship types.
3. Prevent writes from creating unauthorized cross-tenant edges.
4. Enforce tenant checks on intermediate nodes along multi-hop paths; endpoint-only checks are insufficient for every model.
5. Never execute raw client-supplied Cypher strings when fixed query shapes suffice.

Example checking every node on the path (**correct for result filtering**, though it may still expand before filtering, so measure cost):

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..3]->(dep:Skill)
WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN DISTINCT dep.skillId
LIMIT 50;
```

This **is not the sole authorization safeguard**: even when invalid results are filtered out before returning, traversal may still inspect cross-tenant nodes/edges beforehand; enforce tenant integrity when **creating relationships** and use early-pruning query constructs where supported. Guard both application logic and the data model.

## 9. Variable-Length Relationships: Small Bounds vs. Unbounded Traversal

Fetching dependencies up to three hops:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH p = (s)-[:REQUIRES*1..3]->(dep:Skill)
RETURN dep.skillId AS dependencyId, length(p) AS hops;
```

`*1..3` traverses **1 to 3 relationships** in classic Cypher variable-length syntax (across supported versions). It does not mean the query touches fewer edges overall; it enforces a **depth limit**.

Avoid unbounded patterns on large graphs:

```cypher
// Risky on large graphs with many paths:
MATCH p = (s:Skill {tenantId: $tenantId, skillId: $skillId})
          -[:REQUIRES*]->(dep:Skill)
RETURN p;
```

Such traversals can emit huge path counts, spiking memory and latency. Bound depth per **business rules** and benchmarks; never allow clients to supply arbitrary unvalidated depths.

### 9.1. Same Destination, Multiple Routes

In our sample graph, `types` is reachable from `spring` via `java → oop` or `java → collections`. Returning all paths:

```cypher
MATCH (s:Skill {tenantId: 't1', skillId: 'spring'})
MATCH (t:Skill {tenantId: 't1', skillId: 'types'})
MATCH p = (s)-[:REQUIRES*1..4]->(t)
RETURN [n IN nodes(p) | n.skillId] AS pathIds;
```

Two routes sharing start and end still return **two path rows**. Under classic variable-length semantics, relationships do not repeat inside **a single path**, yet nodes can revisit depending on graph structure; never assume all paths are node-unique simple paths. Newer quantified path syntaxes have version-specific semantics—verify separately.

### 9.2. Depth Is a Domain Threshold, Not Just a Timeout Workaround

If skills may have at most 3 prerequisite tiers, `*1..3` is a sound domain bound. If the business genuinely requires 20-step paths, shrinking depth to 3 just to avoid timeouts produces **wrong answers**. Instead change the design: precomputed routes, reachability read models, graph algorithms, or budgeted background jobs.

## 10. Supernodes, Fan-Out, and Skewed Degree Distributions

A typical `User` has 10 `FOLLOWS` edges, while a "popular author" has 2 million followers. A foundational `Skill` like "Java" may be referenced by tens of thousands of skills and lessons. These are **supernodes**—nodes with extreme degree along a relationship type and direction.

| Query Pattern | Potential Hot Spot | Consequence |
| --- | --- | --- |
| `(u)-[:FOLLOWS]->(v)` | User follows huge numbers of accounts | Many neighbor rows |
| `(u)<-[:FOLLOWS]-(v)` | Celebrity followed by millions | Huge inbound edge expansion |
| `(s)<-[:REQUIRES]-(dependent)` | Foundational skill with huge dependents | Reverse traversal fan-out explodes |
| `(course)<-[:ENROLLED_IN]-(u)` | Course with millions of learners | Scanning all enrollments for top N is expensive |
| `(root)-[:REQUIRES*1..5]->(dep)` | High-degree intermediate nodes | Exponential path explosion |

### 10.1. Edge Direction Determines What Gets Scanned

To ask "what does skill X require?", follow `(X)-[:REQUIRES]->(dep)`. To ask "who depends on X?", follow `(other)-[:REQUIRES]->(X)`. Outgoing and incoming degrees can differ vastly. **Never omit arrowheads** and accidentally scan both directions when business logic specifies one direction.

### 10.2. Bucketing Can Help, with Trade-Offs

When a course has massive enrollments and APIs always query "recent enrollments by month", you can:

- Store timestamps on edges and design matching access paths where helpful.
- Split the model or introduce date/month bucket nodes to narrow targets.
- Maintain a `(tenant,course,month)` projection for dashboards.
- Separate "total count" queries from "20 newest" queries rather than expanding all edges and sorting.

Never split nodes or add buckets purely on guesswork: measure write overhead, added hops, synchronization, deduplication, and projection consistency.

### 10.3. Expanding a Supernode Can Be Legitimate When Output Is Genuinely Large

If a background job must export **all two million followers**, reading massive edges is intrinsic to the task. The mistake is running that inside a 500 ms HTTP request or materializing everything into a single Java `List` without pagination or streaming.

## 11. `OPTIONAL MATCH` and Unintended Row Multiplication

`OPTIONAL MATCH` preserves root rows with `null` for unmatched optional variables. Yet when **multiple matches exist**, it emits **multiple rows**. Two independent optional branches from one node multiply row counts across their branch sizes.

Suppose `Course c17` teaches 10 skills and has 100 enrolled users:

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
OPTIONAL MATCH (c)-[:TEACHES]->(s:Skill)
OPTIONAL MATCH (c)<-[:ENROLLED_IN]-(u:User)
RETURN c.courseId, s.skillId, u.userId;
```

When both branches match, Cypher emits **10 × 100 = 1,000 rows** for one course. Naive `collect(s)` and `collect(u)` afterward can collect repeated elements extensively.

### 11.1. Fetching Two Independent Lists

Aggregate each branch **separately** using version-appropriate subqueries, or run two scoped read queries:

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
      -[:TEACHES]->(s:Skill)
RETURN s.skillId;

MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
      <-[:ENROLLED_IN]-(u:User)
RETURN u.userId;
```

Two separate queries do not automatically share a snapshot; if an API needs a consistent view of both lists within **one transaction**, execute them inside the same transaction/session per supported read semantics. If only **counts** are needed, never build giant lists just to call `size()`—write scoped count queries and measure traversed edges.

### 11.2. Understanding `WHERE` After `OPTIONAL MATCH`

A `WHERE` attached directly to `OPTIONAL MATCH` filters optional candidates while keeping the root row under optional semantics. Putting `WHERE` in another clause or mishandling null variables can accidentally convert an optional match into a mandatory filter and drop root rows.

To keep a course even when it teaches no active skills:

```cypher
MATCH (c:Course {tenantId: $tenantId, courseId: $courseId})
OPTIONAL MATCH (c)-[:TEACHES]->(s:Skill)
WHERE s.active = true AND s.tenantId = $tenantId
RETURN c.courseId, s.skillId;
```

This yields one row with `s` equal to null if no active skill matches. Never relocate `WHERE s.active=true` downstream without verifying behavior—especially testing courses with zero relationships.

## 12. `CartesianProduct`: Unconnected Patterns Multiply

```cypher
MATCH (u:User {tenantId: $tenantId})
MATCH (s:Skill {tenantId: $tenantId})
RETURN u.userId, s.skillId;
```

Two patterns with no connecting edge. With 10,000 users and 50,000 skills, logical pairs hit **500 million**. The planner picks `CartesianProduct` or an equivalent cross join. `LIMIT 10` may stop early in certain plans, yet **does not fix the query** when the API truly needs connected pairs.

To query "skills a user is studying", write the explicit path:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
      -[:ENROLLED_IN]->(c:Course)
      -[:TEACHES]->(s:Skill)
WHERE c.tenantId = $tenantId
  AND s.tenantId = $tenantId
RETURN DISTINCT s.skillId;
```

This constrains pairs via edges; `DISTINCT` still costs work if multiple courses teach the same skill. Asking for every `(user, skill)` across a large tenant remains huge—run it via budgeted batch analytics rather than synchronous HTTP responses.

### 12.1. Intentional Cartesian Products

Combining 3 options with 4 variants intentionally forms a Cartesian product. The hazard is **unbounded cardinality**, not the `CartesianProduct` operator itself. Know the size of both sides and query semantics.

## 13. `DISTINCT`, `collect`, and Aggregation: Deduplication Does Not Erase Traversal Cost

Fetching unique prerequisite skills:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId AS dependencyId
ORDER BY dependencyId;
```

`DISTINCT` normally receives all candidates emitted by traversal (modulo specific optimizations) and tracks distinct values. If 300,000 paths lead to 10,000 unique nodes, returning 10,000 rows does not mean only 10,000 expansions occurred.

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN collect(DISTINCT dep.skillId) AS dependencies;
```

`collect` buffers values into **one array**, straining memory. Returning a 100,000-ID array to Java for JSON serialization can exceed response and heap limits. Consider **access-pattern pagination**, reachability checks, or read models with explicit freshness policies.

### 13.1. `count(*)` vs. `count(DISTINCT dep)`

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
RETURN count(*) AS matchedPaths,
       count(DISTINCT dep) AS uniqueDependencies;
```

`matchedPaths` counts **path-match rows**, while `uniqueDependencies` counts distinct target nodes. These two numbers diverge widely. Agree on the reporting unit before optimizing the query.

## 14. `LIMIT` and `ORDER BY`: Small Output Does Not Guarantee Cheap Middle Stages

These two queries have **different semantics**:

```cypher
// Returns at most 20 dependencies after expanding from one skill.
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId
LIMIT 20;

// Caps starting skills first, then expands.
MATCH (s:Skill {tenantId: $tenantId, active: true})
WITH s ORDER BY s.skillId LIMIT 20
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId;
```

The first computes dependencies for **one skill** and caps output (with potential early-stop optimizations depending on plan). The second computes dependencies only for **the first 20 active skills**. If the product expects tenant-wide statistics, putting `LIMIT` before traversal returns wrong answers.

### 14.1. Sorting After Expansion Can Block

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..4]->(dep:Skill)
RETURN DISTINCT dep.skillId, dep.name
ORDER BY dep.name
LIMIT 20;
```

To pick the 20 alphabetically smallest names, Neo4j may have to materialize a large candidate set before selecting top 20; runtimes may use top-N variants, yet **never guarantee** avoiding candidate generation cost. An index on `dep.name` is also unlikely to satisfy `ORDER BY` after a root-anchored traversal.

If the goal is "20 most recently added direct skills", store timestamps on edges with matching access paths or root-scoped projections instead of expanding four hops and sorting everything.

### 14.2. Pagination Does Not Create an Immutable Snapshot

When UI requests page 1 and page 2 across separate transactions, graph edits between calls cause missing or duplicated items. Large `SKIP` offsets discard many rows; sort keys require deterministic tie-breakers. On heavy traversals, trailing pagination never fixes upstream candidate cost. When logical snapshots are required, design versioning, freshness, and dedicated read paths.

## 15. Testing Relationship Existence Instead of Enumerating Paths

When an endpoint only needs **true/false** for a link:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN EXISTS {
  MATCH (s)-[:REQUIRES]->(dep:Skill)
  WHERE dep.tenantId = $tenantId
    AND dep.skillId = $requiredId
} AS directlyRequires;
```

This uses an **existential subquery** in supporting Cypher versions. It expresses a **Boolean** without building path lists for Java to inspect. The planner can optimize for existence semantics, though you must still inspect the plan—especially on high-degree roots.

To check reachability within three hops:

```cypher
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
RETURN EXISTS {
  MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
  WHERE dep.tenantId = $tenantId
    AND dep.skillId = $requiredId
} AS requiresWithinThreeHops;
```

This verifies tenant only at **the endpoint**, not intermediate nodes if cross-tenant edges can exist. Enforce write invariants and/or path-wide traversal conditions as needed. Moreover, `EXISTS` does not promise O(1) runtime: on high-fan-out graphs or hard-to-reach pairs, search still explores many steps.

### 15.1. Do Not Return Path Objects When Only Nodes Are Needed

When the requirement is a list of dependency IDs, `RETURN dep.skillId` avoids constructing and transferring heavy path structures. Return path nodes/relationships only when explanation routes are required, keeping **depth and path counts bounded**. Proper projections reduce CPU and network transfer into Java.

## 16. Shortest Path and Advanced Path Expressions

APIs asking for "a shortest path from skill A to B" differ from "enumerate all paths within four steps". Cypher offers shortest-path forms depending on version; classic syntax:

```cypher
MATCH (start:Skill {tenantId: $tenantId, skillId: $startId})
MATCH (goal:Skill {tenantId: $tenantId, skillId: $goalId})
MATCH p = shortestPath((start)-[:REQUIRES*..5]->(goal))
RETURN [n IN nodes(p) | n.skillId] AS pathSkillIds;
```

This locates one shortest path within the **allowed depth bound** without listing all paths. Still:

- Never assume shortest-path queries are always cheap: dense graphs, high branching, and complex filters remain costly.
- With varying edge weights (study hours, difficulty, cost), **fewest hops** is not lowest total weight.
- Recent Cypher/Neo4j releases introduce newer shortest-path and quantified-path syntaxes with different predicate pushdown and planner behavior. Pin your version and check `EXPLAIN/PROFILE` before adopting.
- Never assume graph algorithm libraries or Graph Data Science (GDS) are always available: GDS has separate installation, privilege, and memory requirements not enabled in every deployment.

### 16.1. Graph Cycles and Unbounded Depth

If prerequisites allow cycles like `A → B → C → A`, traversals can revisit nodes. Path-matching modes enforce version-specific relationship/node uniqueness rules. Never assume all paths forbid node repetition or that `DISTINCT` prevents cycle expansion early. In prerequisite models, **blocking cycles on writes** may be a business invariant requiring pre-insert checks and race-safe transactions.

When reachability across massive graphs is genuinely needed, consider:

1. Constraining direction and relationship types.
2. Indexing both root and target.
3. Checking existence or a single shortest path instead of all paths.
4. Precomputing transitive-closure read models periodically if update costs permit.
5. Offloading to budgeted background jobs with deadlines/checkpoints or governed graph algorithms.
6. Benchmarking sensitivity to graph density and supernodes.

## 17. A Repeatable Workflow for Reading `PROFILE`

Do not look only at fast vs. slow wall-clock time. On a scoped query:

```cypher
PROFILE
MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
MATCH (s)-[:REQUIRES*1..3]->(dep:Skill)
WHERE dep.tenantId = $tenantId
RETURN DISTINCT dep.skillId
ORDER BY dep.skillId
LIMIT 20;
```

Trace operators from source to output, asking at each stage:

| Stage | Diagnostic Question | If Abnormal |
| --- | --- | --- |
| Locating `s` | `NodeIndexSeek` or scanning all `:Skill`? | Check indexes, selectivity, property names, and tenant–ID pair |
| First expand | How many rows per root? | Inspect degree, type, and direction |
| 2nd/3rd expand | Do rows jump from hundreds to hundreds of thousands? | Narrow scope or build a reachability read model |
| `Filter` | Dropping most rows only **after** expanding? | Evaluate predicate pushdown, data model, and traversal shape |
| `Distinct` | How many input rows vs. distinct outputs? | Multiple paths reach the same node; rethink output goal |
| `Sort`/`Top` | Buffering huge intermediate sets? | Review top-N, indexes, ordering, and whether sort is needed |
| Total `DB Hits` | Higher storage access than expected? | Inspect node/edge operators and page cache |
| Estimated vs. actual divergence | Did planner misestimate degree or selectivity? | Check stats, skew, supernodes, and version/runtime |

**DB Hits are not physical disk reads.** They count logical Neo4j storage accesses, many served from page cache. Evaluate alongside page cache hits/misses, memory, CPU, and latency under realistic load.

### 17.1. Benchmarks Must Compare Fairly

Compare query variants across the same node set, tenant, depth, output shape, and parameters. Separate **cold cache** from **warm cache**; avoid judging from a single startup request before JVM and page cache warm up. On Neo4j Clusters, also measure client routing latency, read replicas, and causal freshness when sessions require read-your-writes.

Tuning a query from 800 ms down to 40 ms on a small graph does not guarantee 40 ms when root degree increases 1,000×. Benchmarks must test **degree skew, supernodes, cycles, duplicate data, and concurrent load**.

## 18. Neo4j Java Driver 5.x: Parameterized Queries, Deadlines, and Bounded Results

The Java example below uses **Neo4j Java Driver 5.x**. `Driver` is reused long-term; `Session` is short-lived and **must not be used concurrently by multiple threads**. `executeRead` runs a managed read transaction eligible for policy-controlled transient retries—never place external side effects inside transaction callbacks.

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

import java.time.Duration;
import java.util.List;

record SkillDependency(String skillId, String name) {}

final class Neo4jSkillReader {
    private final Driver driver;

    Neo4jSkillReader(Driver driver) {
        this.driver = driver;
    }

    List<SkillDependency> directDependencies(
            String tenantId, String skillId, int requestedLimit) {
        int limit = Math.min(Math.max(requestedLimit, 1), 100);

        try (Session session =
                 driver.session(SessionConfig.forDatabase("neo4j"))) {

            return session.executeRead(tx -> tx.run("""
                MATCH (root:Skill {
                    tenantId: $tenantId, skillId: $skillId
                })
                MATCH (root)-[:REQUIRES]->(dep:Skill)
                WHERE dep.tenantId = $tenantId
                RETURN dep.skillId AS skillId, dep.name AS name
                ORDER BY skillId
                LIMIT $limit
                """, Values.parameters(
                    "tenantId", tenantId,
                    "skillId", skillId,
                    "limit", limit
                )).list(record -> new SkillDependency(
                    record.get("skillId").asString(),
                    record.get("name").asString("")
                )),
                TransactionConfig.builder()
                    .withTimeout(Duration.ofSeconds(2))
                    .build()
            );
        }
    }
}
```

**Key points to understand:**

- `Driver` is created at the composition root from trusted URIs/credentials/TLS and closed on shutdown. Never instantiate a driver per HTTP request.
- `SessionConfig.forDatabase("neo4j")` uses an **illustrative** database name—target your real deployment database and never treat database naming alone as tenant isolation.
- `tenantId` comes from authentication/authorization context; never let callers pick another tenant freely. Also authorize node/edge visibility per policy.
- Use **parameters** for values rather than concatenating `skillId` into Cypher. Structural elements like relationship types or labels require allowlists/schema design, never raw user string interpolation.
- `LIMIT` bounds rows returned to Java, yet **does not guarantee** small expansion counts; inspect `PROFILE` for high-fan-out roots.
- `.list(...)` materializes all returned records in heap, bounded here to 100. Larger exports need streaming/pagination with proper transaction lifecycles.
- `withTimeout(2s)` configures driver/server transaction timeout; **it does not replace the overall HTTP deadline**, connection pool wait time, retries, or mapping time.
- `executeRead` managed transactions may retry callbacks on transient failures. Keep callbacks strictly to Neo4j reads and data mapping—never send emails, generate new event IDs, increment business metrics, or write to Redis/MongoDB inside them.

### 18.1. Creating and Managing the Driver

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

// Load from controlled secret manager / environment.
String uri = configuration.neo4jUri();
String username = configuration.neo4jUsername();
String password = configuration.neo4jPassword();

Driver driver = GraphDatabase.driver(
    uri, AuthTokens.basic(username, password)
);
// Reuse driver; close on shutdown, not per query.
```

`configuration` is a **hypothetical** application config object, not a Neo4j built-in variable. Production setups must configure TLS, routing, pool sizing, connection timeouts, and readiness checks properly, without logging passwords or committing literal credentials.

### 18.2. Reading Execution Plans from Java

Besides Browser/`cypher-shell`, you can inspect `EXPLAIN` plan summaries programmatically:

```java
import org.neo4j.driver.summary.ResultSummary;

String query = """
    EXPLAIN
    MATCH (s:Skill {tenantId: $tenantId, skillId: $skillId})
    MATCH (s)-[:REQUIRES]->(dep:Skill)
    RETURN dep.skillId AS id
    """;

try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    ResultSummary summary = session.run(
        query, Values.parameters(
            "tenantId", "t1", "skillId", "spring"
        )
    ).consume();

    if (summary.hasPlan()) {
        System.out.println(summary.plan().operatorType());
        // Traverse children / arguments per driver API as needed.
    }
}
```

`EXPLAIN` does not execute `MATCH`, making it safe for plan inspection. Obtaining actual `Rows`/`DB Hits` requires `PROFILE` **in environments authorized to run the query**. Never expose a public endpoint running user-supplied Cypher with `PROFILE`.

### 18.3. Avoid Arbitrary Unbounded Queries from Java

A method passing raw `String cypherFromUser` straight to the database risks both **security** and **runaway cost**. Define purpose-built queries per use case, constraining:

- Root ID and tenant from trusted sources.
- Allowlisted relationship types and directions.
- Predefined max depths or reviewed query templates.
- Hard caps on output rows/paths and input ID lists.
- Timeouts, concurrency caps, retry budgets, and least privilege.
- Read vs. write transaction separation.
- Metrics/tracing per query class without logging sensitive data.

## 19. Uncertain Outcomes, Retries, and Consistency in Neo4j Clusters

A pure read query can retry on transient network failures if deadline remains and no side effects exist; yet **retrying the same query does not guarantee identical results** when concurrent transactions modify the graph. A `MERGE`/`CREATE` write whose response dropped may already have committed; retrying with a newly generated ID risks business duplication.

| Scenario | Observed Signal | Handling |
| --- | --- | --- |
| `MATCH` finds no matching node | Returns 0 records | Valid empty outcome; distinguish from timeout |
| Traversal hits transaction timeout | Exception or server cancellation | Reduce fan-out/depth, check plan—do not raise timeout infinitely |
| Client disconnects after write | Outcome uncertain | Check via operation ID / constraint; never replay `CREATE` blindly |
| Managed transaction callback retries | Callback runs multiple times | Zero external side effects inside callback |
| Replica read after write in cluster | May need causal context / bookmarks | Never promise read-your-writes across unlinked read sessions |
| Path query returns excessive rows | Memory / network pressure | Bound output, adjust query shape or read model |
| Supernode spikes p99 | Dense neighborhood | Adjust data model/access paths, isolate via bulkheads |

### 19.1. Bookmarks Do Not Fix Traversal Cost

The Neo4j Java Driver provides **bookmarks** to carry causal ordering across sessions when needed, helping subsequent reads observe prior Neo4j commits per cluster capabilities. Bookmarks **do not** shrink `Expand(All)` edges, nor synchronize transactions across MongoDB, Redis, or Cassandra.

Architectures projecting events asynchronously from a MongoDB outbox into Neo4j must still monitor **consumer/projection lag**, even when Neo4j bookmarks protect causal visibility **within Neo4j**. Those two mechanisms solve different problems.

### 19.2. Resource Budgeting for Hot Graph Paths

If one traversal costs 300 ms solo, 500 concurrent requests/second hitting a supernode root saturate both database and connection pools. Apply:

- Per-query-class concurrency caps and total timeouts.
- Caching of reachability/recommendation outputs where staleness is tolerable, with TTL/invalidation.
- Event-driven read models carrying versions and checkpoints.
- Backpressure, retry budgets, circuit breakers, and domain fallbacks.
- Tracking p95/p99 by **traversal type, depth, and degree bucket**, not a single `neo4j.query` metric.

## 20. A Verifiable Optimization Workflow

When investigating a "slow Neo4j query" report, follow at minimum:

1. **Confirm the business question.** Need a boolean existence check, node list, top N, or full paths?
2. **Capture the query and representative parameters.** Separate small vs. large tenants, normal nodes vs. supernodes.
3. **Establish bounds.** Explicit root, relationship type/direction, max depth, timeout, and max output.
4. **Run `EXPLAIN`.** Check for unintended full scans, `CartesianProduct`, or wide expansions.
5. **Run `PROFILE` safely.** Inspect actual `Rows`/`DB Hits` vs. `Estimated Rows`, sorting, aggregation, and memory.
6. **Verify schema and indexes.** Confirm roots use right indexes/constraints without bloat.
7. **Evaluate per-step cardinality.** Look for row multiplication from `OPTIONAL MATCH`, duplicate paths, or high-degree nodes.
8. **Tune query shape.** Prefer existence checks over all paths, bounded depth, narrow edge types, and minimal projections.
9. **Re-evaluate the data model.** Consider reversed edge directions, buckets, read models, or background graph algorithms.
10. **Benchmark realistic distributions.** Warm/cold caches, supernodes, concurrent load, and live edits.
11. **Inspect Java code.** No unbounded result materialization, enforce deadlines, and prevent retry storms.
12. **Monitor after release.** Separate read paths, track projection lag, p99, memory, and timeouts, with a rollback plan.

**Symptom-based diagnosis:**

| Symptom | Likely Causes to Investigate |
| --- | --- |
| Huge `NodeByLabelScan` before expanding | Missing index/anchor predicate or planner scan choice |
| `Expand(All)` emits millions of rows | High root degree or overly broad edge type/direction |
| `VarLengthExpand` explodes per hop | Depth/fan-out, cycles, multiple paths to same nodes |
| `Distinct` consumes huge rows for tiny output | Many paths reaching identical endpoints; revise output goal |
| `CartesianProduct` | Unconnected `MATCH` patterns or oversized intentional cross product |
| `OPTIONAL MATCH` inflates rows | Multiple independent one-to-many branches multiplying |
| `Sort` burns memory | Sorting after generating too many candidates |
| Fast in lab, slow in production | Degree skew, index stats, cache warmth, concurrency |
| Java OOM reading graph | Unbounded `Result.list`/`collect` or huge serialization |
| Retried query returns different results | Concurrent graph edits or replica freshness, not necessarily driver bug |

## 21. Hands-On Lab: Learning Paths and Prerequisite Skills

A platform has 50,000 skills, 2 million `REQUIRES` relationships, multiple tenants, and popular foundational skills with extreme degrees. Users request path recommendations via:

1. `GET /skills/{id}/prerequisites?depth=3`: returns unique prerequisite skills within 3 hops.
2. `GET /skills/{id}/requires/{otherId}`: returns boolean for direct requirement.
3. `GET /skills/{id}/dependency-paths/{otherId}`: returns at most 10 explanation routes up to length 5.
4. `GET /courses/{id}/students-and-skills`: returns learner count and taught skills for a course.
5. `GET /admin/graph/export`: exports massive edges for a background job, never open to normal HTTP users.

**Requirements:**

1. Design the index for `(:Skill {tenantId,skillId})`. Does this index alone enforce uniqueness?
2. Write query (1) anchored by tenant-scoped root and depth bound. What does `DISTINCT dep` signify?
3. Compare path counts in a depth-4 tree with fan-out 10 against unique destinations when paths converge.
4. Use `EXPLAIN` to verify root seek vs. scan; use `PROFILE` to locate the highest-row operator.
5. Write query (2) using pattern/existence checks (`EXISTS`) instead of listing and collecting all neighbors.
6. For (3), why might `LIMIT 10` after generating paths still miss deadlines? What other bounds are needed?
7. Why can two `OPTIONAL MATCH`es from one course to 1,000 students and 15 skills create ~15,000 rows?
8. Identify where `CartesianProduct` appears if matching all users and all skills without connecting edges.
9. If millions of skills `REQUIRES` "Java", which edge direction forms the hot supernode when querying "who depends on Java"?
10. Test cyclic data `A→B→C→A`. Which depth bounds and path semantics must be defined?
11. Implement a Neo4j Java Driver 5.x method taking `tenantId` from auth context, using parameters, `executeRead`, depth/row limits, and timeouts.
12. Test two tenants sharing the same `skillId`; verify no cross-tenant nodes or edges leak.
13. If Java times out and retries a read query, is it guaranteed to see the exact same result set?
14. If MongoDB updates a skill while the Neo4j projector lags, does a Neo4j bookmark resolve source lag?
15. Propose metrics when endpoint (1) suffers p99 spikes from degree skew, plus criteria for offloading heavy traversals to background jobs.

### 21.1. Reference Guidance

- **Root:** locate `Skill` by tenant + skill ID via verified index/constraint. Never scan all `Skill`s and filter in Java.
- **Depth:** apply business-bounded traversal; distinguish path `p` from node `dep` and omit full paths when unneeded.
- **Counts:** fan-out 10 at depth 4 yields roughly `10+100+1000+10000=11,110` expansions in an unmerged tree; real graphs add cycles, duplicates, and path-uniqueness semantics.
- **Boolean:** use existence or direct-edge checks; anchoring both endpoints lets the planner narrow candidates.
- **Course:** never combine two one-to-many `OPTIONAL MATCH` branches and `collect` blindly. Split branches or use version-appropriate subqueries.
- **Tenant:** check root, target, and intermediates along paths; better yet, block unauthorized cross-tenant edges at write time.
- **Incidents:** a Java timeout alone does not pinpoint index vs. fan-out vs. network; inspect plans and metrics before tuning policy.
- **Profiling:** `EXPLAIN` does not run queries while `PROFILE` does; never profile production writes just to read a plan.

## 22. Checklist and Conclusion

Before releasing a Java-backed graph API, confirm:

1. **Right goal:** do you need nodes, paths, shortest paths, counts, or booleans—avoiding over-fetching?
2. **Starting point:** is the root anchored by selective keys and indexes?
3. **Security scope:** do tenant and authorization rules cover root, target, and intermediate paths?
4. **Relationship pattern:** are edge directions and types exact, avoiding accidental reverse/undirected scans?
5. **Depth:** are variable-length traversals explicitly bounded with cycle/duplicate-path policies?
6. **Fan-out:** what is the maximum root/supernode degree, not just average degree?
7. **Cardinality:** which operators multiply rows; do `DISTINCT`/`collect`/`OPTIONAL MATCH` inflate intermediate sets?
8. **Cartesian:** are `MATCH` clauses linked via real domain edges rather than accidental cross products?
9. **Sort/limit:** where is `LIMIT` placed, does it alter semantics, and does `ORDER BY` block or force scans?
10. **Plans:** were `EXPLAIN` and `PROFILE` inspected safely, checking `Rows`, `DB Hits`, and estimated vs. actual divergence?
11. **Indexes:** are indexes/unique constraints deployed on the real database and picked on hot queries?
12. **Resources:** are result rows, bytes, memory, transaction timeouts, and concurrency capped?
13. **Java Driver:** driver reused, session lifecycle clean, parameters bound, `executeRead` callbacks side-effect-free?
14. **Retries / consistency:** replica reads/bookmarks, unknown outcomes, projection lag, and retry budgets defined?
15. **Operations:** tested against supernodes, cycles, multi-tenancy, large graphs, high concurrency, with a rollback plan?
16. **Architecture:** when HTTP traversals are too costly, were read models, background jobs, or GDS considered within proper boundaries?

**Takeaway:** **Neo4j excels at relationship queries with clear access paths**, yet costs explode when expanding high-degree nodes or deep paths. Indexes locate **anchors**, not eliminate traversed relationships. `EXPLAIN` shows the intended plan; `PROFILE` reveals which operators burned real rows and DB hits. For Cypher queries that are both accurate and sustainable, govern **starting anchors, direction/type, depth, cardinality, access control, output size, and deadlines**—and prove them under realistic data and load.

### Guiding References

- Neo4j Cypher Manual — Query tuning and execution plans: https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/
- Neo4j Cypher Manual — EXPLAIN and PROFILE: https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/
- Neo4j Cypher Manual — Variable-length patterns, shortest path, and quantified paths: https://neo4j.com/docs/cypher-manual/current/patterns/
- Neo4j Java Driver Manual — Transactions, sessions, routing, bookmarks: https://neo4j.com/docs/java-manual/current/
- Neo4j Operations Manual — Monitoring and resources: https://neo4j.com/docs/operations-manual/current/
