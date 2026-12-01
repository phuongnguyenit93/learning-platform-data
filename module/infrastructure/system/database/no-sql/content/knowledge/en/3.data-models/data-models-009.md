# Multi-Model Support Within a Single Database Management System

## 1. Why Does a Database Management System Support Multiple Models?

In real-world systems, data rarely shares one uniform shape or one uniform access pattern. For instance, a learning platform might need to:

- Store learner profiles with many optional attributes: name, language, skills, and personal preferences.
- Quickly fetch a learner's login session or study progress by identifier.
- Find related courses through connections among learners, topics, and lessons.
- Search lesson content by keywords, filters, and relevance.
- Analyze engagement over time windows.

One approach is using several different databases. Another is choosing a **multi-model database management system**, meaning a system capable of representing and querying **multiple data models** within one product, service, or database engine.

The core idea: **retain the right representation for each kind of data without being forced to operate an independent DBMS per model**. However, the degree of model integration varies drastically across products. “Having multiple APIs” does not automatically mean “all models share one storage engine and one transaction.”

### Lesson Objectives

After this lesson, you will be able to:

1. Distinguish a **multi-model database** from **polyglot persistence** (using multiple specialized DBMSs).
2. Recognize document, key–value, graph models, and common supplementary capabilities.
3. Understand the difference between **native** multi-model support, support via **extensions**, and **multiple APIs/services**.
4. Design an example combining document and graph within a single DBMS.
5. Evaluate benefits and trade-offs across querying, transactions, indexing, scaling, operations, and vendor lock-in.

## 2. Clarifying Three Commonly Confused Concepts

| Concept | Essence | Illustrative example |
|---|---|---|
| **Data model** | How entities and relationships are represented: documents, key–value pairs, vertices/edges, tables, time series... | User profile is a document; follow relationship is a graph edge |
| **Access interface (API / query language)** | How the application reads, writes, and queries data | Key lookup, graph traversal query, or a unified query language |
| **Storage engine** | The component organizing data on disk/memory and handling indexes, transactions, and replication | One shared engine may serve multiple models, or each model uses a separate engine |

These three layers are related yet not identical. For example:

- A document system lets you look up a document by primary key. It offers a **key–value access style**, yet does not necessarily provide every feature of a dedicated key–value store.
- A document system stores a list of friend IDs in an array. It can **represent relationships**, yet may not support efficient multi-hop graph traversals.
- A platform exposing both document-compatible and graph-compatible APIs may run on **separate services or account types**, with distinct data and transaction boundaries.

Therefore, whenever you hear “supports multiple models,” ask: **multiple data structures, multiple query interfaces, or genuinely a shared storage and transactional engine?**

## 3. Data Models That Can Coexist

### 3.1. Document: Storing Flexibly Structured Entities

Documents typically use JSON objects or binary equivalents, supporting nested properties and arrays.

~~~json
{
  "_key": "student-101",
  "displayName": "Minh",
  "city": "Da Nang",
  "skills": ["Java", "NoSQL"],
  "preferences": {
    "language": "vi",
    "theme": "dark"
  }
}
~~~

This model fits when the application usually loads an entire entity, when attributes vary across object types, or when child data shares the parent's lifecycle.

**Note:** documents do not mean no schema is needed. The application still must define required fields, data types, schema versions, validation, and how legacy documents are handled.

### 3.2. Key–Value: Fast Lookup by Identifier

With key–value, each key identifies one value. Typical access operations are `GET(key)`, `PUT(key, value)`, or `DELETE(key)`.

~~~text
student:101:progress  -> { course: "nosql", lesson: 8 }
session:abc-123       -> { studentId: "student-101", expiresAt: "..." }
~~~

Many document systems fetch a document by primary key very efficiently, so they can serve **part of key–value needs** directly inside the document database. Still, capabilities such as automatic TTL, atomic increment operators, in-memory data structures, or the specific latency profile of a dedicated key–value store must be verified per product.

### 3.3. Graph: Modeling and Traversing Relationships

Graphs represent objects as **vertices** and relationships as **edges**. Edges can be directed and carry properties.

~~~text
[Learner Minh] -- FOLLOWS --> [Learner Lan]
       |                             |
       +-- COMPLETED --> [NoSQL Lesson] <-- ENROLLED_IN --+
~~~

Well-suited problems include shortest paths, multi-degree social connections, service dependencies, knowledge networks, or link-based recommendations.

Unlike merely storing an array of IDs inside JSON, systems with **true graph support** typically provide edge models, relationship indexes, and directional/hop-bounded traversals, making queries much more natural to express.

### 3.4. Other Models and Capabilities

Some multi-model systems also support tables/relations, columnar data, time series, geospatial, vectors, or full-text search. **There is no mandatory standard feature set across all multi-model DBMSs.** In particular, distinguish **a directly managed data model** from **an index type or query operator**. For example, a full-text index can be built on documents; that does not necessarily turn the database into a dedicated search engine.

## 4. Levels of Multi-Model Support

Multi-model capability can be classified by how deeply models are integrated, rather than merely counting model names on a product marketing page.

| Support type | How it works | Primary benefit | What to verify |
|---|---|---|---|
| **Native / unified multi-model** | One engine directly supports multiple representations and queries; data can share identifiers, security, and operational tooling | Can combine models in queries and reduce duplication across separate stores | Transaction atomicity, cross-shard limits, index engines, per-model performance |
| **Primary model + supplementary features** | Primarily a document or relational database adding JSON, recursive queries, key lookups, graph extensions... | Reuses familiar technology, avoids replacing the entire platform | Are features truly equivalent to specialized systems? Are extensions actively maintained? |
| **Multiple APIs in one service / platform** | One provider exposes access via different APIs or account modes for different models | Lets existing clients use familiar interfaces | Do APIs share the same data, cross-API queries, transactions, backups, and quotas? |
| **One app using multiple DBMSs (polyglot persistence)** | Selects different databases for different workloads | Deep optimization per problem | Data sync, cross-system transactions, monitoring, operations, cost, and complexity |

**Illustrative examples:** ArangoDB is often presented as a multi-model document/graph/key–value database with the AQL query language; concrete behavior depends on version and configuration. PostgreSQL is a relational system with JSON/JSONB and rich query capabilities that can satisfy several multi-model needs without adopting a new DBMS. Cloud platforms offering multiple APIs must be inspected at the specific account-mode and feature level; **never assume multiple APIs automatically operate on the same underlying dataset**.

### Distinguishing from Polyglot Persistence

~~~mermaid
flowchart LR
  subgraph A["Multi-model approach within one DBMS"]
    App1["Application"] --> Unified["Multi-model DBMS"]
    Unified --> Doc["Document"]
    Unified --> Key["Key lookup"]
    Unified --> Graph["Graph"]
  end
  subgraph B["Multiple DBMS approach"]
    App2["Application"] --> Db1["Document DB"]
    App2 --> Db2["Key–value DB"]
    App2 --> Db3["Graph DB"]
    Db1 -. "Events / ETL" .-> Db3
  end
~~~

The left diagram is **logical**: a single multi-model product may still run across multiple nodes, shards, and storage layers internally. The right diagram shows the application or integration tier coordinating separate stores.

## 5. End-to-End Example: A Learning Platform Using Document and Graph

Suppose you need to build a feature for “learners you follow and the articles they wrote.” The system has three kinds of data:

1. **Learners:** profile, language, skills, and active status — suited for documents.
2. **Learning articles:** title, content, tags — suited for documents.
3. **Relationships:** learner A follows B, learner B writes article X — suited for a graph.

Using a system with both document and graph support, a learner document can **simultaneously act as a graph vertex**. Edges reference documents by identifier. There is no need to maintain a duplicate profile copy in a separate graph database solely to traverse relationships.

### 5.1. Sample Data

Consider these collections:

- `users`: learner documents; each document has its own key.
- `posts`: article documents.
- `follows`: “follow” edges, directed from follower to followed learner.
- `writes`: “writes” edges, directed from learner to article.

~~~json
{
  "_id": "users/u101",
  "_key": "u101",
  "displayName": "Minh",
  "skills": ["Java", "NoSQL"],
  "active": true
}
~~~

~~~json
{
  "_id": "users/u102",
  "_key": "u102",
  "displayName": "Lan",
  "skills": ["MongoDB", "Graph"],
  "active": true
}
~~~

~~~json
{
  "_id": "posts/p201",
  "_key": "p201",
  "title": "Exploring the document model",
  "tags": ["database", "nosql"]
}
~~~

Relationships are represented as edge documents:

~~~json
{
  "_from": "users/u101",
  "_to": "users/u102",
  "since": "2026-01-15"
}
~~~

~~~json
{
  "_from": "users/u102",
  "_to": "posts/p201",
  "role": "author"
}
~~~

In this example, `_id`, `_key`, `_from`, and `_to` follow ArangoDB's characteristic representation. Other systems may use different vertex/edge formats. In ArangoDB, `follows` and `writes` must be created as **edge collections** before inserting edges; `users` and `posts` are **document collections**.

### 5.2. Querying Documents by Attributes

Using AQL, fetch active learners who have the `NoSQL` skill:

~~~aql
FOR u IN users
  FILTER u.active == true
  FILTER "NoSQL" IN u.skills
  SORT u.displayName ASC
  RETURN {
    id: u._id,
    name: u.displayName,
    skills: u.skills
  }
~~~

This is a query on **document attributes**. If the dataset grows large, evaluate indexes and the DBMS's query execution plan; do not assume every array filter is fast.

### 5.3. Querying by Key

Fetch the exact learner with a known identifier:

~~~aql
RETURN DOCUMENT("users/u101")
~~~

This expresses a **key lookup** directly over a document collection. Primary-key retrieval capability does not imply the entire product is a specialized key–value engine.

### 5.4. Single-Hop Graph Query

Fetch learners that Minh is following:

~~~aql
FOR v, e IN 1..1 OUTBOUND "users/u101" follows
  FILTER v.active == true
  RETURN {
    id: v._id,
    name: v.displayName,
    since: e.since
  }
~~~

Meaning of each component:

- `1..1`: traverse exactly **one edge**.
- `OUTBOUND`: follow the direction from `_from` to `_to`.
- `"users/u101"`: starting vertex.
- `follows`: edge collection traversed.
- `v` and `e`: the vertex and edge encountered during traversal, respectively.

This query combines **graph relationships** (who follows whom) with **document attributes** (whether the learner is active) without querying a separate graph system and then making follow-up calls to a document system for profiles.

### 5.5. Combining Two Relationship Types

Starting from learner `u101`, find articles written by people they follow:

~~~aql
FOR followed IN 1..1 OUTBOUND "users/u101" follows
  FILTER followed.active == true
  FOR post IN 1..1 OUTBOUND followed writes
    FILTER "nosql" IN post.tags
    RETURN DISTINCT {
      author: followed.displayName,
      postId: post._id,
      title: post.title
    }
~~~

This is an example of **combining models in one query**:

- Documents hold profiles and content.
- The graph defines direction and relationship chains.
- Document filters narrow down results.
- The query language expresses both access styles together.

In the sample data, tags `"database"` and `"nosql"` must match the filter value exactly; the system must agree on case-normalization rules if case-insensitive search is needed.

~~~mermaid
flowchart LR
  U1["users/u101: Minh"] -->|follows| U2["users/u102: Lan"]
  U2 -->|writes| P1["posts/p201: Document article"]
  U1 --- D1["Document: profile"]
  P1 --- D2["Document: content"]
~~~

**Key point:** a multi-model system does not automatically infer relationships hidden inside an ID string or an array. To traverse as a graph, you still must explicitly model vertices, edges, link directions, indexes, and path bounds.

## 6. Benefits of Supporting Multiple Models in One DBMS

### 6.1. One Entity Can Serve Multiple Access Patterns

A learner profile can be read as a document by key, filtered by attributes, and used as a vertex in graph traversals. When the system genuinely shares underlying data, the application avoids maintaining duplicate copies of the same profile across independent stores.

Reducing copies lowers the risk that a field is updated in the primary store while its projection in the graph store remains stale. However, if the application manually duplicates documents across multiple collections or data regions, synchronization issues still remain.

### 6.2. Combined Queries Are Easier to Express

For example, “find NoSQL articles written by your friends, filtered by author skills” requires both attribute filtering and relationship traversal. A query language supporting both documents and graphs can express the operation in one query instead of multiple round trips from the application to separate stores.

This **does not guarantee a single query is always faster**. Latency still depends on partitioning, indexes, traversed edge counts, filter selectivity, and engine optimization.

### 6.3. Partial Operational Simplification

When multiple models share one database or cluster, the team can reduce the number of technologies to install, monitor, upgrade, back up, secure, and integrate. One identity management policy or backup workflow can cover multiple data types if genuinely supported by the product.

However, **one DBMS does not mean zero operational work**. A multi-model cluster may still require per-collection sharding, monitoring graph load, tuning caches and indexes, and handling incidents that impact multiple feature areas simultaneously.

### 6.4. More Flexible Feature Evolution

If a product starts with documents and later needs “similar users” or “connection paths,” adding edge collections can be more convenient than standing up a whole new graph platform, building sync pipelines, and rewriting access paths.

The greatest benefit emerges when **models frequently reference the same shared entities** and need to be combined in queries.

## 7. Limitations and Trade-Offs to Evaluate

### 7.1. “One DBMS” Does Not Guarantee Every Operation Shares One Transaction

Consider the requirement “create an article and create the author-writes-article edge.” There are two write operations:

~~~text
1. Create posts/p201
2. Create writes: users/u102 -> posts/p201
~~~

If step 1 succeeds while step 2 fails, the application could see an article without an author. To avoid intermediate inconsistent states, check whether the DBMS supports **atomic transactions across the involved collections**, including limits when data spans multiple shards or regions.

Clarify:

- **Atomicity:** do all operations succeed together or roll back together?
- **Isolation:** can concurrent queries observe intermediate state?
- **Durability:** once a write is acknowledged, what happens if a node crashes?
- **Consistency model:** how are read-your-writes or replica reads guaranteed?

These guarantees cannot be inferred from the multi-model label alone. When using multiple independent DBMSs, applications typically need event syncing, outbox patterns, idempotency, retries, or compensating workflows in place of a global transaction.

### 7.2. Optimizing One Model Can Slow Down Another

Some access patterns pull in opposite directions:

| Workload | Typical optimization needed | Risk |
|---|---|---|
| Read document by ID | Primary-key index, data locality | Oversized documents or hot nodes |
| Search documents by attributes | Indexes matching filters and sorts | Index storage cost and write overhead |
| Deep graph traversal | Edge indexes, hop limits, early pruning | Path explosion on high-degree vertices |
| Long-history analytics | Scan- and aggregation-friendly layout | Resource contention with transactional queries |
| Full-text search | Specialized search indexes, ranking | Index refresh lag or storage cost |

A good multi-model system must allow inspecting execution plans and resource usage per query type. Systems must enforce graph depth caps, result size limits, timeouts, and pagination to prevent resource-exhausting queries.

### 7.3. Sharding and Cross-Node Relationships

Horizontal scaling via sharding may fit documents accessed by `userId`. Yet a graph traversal starting from user A may cross thousands of edges spanning many shards.

During design, examine:

- Does the partition key keep co-accessed data close together?
- Do edges frequently cross partitions or shards?
- Are there special vertices with millions of edges (*supernodes*) creating concentrated load?
- Does the system optimize or bound cross-shard queries?
- What is the consistency level when querying across multiple replicas/shards?

A product supporting both documents and graphs may still be unsuitable for massive graph workloads or deep traversals in a distributed deployment.

### 7.4. One Consolidated Cluster Is Also a Shared Failure Domain

Co-locating profiles, sessions, and relationships in one system reduces service dependencies, yet a cluster outage can simultaneously impact multiple features. Design replicas, independent failure zones, backups, recovery, and failover to match availability targets.

### 7.5. Dependency on Vendor-Specific Features

Query languages, edge creation models, transactional semantics, and indexing models differ widely. If an application relies deeply on a proprietary graph query language, migrating to another DBMS can be harder than migrating a simple document model.

This is a trade-off between **leveraging integrated capabilities** and **portability**. You should not avoid every vendor feature at all costs, yet you must recognize which choices create long-term lock-in.

## 8. When Should You Use a Multi-Model DBMS?

Multi-model is often worth evaluating when:

- The same set of entities participates in multiple query types: document reads, attribute filtering, and relationship traversal.
- Business needs evolve, likely adding new relationship types or document shapes.
- The team wants fewer storage systems to operate and can accept the product's boundaries.
- All model workloads fall within performance, cost, and transactional bounds proven for the product.
- Reducing data duplication brings real value because copies across independent stores easily drift.

Consider specialized stores or polyglot persistence if:

- Each workload has sharply divergent demands, such as ultra-low-latency caching, massive full-text search, and ultra-deep graphs.
- Specialized features are needed that a multi-model engine lacks or implements insufficiently.
- Datasets require completely separate retention policies, access controls, environments, and scaling cadences.
- Team expertise, ecosystem, and cost constraints favor sticking with existing relational or document databases.

There is no rule such as “more than two models requires multi-model.” **Choose based on queries, correctness, load, operations, and verifiability**, not on the count of model badges on a feature sheet.

## 9. Comparing a Multi-Model Approach Against Multiple DBMSs

Consider an e-commerce platform with document products, graph co-purchase relationships, and key–value shopping carts.

| Criterion | One multi-model DBMS | Multiple specialized DBMSs |
|---|---|---|
| Number of technologies to operate | Potentially fewer | Typically more |
| Linking data across models | Can be direct if models share identifiers/storage | Usually needs syncing or cross-service queries |
| Cross-model transactions | Depends on the DBMS's collection/shard transaction scope | Usually much harder across separate DBMSs |
| Per-workload tuning | May accept integration trade-offs | Wide choice of specialized engines |
| Independent scaling | May be constrained by shared cluster; product-dependent | Each DBMS scales independently as needed |
| System cost | Fewer components, not automatically cheaper | Higher operational/integration effort, yet tailored resource sizing per workload |
| Fault isolation | Must protect shared failure domain | Systems are more isolated, yet more failure-prone integration points |
| Tech flexibility | Leverages one stack, higher vendor lock-in risk | Freedom to swap engines, higher complexity and data contracts |

**Do not evaluate solely by server count or service count.** Real cost includes deployment engineering, recovery capability, team skills, licensing/cloud spend, application complexity, and the impact of data drift.

## 10. How to Evaluate Whether a Product Truly Fits

### Step 1: List the Most Critical Queries

Example:

~~~text
Q1. Fetch learner profile by ID                     -> key lookup
Q2. Filter learners by skill and status              -> document query
Q3. Find followed learners within two hops           -> graph traversal
Q4. Fetch articles by followed learners              -> document + graph
Q5. Find articles closely matching keywords          -> search (if needed)
~~~

For each query, specify requests/second, target p95/p99 latency, dataset size, typical edge counts, and required data freshness.

### Step 2: Verify Multi-Model Capabilities Technically

Do not stop at “supports document and graph.” Verify:

1. Do documents and graphs reference **the exact same entity**, or must data be duplicated?
2. Can you write **a single query** filtering documents and traversing edges?
3. What is the transaction scope across collections, shards, or models?
4. How are primary-key, property, and edge indexes managed?
5. Are backup/restore, access control, and replication uniform across models?
6. Are drivers, migration tools, monitoring, and query-plan explainers mature?
7. In what formats can data be exported/imported, and what is the cost of migrating away?

### Step 3: Design Keys, Edges, and Data Lifecycle

For graphs, decide **edge direction**, semantics, and relationship uniqueness. For example, a “follows” edge is directed; a “classmate” relationship may be modeled differently.

For documents, decide **embedding vs. referencing**, required fields, schema versions, and indexes. For ephemeral data, define retention, deletion mechanics, and the impact of data loss.

### Step 4: Benchmark Combined Workloads

Generate data matching realistic distributions: learner counts, article counts, average edge degree, and maximum edge degree. Measure:

- Document read latency by key and by filter.
- Single-hop, two-hop, and supernode graph traversal latency.
- Impact of heavy edge writes on read queries.
- Node-loss recovery time and resilience.
- Index storage footprint and cost at scale.
- Behavior when updating documents and edges within the same business operation.

You do not need to build the entire application to gather metrics; a representative query suite over realistically distributed data provides a fair baseline.

### Step 5: Choose Architecture Based on Real Risks

If most features only need documents and key lookups, a document DBMS or a relational DBMS with JSON support may be the simplest option. If many complex graph queries frequently combine directly with document attributes, the advantages of a native multi-model engine stand out. If each workload demands a specialized engine, multiple DBMSs with explicit sync pipelines may be warranted.

## 11. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| “One product means one shared underlying data store.” | Some products are unified multi-model engines; others expose multiple APIs over independent services. |
| “Having JSON and primary keys equals full document, key–value, and graph support.” | Data representation differs from query capabilities, indexing, and atomic operations of each model. |
| “Using a single DBMS eliminates all sync issues.” | Multi-collection transactions, replicas, caches, search indexes, or projections still require careful design. |
| “If a graph supports multi-hop queries, it is always fast.” | Cost depends on edge counts, hops, shards, filters, and vertex degree skew; traversals can still explode. |
| “Multi-model completely eliminates the need for SQL.” | Relational systems remain strong for many domains; many also support JSON and complex queries. |
| “One DBMS always scales more easily than three DBMSs.” | Fewer moving parts to operate, yet independent workload scaling and blast-radius isolation can be limited. |
| “Flexible schema means no data validation needed.” | Every model still needs validation, constraints, and version governance. |
| “Multi-model guarantees ACID transactions for every operation.” | Every product has specific transaction and consistency limits, especially when distributed. |

## 12. Hands-On Scenario

An event management application has:

- Event details: time, venue, description, and type-specific parameters.
- Relationships: attendees follow organizers; events relate to interest groups.
- Ticket sales: must never oversell beyond venue capacity.
- Recommendation screen: prioritize events from organizers the user follows.
- Filters: search events by location, date, category, and price.

Try sketching a design:

1. Which model suits **event details**?
2. Should **graph edges** be created for following and attendance? If so, what are the edge directions and keys?
3. Which models must the query **recommend events by followed organizers** combine?
4. Which transactional constraint must **selling tickets without exceeding capacity** uphold?
5. Which metrics should be measured to decide between one multi-model DBMS and multiple stores?

**Approach:** You can use documents for events, graph edges for follow relationships, and combined queries for recommendations. However, remaining ticket inventory requires verified concurrency control or storage-level transactions; graph traversal alone does not enforce that invariant. Geographic and date filters also demand appropriate indexing capabilities.

## 13. Summary

A multi-model DBMS allows multiple data representations and query styles to coexist in one product or engine, typically to cut the coordination cost of separate stores and let entities serve multiple access patterns.

What matters most is understanding that **multi-model support comes in degrees**. One system may offer documents and key lookups, another lets documents participate directly in graph traversals, while a cloud platform may simply expose separate APIs backed by isolated engines. Always verify **data sharing, query syntax, transaction scope, indexing, consistency, scaling, and operations**.

The right model flows from queries and business invariants. Multi-model is a useful architectural tool when multiple access patterns converge on shared entities; it never replaces sound modeling, benchmarking, and resilience testing.
