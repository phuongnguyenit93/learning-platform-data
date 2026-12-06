# Query Requirements: By Key, Condition, Relationship, or Search

## 1. Why Start from What the Application Needs to Query?

When selecting a NoSQL data store for a Java application, technology names come later. The first question is: **what exact data does the application need to retrieve, from what inputs, in what order, and with what latency and freshness?** A storage model might write quickly yet force the application to scan vast numbers of records for its most important query.

Within **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, we look at four common access patterns across document, key-value, wide-column, and graph stores:

1. **By key**: the identifier is known, and one exact object needs to be fetched or updated.
2. **By condition**: filtering multiple attributes, sorting, and paginating a result set.
3. **By relationship**: traversing edges connecting objects to find neighbors, paths, or connection patterns.
4. **By search content**: the user enters keywords; the system analyzes text, ranks relevance, and sometimes provides suggestions/typo correction.

Examples in an e-commerce system:

| Business Action | Specific Query Requirement | Dominant Access Pattern |
|---|---|---|
| Open product details | `productId` known, fetch one product | By key |
| Browse product listing | `tenantId`, category, price range, status; sort by price | By condition |
| Recommend related products | From current product, follow "same group" or "frequently bought together" edges | By relationship |
| Search "thin light laptop" | Parse phrase, rank by relevance | Text search |

A single API can combine multiple patterns: keyword search first, price filtering second, and key-based detail retrieval last. Therefore **there is no rule that "each query type maps to a single database"**; decisions depend on the queries dominating system load and those that must be served directly and efficiently.

## 2. Write a "Query Contract" Before Choosing a Store

For each endpoint or background job, specify all of the following elements:

| Question to Clarify | Example for `GET /products` |
|---|---|
| Inputs determining the result | `tenantId`, `category`, `minPrice`, `maxPrice`, `cursor` |
| Mandatory and optional conditions | Tenant restriction mandatory; category and price may be optional |
| Result to return | 20 products, only `id`, `name`, `price` fields |
| Sorting and pagination | Price ascending, `_id` as tiebreaker for equal prices; cursor-based |
| Scale and distribution | Products per tenant, popular categories, traffic skew |
| Read/write load | Queries/s, updates/s, peak read/write ratio |
| Latency budget | e.g., p95 under 100 ms at the storage layer, as a hypothetical target for testing |
| Consistency and freshness | How fresh must prices be? How much search index lag is acceptable? |
| Reliability and security | Timeouts, retries, tenant isolation, per-user authorization |

"p95 under 100 ms" means 95% of measured queries complete in at most 100 ms. This is **not a guarantee of any product**. It must be measured in an environment with data volume, connection counts, and load matching reality.

A list of screens is not enough: two APIs that both "filter products" can lead to opposite designs if one always knows tenant and category while the other must filter arbitrarily across dozens of attributes.

## 3. Key-Based Queries: Defining the Shortest Path to a Record

Key-based queries have the form:

```text
GET product:{productId} -> a value or "not found"
GET session:{sessionId} -> session state, with expiration lifetime
```

**Redis** is especially well suited for caches, sessions, counters, or data requiring low-latency key-based reads/writes. The application knows the key name and uses `GET`, `SET`, `HGET`, or corresponding data structures. Java example with Jedis (assuming `JedisPool pool` is already configured):

```java
String redisKey = "product:" + productId;
try (Jedis jedis = pool.getResource()) {
    // Store a copy of the data with a 5-minute TTL.
    jedis.setex(redisKey, 300, productJson);

    // Read directly by key.
    String cachedJson = jedis.get(redisKey);
}
```

In the cache-aside pattern, on a cache miss the application reads from the primary data source and populates the cache. When the source of truth changes, a cache invalidation/update policy is needed and a window of potentially stale data must be accepted. TTL bounds key lifetime but **does not guarantee consistency by itself**; data loss due to persistence settings or eviction must also be accounted for.

Key-based access does not automatically mean Redis:

- **MongoDB** reads documents by `_id` or an indexed unique key; suitable when storing document-shaped objects alongside other conditional queries.
- **Cassandra** reads efficiently when the full partition key is specified; suited for large volumes of data partitioned by known access paths.
- **Neo4j** can also locate nodes by indexed properties, though its standout advantage appears when traversing subsequent relationships.

When designing keys, decide on **unique identifiers**, namespaces (e.g., `tenant:product:id`), hot-key potential, expiration lifetime, records per partition, and not-found handling. Do not use `KEYS *` in Redis for online listing/filtering features; it scans the keyspace and can cause severe impact as data grows. `SCAN` iterates incrementally for operational tasks, but it also does not replace a business query index.

## 4. Conditional Queries: Choosing Indexes and Data Ordering

A conditional query typically has three parts:

```text
WHERE tenantId = ? AND category = ? AND price BETWEEN ? AND ?
ORDER BY price ASC, id ASC
LIMIT 20
```

To run well, the data store needs an **access path** covering the filter conditions and result ordering. Otherwise, it may scan too many records and filter or sort in memory.

### 4.1. MongoDB: Filtering Documents with Appropriate Indexes

For example, a `products` collection has fields `tenantId`, `category`, `price`, `name`. A fixed query with two equality conditions and a price range can use a compound index:

```javascript
db.products.createIndex({
  tenantId: 1,
  category: 1,
  price: 1,
  _id: 1
});

db.products.find(
  {
    tenantId: "tenant-7",
    category: "laptop",
    price: { $gte: 10000000, $lte: 30000000 }
  },
  { name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);
```

Field order in the index matters: in this example, equality fields precede the range field, followed by the tiebreaker key for stable sorting. If a query omits `category` or sorts by `createdAt`, the index above may no longer be the best access path. Test each actual query group.

In Java, the MongoDB Sync Driver expresses the same logic with filters and sort specifications:

```java
var filter = Filters.and(
    Filters.eq("tenantId", tenantId),
    Filters.eq("category", "laptop"),
    Filters.gte("price", minPrice),
    Filters.lte("price", maxPrice)
);

List<Document> results = collection.find(filter)
    .sort(Sorts.orderBy(
        Sorts.ascending("price"),
        Sorts.ascending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

This example fetches the first page. With large datasets and deep pagination, consider **keyset/cursor pagination** based on the `(price, _id)` pair of the last result instead of large `skip` offsets. If prices can change during pagination, shifting results must be accepted or explicitly handled.

Use `explain("executionStats")` to inspect the execution plan, keys/documents examined, records returned, and sort stages. Indexes speed up reads but consume storage and increase write/update costs. Creating indexes indiscriminately for every filter combination carries a heavy cost.

### 4.2. Cassandra: Designing Tables to Match Exact Queries

**Cassandra** organizes data by partition key and clustering columns. Do not expect to add arbitrary `WHERE` conditions as with a search engine. Suppose we need a customer's 20 most recent orders in a given month:

```sql
CREATE TABLE orders_by_customer (
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    total decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);

SELECT order_id, total, created_at
FROM orders_by_customer
WHERE customer_id = 'c-42'
  AND month_bucket = '2026-11'
LIMIT 20;
```

Here, `(customer_id, month_bucket)` is the **composite partition key**, while `created_at` and `order_id` define ordering within the partition. Querying by exact partition and clustering order is the case Cassandra serves very well. Bucketing by month is **a choice that must be verified against partition size and write distribution**; if a customer generates too many orders in a month, a smaller bucket may be needed.

Example using the Cassandra Java Driver:

```java
PreparedStatement statement = session.prepare(
    "SELECT order_id, total, created_at " +
    "FROM orders_by_customer " +
    "WHERE customer_id = ? AND month_bucket = ? LIMIT ?");

ResultSet rows = session.execute(
    statement.bind(customerId, "2026-11", 20));
```

If the business needs "all orders with `status = PAID` across all customers", the table above has no suitable access path. Options include creating a dedicated query table, changing the partitioning model, using supported indexing/search capabilities, and evaluating actual costs. Do not add `ALLOW FILTERING` to legitimize scanning large datasets without measuring the risk.

For Cassandra, watch out for oversized partitions, hot keys, tombstone counts, TTL effects, consistency levels, and the number of partitions read. **A query spanning multiple partitions** can significantly increase latency even when each individual partition reads quickly.

### 4.3. Comparing Filtering Capabilities

| Scenario | MongoDB | Cassandra | Redis |
|---|---|---|---|
| Filtering multiple known attributes | Compound indexes and document queries are a natural fit | Must design tables/partitions around query patterns | Must maintain custom access structures or use appropriate indexing capabilities |
| Reading a data stream for one partition | Achievable with an appropriate index | Very well suited via partition + clustering key | Depends on key modeling and data structures |
| Constantly changing filter combinations | More flexible, though index count must be balanced | Difficult if queries diverge from designed tables | Does not natively support arbitrary value filtering |
| Sorting/pagination | Needs an index matching filter and sort; prefer cursor for deep pages | Within a partition by clustering order, using paging state as appropriate | Must build dedicated sorted sets/indexes if needed |

## 5. Relationship Queries: Traversing Edges and Controlling Fan-Out

Suppose you need to find users whom **the current user's friends follow**, or trace dependency paths between services. The query pattern traverses edges, potentially across multiple hops:

```text
User A --FOLLOWS--> User B --FOLLOWS--> User C
```

In Neo4j, a two-hop query for follow recommendations can be written as:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT EXISTS {
    MATCH (u)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.id AS userId,
       count(DISTINCT friend) AS mutualConnections
ORDER BY mutualConnections DESC, userId ASC
LIMIT 20;
```

The uniqueness constraint allows looking up the starting node by id; from there the database traverses relationships. However, **latency depends heavily on how many edges must be traversed**. If an account follows millions of accounts, a two-hop query can produce a huge intermediate set. Bound hop counts, specify relationship types, check node degrees, and use `PROFILE` to inspect row counts and db hits.

In a Java application using the Neo4j Java Driver:

```java
try (var neoSession = driver.session()) {
    List<String> ids = neoSession.executeRead(tx ->
        tx.run(
            "MATCH (u:User {id: $id})-[:FOLLOWS]->(f:User) " +
            "RETURN f.id AS id LIMIT 20",
            Map.of("id", userId)
        ).list(record -> record.get("id").asString())
    );
}
```

The Java query illustrates a simple one-hop traversal; the Cypher query above illustrates two hops and recommendation ranking. Graph solutions generally fit when **relationships and paths are central**, especially when edge types or traversal depths vary. If you only need to join one or two simple entity sets, a document or relational database may still perform well; compare using actual queries and data.

## 6. Search Queries: Text, Relevance, and Result Filtering

When users type "tai nghe chong on gia re" ("affordable noise-canceling headphones"), they may expect the system to understand terms, phrases, fuzzy spellings, synonyms, result ranking, and suggestions. This is a different problem from key lookups or single-field equality checks.

A **search index** typically requires decisions on:

- Which fields are indexed: name, description, tags, attributes; per-field weights.
- Language analysis: normalization, tokenization, Vietnamese diacritics, synonyms, and typos.
- Ranking logic: text relevance, popularity, freshness, business rules.
- Mandatory filters: tenant, access permissions, visibility status, price.
- Index freshness: after a write, how soon must documents become searchable?

**MongoDB** provides basic text queries with `$text` and text indexes. Advanced search needs can use Atlas Search / equivalent search capabilities of the deployment in use, or a dedicated engine such as OpenSearch/Elasticsearch. **Redis** requires additional indexing/search modules if searching across multiple fields or text. **Neo4j** supports full-text indexes on nodes/relationships in supported editions, though its primary strength remains relationship traversal. **Cassandra** should not be treated as a free-text search engine merely because it can store strings.

Example with MongoDB's basic text index:

```javascript
db.products.createIndex({
  tenantId: 1,
  name: "text",
  description: "text"
});

db.products.find(
  {
    tenantId: "tenant-7",
    $text: { $search: "tai nghe chong on" }
  },
  {
    name: 1,
    score: { $meta: "textScore" }
  }
).sort({ score: { $meta: "textScore" } }).limit(20);
```

This example only illustrates **term matching in a text index**; it does not imply MongoDB `$text` automatically handles all Vietnamese linguistic variants, typos, autocomplete, or semantic search well. Those capabilities require evaluating actual language analyzers and search engines. For multi-tenant systems, access control filters must be enforced consistently inside the query pipeline, not by filtering results after sensitive data has already been exposed.

When syncing data from the primary database to a search index, you must manage delayed updates, deleted records, duplicate events, replay capability, and behavior when the search service is unavailable. Never assume a successful primary database write is immediately searchable via an asynchronous index.

## 7. Combining Multiple Query Patterns in One Business Flow

A "search and view products" flow can be implemented as follows:

```mermaid
flowchart LR
    A[User enters keywords] --> B[Search index: find and rank IDs]
    B --> C[Filter tenant, access rights, and status]
    C --> D[Document store: fetch full details by ID]
    D --> E[Redis: cache hot objects]
    E --> F[Return product list]
```

The diagram shows logical responsibilities; depending on implementation, security filters should be pushed into the appropriate search query step, and the cache may be checked before reading the database. This is not a mandatory call sequence for every request.

When combining MongoDB, Redis, Cassandra, Neo4j, or a search engine, an update event may need to propagate to multiple places. For example, changing a product's price:

1. Write the change to the authoritative data source.
2. Emit the change event reliably (e.g., transactional outbox if the architecture fits).
3. Workers update/invalidate cached copies and search indexes.
4. Monitor sync lag, retry with backoff, and ensure idempotent processing.

There are no automatic cross-store ACID transactions. If search or cache data can lag by a few seconds, state that clearly with the business. If checkout pricing must be exact, the ordering service must verify the authoritative price at the **authoritative source** right before finalizing the transaction, rather than blindly trusting search results or caches.

## 8. Choosing Solutions by Dominant Query Pattern

| Dominant Need | Starting Point to Test | Conditions Requiring Reconsideration |
|---|---|---|
| Read/write by ID, sessions, caches, or counters | Redis/key-value; consider primary store for durable data | Arbitrary filtering, text search, cross-entity transactions, or exceeding memory budget |
| Documents with variable structure, filtering on indexed attributes | MongoDB/document | Too many filter combinations, complex search needs, multi-document updates requiring transaction trade-offs |
| High volume, fixed query patterns by partition and time | Cassandra/wide-column | Arbitrary cross-partition queries, heavy joins, or unpredictable ad-hoc queries |
| Path traversal, multi-hop relationships, graph patterns | Neo4j/graph | Simple key lookups only; edge fan-out grows too large to bound |
| Full-text, ranking, autocomplete, typo tolerance | Dedicated search index or search capability of current store | Source requires instant updates, strict transactions, or extra operational cost is unacceptable |

These are **starting points for verification**, not rigid mappings. For instance, MongoDB also supports key lookups; Redis has sorted sets; Cassandra offers some extended indexing depending on version and configuration; Neo4j also supports indexes. What matters is **which query patterns run most frequently and which access paths can serve them**.

When selecting, evaluate simultaneously:

- **Performance and scale**: p50/p95/p99, throughput, number of partitions/keys read, hot spots, cost at 10× data growth.
- **Consistency**: read-your-writes requirements, stale reads, Cassandra consistency levels, replication mechanics, and how failover affects readable data.
- **Transactions**: required atomic scope; single-document/multi-document, multi-key, or multi-node transactions differ in cost and guarantees.
- **Failures and timeouts**: timeouts, safe retries, duplicate requests, connection pools, circuit breakers, readable data when a node is unavailable.
- **Operations**: Redis memory and eviction, MongoDB indexes, Cassandra compaction/tombstones, Neo4j edge density and memory, search index storage, backup/restore, monitoring.

In particular, **retrying a write command is not inherently safe**. Setting a value by ID may be idempotent, whereas incrementing a counter or creating a new transaction can cause double effects if retried without control. Design idempotency keys or deduplication mechanisms according to business logic.

## 9. Decision and Verification Process in Java Applications

This can be carried out in five steps:

**Step 1 — List real queries.** Gather endpoints, background jobs, and reporting requirements; document filters, sorting, pagination, traversal depth, and search style. Estimate cardinality and frequency.

**Step 2 — Choose an access path for each critical query.** Sketch keys/partitions, indexes, or traversal patterns. Explicitly ask: "Does this query require a full scan, cross-partition fan-out, or traversing millions of edges?"

**Step 3 — Build a small prototype using Java drivers.** Use MongoDB Java Driver, Jedis/Lettuce, Cassandra Java Driver, or Neo4j Java Driver as appropriate. Use prepared/bound parameters; configure timeouts and pools to match serving capacity. Never concatenate untrusted values into query strings.

**Step 4 — Inspect queries and measure under load.** Use `explain` (MongoDB), `PROFILE` (Neo4j), appropriate metrics/query tracing (Cassandra), and measure round-trips/actual commands (Redis). Load data with realistic distributions, including large tenants, hot partitions, high-degree nodes, and sparse/dense search results. Check p95/p99 at target load, not just a single request on a developer laptop.

**Step 5 — Verify correctness under failure.** Test cache misses, timeouts, retries, replication lag, concurrent updates, connection drops, out-of-sync indexes, and pagination during data mutations. Record recovery behavior and observability via metrics/logs/tracing.

### Example Evaluation of a Combined Requirement

A system needs: product detail lookup by ID, category/price filtering, Vietnamese text search, and "frequently bought together" recommendations.

| Query | Viable Implementation Pattern | Verification Questions |
|---|---|---|
| Detail by ID | MongoDB as primary source, Redis caching hot items | What is the cache hit rate? When prices update, how long can stale cache persist? |
| Filtered list by price | MongoDB with index on tenant/category/price | Are any queries missing the index? Are deep pages slow? |
| Vietnamese search | Search index with appropriate analyzer plus tenant/permission filters | Do diacritic/non-diacritic queries match accurately? Do sync lag and ranking meet requirements? |
| Relationship recommendations | Initially precomputed; consider Neo4j if dynamic relationship traversal is needed | How often do relationships update? How much does edge fan-out grow at two or more hops? |

You do not need to deploy all four stores just to prove they exist. Each additional store increases services to operate, data to synchronize, and failure cases to handle. If recommendations simply read a precomputed table per product, a key lookup may make more sense than a graph database.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Choosing a database for the label "NoSQL is fast" | Primary queries still scan data | Write query contracts and inspect execution plans |
| Using Redis and searching by scanning all keys | Latency grows with data size, impacting other commands | Design access structures or use a dedicated index/search engine |
| Building one "all-purpose" Cassandra table | New queries require costly filtering/fan-out | Create tables tailored to query patterns and manage partitions |
| Creating MongoDB indexes for every combination | Write, memory, and storage costs climb | Measure real queries; prioritize indexes serving critical paths |
| Traversing graphs without hop/edge limits | Explosion of intermediate results | Start from indexed nodes, bound patterns, use PROFILE |
| Using simple `regex` instead of search | Hard to rank, fuzzy-match, and scale | Use text search with an appropriate analyzer |
| Assuming cache/search always reflects new writes | Stale prices or statuses displayed | Define authoritative source, bound lag, handle invalidation |
| Retrying every write the same way | Can double counters or duplicate business actions | Classify idempotent commands, add idempotency keys |

## 11. Self-Check

1. If an API knows `sessionId` and returns only a single object with TTL, why is key-based access suitable? What mechanism is needed if sessions must survive an outage?
2. Why does a MongoDB query filtering on `tenantId`, `category`, and sorting by `price` need to consider **field order in the compound index**?
3. Given a Cassandra table partitioned by `(customer_id, month_bucket)`, how must the model change to support "all returned orders across all months for all customers"?
4. What risk does a three-hop Neo4j query across very high-degree nodes carry even when the starting node is indexed?
5. Why is relevance search for `"tai nghe chong on"` different from `WHERE name = ...`? When a search index updates asynchronously, where should the order placement flow check prices?

### Key Takeaway

**Key**, **condition**, **relationship**, and **search** are four ways to describe retrieval requirements, not four mutually exclusive database labels. Define inputs, access paths, result ordering, latency, consistency, and failure scenarios for each query. Then use Java drivers and scaled test data to prove the choice fits the business domain.
