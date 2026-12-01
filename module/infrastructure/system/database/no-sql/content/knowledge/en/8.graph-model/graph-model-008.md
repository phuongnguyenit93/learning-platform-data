# Indexes, Constraints, and Choosing Query Starting Points in a Graph Model

## 1. The problem: why do we still need indexes when we have a graph?

Suppose a fraud-detection system stores the following entity types:

- `Account`: user account.
- `Device`: login device.
- `Card`: tokenized payment method.
- `IP`: network address.
- `Transaction`: transaction.

Common relationships are `USES_DEVICE`, `PAID_WITH`, `LOGGED_IN_FROM`, and `MADE_TRANSACTION`.

```text
(Account A1) --USES_DEVICE--> (Device D9) <--USES_DEVICE-- (Account A2)
     |                                                    |
     +--PAID_WITH--> (Card C7) <--PAID_WITH---------------+
     |
     +--MADE_TRANSACTION--> (Transaction T100)
```

A risk analyst asks:

> "Starting from account A1, find other accounts sharing a device or payment card."

Graph querying feels natural because we step across edges connecting objects. Yet if the system holds tens of millions of accounts, the database still has to locate **node A1 first**. Without an efficient way to locate the starting node, the query may have to scan a huge number of nodes just to find where traversal begins.

Three components work together:

1. **Index** helps locate nodes or relationships matching property predicates quickly.
2. **Constraint** keeps data compliant with rules such as unique identifiers, required fields, or allowed value types, depending on product capabilities.
3. **Query starting point (anchor)** is the initial node or set of nodes from which relationship traversal begins.

Therefore, graph query design is not just writing a clean-looking path. We need to help the engine **locate the right starting point, bound how many branches get expanded, and keep data valid enough that paths remain meaningful**.

Code examples in this lesson use **Cypher and Neo4j** for illustration. Graph databases differ in indexing, constraint, and query language capabilities; some Neo4j features depend on version or edition. Principles of selectivity, correctness, and traversal cost apply much more broadly.

## 2. Nodes, relationships, labels, and properties

A **property graph** model typically consists of:

| Component | Example | Role |
|---|---|---|
| Node | `(:Account {accountId: "A1"})` | Represents an entity |
| Label | `Account`, `Device` | Classifies nodes |
| Relationship | `[:USES_DEVICE]` | Connects two nodes, directed and typed |
| Property | `accountId`, `email`, `createdAt` | Stores data on a node or edge |
| Pattern | `(a)-[:USES_DEVICE]->(d)` | Describes the subgraph to match |

A simple Cypher query:

```cypher
MATCH (a:Account {accountId: $accountId})
RETURN a.accountId, a.status;
```

Here, `Account` is the label, `accountId` is the property, and `$accountId` is a parameter supplied by the application.

Querying across links:

```cypher
MATCH (a:Account {accountId: $accountId})-[:USES_DEVICE]->(d:Device)
RETURN d.deviceId;
```

The second query performs two distinct tasks:

1. **Locate node `a`** using the predicate on `Account.accountId`.
2. **Expand `USES_DEVICE` edges from `a`**, reading connected device nodes.

An index can assist the first step. The second step typically uses the graph engine's adjacency storage structure. Indexing `Account.accountId` does not automatically make every long traversal cheap.

## 3. What are indexes used for in a graph database?

An index is an auxiliary structure allowing the database to locate elements with matching properties rapidly rather than checking every node or edge in a large dataset.

Suppose there are 20 million `Account` nodes and a user looks up `accountId = "A1"`.

**Without an appropriate index:**

```text
20 million Account nodes
       |
       v
Scan many nodes to find accountId = "A1"
       |
       v
Start traversing connected edges
```

**With an appropriate index:**

```text
Index(Account.accountId)
       |
       v
Locate node with accountId = "A1"
       |
       v
Start traversing connected edges
```

Internal layout and actual complexity vary by engine, yet the core idea is **shifting from broad scanning to targeted lookup**.

### 3.1. Property indexes and edge traversal are two different mechanisms

In a property graph, two access patterns stand out:

- **Lookup elements by property value**: `Account.accountId`, `Device.deviceId`, `Transaction.amount`.
- **Follow existing edges**: from account A1 to devices, then to other accounts.

Property indexes primarily help identify elements based on property conditions. Once node A1 is found, the graph engine can use its adjacency structures to traverse edges without necessarily needing an index on `Device.deviceId` for each traversal step.

Example:

```cypher
MATCH (a:Account {accountId: $accountId})-[:USES_DEVICE]->(d:Device)
RETURN d.deviceId;
```

An index on `Account.accountId` is typically critical for the starting point. An index on `Device.deviceId` **is not necessarily used** when the engine reaches `d` by directly traversing edges.

Conversely, if the question is "Find device D9 and inspect all accounts using that device", an index on `Device.deviceId` becomes essential for locating the **new starting point**.

### 3.2. Indexes carry operational cost

Creating an index is not free. Whenever indexed property values are inserted, deleted, or updated, the DBMS must also update index structures.

Common costs include:

- Disk and memory footprint.
- Initial index build time on large datasets.
- Higher write overhead or update latency.
- Index maintenance and monitoring.
- Risk of redundant indexes when a unique constraint already created a backing index.

Do not index every property. Choose based on **real queries, selectivity, usage frequency, and write overhead**.

## 4. Common index types in Neo4j

Neo4j supports several index types, which may vary by version. Below are key types useful when learning how to choose.

### 4.1. Range index: value lookup and range filtering

Range indexes are commonly used for equality, comparison, or range predicates on suitable properties.

Example:

```cypher
CREATE RANGE INDEX account_created_at_idx IF NOT EXISTS
FOR (a:Account)
ON (a.createdAt);
```

Query:

```cypher
MATCH (a:Account)
WHERE a.createdAt >= datetime($fromTime)
  AND a.createdAt < datetime($toTime)
RETURN a.accountId, a.createdAt
ORDER BY a.createdAt DESC
LIMIT 50;
```

If parameters are valid ISO 8601 timestamps and `createdAt` stores compatible datetime values, the predicate can leverage the appropriate index. Inspect the execution plan, since whether the engine uses an index also depends on matching row counts, query shape, and estimated cost.

If `createdAt` is stored inconsistently as strings in some nodes and datetimes in others, or is missing, comparison semantics become unreliable. **Data types and schema discipline** directly affect query outcomes.

### 4.2. Composite indexes across multiple properties

In a multi-tenant system, an account may be identified by the pair `(tenantId, accountId)`.

```cypher
CREATE RANGE INDEX tenant_account_idx IF NOT EXISTS
FOR (a:Account)
ON (a.tenantId, a.accountId);
```

Query:

```cypher
MATCH (a:Account)
WHERE a.tenantId = $tenantId
  AND a.accountId = $accountId
RETURN a;
```

Composite indexes optimize query patterns matching the declared properties. However, **which predicates can use a composite index effectively** depends on prefix rules, operators, and engine version. A query providing only `accountId` without `tenantId` may not exploit the composite index as expected.

Inspect plans and real queries. If system-wide lookups by `accountId` alone are frequent, consider another access path or revisit the identifier design.

### 4.3. Text index and full-text index

Text indexes and full-text indexes address different text-search needs.

A **Text index** supports certain string filters, such as prefix or suffix conditions, depending on engine capabilities and query structure.

```cypher
CREATE TEXT INDEX account_display_name_idx IF NOT EXISTS
FOR (a:Account)
ON (a.displayName);
```

Example query:

```cypher
MATCH (a:Account)
WHERE a.displayName STARTS WITH $prefix
RETURN a.accountId, a.displayName
LIMIT 20;
```

A **Full-text index** handles token-based content search, text analysis, and relevance scoring. Example:

```cypher
CREATE FULLTEXT INDEX account_search_idx IF NOT EXISTS
FOR (a:Account)
ON EACH [a.displayName, a.biography];
```

Full-text query via Neo4j procedure:

```cypher
CALL db.index.fulltext.queryNodes("account_search_idx", $queryText)
YIELD node, score
RETURN node.accountId AS accountId, score
ORDER BY score DESC
LIMIT 20;
```

Some environments/configurations may update full-text indexes asynchronously, so freshness requirements must be clear. Full-text indexes are not equivalent to unique constraints and do not replace exact ID lookup indexes.

### 4.4. Point index for geographic coordinates

If a `Store` node has a point-typed `location` property, a point index can accelerate corresponding spatial queries.

```cypher
CREATE POINT INDEX store_location_idx IF NOT EXISTS
FOR (s:Store)
ON (s.location);
```

Example storing a location:

```cypher
CREATE (:Store {
  storeId: "S1",
  location: point({latitude: 10.7769, longitude: 106.7009})
});
```

Geographic distance queries differ from traversing relationships between stores and customers. When you need stores near coordinate X before traversing `DELIVERS_TO` or `PARTNERS_WITH` edges, a spatial index helps **select the starting store set**.

Syntax and index eligibility for each spatial predicate must be verified against your target product version.

### 4.5. Indexes on relationship properties and other index types

Some Neo4j versions support indexes on **relationship properties**, such as `firstSeenAt` or `amount` on `TRANSFERRED_TO` edges. This helps when the query anchor is a **property-filtered relationship** rather than a known node.

Data model example:

```text
(Account A)-[:TRANSFERRED_TO {amount: 5000, at: ...}]->(Account B)
```

Yet if the query starts from known account A and inspects only a few transactions attached to A, the engine can read A's adjacency list and filter inline rather than consulting a global relationship property index.

Specialized capabilities such as **vector indexes** suit embedding similarity search. They help fetch "semantically close" nodes as starting candidates for further graph traversal, without automatically speeding up edge-by-edge paths.

**Rule:** the index type must match **the query operator and property used to locate the starting point**, not merely the field name.

## 5. Constraints: ensuring the graph represents valid data

Indexes assist performance. **Constraints** ensure data rules are enforced by the database.

In a graph, bad data causes obvious harm:

- Two `Account` nodes sharing `accountId = "A1"` split queries across two separate accounts.
- A `Device` node missing `deviceId` prevents linking by canonical device ID.
- A wrong or missing `tenantId` can cause cross-tenant query leaks.
- A `USES_DEVICE` edge wired to the wrong endpoint makes the graph represent falsehoods.

Constraints reduce several of these errors at storage level. Still, not every business rule can be expressed via built-in constraints.

### 5.1. Uniqueness constraints

Suppose an account must have a unique `accountId`:

```cypher
CREATE CONSTRAINT account_id_unique IF NOT EXISTS
FOR (a:Account)
REQUIRE a.accountId IS UNIQUE;
```

This constraint prevents two nodes labeled `Account` from holding the same `accountId` value, per Neo4j constraint semantics and scope.

Example:

```cypher
CREATE (:Account {accountId: "A1", status: "ACTIVE"});
```

Attempting to create another node with `accountId = "A1"` is rejected due to constraint violation.

**Key distinction:** a uniqueness constraint on a property usually **does not mean that property is required to exist**. A node missing `accountId` does not necessarily violate uniqueness. If the ID must always be present, add a property existence mechanism or a node key constraint where supported.

In Neo4j, creating a uniqueness constraint also creates a backing index for lookups on that property; inspect `SHOW INDEXES` to avoid creating redundant indexes unnecessarily.

### 5.2. Property existence constraints

If every account node must carry `accountId`:

```cypher
CREATE CONSTRAINT account_id_exists IF NOT EXISTS
FOR (a:Account)
REQUIRE a.accountId IS NOT NULL;
```

Property existence constraints in Neo4j may depend on **edition and version**. In environments without support, the application needs validation or an alternative enforcement design; do not assume the statement runs on every Neo4j build.

Property existence alone does not guarantee values satisfy all business rules. For instance, an empty string `""` can still count as non-null; add separate validation if blank IDs are forbidden.

### 5.3. Node keys and composite identifiers

In some multi-tenant systems, IDs are unique only **within a tenant**. Then the pair `(tenantId, accountId)` forms the business identifier.

Neo4j provides **node key constraints** on supporting editions/versions:

```cypher
CREATE CONSTRAINT tenant_account_key IF NOT EXISTS
FOR (a:TenantAccount)
REQUIRE (a.tenantId, a.accountId) IS NODE KEY;
```

A node key combines **required presence of key properties** and **uniqueness of their value tuple**. The example uses a dedicated `TenantAccount` label to illustrate a schema option; never apply conflicting or redundant constraints to a live dataset without evaluating impact.

If the product does not support node keys, combine uniqueness/existence constraints where allowed, or enforce globally unique identifiers from the application.

### 5.4. Property type constraints

Some Neo4j versions/editions support property type constraints, ensuring properties conform to a declared type. This is helpful when `amount` must be numeric, `createdAt` must be temporal, or `accountId` must be a string.

Even so, type rules **do not automatically guarantee**:

- `amount > 0`;
- `status` belongs to an allowed enum list;
- An account has exactly one `BELONGS_TO` relationship;
- `TRANSFERRED_TO` is created only when business rules permit;
- `riskScore` changes only per approved logic.

Those rules require application-layer checks, transaction models, or product-specific constraint capabilities.

### 5.5. How do graph constraints differ from SQL foreign keys?

In a relational database, a foreign key ensures a column references an existing row. In a property graph, an edge directly connects **two existing nodes**. Graph storage engines do not create dangling relationships pointing to nonexistent nodes the way an unconstrained `customer_id` column can hold a broken reference.

Yet that **does not automatically enforce all business relationship rules**. For example:

- An account might lack a `BELONGS_TO_TENANT` relationship.
- An account might accidentally link to two tenants.
- A `Transaction` node might lack `MADE_BY`.
- A device might link to the wrong account.

Distinguish **structural referential integrity in graph storage** from **business constraints on edge types, cardinality, and semantics**.

## 6. Defining a sample schema for fraud detection

An initial model:

```text
(:Account {accountId, status, createdAt})
(:Device  {deviceId, riskFlag})
(:Card    {token})
(:IP      {address})

(:Account)-[:USES_DEVICE {firstSeenAt}]->(:Device)
(:Account)-[:PAID_WITH]->(:Card)
(:Account)-[:LOGGED_IN_FROM]->(:IP)
```

We want exact lookups by each node type's ID, so we declare uniqueness constraints:

```cypher
CREATE CONSTRAINT account_id_unique IF NOT EXISTS
FOR (a:Account)
REQUIRE a.accountId IS UNIQUE;

CREATE CONSTRAINT device_id_unique IF NOT EXISTS
FOR (d:Device)
REQUIRE d.deviceId IS UNIQUE;

CREATE CONSTRAINT card_token_unique IF NOT EXISTS
FOR (c:Card)
REQUIRE c.token IS UNIQUE;

CREATE CONSTRAINT ip_address_unique IF NOT EXISTS
FOR (i:IP)
REQUIRE i.address IS UNIQUE;
```

Depending on real needs, add indexes on `Account.createdAt` or `Account.status` for queries that frequently start from accounts filtered by time or status. There is no need to index `riskFlag` if it is just a two-value flag and few queries start by scanning all flagged devices.

### 6.1. Creating nodes with MERGE

Once uniqueness constraints are in place, ingesting an account by ID can use:

```cypher
MERGE (a:Account {accountId: $accountId})
ON CREATE SET a.createdAt = datetime(),
              a.status = "ACTIVE"
RETURN a;
```

`MERGE` matches or creates a pattern when absent, yet **does not replace** a uniqueness constraint across all concurrent write scenarios. Constraints let the database detect and handle uniqueness conflicts according to system guarantees.

Under concurrent writers, the application must be prepared to catch constraint violations and implement safe retry policies.

### 6.2. Creating relationships between existing nodes

```cypher
MATCH (a:Account {accountId: $accountId})
MATCH (d:Device {deviceId: $deviceId})
MERGE (a)-[r:USES_DEVICE]->(d)
ON CREATE SET r.firstSeenAt = datetime()
RETURN a.accountId, d.deviceId, r.firstSeenAt;
```

The two `MATCH` clauses locate nodes by ID, and then `MERGE` creates or matches the relationship between them.

If either the referenced account or device does not exist, `MATCH` produces zero rows and the relationship `MERGE` does not execute. The application must decide whether to **create missing nodes**, raise an error, or queue the event for retry.

Avoid writing `MERGE` over a large pattern packed with mutable properties without understanding its behavior: if the **entire pattern** fails to match, the engine may try to create unexpected duplicate nodes. Locating nodes by unique keys first and then manipulating relationships explicitly is far easier to control.

## 7. What is a "query starting point"?

A **starting point (anchor)** is the node or set of nodes located first, from which edges are traversed and results expanded.

Compare two questions:

**Question A:** "Which accounts share a device with A1?"

**Question B:** "What are all pairs of accounts sharing a device across the entire system?"

Question A has a clear anchor: **A1**. If `Account.accountId` is indexed or unique-constrained, the engine locates one node and traverses its connected edges.

Question B lacks a selective anchor; the engine may have to inspect huge numbers of devices and accounts and emit huge numbers of pairs. It is vastly heavier despite using the exact same `USES_DEVICE` relationship.

### 7.1. Anchor selectivity

A **highly selective** condition filters out almost all elements and leaves very few candidates. For example:

| Node lookup condition | Illustrative matched nodes | Selectivity |
|---|---:|---|
| `accountId = "A1"` | 1 | Very high |
| `email = "a@example.com"` | 1–a few | High, if data is well governed |
| `tenantId = "T42"` | 10,000 | Depends on tenant size |
| `status = "ACTIVE"` | 8,000,000 | Low if most accounts are active |
| `riskFlag = true` | 300,000 | Medium/low depending on dataset |

These numbers are illustrative only; even a field named "ID" is not guaranteed unique without an enforced constraint.

When a query has multiple potential starting points, the engine usually relies on statistics and its optimizer to pick an execution plan. Authors should provide **precise labels and predicates**, then inspect the execution plan rather than guessing from clause ordering in Cypher text.

### 7.2. A good anchor is insufficient if a node has very high degree

**Degree** is the number of edges incident to a node; it can be broken down by direction and relationship type.

Example:

- A1 has used 3 devices;
- each device was used by 2–10 other accounts;
- a two-hop traversal produces a few dozen results before deduplication.

Another case:

- A1 once logged in from a public IP address;
- that IP is shared by millions of users;
- traversing `Account -> IP -> Account` can fan out to millions of candidates.

**A unique anchor connected to a supernode** can still produce an extremely slow query. Evaluate both **starting-point selectivity** and **branching along the traversal path**.

### 7.3. Starting points can also be edges

In some queries, the most selective predicate sits on a **relationship property**, such as a transaction with `transactionId` or a transfer edge within a very narrow timestamp window. When the engine supports an appropriate relationship index, it can start from the matching edges and look up both endpoints.

Still, how fast edge-anchored lookup performs depends on index type, storage engine, and operators. If you only need edges connected to a known account, anchoring on the account is often still more efficient.

## 8. Well-anchored queries: stepping from one account to related accounts

### 8.1. Step one: locate the account

```cypher
MATCH (a:Account {accountId: $accountId})
RETURN a;
```

With a uniqueness constraint, the engine can use the index to look up the node by `accountId`. If A1 does not exist, the result is empty; the application can return an appropriate status.

### 8.2. Step two: expand across devices

```cypher
MATCH (a:Account {accountId: $accountId})
MATCH (a)-[:USES_DEVICE]->(d:Device)
RETURN d.deviceId;
```

Most likely the engine locates A1 and traverses its outgoing `USES_DEVICE` edges. If A1 uses only a few devices, this traversal is short and fast.

### 8.3. Step three: find accounts sharing devices

```cypher
MATCH (a:Account {accountId: $accountId})
MATCH (a)-[:USES_DEVICE]->(d:Device)<-[:USES_DEVICE]-(other:Account)
WHERE other.accountId <> a.accountId
RETURN DISTINCT other.accountId AS relatedAccountId
LIMIT 50;
```

Key details:

- `a` is the anchor selected by `accountId`.
- Both edges have explicit types and directions.
- `other` represents accounts using the same device.
- `DISTINCT` removes duplicate IDs if two accounts share multiple devices.
- `LIMIT 50` caps returned rows; it **does not guarantee** the database only inspects 50 pairs before returning results, especially when deduplicating or sorting.

If a device is very popular, stepping from `d` to `other` can still be expensive. Check Device degree distributions, business goals, and fan-out caps.

### 8.4. Starting from device D9 instead of account A1

If the requirement is "Who has used D9?":

```cypher
MATCH (d:Device {deviceId: $deviceId})
MATCH (d)<-[:USES_DEVICE]-(a:Account)
RETURN a.accountId
LIMIT 100;
```

Here the right anchor is **Device D9**, not Account. If both a specific account and a specific device are given, the engine can choose to start from whichever predicate is more selective.

**Core lesson:** the same edge type under different questions leads to **different critical anchors and indexes**.

## 9. When multiple potential starting points exist

Consider the query:

> "Among accounts with status S, find accounts using device D9."

Execution could start from:

- All accounts with `status = S` and traverse to device D9;
- Device D9 and traverse to accounts while checking status.

If `status = "ACTIVE"` matches millions of accounts while D9 has only 4 users, starting from the device makes far more sense. If D9 is shared by millions of accounts while status S matches only a handful, the optimal plan may flip.

Cypher example:

```cypher
MATCH (d:Device {deviceId: $deviceId})<-[:USES_DEVICE]-(a:Account)
WHERE a.status = $status
RETURN a.accountId;
```

Writing `d` first in syntax **does not guarantee** the engine starts from `d` in every case. The Cypher optimizer can reorder execution based on statistics, indexes, and cost plans. Inspect `EXPLAIN` or `PROFILE` to confirm.

### 9.1. Composite indexes and multi-tenant environments

Suppose a SaaS app has millions of accounts and `accountId` is unique only within each tenant. Finding the exact account requires both predicates:

```cypher
MATCH (a:Account)
WHERE a.tenantId = $tenantId
  AND a.accountId = $accountId
RETURN a;
```

An appropriate composite index/constraint makes the anchor unique.

However, **filtering by tenant at the starting node does not automatically ensure every node traversed along the path belongs to the same tenant**. If the system allows cross-tenant relationships or bad data exists, traversal can cross into another tenant's accounts. Applications must enforce tenant isolation across schema, writes, queries, and access controls.

Example adding tenant checks on result nodes:

```cypher
MATCH (a:Account {tenantId: $tenantId, accountId: $accountId})
MATCH (a)-[:USES_DEVICE]->(d:Device)<-[:USES_DEVICE]-(other:Account)
WHERE other.tenantId = $tenantId
RETURN DISTINCT other.accountId;
```

This illustrates scoping result accounts by tenant; it is **not sufficient** as a complete security boundary if `Device` or intermediate nodes have their own isolation policies.

## 10. Expanding edges: short paths and long paths behave differently

### 10.1. Constrain relationship type and direction

Compare:

```cypher
// Broad pattern: may traverse many relationship types in both directions
MATCH (a:Account {accountId: $accountId})--(n)
RETURN n
LIMIT 50;
```

with:

```cypher
// Narrow pattern: fetches only devices used by the account
MATCH (a:Account {accountId: $accountId})-[:USES_DEVICE]->(d:Device)
RETURN d.deviceId
LIMIT 50;
```

The second pattern gives far more information about **edge type, direction, and target label**. This eliminates unrelated paths and reflects business semantics accurately.

Avoid untyped/undirected patterns whenever the domain has well-defined relationships.

### 10.2. Multi-hop queries and combinatorial explosion

Example finding accounts potentially connected through up to three `TRANSFERRED_TO` relationships:

```cypher
MATCH (a:Account {accountId: $accountId})
MATCH (a)-[:TRANSFERRED_TO*1..3]->(other:Account)
WHERE other.accountId <> a.accountId
RETURN DISTINCT other.accountId
LIMIT 100;
```

Exact variable-length path syntax varies by Cypher version, yet the intent here is **traversing one to three edges**.

Suppose each account has 20 matching edges on average before deduplication:

```text
Level 1:               20 candidates
Level 2:          20 × 20 = 400 candidates
Level 3:     20 × 20 × 20 = 8,000 candidates
```

After `DISTINCT`, only a few hundred accounts may remain, yet the engine may still process vast numbers of intermediate paths.

In real data, degrees are skewed; a few supernodes can make path counts spike abruptly. Depth limits narrow scope, yet do not eliminate explosion on their own.

### 10.3. Shortest path is not always cheap

"Shortest path from A to B" can be optimized by specialized algorithms when both endpoints are known. Still, cost depends on edge count, allowed relationship types, path constraints, and search implementation.

If both A and B have unique IDs, specify both anchors explicitly. If the question is "all pairs of accounts connected in fewer than K steps", the problem scope is vastly larger.

Never assume every `shortestPath` query or graph-algorithm query is automatically cheap just because the engine is graph-native.

### 10.4. Supernodes and modeling choices

Some nodes naturally have very high degree:

- Public network IP addresses.
- Shared store devices or kiosks.
- Payment system clearing/escrow accounts.
- Popular authors or content followed by millions.

In fraud analysis, sharing a public IP does not carry the same meaning as sharing a personal device. You may need risk-tiering models, depth bounds, supernode skipping, or specialized algorithms. These choices must stem from **business semantics**, not purely optimization tricks.

## 11. Avoiding query patterns that inflate cost unnecessarily

### 11.1. Unanchored queries

```cypher
MATCH (a:Account)-[:USES_DEVICE]->(d:Device)
      <-[:USES_DEVICE]-(b:Account)
WHERE a.accountId <> b.accountId
RETURN a.accountId, b.accountId
LIMIT 100;
```

This query searches for device-sharing account pairs across the entire graph. It may expand from vast numbers of accounts or devices; it is unsuitable for frequent interactive requests on large datasets.

If the goal is investigating one specific account, add `accountId` and ensure an appropriate index narrows the scope.

If system-wide reporting is needed, consider:

- Running background batch jobs.
- Partitioning by device batches or time windows.
- Storing precomputed analytics outputs.
- Using graph analytics or tooling sized for bulk workloads.
- Enforcing time and resource limits.

### 11.2. Unnecessary Cartesian products

Two disconnected patterns:

```cypher
MATCH (a:Account), (d:Device)
WHERE a.status = "ACTIVE"
  AND d.riskFlag = true
RETURN a.accountId, d.deviceId;
```

can produce a **Cartesian product** between both node sets. With 10,000 accounts and 5,000 devices, that is 50 million theoretical pairs even though the domain never wanted every arbitrary pairing.

To find **risky devices used by active accounts**, express the connecting relationship:

```cypher
MATCH (a:Account)-[:USES_DEVICE]->(d:Device)
WHERE a.status = "ACTIVE"
  AND d.riskFlag = true
RETURN DISTINCT a.accountId, d.deviceId;
```

This query can still be broad without an anchor, yet its semantics match connected pairs rather than arbitrary combinations.

### 11.3. Ignoring data types and property transformations

If `Account.createdAt` is stored as a datetime, pass compatible temporal parameters. Expressions transforming a property inside a filter predicate can prevent the engine from using an index effectively, depending on planner and version.

For instance, a cleaner pattern is usually:

```cypher
MATCH (a:Account)
WHERE a.createdAt >= $fromDateTime
  AND a.createdAt < $toDateTime
RETURN a.accountId;
```

with `$fromDateTime` and `$toDateTime` bound by the driver to compatible datetime types.

If the database contains mixed strings and datetimes, perform schema/data migration; adding an index will not fix mistyped stored values.

### 11.4. Unintentional use of DISTINCT and ORDER BY

`DISTINCT` removes duplicates yet may buffer intermediate state; `ORDER BY` incurs sorting overhead when the engine cannot leverage index order. When graph fan-out is huge, putting `LIMIT` at the end does not necessarily reduce how many elements must be expanded beforehand.

Clarify whether you truly need:

- All paths or just a deduplicated list of target nodes?
- Ranking by risk score or just any sample of results?
- Deterministic sort order for pagination?
- Exact counts or an acceptable candidate set?

Changing sorting or deduplication changes **result semantics**, so optimization must begin from business requirements.

## 12. Reading query plans with EXPLAIN and PROFILE

Neo4j lets you inspect planned execution via `EXPLAIN` and measure an actual run via `PROFILE`.

### 12.1. EXPLAIN: inspecting the planned strategy

```cypher
EXPLAIN
MATCH (a:Account {accountId: $accountId})-[:USES_DEVICE]->(d:Device)
RETURN d.deviceId;
```

`EXPLAIN` displays the plan without executing the query. With appropriate statistics, you will see operators roughly like:

```text
ProduceResults
     |
Projection
     |
Expand(...)
     |
NodeUniqueIndexSeek / NodeIndexSeek
```

Exact operator names and formatting depend on Neo4j version, index type, and query shape.

What to look for is whether the engine uses an **index seek** for `Account.accountId` followed by **expand** to `Device`, or falls back to a **label scan** across huge numbers of nodes.

### 12.2. PROFILE: observing what happens at runtime

```cypher
PROFILE
MATCH (a:Account {accountId: $accountId})-[:USES_DEVICE]->(d:Device)
RETURN d.deviceId;
```

`PROFILE` runs the query and collects runtime metrics, which can include rows flowing through each operator, DB hits, memory, and version-specific counters.

Be careful: if `PROFILE` is run on a `CREATE`, `MERGE`, `DELETE`, or `SET` query, **the write operation actually executes**. Use a test environment and understand side effects before profiling mutating statements.

### 12.3. Common operators

| Operator / operation group | Typical meaning |
|---|---|
| NodeByLabelScan | Scans nodes with a label; expensive when label cardinality is huge |
| AllNodesScan | Scans all nodes in the graph |
| NodeIndexSeek | Uses an index to locate nodes matching predicates |
| NodeUniqueIndexSeek | Locates nodes via a uniqueness-backed index |
| Expand | Traverses from nodes across matching edges |
| Filter | Evaluates filter predicates |
| Sort | Sorts intermediate rows |
| Distinct / Aggregation | Deduplicates or aggregates groups |
| CartesianProduct | Pairs every row from two independent sets |
| Apply / Subquery | Executes inner expressions or subplans |

Not every `NodeByLabelScan` is a bug. If a label has few nodes or the query intentionally reads all nodes with that label, a scan can be reasonable. Likewise, a `NodeIndexSeek` does not guarantee the overall query is fast; subsequent expansion steps can dominate total cost.

### 12.4. What to check in PROFILE

1. **Input/output rows per step:** do row counts spike at `Expand` or `CartesianProduct`?
2. **DB hits/reads:** which operator accesses the most data?
3. **Starting operator:** does it seek by unique ID or scan a large set?
4. **Intermediate result size:** are huge numbers of rows discarded after traversal?
5. **Sort/Distinct/Aggregation:** are millions of rows processed prior to `LIMIT`?
6. **Real cost:** p95/p99 latency and resource usage under representative load.

Compare plans before and after changing indexes or query structure on datasets with realistic scale and skew.

## 13. Intentional use of labels, parameters, and indexes

### 13.1. Always specify the label when node type is known

Compare:

```cypher
MATCH (n {accountId: $accountId})
RETURN n;
```

with:

```cypher
MATCH (n:Account {accountId: $accountId})
RETURN n;
```

When the entity is known to be an `Account`, adding the label conveys exact semantics and enables using label-property indexes.

If multiple node types happen to carry an `accountId` field, an unlabeled query also risks returning non-account entities.

### 13.2. Use parameters instead of concatenating Cypher strings

In Java code, pass parameters to the driver rather than concatenating `accountId` into the query string.

Conceptual pattern:

```java
String cypher = """
    MATCH (a:Account {accountId: $accountId})
    MATCH (a)-[:USES_DEVICE]->(d:Device)
    RETURN d.deviceId AS deviceId
    """;

var params = Map.of("accountId", accountId);
// Pass cypher and params to the Neo4j Java Driver per your version's API.
```

Parameterization separates data from query code, enforces typing, and prevents query injection from user input. It also enables query plan reuse where supported.

The snippet above illustrates constructing `cypher` and `params`, not a complete program; real projects must import `java.util.Map` and invoke the actual driver API.

### 13.3. Design indexes around primary queries

Example screens:

| Screen / task | Input predicate | Index / constraint to consider |
|---|---|---|
| Account page | `accountId` | Uniqueness constraint on `Account.accountId` |
| Device lookup | `deviceId` | Uniqueness constraint on `Device.deviceId` |
| Transactions in date range | `createdAt` on `Transaction` | Range index |
| Account by tenant and ID | `tenantId + accountId` | Composite range index or node key |
| Name prefix search | `displayName STARTS WITH ...` | Text/range index per engine support |
| Free-text profile search | Keywords, relevance | Full-text index |
| Nearby locations | Point and distance | Point index |

Not every screen needs a dedicated index. Check whether an existing constraint already backs lookups and whether the write workload can sustain index maintenance overhead.

## 14. How constraints interact with MERGE and updates

### 14.1. Duplicate nodes break graph answers

Suppose a service ingests device events from multiple sources. Without a uniqueness constraint on `Device.deviceId`, two streams can create two separate nodes both carrying `"D9"`.

```text
Account A1 --> Device "D9" (node 1)
Account A2 --> Device "D9" (node 2)
```

A query traversing through device nodes fails to connect A1 and A2 because the graph actually holds two distinct D9 nodes. Fraud detection **misses real links**, even though external facts show both accounts used the same device.

Uniqueness constraints paired with idempotent ingestion prevent this class of bugs.

### 14.2. Uniqueness does not make every MERGE safe

Example:

```cypher
MERGE (a:Account {accountId: $accountId, status: $status})
RETURN a;
```

If `accountId` already exists with a different `status`, the full property pattern in `MERGE` fails to match. The engine then tries to create a new node with the same ID, triggering a uniqueness constraint violation.

A clearer pattern:

```cypher
MERGE (a:Account {accountId: $accountId})
SET a.status = $status
RETURN a;
```

Here, **only the immutable identifier field** identifies the entity; `status` is updated as a mutable property.

In practice, business states should not always transition arbitrarily. You may need version checks, transactions, or state-transition validation in the business layer.

### 14.3. Duplicate relationships and business constraints

`MERGE (a)-[:USES_DEVICE]->(d)` helps avoid duplicating a single relationship of the same type/direction between two nodes when used appropriately. Yet graphs also have cases requiring multiple edges between the same two nodes, such as distinct money transfers.

Therefore, **never blindly delete parallel edges** when each edge represents a separate event. For transfers, model a `Transaction` node with a unique ID linking both endpoints, or use an event-identified edge model with appropriate constraints.

Clearly distinguish:

- Relationships representing **persistent state**: "A currently uses D".
- Relationships representing **events**: "A transferred money to B at time T with transactionId X".

Both relationship categories require different creation, update, uniqueness, and query strategies.

## 15. Not every business constraint can be solved at schema level

A transaction system might require:

> "Every account must belong to exactly one tenant, and must never use a banned device."

Uniqueness constraints on `Account.accountId` or `Device.deviceId` do not enforce those rules automatically. You must define:

1. Who creates or modifies `BELONGS_TO` relationships?
2. How is "exactly one tenant per account" verified?
3. Does the "banned device" list change over time?
4. Is an atomic transaction needed across checking and creating the relationship?
5. Must relationship changes be audited?
6. Can two services write concurrently?

If a rule must hold strictly at write time, enforce it inside transactions and validation checks rather than relying solely on post-hoc audits. If a rule is asynchronous risk scoring, use event processing and periodic audit jobs.

Database constraints are a valuable defense layer, yet **they do not replace business-correctness design**.

## 16. Graph expansion cost when anchors have low selectivity

### 16.1. A rough back-of-the-envelope estimate

Suppose:

- 1 million accounts have `status = "ACTIVE"`.
- Each account uses 3 devices on average.
- Each device is used by 10 accounts.
- A query starts from **all active accounts** and traverses two hops through devices.

Raw intermediate expansions can reach:

```text
1,000,000 accounts
  × 3 devices/account
  × 10 accounts/device
≈ 30,000,000 intermediate link traversals
```

This number is illustrative and includes duplicates; real degree distributions also differ from averages.

If instead you start from **one** account by ID:

```text
1 account
  × 3 devices
  × 10 accounts/device
≈ 30 intermediate link traversals
```

The difference does not lie in label count or lines of Cypher. It lies in **starting node count and traversal fan-out**.

### 16.2. Filter as early as possible while preserving semantics

If you only want devices with `riskFlag = true`, state that condition:

```cypher
MATCH (a:Account {accountId: $accountId})-[:USES_DEVICE]->(d:Device)
WHERE d.riskFlag = true
MATCH (d)<-[:USES_DEVICE]-(other:Account)
WHERE other.accountId <> a.accountId
RETURN DISTINCT other.accountId
LIMIT 50;
```

The optimizer can apply the filter per its plan. Still, starting from a known account, the engine may inspect that account's devices to check `riskFlag`. Having an index on `Device.riskFlag` does not mean it will be used in this scenario.

If a filter predicate has very low selectivity, creating an index solely for a boolean flag may offer negligible benefit. Measure concretely.

### 16.3. Optimize without changing the question

For instance, filtering out public IPs to shrink account pairs is a valid business choice if the system treats only private IPs as strong signals. Yet if the real problem requires detecting every link across all IPs, silently dropping common IPs alters coverage.

Every depth limit, node filter, path pruning, or sampling step must first be justified by **result requirements**, and only then evaluated for performance gain.

## 17. End-to-end workflow for designing indexes, constraints, and anchors

### Step 1: Write the exact business question

Example:

> "Given an accountId, find accounts in the same tenant sharing a device within the last 90 days; return up to 50 distinct accounts."

Break it down:

- Inputs: `accountId`, `tenantId`, cutoff timestamp.
- Starting point: one specific account.
- Relationship pattern: `Account -> Device <- Account`.
- Filters: same tenant, relationship/event within 90 days.
- Output: distinct accounts, limit 50.
- Freshness requirement: how much delay is acceptable for newly arrived device data?

### Step 2: Choose identifiers and constraints

If globally unique, use `Account.accountId`. If unique only within a tenant, use `(tenantId, accountId)` with a matching composite constraint/index.

Ensure `Device` nodes have canonical normalized identifiers so the same physical device is never duplicated into multiple nodes.

### Step 3: Select a high-selectivity anchor

When the query already knows `accountId`, that is usually a strong starting point. If the requirement shifts to "all accounts on device D9", the anchor switches to Device D9.

### Step 4: Describe exact edges to traverse

Specify labels, relationship types, directions, depth bounds, time predicates, and deduplication. Avoid overly broad patterns unless truly required.

### Step 5: Inspect existing indexes

In Neo4j, check:

```cypher
SHOW INDEXES;
```

and:

```cypher
SHOW CONSTRAINTS;
```

Output columns and exact syntax vary by version. The goal is confirming required indexes/constraints exist, are online, and have the right type.

### Step 6: Inspect plans and measure on realistic data

Use `EXPLAIN` for planned strategy and `PROFILE` to measure an execution on representative data. Check:

- Index seek or label scan?
- At which expand step do row counts surge?
- Are DB hits concentrated on high-degree nodes?
- Do `DISTINCT` or `ORDER BY` process excessive rows?
- Does p95/p99 latency degrade under concurrent clients?

### Step 7: Optimize based on measured bottlenecks

Options include:

- Add an appropriate index if locating the starting point scans too many nodes.
- Switch anchors if another predicate is far more selective.
- Restrict relationship types, direction, or depth per requirements.
- Push selective filters into the query.
- Precompute candidate sets for heavy analytical workloads.
- Run graph-wide reports in batch jobs rather than interactive requests.
- Adjust the data model if supernodes cause extreme fan-out.

Never add indexes blindly just because a query is slow; if the plan already seeks a single node and `Expand` blows up to millions of rows, the bottleneck is not locating the anchor.

## 18. Managing index and constraint changes

### 18.1. Adding a uniqueness constraint to existing data

If the database already holds two `Account` nodes sharing `accountId = "A1"`, creating a unique constraint will fail because existing data violates the rule.

Before adding a constraint to live data, follow a migration plan:

1. Identify duplicate records or records missing keys.
2. Decide which node is canonical and how incident edges should be merged.
3. Normalize identifiers and property types.
4. Fix write paths so applications stop producing invalid records.
5. Create the constraint in an appropriate maintenance window and environment.
6. Monitor write errors after deployment.

Never simply "delete duplicate nodes" without handling their connected edges; careless deletion loses valuable relationships.

### 18.2. Distinguish index changes from business rule changes

Adding an index does not normally change whether query answers are right or wrong, though it increases write cost and changes execution plans.

Adding a uniqueness constraint can reject write operations that previously succeeded. That is a **data contract change** requiring coordination across producers and services.

### 18.3. Monitoring created but rarely used indexes

Unused indexes consume resources without improving performance. Monitor index usage and workloads, yet avoid dropping an index merely because a short observation window showed zero hits: it may serve periodic jobs or rare but critical queries.

In particular, indexes backing uniqueness constraints protect data correctness; never treat them as disposable optional secondary indexes.

## 19. Scenarios comparing starting-point choices

### Scenario A: finding an account by email

**Requirement:** "Find the account with a specific email and inspect its logged-in devices."

- Anchor: `Account.email` if email storage follows consistent rules.
- Index: index or uniqueness constraint matching the unique-email policy.
- Traversal: `Account -[:USES_DEVICE]-> Device`.
- Note: emails can change; if uniqueness is not enforced, results may return multiple accounts.

**Takeaway:** using a property as an anchor requires understanding uniqueness, mutability, and validation.

### Scenario B: finding users sharing a public device

**Requirement:** "Find every account that shared public kiosk device K."

- Anchor: `Device.deviceId = K`, backed by an identifier index.
- Traversal: `Device <-[:USES_DEVICE]- Account`.
- Risk: a kiosk may link to hundreds of thousands of accounts.
- Design direction: bound time windows/result pages, run background reports, or refine business criteria.

**Takeaway:** even a unique anchor can still be a supernode.

### Scenario C: from one transaction to transfer chains

**Requirement:** "Starting from transaction T100, find accounts that received funds within at most 3 steps."

- Anchor: `Transaction.transactionId` or the source account linked to the transaction.
- Index: unique transaction ID to locate the start.
- Traversal: transfer edge types, direction, depth limit.
- Risk: transfer chains branch heavily; handle repeated transactions and time-ordering predicates.

**Takeaway:** transaction constraints and edge modeling directly affect path explainability.

### Scenario D: text search for products followed by graph recommendations

**Requirement:** "From a search query string, retrieve relevant products and then recommend co-purchased products."

- Anchor: product nodes returned as candidates by a full-text or vector index.
- Traversal: modeled `BOUGHT_WITH` or `VIEWED_WITH` edges.
- Risk: too many initial candidates and high-degree popular products; ranking can be costly.
- Trade-off: define how search relevance scores combine with graph scores.

**Takeaway:** a starting point does not have to be one unique ID; it can be a **small candidate set** produced by a specialized index.

### Scenario E: which tenant does a user belong to?

**Requirement:** "Given tenantId and userId, find the user's roles and permissions within that tenant."

- Anchor: identifier pair `tenantId + userId`.
- Constraint/index: appropriate composite key with presence validation.
- Traversal: `Account -[:HAS_ROLE]-> Role -[:GRANTS]-> Permission`.
- Risk: cross-tenant links or differently scoped permissions.

**Takeaway:** getting the key right is not enough; traversal paths must stay within security and business boundaries.

## 20. Common misconceptions

**"Graphs have edges, so indexes are unnecessary."** False. You still need indexes or suitable access structures to locate starting nodes/edges in large graphs.

**"Once indexed, multi-hop queries are always fast."** False. Indexes only reduce anchor-lookup cost; expanding across many edges and supernodes remains expensive.

**"Target node property indexes are used at every traversal step."** Not necessarily. Stepping to a node via an edge uses adjacency structures rather than starting from a property index lookup.

**"Whichever node appears first in Cypher syntax always runs first."** Not always true. The query planner chooses execution order based on statistics and indexes; verify with `EXPLAIN`/`PROFILE`.

**"A uniqueness constraint automatically requires the field to exist."** Not by default; understand constraint rules or use node keys / existence constraints where supported.

**"MERGE automatically solves all duplicate data and concurrency issues."** No. Which properties appear in `MERGE` and which constraints exist determine correctness; concurrent conflicts still require error handling.

**"DISTINCT and LIMIT completely prevent result explosion."** No. They may execute only after huge numbers of intermediate paths have already been generated.

**"Every property should be indexed."** No. Indexes increase storage and update cost; multiple indexes can overlap redundantly.

**"Existing relationships mean all business rules are already enforced."** No. Graph engines maintain edges between existing nodes without automatically enforcing domain edge types, tenant isolation, or cardinality.

**"A fast graph read is enough to authorize a sensitive action."** No. Financial, authorization, or critical state updates require strict consistency checks and appropriate transaction guarantees.

## 21. Self-check exercises

### Exercise 1: choosing an index and anchor

A graph has 30 million `Customer` nodes, each with a unique `customerId`, connected to `Store` nodes via `VISITED` relationships. Question: "Which stores has customer C123 visited?".

**Task:** Identify the anchor, constraint, and query.

**Hint:**

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerId IS UNIQUE;

MATCH (c:Customer {customerId: $customerId})-[:VISITED]->(s:Store)
RETURN DISTINCT s.storeId;
```

The anchor is a single Customer node looked up by ID. The query then traverses that customer's VISITED edges.

### Exercise 2: spotting a supernode

Due to an ingestion bug, every account got linked to `IP = "0.0.0.0"`. The query finding accounts sharing an IP with A1 suddenly returns millions of rows.

**Question:** Does adding an index on `IP.address` eliminate the entire query cost?

**Hint:** An index helps locate the IP node, yet does nothing to shrink the millions of edges attached to that mis-linked IP node. Clean up data quality, define valid IP rules, and then re-evaluate fan-out.

### Exercise 3: uniqueness differs from existence

The database holds nodes:

```cypher
(:Account {accountId: "A1"})
(:Account {accountId: "A2"})
(:Account {status: "ACTIVE"})
```

**Question:** Does a uniqueness constraint on `Account.accountId` guarantee the third node always has an `accountId`?

**Hint:** No. Uniqueness and property existence are separate requirements; node keys can combine them in supporting editions.

### Exercise 4: fixing MERGE

An application writes:

```cypher
MERGE (a:Account {accountId: $id, status: $status})
RETURN a;
```

When status changes, the operation fails with a uniqueness error.

**Question:** What needs fixing?

**Hint:**

```cypher
MERGE (a:Account {accountId: $id})
SET a.status = $status
RETURN a;
```

Also enforce valid state-transition rules if required by the business domain.

### Exercise 5: analyzing an unanchored query

```cypher
MATCH (a:Account)-[:USES_DEVICE]->(d:Device)
      <-[:USES_DEVICE]-(b:Account)
RETURN a, b
LIMIT 10;
```

**Question:** Why is `LIMIT 10` not necessarily a reliable cost control?

**Hint:** The planner may generate massive numbers of candidates before producing 10 qualifying rows; adding `DISTINCT` or `ORDER BY` makes it even heavier. If the question targets a specific account, add an ID anchor. If a system-wide report is needed, use an approach sized for analytical volume.

### Exercise 6: multi-tenant

One user has `accountId = "U100"` in tenant `T1` and another user has `accountId = "U100"` in tenant `T2`.

**Question:** Why might graph-wide uniqueness on `accountId` violate business requirements? What should be used instead?

**Hint:** If IDs are unique only within a tenant, the logical key is `(tenantId, accountId)`. Use a composite constraint/index supporting that rule and ensure queries and relationships never cross tenant boundaries.

### Exercise 7: reading a plan

A query uses `NodeUniqueIndexSeek` to locate an account, then `Expand` emits 2 million rows and `Distinct` reduces them to 500 rows.

**Question:** Should you prioritize adding another index on `Account.accountId`?

**Hint:** There is no evidence another anchor index is needed since a unique index seek is already happening. The bottleneck likely lies in edge fan-out, a supernode, or filter/depth rules; analyze the expand stage and business requirements.

## 22. Conclusion

In the graph model, **indexes locate nodes or relationships by property**, **constraints safeguard key identifiers and data rules**, and **query starting points determine traversal scope**. These three elements are tightly coupled: a proper identity constraint provides an index to locate a unique anchor; from that anchor, the graph engine uses relationship storage structures to expand results.

An effective graph query typically starts from a **sufficiently selective entity or candidate set**, traverses **specific edge types and directions**, enforces **business-aligned bounds**, and verifies cost via `EXPLAIN`/`PROFILE`. If the anchor is already found rapidly yet the query remains slow, inspect **node degree, fan-out, depth, and intermediate result size** before adding more indexes.

Constraint design is equally part of graph design: splitting one ID across duplicate nodes, missing required fields, or miswiring edges across scopes can produce **wrong path answers** even when a Cypher query runs fast. Combining an accurate data model, targeted indexes, and well-anchored queries is the foundation for using graph databases reliably and efficiently.
