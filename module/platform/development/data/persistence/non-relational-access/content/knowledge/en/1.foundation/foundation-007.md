# Essential Concepts: Keys, Documents, Partitions, Replicas, and Indexes

When a Java application accesses NoSQL, five concepts—**keys**, **documents**, **partitions/shards**, **replicas**, and **indexes**—determine how data is organized, where a query must be routed, and what happens as data grows or a server fails. They appear across MongoDB, Redis, Cassandra, and Neo4j, yet manifest differently in each. Understanding these differences helps you choose data structures, drivers, and read/write patterns aligned with business needs.

## 1. The Big Picture

Suppose a system has user `u42` and needs to store a profile, an activity list, and follow relationships:

- **Keys** help identify or route to `u42`'s data.
- **Documents** can bundle profile fields into one read/write unit.
- **Partitions** determine which data sits together and which nodes receive it when scaling.
- **Replicas** maintain multiple copies of data to improve availability and fault tolerance.
- **Indexes** provide efficient lookup paths for query predicates instead of scanning all records.

| Model | Representative Engine | Common Data Unit | Prominent Access Pattern |
| --- | --- | --- | --- |
| Document | MongoDB | BSON document in a collection | Find by `_id` or indexed fields; filter, sort, aggregate |
| Key–value | Redis | Key mapped to string, hash, list, set, sorted set… | Direct access by key; data-structure-specific operations |
| Wide-column | Cassandra | Rows organized in partitions and sorted by clustering columns | Efficient queries when partition key and clustering range are known |
| Graph | Neo4j | Nodes, relationships, and properties | Locate starting point, then traverse relationships by graph pattern |

**Key point:** NoSQL is a group of storage models; there is no single key structure, partitioning algorithm, or indexing mechanism shared by all systems.

## 2. Keys: Identifying and Routing Data

### 2.1. Not Every Key Does the Same Job

A system may involve several kinds of keys:

| Concept | Purpose | Example |
| --- | --- | --- |
| Identifier key | Identifies an object or record | `_id: "u42"` in MongoDB |
| Access key | Name used to fetch a value directly | `user:u42:profile` in Redis |
| Partition key | Determines logical partition or data routing | `(tenant_id, user_id, event_month)` in Cassandra |
| Clustering key | Determines sort order and distinguishes rows inside a partition | `(occurred_at, event_id)` in Cassandra |
| Shard key | Distributes and routes documents across shards | One or more fields of a sharded MongoDB collection |
| Business key | Value meaningful in the business domain | `email`, `orderCode`; may change over time |

A **primary key** does not always consist of a single column. In Cassandra, the primary key comprises a partition key and optional clustering columns. In MongoDB, `_id` is the unique identifier in a collection and has a default `_id` index. In Redis, the key string itself is the entry point for most operations. In Neo4j, a node has an internal ID, though applications typically use a property like `User.id` with a uniqueness constraint for a stable business identifier.

### 2.2. Designing Keys from the Queries to Serve

A good key balances **uniqueness**, **stability**, **access patterns**, and **load distribution**. For instance, using an email address as the primary identifier is inconvenient when a user changes their email. A stable ID like `u42` fits better; email is then a separately uniqueness-checked attribute.

For Redis, readable namespace conventions help:

```text
user:u42:profile             -> serialized profile
user:u42:session:7ab         -> session info, with TTL
post:p808:likes             -> set of user IDs who liked
leaderboard:2026-11         -> sorted set of ranking scores
```

`TTL` (time to live) can cause a key to expire automatically. Therefore, do not assume cached data in Redis always exists or can replace a primary data store unless the application implements corresponding durability guarantees.

With Cassandra, suppose an API frequently asks: “Get the 20 latest activities of a user in a month”. A table designed *around that query* might be:

```sql
CREATE TABLE activity_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, user_id, event_month), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);

SELECT occurred_at, event_type
FROM activity_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
LIMIT 20;
```

Here, the three columns inside the nested parentheses `((...))` form a **composite partition key**; `occurred_at` and `event_id` are clustering columns. The query hits the exact partition and reads in the specified order. `event_month` bounds each partition's size; if a user generates too many events per month, consider splitting by week/day or another bucketing scheme. You cannot arbitrarily omit partition key predicates and expect Cassandra to stay fast like a relational database scanning a table.

## 3. Documents: Grouping Data by Unit of Use

Documents are central to document databases. MongoDB stores documents in **BSON** format, supporting fields, nested values, and arrays. Example profile:

```javascript
{
  _id: "u42",
  tenantId: "t1",
  displayName: "Lan",
  preferences: { language: "vi", theme: "dark" },
  addresses: [
    { label: "home", city: "Hà Nội" },
    { label: "office", city: "Đà Nẵng" }
  ]
}
```

The application can retrieve the profile in a single query by `_id`, even with deeply nested contents. Fields across two documents do not have to match identically, yet the Java application still needs schema rules, validation, and a strategy for handling older document versions.

Two common modeling patterns:

- **Embed:** place `preferences` and small addresses frequently read with the profile directly inside the document. Beneficial for single-round-trip reads and atomic updates within one document.
- **Reference:** store the ID of another object, such as `authorId` in a post. Fits when data grows unboundedly, has an independent lifecycle, is shared, or is queried independently.

For instance, embedding **all** millions of activities inside an `activities` array on the user document bloats the document, makes updates heavy, and can exceed MongoDB's BSON document size limit (16 MiB). Separating activities into another collection or model is usually better.

**Atomicity:** MongoDB guarantees that writes to a **single document** are atomic, even when updating multiple fields in that document. Multi-document transactions are also supported, though transaction cost and scope must be assessed. Do not extrapolate single-document atomicity into atomicity across every collection or database in the application.

“Document” does not mean any JSON value. Redis can store JSON strings or other structures under a key, yet field-level querying and indexing depend on the data type and deployed components. Cassandra stores rows by partition and clustering columns, while Neo4j prioritizes nodes/relationships for connected data.

## 4. Partitions: Where Does Data Live When Scaling?

**Partitioning** splits data into parts for placement, routing, and processing. When horizontal scaling is needed, these parts can live across multiple nodes or shards. Distinguish the logical partition concept from the physical storage or distribution unit used by each engine.

```mermaid
flowchart TD
    J[Java application] --> K[Select routing key]
    K --> P1[Partition A]
    K --> P2[Partition B]
    K --> P3[Partition C]
    P1 --> N1[Node / node group 1]
    P2 --> N2[Node / node group 2]
    P3 --> N3[Node / node group 3]
```

In the diagram, the same routing key must lead to the exact place holding the related data. Each system determines that location differently:

| Technology | Relationship to Partitioning |
| --- | --- |
| **MongoDB** | Sharded collections use a **shard key** to distribute documents; routers can target the appropriate shard if filters include sufficient key info. Queries lacking routing info may scatter across shards. |
| **Redis Cluster** | Each key maps to **one of 16,384 hash slots**; slots are assigned to nodes. Multi-key operations must consider same-slot requirements; hash tags like `{u42}` explicitly colocate related keys in the same slot. |
| **Cassandra** | The **partition key** is hashed to a token; token distribution and replication determine responsible nodes. Rows within a partition are sorted by clustering columns. |
| **Neo4j** | The core query model is graph traversal. Do not mechanically apply Cassandra/MongoDB shard keys to Neo4j; distribution capabilities depend on deployment architecture and edition. |

### 4.1. Partition Key Choices Impact Performance

Suppose a system is multi-tenant. Using only `tenant_id` as the partition key may funnel all activity from a large tenant into a massive partition or hotspot. Adding `user_id` and a time bucket splits load, though it also requires queries to know these key components or issue multiple reads to aggregate.

Three key design questions:

1. By which predicates do APIs typically read data? Can requests route directly using that key?
2. Does the key distribute evenly in both record count **and actual traffic**? A key with few records can still run “hot” if accessed constantly.
3. Can a partition grow without bound? If yes, introduce bucketing, bounds, or an alternate access model.

**Partitioning is not backup.** Splitting a dataset into three parts distributes work, yet if each part has only one copy and the node holding it fails, that data becomes unavailable. That is why replication must be examined next.

## 5. Replicas: Increasing Availability and Choosing Consistency

A **replica** is a copy of data kept on another node according to the system's mechanism. Goals typically include fault tolerance, maintaining availability, and sometimes scaling reads. One partition can have multiple replicas; these are two distinct axes: **partitioning splits datasets**, whereas **replication duplicates data**.

```mermaid
flowchart LR
    P[Activity partition for u42] --> R1[Replica on node A]
    P --> R2[Replica on node B]
    P --> R3[Replica on node C]
```

| Technology | Replica Mechanism Example | What the Application Must Consider |
| --- | --- | --- |
| MongoDB | Replica set with primary and secondaries | `writeConcern`, `readConcern`, and read preference affect durability, data freshness, and availability on failure. |
| Redis | Primary typically propagates updates to replicas asynchronously | Replicas may lag behind primary; failover does not automatically guarantee zero loss of recent writes. |
| Cassandra | Partition data stored on multiple nodes per replication factor | Per-operation consistency level, e.g., `LOCAL_QUORUM`, dictates how many replicas must respond under configured topology. |
| Neo4j | Clustered deployments with members coordinating database state | Read/write roles, availability, and consistency guarantees depend on cluster mode and specific configuration. |

A write acknowledged by one node and a write acknowledged by a majority of replicas do not carry the same guarantees during failures. Similarly, reading from an asynchronous replica can return stale results right after a write to the primary. In Java applications, timeout, retry, and consistency choices must stem from business needs: for example, analytics dashboards may tolerate brief lag; access control checks or payment processing usually require stricter rules.

Actual guarantees depend on the system and configuration; you cannot blanket-label all queries on a NoSQL database as “eventually consistent” or “strongly consistent”.

**Replicas do not replace backups.** Accidental deletes or corrupt writes can replicate to every replica. Point-in-time recovery still requires backups, verified restore testing, and appropriate retention policies.

## 6. Indexes: Finding Data Without Full Scans

An index maintains an auxiliary structure to locate values matching specific predicates. In return, indexes consume resources and usually add overhead to writes/updates. Having an index does not automatically make every query fast; query shape, selectivity, field order, and execution plans still matter.

### 6.1. MongoDB Example: Index Matching the Query Pattern

An API needs the 20 latest activities for a user in a tenant:

```javascript
db.activities.createIndex({ tenantId: 1, userId: 1, occurredAt: -1 });

db.activities
  .find({ tenantId: "t1", userId: "u42" })
  .sort({ occurredAt: -1 })
  .limit(20);
```

The compound index matches the filter predicates `tenantId`, `userId`, and sort direction `occurredAt`. Field order in an index affects which queries can use it effectively. Use `explain()` to inspect the execution plan instead of guessing whether the engine used the index. If the collection is sharded, also check whether the query routes efficiently by shard key; **indexes** and **shard keys** solve related yet distinct problems.

### 6.2. Indexes Across Models

| Technology | Access and Indexing Notes |
| --- | --- |
| **MongoDB** | Has default `_id` index; supports single-field, compound, and specialized indexes. Pick indexes based on filters, sorts, and query frequency. |
| **Redis** | Key lookup is the primary operation and usually very fast. Finding “all users in Hanoi” may need app-managed auxiliary structures (sets/sorted sets) or search/index modules when deployed. Redis key lookup is not equivalent to ad-hoc indexing across arbitrary fields. |
| **Cassandra** | Partition key and clustering columns define the primary read path. Secondary indexes such as Storage-Attached Index (SAI) where supported have valid use cases, yet do not remove the need for query-driven tables and bounded access. |
| **Neo4j** | Property indexes locate entry nodes/relationships for queries. Once entry points are found, the engine traverses edges; uniqueness constraints are commonly used for business IDs. |

For instance, in Neo4j you can enforce unique user IDs and use them as traversal starting points:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: 'u42'})-[:FOLLOWS]->(other:User)
RETURN other.id AS followedUserId
LIMIT 20;
```

With Redis, if the application manually maintains `users:city:hanoi` as a set of user IDs, it must update the set whenever a user changes city. A profile update succeeding while the set update fails creates an **inconsistent secondary index**. Address this with suitable update flows (e.g., atomic execution where Redis permits, or synchronization and reconciliation).

### 6.3. Indexes Cannot Fix Every Data Design

Warning signs that a design needs revisiting include: scanning multiple partitions to return one page; creating too many indexes for every query variant; writes slowing down sharply as indexes are added; or one key value absorbing most traffic. When that happens, revisit **how the API reads**, **how data is colocated**, and **which storage model fits**.

## 7. Putting the Five Concepts Together in a Java Application

Suppose a Java service needs to: display profiles, fetch recent activities, check follow relationships, and speed up frequent profile lookups. The table illustrates design choices, **without implying all four databases must be used in one product**:

| Need | Illustrative Choice | Key / Data Unit | What to Verify |
| --- | --- | --- | --- |
| Read/update profile with nested fields | MongoDB | `users` document with `_id = "u42"` | Embed vs. reference, indexes, required atomicity |
| Cache frequently read profiles | Redis | `user:u42:profile` with TTL | Cache misses, expiration, refresh, source consistency |
| 20 latest activities by user and month | Cassandra | Partition `(tenant_id, user_id, event_month)` | Partition size, clustering order, consistency level |
| List accounts a user follows | Neo4j | `User{id}` node and `FOLLOWS` edge | Entry constraint/index, traversal direction and depth |

Small Java snippets show how key structure shapes driver calls directly. The snippets below focus solely on the **data access path**; client creation, resource management, authentication, and error handling are omitted:

**MongoDB Java sync driver — find by document identifier:**

```java
MongoCollection<Document> users = mongoDatabase.getCollection("users");
Document profile = users.find(Filters.eq("_id", "u42")).first();
```

**Redis with Lettuce — direct key lookup:**

```java
RedisCommands<String, String> redis = connection.sync();
String cachedProfile = redis.get("user:u42:profile"); // May be null on cache miss
```

**Cassandra Java driver — supply full partition key:**

```java
PreparedStatement select = cqlSession.prepare(
    "SELECT occurred_at, event_type FROM activity_by_user_month " +
    "WHERE tenant_id = ? AND user_id = ? AND event_month = ? LIMIT 20");
ResultSet result = cqlSession.execute(select.bind("t1", "u42", "2026-11"));
```

**Neo4j Java driver — locate node then traverse relationship:**

```java
try (var session = neo4jDriver.session()) {
    var records = session.run(
        "MATCH (u:User {id: $id})-[:FOLLOWS]->(v:User) " +
        "RETURN v.id AS id LIMIT 20",
        Map.of("id", "u42")
    ).list();
}
```

These examples show that **a Java driver cannot fix poorly designed data keys**. A Cassandra query missing its partition key, a MongoDB query scanning multiple shards, or a Neo4j query starting from too many nodes will be slow regardless of concise Java code. Inspect query plans, network round trips, and read scope.

In real deployments, also define: whether timeouts and retries are safe when writes are resent; whether the application needs idempotency keys; which read/write consistency level fits; and how many round trips an API makes to data stores. Splitting data across multiple technologies adds synchronization, operational, and error-observability overhead.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Having a primary key makes queries by any attribute fast.” | Keys serve the access paths designed for them; querying other fields may need indexes or additional tables/models. |
| “A document is like an SQL row, embed every relation.” | Embedding fits bounded data with shared lifecycles; unbounded subsets often need separation. |
| “Fewer columns in a partition key is always better.” | Balance routing capability, load distribution, and partition size; overly coarse keys cause hotspots. |
| “Three replicas mean three shards.” | Shards/partitions split data; replicas hold copies of each part. |
| “Replicas eliminate the need for backups.” | Logical mistakes such as accidental deletes propagate to every replica. |
| “Indexes always speed up both reads and writes.” | Indexes generally accelerate matching queries, yet consume resources and increase write maintenance cost. |
| “All NoSQL systems lack transactions or are only eventually consistent.” | Transaction and consistency guarantees depend on the specific engine, operation, and configuration. |

## 9. Applied Exercise

Consider a system with APIs: `GET /tenants/{tenantId}/users/{userId}/activities?month=2026-11` returning the 20 latest events; `GET /users/{id}` fetching profile; and `GET /users/{id}/following` returning followed accounts.

1. **Identify keys:** For the activity API, which fields are the partition key and which are clustering keys in the Cassandra table in section 2? Why is `event_month` needed?
2. **Document design:** Should a few small addresses be embedded in the profile document or the entire activity history? Explain via size, read pattern, and data lifecycle.
3. **Partitioning and hotspots:** If one user generates millions of activities per day, is `event_month` still enough to bound partition size? How could it be split further?
4. **Replicas:** If a Redis replica lags behind, how can reads immediately after writing to the primary differ? Do replicas help recover from an accidental delete command?
5. **Indexes:** For a MongoDB query filtering on `tenantId`, `userId` and sorting by `occurredAt` descending, propose an index and how to verify its usage.

**Reference answers:** (1) Partition key is `(tenant_id, user_id, event_month)`, clustering key is `(occurred_at, event_id)`; time bucketing bounds partition growth. (2) Embed small, co-read data; separate continuously growing history. (3) Consider daily/hourly buckets or load buckets and adapt queries accordingly. (4) Replica reads may see stale data; replicas do not replace backups. (5) Use `{ tenantId: 1, userId: 1, occurredAt: -1 }` and inspect the plan via `explain()`.

## 10. Takeaways Before Designing NoSQL Access

Before picking a driver or writing Java repositories, document **critical queries and their frequencies**, then decide identifier keys, how data groups into documents/partitions, distribution and replication strategies, and truly necessary indexes. Always test edge cases: large datasets, hot keys, lagging replicas, and unrouted queries. These decisions determine most of the cost and reliability of reading/writing with MongoDB, Redis, Cassandra, and Neo4j.
