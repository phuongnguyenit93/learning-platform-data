# Favorable Query Patterns and Limitations of Each NoSQL Data Model

## 1. Start from the Query Rather Than the Technology Name

Suppose an e-commerce system needs to perform the following operations:

1. Read the shopping cart of user `u42`.
2. Display all information for product `p100`, including color and size variants.
3. List the 50 most recent events of device `d7`.
4. Find accounts indirectly linked to a suspicious account through shared devices and payment cards.
5. Find products whose names closely match the phrase the user just typed.
6. Aggregate average sensor temperatures over 5-minute intervals.

Every operation is a “data query,” yet the way each answer is found differs. One query knows the exact key; one filters by attributes; one follows chronological order; one traverses multiple relationship hops; and another requires lexical text analysis.

That is why **a data model determines not only how data is represented, but also which query patterns are handled favorably**. Once data is stored in a given structure, certain operations can quickly pinpoint the slice of data to read; others are forced to scan broadly, make many round trips, assemble results in the application, or maintain auxiliary structures.

In NoSQL, common models include:

- **Key–value:** look up a value from a key.
- **Document:** query documents with nested structures, often JSON-like.
- **Wide-column / column-family:** query by partition key and the ordering of columns/records within a partition.
- **Graph:** query objects and the relationship edges connecting them.
- **Time-series:** query measurement/event streams over time.
- **Search-oriented:** look up and rank text using search indexes.

Time-series and search-oriented are **specialized models or systems organized around query type**, not necessarily separate isolated NoSQL silos: some time-series products support SQL, and some document databases integrate search functionality. These labels simply help frame the dominant data access path.

This lesson focuses on **what makes a query favorable, which queries easily become expensive, and how to recognize each model's boundaries**.

## 2. What Does a “Favorable” Query Mean?

A query is favorable when the storage model and indexes allow the system to **locate a small amount of data, perform few steps, and return the required result accurately**.

Do not interpret “favorable” as “always fast” or “always cheap.” In practice, data size, hardware, network, concurrent users, consistency levels, and update volume all matter.

### 2.1. Six Questions to Analyze a Query

Before choosing a model, ask:

| Question | What to observe | Example |
|---|---|---|
| Is an identifier key known? | Can a record or partition be located directly? | `cart:user:42` |
| What are the filters? | Fixed fields, flexible attributes, value ranges, keywords? | `category = "laptop"`, `price < 20_000_000` |
| Is sorting/pagination needed? | Can the top 20 records be fetched without a full scan? | Newest events first |
| Must entities be combined? | Single entity, multiple entities, multi-hop relationships? | Account → device → account |
| What is the real scale? | One small record, millions of events, distributed data? | 10 million logs/day |
| What read/write guarantees are needed? | Are stale replicas acceptable? Are transactions needed? | Orders must update accurately |

**Filter predicates** are critical. “Fetch product by ID” is completely different from “find all products modified last week, priced below X, belonging to brand Y,” even though both return products.

### 2.2. Selectivity, Indexes, and Scan Scope

Suppose a collection holds 10 million products:

- Querying by unique ID can go straight to a single document.
- Querying by category `"electronics"` might match hundreds of thousands of documents.
- Querying by color `"black"` may read a huge volume of data without an appropriate index.
- Querying for products “similar” to free-form user keywords requires a different index structure than exact matching.

**Selectivity** measures how narrowly a filter reduces the dataset. Indexes help when they shrink the portion that must be examined; yet if a query returns most of the dataset, the cost of reading many records remains. Indexes also have a price: extra storage, higher write overhead, and ongoing maintenance.

### 2.3. One Query Can Turn into Many Operations

In a booking application, an API to “display room and amenities” might:

- Read a single document containing the room, photos, and amenities;
- Read the room and then call an amenities table/collection;
- Traverse multiple relationships to find similar rooms;
- Simultaneously query prices or availability from another source.

API latency depends on the **total data path**, not just the milliseconds of one DB command. A model that reduces round trips for a common read may trade off more complex updates.

## 3. Key–Value: Strongest When the Key Is Known

### 3.1. Data Organization

The key–value model maps a unique key to a value. Depending on the product, the value can be a string, list structure, hash, JSON, or binary blob.

```text
cart:user:42      -> {"items":[{"sku":"A1","qty":2}]}
session:token:abc  -> {"userId":42,"expiresAt":"..."}
config:feature:x   -> "enabled"
```

Some key–value systems like Redis also provide native data structures, atomic operations on those structures, TTL, and specialized commands. Never assume an arbitrary key–value system has all of those capabilities.

### 3.2. When Are Queries Favorable?

**Core condition: the application knows the exact key or can derive it from input data.**

Illustrative command interface:

```text
GET cart:user:42
SET cart:user:42 {"items":[{"sku":"A1","qty":3}]}
DEL cart:user:42
```

Well-suited operations:

- Reading or writing an object by ID.
- Storing login sessions by session ID.
- Storing shopping carts by user ID.
- Caching precomputed results for a query with known parameters.
- Counters, queues, or sets when the product offers matching structures and commands.

When queries always carry the key, the system can route directly to the owning shard/node without inspecting every record. Actual speed still depends on protocol, value size, and load on that key.

### 3.3. Limitations: Reverse Lookup by Value or Multiple Attributes

Now ask: “Find **all** shopping carts containing product `A1`.”

If the key–value store only has keys `cart:user:{id}` and values are JSON strings, the system may have no direct way to find matching keys. A naive and inefficient approach reads a vast number of carts one by one to inspect them.

Similarly, the following are unnatural for pure key–value stores:

- Listing all users who logged in during a time window;
- Filtering carts by both total amount and distinct item count;
- Joining cart data with user profiles and product prices;
- Full-text search inside arbitrary values.

You can build **application-maintained secondary indexes**, use sets/sorted sets if supported, or route queries to another database. In return, every write must keep multiple structures consistent.

### 3.4. Factors Requiring Caution

| Factor | Why does it affect queries? |
|---|---|
| Hot key | A key with disproportionately high traffic can bottleneck a single node |
| Large values | Reading one key still consumes bandwidth and deserialization if the value is megabytes |
| TTL and eviction | Data may expire or be evicted from cache per policy |
| Key fragmentation | Business-related keys may reside across different nodes |
| Atomic operations | Guarantees may apply only within a single key or depend on product features |

**Identification rule:** if the question starts with “Give me the value for this key,” key–value is a strong candidate. If the question starts with “Find all objects matching these traits,” evaluate the product's indexing/querying features or another model.

## 4. Document: Favorable When Queries Center on One Object with Nested Attributes

### 4.1. Document Structure

Document databases store entities as documents, typically featuring nested attributes and arrays. Each document can contain different fields.

```json
{
  "_id": "p100",
  "name": "Laptop M",
  "category": "laptop",
  "brand": "Example",
  "price": 18000000,
  "specifications": {
    "ramGB": 16,
    "storageGB": 512
  },
  "variants": [
    {"sku": "p100-gray", "color": "gray", "stock": 5},
    {"sku": "p100-black", "color": "black", "stock": 8}
  ],
  "tags": ["office", "portable"]
}
```

If the product screen always needs name, price, specs, and variants in a single read, keeping them in one document keeps querying simple.

### 4.2. When Are Queries Favorable?

Well-supported patterns include:

- Reading a document by ID or an indexed key.
- Filtering on document attributes, including nested attributes, with appropriate indexes.
- Returning a co-read group of data together.
- Retrieving a small, bounded array whose lifecycle matches the main entity.
- Varying attribute shapes across object types without a table full of sparse null columns.

MongoDB syntax example, assuming the collection already has data and required indexes:

```javascript
// Fetch one product by ID
db.products.findOne({ _id: "p100" });

// Filter and sort products within a brand
db.products.find(
  { category: "laptop", brand: "Example" },
  { name: 1, price: 1 }
).sort({ price: 1 }).limit(20);

// Index aligned with the equality filters and sort order above
db.products.createIndex({ category: 1, brand: 1, price: 1 });
```

In the second query, equality filters on `category` and `brand` combined with sorting on `price` can leverage a matching compound index. However, actual index selection depends on the optimizer and query shape; inspect the execution plan on realistic data.

With heterogeneous documents:

```javascript
db.products.find({
  category: "laptop",
  "specifications.ramGB": { $gte: 16 }
});
```

Querying nested fields is natural in the document model; that **does not guarantee** every nested query runs fast without an index.

### 4.3. Strengths of Embedding Data

Suppose a product has 4 variants and the detail page always displays all 4. Embedding the `variants` array avoids extra calls to another collection. That data is read together, small in count, and shares the same update lifecycle.

However, replacing `variants` with an array holding **millions of view events** makes the document huge and constantly mutated. In that case, embedding is a poor choice: events differ in lifecycle and scale from the product.

Pragmatic guidelines:

- **Embed** when child data is small, frequently co-read, and shares a close lifecycle with the parent.
- **Reference** when data is large, grows unboundedly, is shared across many objects, or updates independently.
- **Create a separate read model** when a completely different access path is needed, with a clear sync plan.

### 4.4. Limitations: Multi-Entity Joins and Duplicated Data

Consider an order management system:

```text
Customer <---- Order ----> Product
                      \--> Shipment
                      \--> Payment
```

If every order duplicates the customer's current name, email, and address, a profile edit might require updating many documents. Conversely, sometimes you **intentionally snapshot data at order time**: an order must preserve purchase price and delivery address at checkout, independent of later edits.

The following queries can be costly or complex depending on the product and design:

- Arbitrary JOINs across multiple large collections;
- Atomically updating many interconnected documents;
- Multi-dimensional aggregations across most of a collection;
- Multi-hop relationship traversals when links change frequently;
- Filtering/sorting across many fields without matching indexes;
- Querying oversized nested arrays or bloated documents.

Some document databases offer aggregation pipelines, lookups, and multi-document transactions. Hence, the limitations above concern **cost and suitability**, not absolute impossibility.

**Identification rule:** document models shine when answers revolve around **one entity or aggregate** with nested attributes and key filters can be indexed. If most queries must join many independent entities, consider a relational model or a purpose-built read structure.

## 5. Wide-Column / Column-Family: Strong When Partition Key and Ordering Are Known

### 5.1. Query-Driven Organization

A distributed wide-column system such as Apache Cassandra organizes access around:

- **Partition key:** determines which data group is distributed across nodes.
- **Clustering columns:** determine row sort order inside a partition.
- **Data columns:** values stored with each row.

Example storing events by user and day, using illustrative CQL:

```sql
CREATE TABLE user_events_by_day (
    user_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    details text,
    PRIMARY KEY ((user_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

The partition key is the pair `(user_id, event_day)`. Within each partition, the system retrieves records in clustering order, starting from the most recent event by `occurred_at`.

### 5.2. When Are Queries Favorable?

Typical query:

```sql
SELECT occurred_at, event_id, event_type
FROM user_events_by_day
WHERE user_id = 'u42'
  AND event_day = '2026-11-14'
LIMIT 50;
```

The application supplies the exact partition and fetches only a slice from the start of the sorted list. This fits the table design directly.

Typically favorable patterns:

- Lookup by full partition key.
- Reading records in the designed clustering order.
- Fetching the “N newest events” for an entity within a well-partitioned bucket.
- Writing many independent records across partitions without JOINs.
- Queries with relatively fixed, known-in-advance access patterns.

### 5.3. Limitations: Queries That Do Not Match the Partition Key

Suppose analytics asks:

> “Find all `purchase` events today, regardless of user.”

The `user_events_by_day` table is partitioned by `user_id` and day. Without `user_id`, the query cannot target a specific partition. Scanning many partitions differs fundamentally from reading one targeted partition.

In Cassandra, do not treat `ALLOW FILTERING` as a general fix: it can force wide data scans whose cost scales with dataset size. Secondary features such as secondary indexes, materialized views, or search indexes vary by version, configuration, and product; evaluate them case by case.

A common pattern is **designing an additional table for the target question**:

```sql
CREATE TABLE purchases_by_day (
    event_day date,
    bucket int,
    occurred_at timestamp,
    event_id uuid,
    user_id text,
    PRIMARY KEY ((event_day, bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

To query all purchase events for the day, the application reads multiple `bucket` partitions and merges results. Bucketing avoids cramming an entire day's transactions into one oversized partition, though it requires read fan-out across buckets. The system must ensure this auxiliary table receives only purchase events and stays synchronized with the source stream.

**A new query may require a new table or a new access model.** This is a core trade-off of query-first wide-column design.

### 5.4. Oversized or Hot Partitions

A poor partition key causes two issues:

1. **Oversized partition:** a user generating billions of events in one partition makes reads, compaction, repair, and data management expensive.
2. **Hot partition:** many concurrent reads/writes hit a single partition, overloading specific nodes while others sit idle.

Daily/hourly partitioning or bucketing bounds partition size and spreads load, while increasing the number of partitions queried. Choosing keys must balance **traffic distribution** and **primary query paths**.

### 5.5. Limitations to Recognize

| Query pattern | Assessment against the wide-column table above |
|---|---|
| Newest events of `u42` today | Favorable |
| Events of `u42` over 30 days | Can read multiple daily partitions and merge |
| Find all events with `event_type = "purchase"` | Not optimized by the current key |
| Sort all events of all users chronologically | Unfavorable without a different read model |
| JOIN events with user profiles | Not a strength of the model |
| Ad-hoc multi-dimensional analytical queries | Usually needs an analytics engine / dedicated index |

**Terminology note:** wide-column/column-family stores like Cassandra are not synonymous with **columnar analytics** OLAP engines that store columns together for massive scans and aggregations. The names sound similar, yet their query optimizations differ.

**Identification rule:** wide-column fits large-scale read/write workloads where queries map to **partition key + clustering order**, and designing tables per known query is acceptable.

## 6. Graph: Favorable When Queries Traverse Relationships

### 6.1. Data Lives in Vertices and Edges

Graph databases model entities as **nodes/vertices** and links as **edges/relationships**, attaching properties to both.

```text
(User u1) --USES--> (Device d5) <--USES-- (User u2)
(User u2) --PAID_WITH--> (Card c7) <--PAID_WITH-- (User u3)
```

For fraud detection, connections can matter more than the contents of a single isolated document. Queries typically start from an account and follow edges to discover connected entities.

### 6.2. When Are Queries Favorable?

Typical questions:

- Which accounts share a device with account A?
- Is there a path from user A to user B within at most 4 hops?
- Which products attract users with overlapping interests?
- Which system components depend indirectly on a failing service?
- Which node clusters form densely connected communities?

Illustrative Neo4j Cypher example:

```cypher
MATCH (a:Account {id: 'A'})-[:USES_DEVICE]->(d:Device)
      <-[:USES_DEVICE]-(other:Account)
RETURN DISTINCT other.id;
```

The query directly expresses two consecutive hops. When the system has an index to locate `Account.id` and efficient adjacency structures, traversal works well across multi-level connections.

### 6.3. Limitations: Excessive Fan-Out and High-Degree Nodes

Graph does not mean every relationship query is cheap.

- **Supernodes:** a node connected to millions of others (such as a shared public IP). Traversing through it can produce massive intermediate results.
- **Deep traversals:** each extra hop can multiply candidate paths exponentially.
- **Unanchored pattern searches:** matching “all relationship patterns” across the entire graph can examine huge portions of nodes and edges.
- **Tabular aggregations:** computing monthly revenue across all orders is often better suited to SQL/OLAP.
- **Large-scale writes:** graph models require planning for partitioning, indexing, and write contention.

For example, “find unbounded paths between all pairs of accounts” is a completely different problem from “starting at account A, find accounts sharing a device within 2 hops.” Both use a graph, yet differ vastly in difficulty and cost.

### 6.4. Graph Is Not the Default Choice for Every Relationship

If you only need to look up a customer's orders:

```sql
SELECT *
FROM orders
WHERE customer_id = 42;
```

An index on `orders(customer_id)` in a relational database handles this very well. Do not deploy a graph database just because a “customer has orders” relationship exists.

**Identification rule:** graphs are worth considering when **multi-hop traversals, evolving relationships, or connection structures themselves are the primary query output**. If most queries fetch individual records, aggregates, or columnar summaries, another model can be simpler.

## 7. Time-Series: Favorable When Always Querying by Entity and Time

### 7.1. Common Characteristics of Time-Series Data

A measurement record might contain:

```json
{
  "device_id": "sensor-7",
  "timestamp": "2026-11-14T08:00:00Z",
  "temperature": 24.6,
  "humidity": 71.2,
  "site": "warehouse-2"
}
```

Data is typically **appended chronologically** and queried by:

- Which device/source?
- Within what time range?
- Individual points or interval averages/sums/max/min?
- How long must raw data be retained?
- Is downsampling needed for long-term charts?

Time-series databases or time-series engines are built around these exact access patterns.

### 7.2. When Are Queries Favorable?

- “Temperature chart of sensor S over the last 24 hours.”
- “5-minute CPU average over 7 days.”
- “Per-minute error counts during peak hour.”
- “Delete or archive measurements older than 90 days.”
- “Fetch the latest reading of each device.”

Conceptual query:

```text
SELECT average(temperature) GROUP BY 5-minute window
FROM measurements
WHERE device_id = 'sensor-7'
  AND timestamp BETWEEN start_time AND end_time
ORDER BY time ASC
```

This is **query pseudocode**, not runnable syntax across all time-series databases. Each product defines its own query language and time-bucketing functions.

To execute favorably, systems organize data by **time and series tags/keys**, often combining compression, time-partitioned storage, retention policies, and pre-aggregation structures.

### 7.3. Limitations: High Series Cardinality and Non-Time Queries

In many time-series systems, tag sets identify each series. Using tags with vast numbers of unique values—such as a `request_id` changing on every record—causes series **cardinality** to explode, straining indexes and memory.

Other limitations:

- Complex JOINs with customer profiles or tightly coupled transactional tables.
- Querying arbitrary semantically linked event pairs without an explicit relationship model.
- Free-form full-text log search if the engine lacks text indexing.
- High-frequency updates or deletes of individual historical events in append-optimized engines.
- Multi-year historical queries at one-second resolution without retention or downsampling policies.

**Identification rule:** time-series fits when queries almost always contain a **time range**, typically paired with a **source or tag set** and windowed aggregations.

## 8. Search-Oriented: Favorable When Queries Involve Language and Relevance

### 8.1. Text Search Differs from Exact Field Matching

When a user searches for `"good night camera phone"`, the system may need tokenization, accent/diacritic folding, typo tolerance, synonyms, relevance scoring, and category filters. That differs fundamentally from `WHERE sku = 'A100'`.

Search engines like Elasticsearch or OpenSearch rely on **inverted indexes**: mapping analyzed terms to the documents containing them, alongside statistics for relevance scoring.

```text
"laptop"  -> [doc1, doc4, doc8, ...]
"slim"    -> [doc1, doc5, ...]
"office"  -> [doc2, doc4, ...]
```

Illustrative Elasticsearch JSON query structure:

```json
{
  "query": {
    "bool": {
      "must": [
        {"match": {"title": "slim office laptop"}}
      ],
      "filter": [
        {"term": {"category.keyword": "laptop"}}
      ]
    }
  },
  "size": 20
}
```

This example assumes `category.keyword` is declared in the mapping. `match` uses text analysis and relevance scoring, whereas `term` filters on exact values of the keyword field.

### 8.2. When Are Queries Favorable?

- Keyword search across titles, descriptions, or multiple text fields.
- Fuzzy matching, autocomplete, or synonyms when configured.
- Ranking results by relevance score.
- Combining keyword search with structured filters.
- Faceted aggregations for search UIs when supported by the engine.

### 8.3. Limitations: Freshness and Transactions

Many search systems maintain a separate index synchronized from a primary data source. A change in the transactional database may **not appear immediately** in search results if syncing is asynchronous or index refresh has lag.

Common limitations:

- Multi-entity consistent transactional updates are not a primary strength.
- Relevance ranking does not replace queries requiring strict exactness.
- Index refresh lag, mappings, and text analyzers must be managed.
- Keyword search engines are not the cheapest way to fetch single records by ID.
- Multi-hop relational joins or arbitrary analytical joins usually fit poorly.
- Vector/semantic queries carry their own index structures and accuracy–performance trade-offs requiring product-specific evaluation.

**Identification rule:** when users want to “find approximate or most relevant content,” think search-oriented. When you need to “verify stock before confirming an order,” read from a transactional source of truth rather than treating a search index as the sole authority.

## 9. Relational Model as an Essential Baseline

Even when focusing on NoSQL, limitations only make sense relative to alternatives. Relational databases organize data into tables, primary keys, foreign keys, indexes, JOINs, and transactions.

They fit particularly well when:

- Strict data integrity constraints must hold across multiple entities.
- Queries join multiple tables along well-defined relationships.
- Diverse filters and aggregations are needed without knowing every access pattern upfront.
- Transactions must update multiple tables synchronously.
- Workload demands can still be met cleanly via indexing, partitioning, caching, and scaling options of the system.

Example:

```sql
SELECT c.id, c.name, COUNT(o.id) AS order_count
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.created_at >= TIMESTAMP '2026-11-01 00:00:00'
GROUP BY c.id, c.name
ORDER BY order_count DESC
LIMIT 20;
```

Multi-entity joins and aggregations like this are expressed naturally in SQL. Some document databases or other systems can run them too, yet execution mechanics, cost, and constraint enforcement differ.

**NoSQL does not mean “no SQL,” “no transactions,” “no schema,” or “always distributed.”** Many systems support transactions, secondary indexes, or SQL-like query syntax. Evaluate the **specific product, version, configuration, and workload** rather than relying on technology labels.

## 10. Quick Comparison: Which Queries Fit Each Model?

The table below uses “Favorable” to mean **aligned with the model's primary data organization**, assuming proper key/index design and reasonable data sizing.

| Query pattern | Key–value | Document | Wide-column | Graph | Time-series | Search |
|---|---|---|---|---|---|---|
| Fetch single object by exact key | Very favorable | Very favorable | Favorable with full partition key | Possible, graph usually unnecessary | Possible depending on model | Possible, search usually unnecessary |
| Filter across multiple attributes of one entity | Limited without secondary indexes | Favorable with right indexes | Limited unless matching designed keys/tables | Possible, not primary focus | Fits tags and time | Favorable with right indexes |
| Fetch N newest events by ID | Needs extra structures | Possible with index | Very favorable with partition + clustering | Possible | Very favorable | Possible, not ideal as primary store |
| Multi-hop relationship traversal | Must manually maintain index/links | May require multiple queries | Usually unfavorable | Very favorable | Not primary focus | Not primary focus |
| Fuzzy keyword search and ranking | Not primary focus | Depends on search features | Not primary focus | Not primary focus | Not primary focus | Very favorable |
| Time-window aggregation | Needs external computation | Possible with indexes/aggregation | Possible via summary tables or external jobs | Not primary focus | Very favorable | Possible via aggregations |
| Flexible multi-entity JOINs | Unfavorable | Possible with trade-offs | Unfavorable | Favorable for relationships, distinct from table JOINs | Product-dependent | Unfavorable |
| Large-scale ad-hoc multi-dimensional queries | Not primary focus | Depends on engine and indexes | Often needs analytics engine | Not primary focus | Limited outside time | Engine-dependent; does not replace general OLAP |

Tables do not replace benchmarks. A document database with a text index can handle basic search well; a relational database with JSON and full-text search can satisfy many workloads often labeled NoSQL. For multi-column scans across billions of records, a **columnar OLAP / data warehouse** may outperform all six categories above.

## 11. Same Data, Changing the Question Changes the Query Path

Take a sales dataset with these entities:

```text
User ---- Order ---- OrderItem ---- Product
 |                         |
 +---- ActivityEvent       +---- Review
            |
         Timestamp
```

### 11.1. Question A: “What is in user 42's shopping cart?”

Knowing `user_id = 42` upfront, we only read or replace a small structure. Key–value is a natural choice.

One key:

```text
cart:u42 -> {"items":[{"productId":"p100","quantity":2}]}
```

If checkout must verify price and stock, the system still must query an authoritative data source. Cached prices should only be treated as display estimates if business rules allow.

### 11.2. Question B: “Display details of product p100”

The UI needs name, description, attributes, and several variants. A document groups co-read data together; an `_id` index enables fast lookup. Unboundedly growing data such as all comments or view logs should be stored separately.

### 11.3. Question C: “50 newest events of user 42 today”

An identifier + chronological order query; wide-column or time-series fits if volume and architecture demand it. You can use an `events_by_user_day` table partitioned by `(user_id, day)` and clustered by descending timestamp.

### 11.4. Question D: “Which accounts connect to user 42 through payment instruments?”

A path-based relationship query that may traverse multiple hops and deduplicate results. Graph is favorable if this is a frequent requirement and connectivity is rich.

### 11.5. Question E: “Find products matching a user's search phrase”

A text-processing and ranking query where a search index retrieves candidates. Stock levels, locked prices, and order eligibility should still be verified against authoritative source data per business rules.

### 11.6. Question F: “Revenue by region, month, and segment”

An analytical aggregation over a large dataset combining multiple dimensions. SQL, a data warehouse, columnar OLAP, or a dedicated analytics system fits best. Never assume key–value or Cassandra-style wide-column is the answer merely because data volume is large.

**Takeaway:** one application may need multiple **read views (read models)** over the same underlying data. Do not make using many databases a goal in itself; add components only when query benefits outweigh synchronization and operational costs.

## 12. Query-Driven Design: From Requirements to Keys and Indexes

### 12.1. Write Queries in Plain Language Before Designing Schemas

Example requirement:

> “Retrieve a customer's 20 newest completed orders within a time period.”

Clarify:

- Is `customer_id` always known?
- Is `status = "COMPLETED"` always fixed or variable?
- Must results be sorted by `created_at` descending?
- How many orders can a heavy customer have?
- How deep does pagination go?
- How often does an order's status change?
- When an order changes, how quickly must secondary views reflect it?

The answers determine whether to use a compound index in document/relational, a status-partitioned table in wide-column, or another model.

### 12.2. Match Structures to Filters and Sorting

In a document database, a query:

```javascript
db.orders.find({
  customerId: "u42",
  status: "COMPLETED"
}).sort({ createdAt: -1 }).limit(20);
```

can be supported by a compound index:

```javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  createdAt: -1
});
```

Equality-filter fields usually precede sort fields in indexes matching this query pattern. In practice, inspect query plans alongside other workloads: an index optimal for one query may not be optimal across all queries.

In wide-column stores, a design might use **a table keyed by customer/status and date or bucket**, sorted by timestamp, fetching the leading records. However, changing `status` can require deleting/inserting rows in status-keyed tables—an update cost that must be factored in from the start.

### 12.3. Avoid Unbounded Queries

Regardless of model, “return all matching records” often generates huge responses, consuming RAM and bandwidth. Define:

- Sensible result limits;
- Cursor/seek pagination when deep paging is required;
- Stable ordering and a tie-breaker key when two records share the same timestamp;
- Which data can be returned strictly as aggregates;
- Which queries must run asynchronously or on an analytical path.

For example, when paging time-ordered events, using a `(timestamp, event_id)` cursor prevents duplicate or skipped items when events collide on timestamp. Exact implementation depends on the database and consistency guarantees.

### 12.4. Account for Write Cost per Index or Read Model

If an event is written to a primary store plus three query/aggregation tables, there are four places where updates must be managed. A failure mid-way can leave data out of sync.

Specify:

- Which store is the **source of truth**?
- Which read models update synchronously?
- Which update asynchronously from events?
- Is idempotency guaranteed for duplicate events?
- On sync errors, how are retries, drift detection, and index rebuilds performed?
- How much staleness can users tolerate?

A design is sound only when **both read queries and write/update paths** meet requirements.

## 13. Commonly Overlooked General Limitations

### 13.1. Data Distribution and Multi-Node Queries

Having many shards does not automatically make every query faster.

- Queries hitting a single known shard are typically cheap.
- Queries missing the shard/partition key may have to fan out to many nodes.
- Global sorting over distributed data may require merging results across shards.
- One hot shard can bottleneck overall request latency even when most nodes have spare capacity.

So when evaluating a NoSQL query, ask: **Can this query target one or a few specific partitions?**

### 13.2. Indexes Are Not Free

Indexes accelerate filtering at the expense of storage space and write amplification. Compound indexes must match filter/sort order; an index tailored to one query is not automatically optimal for another.

For example, adding 20 indexes to support rare filter combinations can slow writes and inflate storage costs. Prioritize indexes for frequent queries or strict SLOs based on observed telemetry.

### 13.3. Consistency and Transactions Affect Correctness

Reading from replicas can reduce latency or bring reads closer to users, yet may occasionally return stale copies depending on product and consistency settings. Post-write queries requiring **read-your-writes** must verify actual read/write mechanics.

Transactional updates such as “reserve the last seat” require atomic check-and-write semantics. Never pick a data model purely for fast reads at the expense of correctness. Some NoSQL databases support transactions and conditional writes, though guarantee scopes vary.

### 13.4. Limits on a Single Record, Document, or Partition

Some systems cap document sizes or recommend partition size limits. Bloated arrays or partitions complicate pagination, slow updates, and create hot spots.

Nested structures work well only when embedded sub-data has **reasonable size and lifecycle**.

### 13.5. Performance Depends on Real Data

The exact same query behaves completely differently at:

- 10,000 records vs. 1 billion records;
- Uniform key distribution vs. 1% of keys receiving most traffic;
- Returning 200 bytes vs. 2 MB;
- Working set fitting in RAM vs. hitting disk;
- Single machine vs. multi-region cluster;
- Zero concurrent writes vs. thousands of writes/second.

Therefore, you cannot claim “model X is faster than Y” from a single isolated measurement.

## 14. Framework for Selecting a Model from Real Queries

Follow this sequence:

**Step 1 — Pick the 5–10 most important queries.** Document inputs, outputs, filters, sorting, and scale.

**Step 2 — Identify the primary read paths.** Known key, attribute filtering, chronological reads, relationship traversal, keyword search, or multi-dimensional aggregation?

**Step 3 — Identify data constraints.** Multi-entity atomic updates, uniqueness, read-your-writes, write durability, or immediate index sync?

**Step 4 — Sketch keys, indexes, and storage units.** Trace whether each query touches one record, one partition, a few partitions, or nearly the whole dataset.

**Step 5 — Calculate write overhead.** Which data is duplicated? When one field changes, what must be updated?

**Step 6 — Evaluate load distribution.** Are there hot keys, oversized partitions, fan-out, high concurrency, or traffic spikes?

**Step 7 — Benchmark under explicit conditions.** Measure p50/p95/p99 latency, successful throughput, data drift, CPU/I/O usage, and operational cost near target scale.

### 14.1. Quick Selection Matrix

| Prominent requirement characteristic | Model worth evaluating | Confirmation question before deciding |
|---|---|---|
| Always know the key of the object to read/write | Key–value | Do we need reverse value filtering, scans, or durable persistence? |
| Regularly read many nested fields of a single object | Document | Could arrays grow unboundedly? Do many relations need atomic updates? |
| Heavy writes, fixed queries by partition key and order | Wide-column | Is the partition key balanced? Are there ad-hoc off-key queries? |
| Primary answer is paths, proximity, or link patterns | Graph | Can traversal depth and supernodes be bounded? |
| Timestamped measurements needing windowed aggregation and retention | Time-series | Is tag cardinality bounded? Are complex business JOINs required? |
| Fuzzy text search with linguistic analysis and ranking | Search-oriented | How much index lag is acceptable? Where is the source of truth? |
| Multi-entity transactions, flexible JOINs, strict constraints | Relational | Can indexing, JSON, and partitioning handle it before adding another DB? |
| Multi-dimensional aggregations over huge datasets | Columnar OLAP / warehouse | Is real-time freshness needed, or is batch/stream sync fine? |

You do not need to force one system onto the entire application. Yet avoid splitting prematurely: **every additional database adds synchronization, operational, backup, security, monitoring, and incident-response overhead**.

## 15. Practice Scenarios

### Scenario 1 — Product Catalog with Evolving Attributes

A platform carries 20 product categories. Each category uses different attributes; detail pages always show name, description, price, and 5–10 variants. Users filter by category and a handful of common attributes.

**Analysis:** document is a strong candidate because attribute shapes vary and most display data is read together. Index common filters, bound embedded variants, and separate high-churn/unbounded data such as large comment threads or view histories.

**Follow-up question:** If the business suddenly needs quarterly revenue reports per supplier, is catalog data alone enough? Must it combine order data or an analytical system?

### Scenario 2 — Activity Stream with Tens of Millions of Events Daily

An app logs user activity and frequently asks: “What did user U do on day D, newest first?” Occasionally it needs click counts across all users by country.

**Analysis:** wide-column with key `(user_id, day)` and timestamp clustering fits the first query if partitions stay bounded. System-wide analytics require a dedicated aggregation pipeline or offloading to an analytical store. Never expect a per-user table to serve arbitrary global analytics well.

### Scenario 3 — Fraud Detection via Shared Devices

A financial service wants to detect account rings sharing devices, IPs, and payment methods. Queries typically traverse 2–4 hops and must explain connection paths to analysts.

**Analysis:** graph fits edge and path traversals. Bound traversal depth, handle high-degree supernodes, and index start nodes. The transactional source system still enforces account and payment invariants.

### Scenario 4 — Multi-Sensor Monitoring System

Each sensor emits 1 event/second. Operators view 24-hour charts, per-minute averages, and threshold alerts. Raw data is kept 30 days; aggregated metrics are kept 2 years.

**Analysis:** time-series excels because all queries center on device/time and windowed aggregations. Plan retention, downsampling, burst-write handling, and avoid using unique request IDs as series-identifying tags if the engine tracks cardinality on tags.

### Scenario 5 — Apartment Rental Search Page

Users type “apartment near downtown with balcony,” expect relevant results, and then filter by neighborhood, price, bedrooms, and available dates.

**Analysis:** text search and filtering fit a search index; final pricing, booking status, and availability must be verified against the authoritative transactional source per business rules. If the index syncs asynchronously, a freshly booked room may temporarily appear in search results, so confirmation must validate fresh state.

## 16. Review Questions and Answer Guide

**1. Why does key–value excel at `GET cart:user:42` yet struggle with “all carts containing SKU A1”?**

Because the first operation knows the exact key to read; the second filters by a value inside many keys. Without an auxiliary index structure, the system may have to scan many values.

**2. Why can a document with a 2-million-element array be a poor design even if the UI displays that entity?**

Because unboundedly growing arrays bloat the document, complicate updates, and consume heavy resources on reads/writes. Independently growing data should be separated under an appropriate query model.

**3. Why doesn't a wide-column table with partition key `(user_id, day)` automatically serve queries for all events on a given day?**

Because without `user_id`, the query cannot locate a single partition. Querying across all users for a day typically requires a day-partitioned/bucketed table or a separate analytical system.

**4. When does a graph beat foreign-key queries?**

When the core question traverses relationships of varying depth and structure, such as discovering indirectly connected accounts. Single-table lookups by foreign key with proper indexes remain very effective in relational databases.

**5. A time-series system holds lots of data and queries look slow. Should we immediately add more nodes?**

Not enough information yet. Check time ranges, series tags, cardinality, partitioning, aggregation level, data retention, indexes, and saturated resources. Adding nodes will not fix bad queries or poor tag design.

**6. Should search index results be treated as final inventory confirmation?**

Not by default. Search indexes can lag behind the transactional source, so verify inventory and order conditions against an authoritative transactional store.

**7. Why can an indexed query still be slow?**

The index may have low selectivity, fetch many large records, return huge payloads, sort/aggregate outside the index, hit a hot partition, or suffer network/I/O bottlenecks. Inspect the execution plan and actual rows/bytes examined.

## 17. Conclusion

Every NoSQL data model creates a **favorable access path**:

- Key–value optimizes queries with a known key.
- Document favors reading and filtering a single entity with nested attributes.
- Wide-column favors queries matching the designed partition key and clustering order.
- Graph favors traversing relationships.
- Time-series favors queries anchored on time and source.
- Search-oriented favors text search, ranking, and fuzzy matching.

Limitations usually surface when queries **work against how the data is organized**, forcing wide scans, multi-shard assembly, or extra indexes/read models. Therefore, before choosing a database, specify real queries, returned payloads, sizes, frequencies, correctness guarantees, and latency targets. Only then select keys, indexes, data grouping, and appropriate technologies.
