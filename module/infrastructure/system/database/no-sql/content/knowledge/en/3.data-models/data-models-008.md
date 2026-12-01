# Relationship Between Data Models and Indexing Capabilities

When designing a NoSQL database, choosing the **data model** and choosing **indexes** are two tightly coupled decisions. The data model determines whether data is represented as tables, documents, key–value pairs, graph relationships, or rows grouped by a partition key. An *index* creates an access path enabling the DBMS to locate the exact data needed without inspecting every record.

However, three distinctions must be made from the start:

- **The data model** does not automatically determine all indexing capabilities. Two DBMSs both following the document model can support very different index types, query syntax, predicates, and update guarantees.
- **Having an index** does not guarantee **a query will actually use the index**. That also depends on filter predicates, sort order, selectivity, field order in the index, partitioning, and the query optimizer.
- **Lacking a suitable secondary index** does not necessarily make data unqueryable. The system may still scan data, yet cost rises rapidly as data grows or queries span many partitions.

Understanding the relationship between data and indexes helps answer a more practical question than simply asking “Does this DBMS support indexes?”: **Which query patterns are well served by the data organization and available access paths?**

## 1. Which Layers Do Data Models, Access Patterns, and Indexes Sit On?

Suppose a sales system has these requirements:

1. Find a product by product code.
2. List products in a category, ordered by ascending price.
3. Find products whose descriptions contain specific keywords.
4. Retrieve a customer's 20 most recent orders.

All of these work on product or order data, yet they demand different **access paths**. We can view this across four layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Logical model** | Which entities, attributes, links, and constraints exist in the data? | Product has code, category, and price; order belongs to customer. |
| **DBMS representation** | How is data packaged and distributed into storage units? | Product table, product document, product key, partition by customer. |
| **Access path / index** | Given query predicates, how is data located quickly? | Index on product code, category–price pair, text search index. |
| **Query execution** | How does the DBMS actually read the data? | Index scan, table/collection scan, reading multiple partitions, fetching base records. |

~~~text
      Application requirement
       WHERE category = ?
       ORDER BY price ASC
               │
               ▼
    Model and representation
     Product {id, category, price}
               │
               ▼
          Access path
      (category ASC, price ASC)
               │
               ▼
        DBMS execution
  Locate category slice and read by price
               │
               ▼
         Query results
~~~

The diagram conveys the general idea; it does not claim every DBMS executes identically. Models and indexes influence the query plan; a DBMS may still choose a full scan if the dataset is tiny or the index is not beneficial.

## 2. What Is an Index Really?

An **index** is a data structure that supports locating or organizing access by one or more values, returning either records or pointers to records. In exchange, the DBMS must spend extra storage space and work to maintain indexes when data changes.

Imagine a paper filing cabinet with millions of sheets. To find a file by code, you could flip through every sheet. A catalog mapping file codes to drawer locations makes lookup much faster; yet whenever a file is added, modified, or deleted, that catalog must be updated too.

In DBMSs, common access methods include:

| Mechanism | Suitable query patterns | Notes |
| --- | --- | --- |
| **B-tree / B+tree and variants** | Equality checks, value ranges, key-ordered reads | Can support prefix conditions on multi-column indexes; depends on how the DBMS organizes indexes. |
| **Hash index / key mapping** | Exact lookup by key | Usually does not support range queries or ordering like sorted structures. |
| **Inverted index** | Find documents by words, tokens, elements, or indexed values | Suited for full-text and many-to-many lookups; capabilities depend on tokenizers and the DBMS. |
| **Array-element / nested-field index** | Find documents containing a value in an array or by nested path | Must understand how array values are expanded into index entries and predicate-combining limits. |
| **Spatial index** | Region, proximity, and geometric intersection queries | Relies on spatial representations and product-supported index structures. |
| **Vector index** | Find nearby vectors under a distance metric | Typically optimizes *approximate nearest neighbor*, trading off accuracy, speed, and memory. |

Common terminology:

- **Primary key / key lookup:** record identifier. Many DBMSs establish an efficient access path on the primary key or document key as soon as data is created.
- **Secondary index:** an index on attributes other than the primary access path, such as finding products by category.
- **Composite / compound index:** an index built across multiple attributes in a specific order, such as *(category, price)*.
- **Covering index:** for a specific query, an index containing enough fields to answer the query without fetching the base record from primary storage, if supported by the DBMS.
- **Unique index / constraint:** supports or enforces that no two records share the same identifier/key within a defined scope; limits and handling of missing/null values can vary.

An index **is not the data model itself**. A document model can use a B-tree for simple fields, a multikey index for arrays, and an inverted index for text content. A relational system can also have full-text indexes, spatial indexes, or JSON indexes.

### How Do Indexes, Partitions, and Materialized Views Differ?

All three mechanisms can speed up queries, yet they solve different problems:

- **Partition / shard key** determines which partition a record belongs to. Knowing the right partition avoids reading the whole cluster; partitioning by itself does not imply having secondary indexes on every attribute.
- **Index** provides an access path within the scope supported by the system, such as mapping a category value to product locations. An index may be local to a partition or structured to support cross-partition queries.
- **Materialized view / auxiliary lookup table** stores data already sorted or reorganized to answer a different query pattern. It is derived data requiring a synchronization mechanism, rather than merely an auxiliary index over the same base structure.

In some NoSQL DBMSs, serving an important query is handled via **an additional query-driven table/collection**, because simply adding a secondary index does not deliver the same efficiency or filtering flexibility as in an RDBMS.

## 3. Relational Model: Diverse Index Types on Tables and Columns

In the **relational model**, data is represented as relations typically implemented as tables with columns and rows. Relational DBMSs generally allow creating indexes on one or more columns using various mechanisms depending on the product.

Example of an orders table:

~~~sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);

CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC);

SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
~~~

The **relational model** lets you design orders independently from customers and link them by keys. An **index** on *(customer_id, created_at DESC)* provides an access path suited to fetching a customer's most recent orders in chronological order.

The DBMS can leverage the index to locate the slice matching *customer_id* and scan sequentially by *created_at*. Still, whether the index is actually used must be checked via the execution plan; data volume, statistics, and selected columns can all influence the choice.

In many RDBMSs, users can:

- Create indexes serving multiple queries without altering the logical table structure.
- Use indexes on foreign keys, filter columns, sort columns, or expressions where supported.
- Use different index types for equality checks, text search, spatial data, or semi-structured data.
- Combine multiple tables via JOINs, though indexes only reduce access costs; indexes alone do not eliminate the overall complexity of a JOIN.

**Note:** the SQL naming and syntax here follow familiar PostgreSQL/SQL conventions; syntax, index types, and optimizer behavior vary across DBMSs. The relational model does not mandate a single specific indexing mechanism.

## 4. Key–Value Model: Key Lookup as the Central Access Path

In the **key–value model**, the fundamental unit is an **identifying key** and its corresponding **value**:

~~~text
Key                         Value
--------------------------------------------------
product:P-1001              {name: "Book A", price: 120000}
product:P-1002              {name: "Book B", price: 190000}
cart:C-42                   {items: [...]}
~~~

The standout advantage is that knowing the **key** lets you fetch the value along the system's primary access path:

~~~text
GET product:P-1001
~~~

However, if the requirement changes to “find all products priced under 200,000” while keys only contain product codes, a pure key–value store **cannot immediately deduce** where products matching that price live. You need one of these approaches:

1. Scan keys and read each value if scale and the product permit; this usually fails to scale on large datasets.
2. Build and maintain auxiliary lookup structures, such as sets of product keys by category or sorted sets by score.
3. Use search/secondary-index features provided by the product or an extension module.
4. Route multi-attribute query workloads to another data model or store.

For instance, with Redis, applications can use structures such as sets and sorted sets to build custom access paths; field-level search capabilities depend on the deployed Redis version and modules. Never equate **Redis's fast key lookup** with an automatic ability to arbitrarily query every field inside values.

**Design implication:** when queries center on identifier lookups, key–value fits naturally. When queries continuously vary across many attributes, maintaining auxiliary access paths can become a major part of the architecture.

## 5. Document Model: Nested Fields and Arrays Shape Indexing

The **document model** organizes data into documents, commonly with nested fields and arrays. A product document might look like:

~~~json
{
  "_id": "P-1001",
  "name": "Learning NoSQL Book",
  "category": "books",
  "price": 180000,
  "tags": ["database", "backend"],
  "publisher": {
    "country": "VN",
    "name": "Publisher A"
  }
}
~~~

A document DBMS such as MongoDB typically provides an access path by document identifier while supporting indexes on single fields, nested fields, and compound fields. Example:

~~~javascript
// Find products by category and price range.
db.products.createIndex({ category: 1, price: 1 });

db.products.find({
  category: "books",
  price: { $gte: 100000, $lte: 200000 }
}).sort({ price: 1 });

// Index on a nested field.
db.products.createIndex({ "publisher.country": 1 });

// Index on values of an array field.
db.products.createIndex({ tags: 1 });

db.products.find({ tags: "backend" });
~~~

Conceptually:

- **Single fields** like *category* can be indexed directly by value.
- **Nested field paths** like *publisher.country* require an engine that understands document structure and path traversal.
- **Arrays** like *tags* generally require multi-value (*multikey*) indexing so documents containing a specific element can be located.
- **Compound indexes** like *(category, price)* serve a clear query pattern better than multiple separate single-field indexes in many cases.

Putting all data into one large document does not automatically make every query fast. If you frequently filter on a deeply nested field or array element, check **whether the DBMS supports indexing that exact field**, whether the query predicate can use the index, and what limits apply to array elements, compound field counts, or document size.

### Embedding and Referencing Also Affect Access Paths

Suppose each order embeds the list of purchased products. That is convenient when the application mostly reads **one order and all its line items**. Yet if a frequent question is “find all orders containing this SKU over the past six months,” the application needs an access path into SKUs inside the array or a separate SKU-oriented structure.

Conversely, if line items live in a separate collection referenced by *orderId*, queries may need multiple reads or joins. **Embedding/referencing decisions** and **index design** must be evaluated together with access patterns rather than in isolation.

An index cannot eliminate all assembly costs if the application must fetch many related documents from multiple places. Likewise, over-embedding bloats records and increases update cost.

## 6. Wide-Column Model: Partition Keys and Clustering Column Order

**Wide-column** systems such as Apache Cassandra orient table design around query patterns. Efficient access is heavily determined by:

- **Partition key:** determines where rows reside in terms of partitioning.
- **Clustering columns:** define row ordering within a partition per the table definition.
- **Secondary indexing or extra search mechanisms:** product- and version-dependent, with specific scope and trade-offs.

Suppose an application needs a customer's most recent orders:

~~~sql
CREATE TABLE orders_by_customer (
    customer_id UUID,
    created_at TIMESTAMP,
    order_id UUID,
    status TEXT,
    total_amount DECIMAL,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

Given **customer_id**, the DBMS can locate the corresponding partition; inside that partition, rows are organized by clustering columns for efficient chronological reads. A matching query:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer
WHERE customer_id = 11111111-1111-4111-8111-111111111111
LIMIT 20;
~~~

This structure serves **one known query type** very well. If the application later wants *all PAID orders across the entire system*, that query may have to read very many partitions, or rely on a secondary index / auxiliary table compatible with the DBMS version and real load.

A common approach is maintaining another read table keyed for the new query. Example:

~~~text
orders_by_customer
  partition key: customer_id
  clustering: created_at
  primary query: 20 newest orders of a customer

orders_by_status_day
  partition key: (status, day)
  clustering: created_at, order_id
  primary query: orders with status X on a given day
~~~

The second table is **a separate query-driven data organization**, not merely “flipping on another index.” The application must handle data duplication, sync on status transitions, update ordering, lag, and error recovery.

**Distinction to keep clear:** CQL has SQL-like statements, yet its filtering, JOIN, and query organization differ from an RDBMS. Cassandra provides secondary index mechanisms whose capabilities evolve across versions, so do not claim “Cassandra has no secondary indexes”; what matters is index suitability and cost for the concrete query.

### Do Not Pick a Partition Key Just Because It Has Many Values

An oversized partition incurs heavy read/write costs. A partition key where all requests converge on one value creates a **hot partition**. Conversely, slicing partitions too finely or spreading against the read pattern forces a single query to fan out across many nodes.

Therefore, wide-column design asks: **to run this query, do I already know the partition key, is the target slice small enough, and does clustering order enable direct reading?**

## 7. Graph Model: Indexes Bring You to the Start Node, Links Carry You Forward

The **graph model** describes **nodes**, **relationships/edges**, and **properties**. A query typically has two phases:

1. Locate the right **start node(s)** by label and property.
2. Follow **links** matching the required relationship pattern.

Example of a social network with users and follow relationships:

~~~cypher
CREATE INDEX person_id_idx IF NOT EXISTS
FOR (p:Person) ON (p.id);

MATCH (p:Person {id: 'U-42'})-[:FOLLOWS]->(followed:Person)
RETURN followed.id, followed.name;
~~~

In a graph database like Neo4j, a property index helps find the **Person node with id = U-42**. Next, the system executes a *traversal* across *FOLLOWS* edges. Traversal efficiency depends on how the graph DBMS stores and accesses connections, along with how many edges must be traversed.

An index on **Person.id** does not turn finding everyone followed into searching a global B-tree index. **Edge-navigation capability** is a core part of the graph model and engine, complementing the index that locates the starting point.

This also explains why:

- For “find person by email,” a property index can be critical.
- For “from person X, traverse friends of friends in 2 hops,” relationship organization and edge counts dominate.
- For “find all paths between A and B,” cost depends on length bounds, edge direction, filters, and branching factor; adding a property index alone does not solve all path queries.

A relational DBMS can still store an edge table and use JOINs or recursive queries; a graph DBMS emphasizes explicit link representation and traversal. **The difference lies in the combination of data model, query interface, and execution engine**, not “graphs have indexes and relational doesn't” or vice versa.

## 8. Time-Series and Search Data: Indexes Must Match the Query Type

Time-series and text search are often called specialized *workloads* or *access types*. They can be built atop several data models, yet impose very different indexing requirements.

### 8.1. Time-Series: Filtering by Source and Time Range

For example, each sensor emits a temperature reading every 10 seconds:

~~~text
device_id     measured_at                  temperature_c
SENSOR-17     2026-10-12T09:15:00Z        28.4
SENSOR-17     2026-10-12T09:15:10Z        28.6
SENSOR-17     2026-10-12T09:15:20Z        28.3
~~~

A typical query **fetches measurements of one device over a time interval**. In an RDBMS, an index on *(device_id, measured_at)* can fit:

~~~sql
CREATE INDEX idx_readings_device_time
ON sensor_readings (device_id, measured_at DESC);

SELECT measured_at, temperature_c
FROM sensor_readings
WHERE device_id = 'SENSOR-17'
  AND measured_at >= TIMESTAMP '2026-10-12 09:00:00'
  AND measured_at <  TIMESTAMP '2026-10-12 10:00:00'
ORDER BY measured_at DESC;
~~~

In specialized time-series systems, data may be time-partitioned, series-compressed, or organized by device and time chunks; many also retain high-resolution data briefly while keeping aggregated rollups longer.

A single index does not replace **partition pruning**, retention, compression, and windowed rollups once datasets reach hundreds of millions of points. Meanwhile, adding too many indexes to a high-ingest table can noticeably increase write overhead.

### 8.2. Text: Keyword Queries Differ from Equality Matching

An index on the full string value of a *description* field usually fails to optimize “find all products containing these keywords anywhere,” especially when tokenization, normalization, relevance scoring, or linguistic processing are required.

An **inverted index** typically maps each token/term to the list of documents containing it:

~~~text
Term          Documents
---------------------------------
nosql         P-1001, P-1042
database      P-1001, P-1090
index         P-1042, P-1090
~~~

The query “nosql AND database” can intersect the document lists for those terms. This is a simplified illustration; real engines also handle tokenization rules, diacritics, stop words, term positions, weights, and ranking.

A document DBMS may support text indexes; an RDBMS may support full-text search; dedicated search engines such as OpenSearch/Elasticsearch provide rich mechanisms tailored to text retrieval. Distinguish **index type** from the **SQL/NoSQL label**.

### 8.3. Spatial and Vector: Indexes Serving Specialized Comparison Semantics

A query like “stores within a 2 km radius” requires geometric semantics and typically uses a spatial index. A query like “find passages whose embeddings are closest to the query” requires vector distance or similarity metrics and can use a vector index.

Do not place regular B-tree indexes on individual vector components expecting them to solve nearest-neighbor search. **The index structure must match the query operator**, and the product must support that operator.

## 9. Compound Indexes: Same Fields, Different Order Changes Efficiency

Consider product data:

~~~json
{
  "id": "P-1001",
  "category": "books",
  "price": 180000,
  "brand": "Publisher A"
}
~~~

Two requirements:

- **Q1:** List books by ascending price.
- **Q2:** List products in a price range, regardless of category.

A compound index *(category, price)* typically fits Q1, because it locates the *category = books* slice and reads prices in order. However, Q2 may not effectively use the full compound index because price is the trailing component and entries are grouped by category first.

Example in MongoDB:

~~~javascript
db.products.createIndex({ category: 1, price: 1 });

// Matches category equality prefix, then filters/sorts by price.
db.products.find({ category: "books" })
           .sort({ price: 1 })
           .limit(20);

// Missing category predicate: inspect the execution plan.
db.products.find({ price: { $lt: 200000 } });
~~~

The **leftmost prefix** rule is a useful mental model for many compound B-tree indexes: leading fields strongly govern how efficiently trailing fields can be searched. Still, this rule does not describe every DBMS, every index type, or every optimizer strategy; some systems support specialized scan strategies.

When choosing field order, evaluate:

1. Which equality predicates appear most frequently?
2. Which range predicates are used?
3. Which fields does the query sort on?
4. Is only a small subset of fields returned to leverage a covering index?
5. What fraction of records matches the filter, and how large is the total dataset?

**Selectivity** captures how sharply a filter narrows the dataset. A predicate like *status = ACTIVE* might still match 95% of records; a standalone index on that field offers little benefit for queries reading most rows. Meanwhile, *customer_id = 42* might match only a few dozen records among millions of orders. Whether an index helps depends on actual access cost, not merely distinct value counts.

## 10. When Does an Index Work, and When Must the Model Change?

Suppose a system previously only needed “view order by *orderId*,” so it stored records by identifier key. Later a screen is added for “a customer's 20 newest orders, filtered by status.”

Several options exist:

| Approach | When worth considering | Trade-offs |
| --- | --- | --- |
| **Add a compound index** | DBMS supports attribute queries and matching indexes | Storage cost, write overhead, build time; planner must still choose the index. |
| **Change key / partition layout** | This query is a critical access path and data can be redesigned | May affect other read/write patterns; requires data migration. |
| **Create a query-driven table / collection** | Secondary indexes are limited, queries span too broadly, or custom ordering is needed | Must sync auxiliary data, handle lag, failures, and duplicate updates. |
| **Use a specialized search / read store** | Needs text search, analytics, or filtering beyond the transactional store | Adds operational components, indexing pipelines, and potential lag behind source. |

NoSQL design often emphasizes **query-first modeling**: list important queries first, then choose data structures to answer them efficiently. This **does not mean every NoSQL DBMS forces duplicating data**, nor that relational models skip query-driven index design. Flexibility depends on the DBMS and workload.

### Indexes Cannot Fix Every Modeling Problem

Suppose an order is a massive document holding years of update history. An index on *orderId* finds the document fast, yet does not eliminate the cost of transferring, decoding, and rewriting unnecessary portions if the application constantly touches oversized documents.

Or suppose a daily-partitioned design forces creating thousands of partitions for a query “fetch a customer's three-year history.” Adding a local index may still fail to avoid touching many partitions. When **storage units and query units mismatch**, revisit partition design, derived data, or actual requirements.

## 11. Distribution Changes the Meaning of an Index

In a distributed DBMS, a query may touch multiple nodes. Therefore, ask whether an index is **local** or **global**, and how the index assists query routing.

~~~text
                       Client query
                            │
                     Query coordinator
                            │
                Is partition key known?
                      /          \
                    Yes           No
                    │              │
              Go to relevant  May fan out, use
              partition       global index,
                    │         or scan multiple nodes
                    └──────────┬─────────┘
                               ▼
                         Return results
~~~

This diagram is not the sole model of every system. Some DBMSs provide global secondary indexes; some use shard-local indexes; some use key-distributed tables; others pair with a separate search service. Efficiency and consistency guarantees depend on product and configuration.

Pay special attention to:

- **Fan-out:** a single query condition may hit many partitions if the owning partition cannot be determined.
- **Hot key / hot partition:** concentrating reads or writes on a single key can create bottlenecks, even with indexes.
- **Distributed index updates:** secondary indexes may update within the same transaction or asynchronously depending on the DBMS. When asynchronous, search results can lag behind the source record.
- **Uniqueness guarantees:** a uniqueness constraint within one partition differs from global uniqueness; never assume every secondary index enforces uniqueness across shards.
- **Partitioning and capacity:** adding partitions or replicas does not erase index storage overhead; total storage and replication traffic can increase.

For instance, in Amazon DynamoDB, primary-key lookups and secondary-index queries have distinct semantics. A Global Secondary Index provides an alternate access key, yet its maintenance mechanics and read guarantees must be evaluated separately; never extrapolate DynamoDB's behavior verbatim to Cassandra, MongoDB, or other DBMSs.

## 12. Index Costs: Faster Reads Usually Make Writes and Operations Costlier

When adding indexes, the DBMS must typically update both base data and associated index structures. Consider an application with three secondary indexes on a products collection:

~~~text
Write new product
     │
     ├──> Write product record
     ├──> Update category + price index
     ├──> Update brand index
     └──> Update tags index
~~~

Cost does not necessarily scale linearly with index count, yet **write amplification** and storage overhead are trade-offs you must evaluate. Modifying a non-indexed field may minimally affect indexes; modifying an indexed field may require repositioning entries in those indexes.

| Impact | What to monitor |
| --- | --- |
| **Storage capacity** | Total index footprint, growth with data, replication multiplier. |
| **Write latency** | Do inserts/updates/deletes have to maintain more structures? |
| **Index initialization** | Building an index on a large dataset takes time, CPU, RAM, and I/O. |
| **Memory / cache** | Indexes compete for RAM against working-set data and other structures. |
| **Reads and sorting** | Indexes cut scans, yet may still fetch base records or perform extra sorts. |
| **Distribution** | Updating and syncing indexes across nodes affects visibility lag. |
| **Maintenance** | Auditing rarely used indexes, rebuilding when needed, schema and access-path changes. |

**Do not index every field reflexively.** Tie each index to frequent queries or explicit constraint needs. The goal is optimizing the **overall workload**, not one isolated query at any cost.

## 13. Query-First Index Design Workflow

A practical workflow applicable to both SQL and NoSQL:

### Step 1 — List Truly Important Query Patterns

Example for a product and order store:

| Code | Query | Frequency | Latency target |
| --- | --- | --- | --- |
| Q1 | Find product by ID | High | Low |
| Q2 | Filter by category, sort by price, fetch 20 items | High | Low |
| Q3 | Keyword search in title/description | Medium | Low to medium |
| Q4 | Fetch a customer's newest orders | High | Low |
| Q5 | Compute monthly revenue across all orders | Low, periodic batch | Can be higher |

Latency targets must be quantified with measurable goals (e.g., p95) alongside expected storage and load. The table above only shows relative priority.

### Step 2 — Identify Access Keys and Filter Fields

For each query, document:

- Fields with equality predicates, range predicates, keyword search, graph links, or spatial filters.
- Sort fields, result limit, pagination method, and projected fields.
- Whether exact keys or partition keys are known, and whether data spans multiple entities.
- Predicate selectivity and value skew.

### Step 3 — Choose Matching Data Organization

Examples:

- Q1: an ID access path is foundational across tables, documents, and key–value stores.
- Q2: an index on *(category, price)* on documents/tables may fit; on wide-column DBMSs, design a table keyed by category and ordered by price.
- Q3: evaluate full-text/inverted indexes; a plain equality index on titles cannot substitute for text analysis.
- Q4: index *(customer_id, created_at)*, or partition by *customer_id* clustered by *created_at*, depending on the DBMS.
- Q5: periodic batch scan/aggregation may suffice, or materialize derived summaries if queried often at scale.

### Step 4 — Inspect Actual Execution Plans

Example in MongoDB:

~~~javascript
db.products.find({
  category: "books",
  price: { $gte: 100000, $lte: 200000 }
}).sort({ price: 1 }).explain("executionStats");
~~~

In many RDBMSs, use **EXPLAIN** to inspect the plan. Check which index is chosen, how many index entries/records were scanned, whether full scans or extra sorts occur, and runtime on representative data. **EXPLAIN** does not prove performance holds across all data distributions.

In other DBMSs, use equivalent profiling, tracing, or query inspection tools. In distributed systems, watch participating partitions/nodes, fan-out, wasted reads, and network latency.

### Step 5 — Evaluate Write Impact, Growth, and Updates

If Q2 dominates read traffic, an index on *(category, price)* is likely worthwhile. Yet if product prices update tens of thousands of times per second, measure the added write cost on that index. If Q5 runs once nightly, avoid maintaining an expensive dedicated index just for it.

Good index design pairs with post-deployment monitoring: data growth, query frequencies, selectivity shifts, key skew, latency, index sizes, and emerging queries.

## 14. Misleading Assumptions

**“NoSQL has no indexes.”** False. Many NoSQL DBMSs support key access paths plus secondary, full-text, spatial, or vector indexes. Exact capabilities vary by product.

**“Document DBMSs automatically index every JSON field.”** Never assume this. Many DBMSs require declaring indexes on queried fields, and automatic indexing—where it exists—carries limits and overhead.

**“An index on a field speeds up every query referencing that field.”** Not enough. Operators, field order, range predicates, sort order, collation, and matched row counts all matter.

**“Having a partition key gives you an index on every filter.”** A partition key locates the partition; filtering other attributes still depends on clustering, secondary indexes, or query-aligned tables.

**“Graph queries need no indexes because edges exist.”** Edge traversal starts from known nodes. Locating start nodes by attribute typically still needs a proper index.

**“An index turns full-text search into ordinary equality matching.”** Full-text relies on tokenization, linguistic analysis, and ranking semantics; indexes must support those semantics.

**“The more indexes, the better.”** Each index consumes RAM, disk, and maintenance, and can slow writes. Rarely used indexes should be re-evaluated.

**“An indexed query always performs minimal I/O.”** If a predicate matches most rows or requires fetching many unindexed fields, scanning data may be cheaper. The DBMS may choose another plan.

## 15. Thought Exercises: From Model to Access Path

### Exercise 1: Product Document Store

An application stores:

~~~json
{
  "_id": "P-001",
  "category": "phone",
  "brand": "A",
  "price": 8000000,
  "attributes": {
    "color": "black",
    "memoryGb": 256
  }
}
~~~

Requirement: “List phones priced under 10 million, sorted by ascending price.” Identify:

1. Which data model is in use?
2. Which fields are filtered and sorted?
3. Which compound index should be evaluated first?
4. When changing to “find all products priced under 10 million regardless of category,” how well does the initial index still fit?

**Hint:** Document model; filters *category = phone*, *price < 10000000*, sorted by *price*; evaluate index *(category, price)*. For queries omitting *category*, re-evaluate the access path and execution plan.

### Exercise 2: Friendship Graph

An application needs to find everyone account **U-42** follows. Pick where an index helps most directly: (a) locating node U-42, (b) shortening every edge traversal path, (c) guaranteeing no cycles exist in the graph.

**Hint:** A property index helps (a), while traversing *FOLLOWS* depends on how the DBMS organizes links. Indexes do not automatically enforce (b) or (c).

### Exercise 3: Sensor Telemetry

There are 10,000 devices, each sending 1 point/second. A dashboard views the last 15 minutes of **one** device, while an end-of-day report computes the system-wide average temperature. Is the same single index guaranteed to be optimal for both?

**Hint:** Querying by device and time range requires a different access path from whole-system aggregation. Time partitioning, device indexing, downsampling, or derived reports may be needed depending on volume and DBMS.

### Exercise 4: Wide-Column Table

A table is partitioned by **customer_id** and ordered by **created_at**. Users ask to find all orders with **status = FAILED** across every customer. Why is this query harder than querying by *customer_id*?

**Hint:** Without *customer_id*, the system cannot pinpoint a single partition; you must evaluate secondary indexes, auxiliary structures, or a query-aligned table design.

## 16. Practical Conclusion

Data models and indexing capabilities have a **two-way** relationship: the data model determines the units and link paths the system can access; query demands and DBMS indexing capabilities in turn shape model choice, embedding vs. referencing, partition keys, sort ordering, and derived data views.

When evaluating a NoSQL design, ask in order:

1. **How is data modeled?** Key–value, document, wide-column, graph, relational, or a combination?
2. **What is the application asking?** ID lookup, field filtering, time ranges, text search, link traversal, or vector nearest neighbors?
3. **Which access paths does the DBMS provide?** Primary keys, clustering, secondary indexes, inverted indexes, traversals, partition pruning, or a read model?
4. **Does that access path actually narrow the read scope?** Check predicates, ordering, data distribution, partition counts, index limits, and execution plans.
5. **What is the maintenance cost?** Write amplification, storage, update lag, replication, event processing, and rebuildability.

**Never add an index merely because a column or field exists.** Choose the data model and access paths together to serve the application's critical queries, then measure against real data and load.
