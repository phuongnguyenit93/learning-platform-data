# Distinguishing Logical Models from Physical Data Organization

## 1. Two Different Questions in Data Design

When designing a NoSQL database, two questions must be separated:

1. **Logical data model:** Which entities, attributes, and relationships does the system manage? What does the data mean to the business? In what structure does the application need to view and access the data?
2. **Physical data organization:** Where and how does the database management system actually encode, sort, index, partition, replicate, and store the data bytes to serve those operations?

For example, the statement “a customer has many orders; each order consists of line items” is a **logical** relationship. The decision “store orders in partitions by customer ID, sorted in descending time order, create a secondary index, and replicate across three nodes” belongs to **physical** design or deployment configuration choices.

These two layers are closely related, yet not identical. In NoSQL, some choices that look like logical structure — such as choosing a **partition key** — also directly affect storage location and physical scalability. Separating the design layers helps avoid confusing “how data is represented” with “how the system stores and finds data.”

### Three Layers Commonly Used to Describe a System

| Layer | Central question | Example for a sales system |
| --- | --- | --- |
| **Conceptual** | What are the core business concepts and relationships? | Customers place orders; orders contain products |
| **Logical** | Which data structures and identifiers does the application use, regardless of byte location on disk? | Order document has \`orderId\`, \`customerId\`, \`items[]\`; order–customer relationship via ID |
| **Physical** | On a specific product and infrastructure, how is the data distributed, sorted, indexed, stored, and replicated? | Index on \`customerId, createdAt\`, sharded by the chosen key, replicas, page format or storage structure |

A logical model may be associated with a database family (document, key–value, wide-column, graph), because each family provides its own representations and operations. However, **the model family does not uniquely determine the physical implementation**: two products that both support documents may use different storage engines, indexes, and partitioning mechanisms.

~~~mermaid
flowchart TD
    R["Business requirements and access patterns"] --> C["Conceptual model"]
    C --> L["Logical model: objects, relationships, keys, structures"]
    L --> P["Physical design: partitioning, indexes, ordering, storage"]
    P --> D["Deployment: nodes, replicas, disk, memory, network"]
    D -. "Actual metrics: latency, load, errors" .-> L
~~~

The feedback path in the diagram serves as a reminder that an unsatisfactory physical decision may require the team to adjust the keys or even the logical model. This happens frequently in NoSQL, where data access paths strongly influence how data is modeled.

## 2. Identifying Components of the Logical Layer

The logical model describes the **data contract** between application components and how query authors understand the data. Items that typically belong to this layer include:

- **Entities and identity:** customers, orders, devices, events; what keys such as \`customerId\` and \`orderId\` mean and the scope within which they are unique.
- **Attributes and data types:** quantity is a non-negative integer; time is a timestamp; status belongs to the set \`PENDING\`, \`PAID\`, \`CANCELLED\`.
- **Relationships and cardinality:** one-to-one, one-to-many, many-to-many; referenced by ID or represented as nested structures.
- **Units of access and mutation:** one document representing one order, or one record per event; which fields must be read and updated together.
- **Data rules:** required fields, uniqueness, which data is a historical snapshot, which data is current state, lifecycle, and deletability.
- **Expected query interface:** lookup by ID; list a customer's orders; read an event stream by device and time range.

In NoSQL, logical structure is often organized around **access patterns**. For example, if an API always needs an order together with its line items, \`items[]\` can be embedded inside an \`Order\` document. This embedding decision is **logical modeling**: it defines the unit of data the application operates on. It does not yet specify which disk the document will sit on, how many replicas it will have, or which internal index it will use.

### Logical Example: An Order

~~~json
{
  "orderId": "O-2026-0142",
  "customerId": "C-008",
  "createdAt": "2026-11-14T08:15:00Z",
  "status": "PAID",
  "currency": "VND",
  "items": [
    {
      "productId": "P-19",
      "nameAtPurchase": "Java Book",
      "quantity": 2,
      "unitPrice": 125000
    },
    {
      "productId": "P-57",
      "nameAtPurchase": "Notebook",
      "quantity": 1,
      "unitPrice": 45000
    }
  ]
}
~~~

This is an **illustrative logical representation**. JSON helps readers understand the structure; it does not claim that the database product will write literal JSON text to disk. The system may store it in binary form, compress the data, create different internal records, or store indexes separately.

Note \`nameAtPurchase\`: the name at the time of purchase is part of the order's history; it does not necessarily have to stay synchronized with the current product name. Conversely, \`customerId\` is a reference to the customer, which does not mean every field of the customer profile should be copied into every order.

### Logical Does Not Mean “Schemaless”

Many document databases allow documents to have different fields, yet the application still relies on a logical contract. When the \`unitPrice\` field changes from a number to a string or \`items\` changes from an array to an object, the API can break even though the database still accepts the new record.

Therefore, the logical model still needs data type conventions, versioning, validation, backward compatibility, and a migration plan. A “flexible schema” only changes how the schema is **enforced** and **evolved**; it does not eliminate the need for design.

## 3. Identifying Components of the Physical Layer

Physical design explains **how the database management system performs data access and protection**, given a specific workload and configuration. Important components include:

| Physical decision | Primary impact | Example |
| --- | --- | --- |
| **Partitioning / sharding** | Which node/partition a record resides on; whether load is evenly distributed | Hash by \`customerId\` or partition by key range |
| **Storage order / sort key** | Range access and result ordering | Sort a device's events by \`eventTime\` |
| **Indexes** | Queries find records without a full scan | Index on \`(customerId, createdAt)\` |
| **Storage structure** | Write, read, update, compaction, and disk usage costs | B-tree, LSM-tree, log, file segments |
| **Encoding / serialization / compression** | Byte size, CPU, and format compatibility | BSON or internal binary format; block compression |
| **Replication** | Fault tolerance, where reads are served, and propagation lag | Copies across nodes or regions |
| **Cache / buffer** | Which data is kept in RAM to speed up reads | Page, block, or result cache |
| **TTL, retention, compaction** | How expired data is removed and resources are reclaimed | Logical delete followed by reclamation via compaction |
| **Infrastructure layout** | Network/disk latency, resilience, and cost | Nodes across availability zones, SSDs, RAM limits |

Some of these components are configured directly by administrators; others are implemented by the storage engine and can only be influenced through parameters. Not every NoSQL database has the same mechanisms or exposes the same level of control.

### Distinguishing “Where It Is Stored” from “How It Is Queried”

A collection named \`orders\` is a **logical organization name** accessed by the application. However, the documents in that collection may:

1. Be mapped to different shards according to a key;
2. Have each shard maintain one or more copies of the data;
3. Have separate data files and index files;
4. Be encoded into bytes in an internal format and arranged in a storage structure;
5. Be partially loaded into a cache when accessed by the system.

Therefore, one should not think of “one collection = one file”, “one document = one JSON line on disk”, or “one node in a graph = one physical file”. These confuse the API abstraction with internal storage.

## 4. The Same Logical Model Can Have Multiple Physical Organizations

Suppose an ordering API has two primary queries:

~~~text
Q1: Retrieve order details by orderId.
Q2: Retrieve the 20 most recent orders of customerId, with pagination.
~~~

The application needs a logical \`Order\` model like the example above. There are multiple ways to implement it:

**Option A — Focused on lookup by ID.** Use \`orderId\` as the primary key/identifier, and create a suitable secondary index for \`customerId\` and \`createdAt\`. If there are only Q1 and Q2, this design may be simple enough.

**Option B — Organized by customer.** Choose \`customerId\` or a composite key with a customer component to group orders, while using time ordering within the group. Q2 may be faster if the data resides in the same access scope, but Q1 with only \`orderId\` may need another lookup table/mapping.

**Option C — Read-serving projection.** Keep a source of truth for each order and add an \`ordersByCustomer\` structure for fast listing. Order status changes must be synchronized to the projection, incurring extra write cost and requiring a defined acceptable lag.

All options express the **same business meaning**. The differences lie in the keys used for retrieval, data grouping, indexes, read paths, and auxiliary structures. Depending on the NoSQL product, some choices sit directly in the table/collection definition and simultaneously affect both the query interface and data distribution.

### Diagram of Two Ways to Store One Logical Object

~~~mermaid
flowchart TB
    O["Logical: Order(orderId, customerId, createdAt, items)"]
    O --> A["Option A: orderId key"]
    O --> B["Option B: grouped by customerId"]
    A --> IA["Secondary index for customer order list"]
    B --> IB["createdAt ordering within group"]
    A --> Q1["Q1: convenient lookup by orderId"]
    B --> Q2["Q2: convenient traversal of orders by customer"]
~~~

No single option is always fastest. The benefit depends on the number of orders per customer, the frequency of Q1/Q2, data distribution, pagination requirements, write cost, and partitioning capability.

## 5. The Logical/Physical Boundary Across NoSQL Families

### 5.1. Key–Value: Keys and Values Do Not Determine Storage Structure

**Logical layer:** The application stores a \`key -> value\` pair, for example:

~~~text
cart:C-008 -> { items: [{sku: "P-19", quantity: 2}], updatedAt: "..." }
~~~

From the application's perspective, the primary operations are \`GET(key)\`, \`PUT(key, value)\`, and possibly \`DELETE(key)\`. Key naming conventions, value format, business TTL, and cart lifecycle are logical decisions.

**Physical layer:** The engine may use a hash table, B-tree, LSM-tree, or another mechanism; distribute keys across multiple partitions; replicate across multiple nodes; keep part of the data in RAM or persist it to disk. The characters in the key \`cart:C-008\` do not by themselves guarantee that the cart will reside on a specific node or byte location.

If all clients write to a small set of very hot keys, increasing the number of shards may not resolve the bottleneck. **Key cardinality** and how keys map to partitions are physical concerns that must be measured and designed.

### 5.2. Document: Nested Objects Do Not Mean Storing Raw JSON

**Logical layer:** A document has arrays, nested objects, ID keys, typed fields, and filter/update operations. Deciding whether to embed \`order.items[]\` or keep only \`productId\` is a logical modeling decision, because it affects the data contract and unit of update.

**Physical layer:** A document may be binary-encoded, placed in pages/segments, sharded by a key, and accompanied by separate indexes on fields. The DBMS may even index nested paths, but indexes must be configured appropriately and carry storage/write overhead.

For example, a query listing orders by customer may need an index on:

~~~text
(customerId ASC, createdAt DESC)
~~~

This describes the **desired index key order**, not the index creation syntax for a specific product. Index usability also depends on engine rules, filter predicates, and query sort order.

### 5.3. Wide-Column: Keys Play Two Roles

In many wide-column systems, table definitions are tightly coupled to access paths and data distribution:

~~~text
Logical row:
  deviceId = "D-17"
  day = "2026-11-14"
  eventTime = "08:15:03Z"
  temperature = 29.3

Illustrative key design:
  partition key = (deviceId, day)
  clustering key = eventTime
~~~

**Logical:** Each record represents a measurement, with device identity, time, and value. The application needs to view events by device and time range.

**Physical:** The partition key typically determines how records are grouped/distributed, while the clustering key affects ordering within a partition according to the DBMS's rules. Reading a short time range within the same partition can be more efficient than scanning the entire device.

The intersection is that **the partition key appears in the logical schema yet determines physical organization**. One should not try to force it into a single layer in every document. State both effects clearly: “the application queries using this key” and “the engine distributes/sorts data based on this key.”

If all events from a very busy device in a single day funnel into one partition, the design can still create a **hot partition** or an oversized partition. After measuring real load, it may be necessary to change the time window size, add bucketing according to query rules, or use an appropriate time-series technology.

### 5.4. Graph: Logical Relationships Are Not Literal Physical Edges

**Logical:** Vertices \`Customer\`, \`Device\`, \`PaymentMethod\` and edges \`USES_DEVICE\`, \`PAID_WITH\`:

~~~text
(Customer C-1) --USES_DEVICE--> (Device D-7)
(Customer C-2) --USES_DEVICE--> (Device D-7)
(Customer C-2) --PAID_WITH-->  (PaymentMethod M-9)
~~~

The application may ask, “Starting from C-1, which customers are connected through a device within two hops?” That is a logical query about connectivity.

**Physical:** The engine may store vertices/edges as records, adjacency lists, lookup indexes, or other structures; on a distributed system, related vertices may reside on different machines. When a query crosses multiple shards, network cost can be substantial, even though the logical query is just a short traversal.

A graph is **a way of modeling and querying relationships**, not an automatic guarantee that all connected edges are placed next to each other on disk.

### Quick Comparison

| Data family | Logical model seen by the application | Examples of physical organization choices |
| --- | --- | --- |
| Key–value | Unique key and value; read/write by key | Key hashing/partitioning, storage structure, RAM/SSD, replication |
| Document | Documents, nested fields, arrays, queryable fields | Binary encoding, indexes, shard key, compression |
| Wide-column | Tables/rows with partition/clustering keys and predefined query patterns | Partition distribution, data ordering, SSTables/compaction in applicable engines |
| Graph | Vertices, edges, labels, properties, paths | Adjacency/indexes, vertex/edge placement, traversal execution strategy |

These are **common characteristics**, not mandatory standards for every product in each family. Many databases support more than one API type or storage model.

## 6. Partitioning, Indexing, and Replication: Three Concerns Not to Conflate

These three concepts appear together when optimizing a NoSQL system, yet they solve different problems.

### 6.1. Partition / Shard: Which Slice Does Data Belong To?

For a large dataset, the system can split data into parts. **Partitioning** is how data is divided by key or value range; **sharding** usually refers to splitting/distributing those parts across independent storage resources or nodes, though exact terminology varies by product.

Illustrative example:

~~~text
Order O-101, customer C-1  -> shard A
Order O-102, customer C-2  -> shard B
Order O-103, customer C-1  -> shard A
~~~

If partitioned by \`customerId\`, C-1's orders may sit on the same shard, which is convenient for customer-scoped queries. However, an overly large customer can create an imbalanced load. If partitioned by \`orderId\`, orders spread more evenly in some workloads, but a query for “all orders of C-1” may need to query multiple shards or use another lookup structure.

The physical questions to ask are: does the key have enough distinct values, is any customer/tenant too hot, do queries include the partition key, how large do partitions grow over time, and how does rebalancing work?

### 6.2. Index: By Which Attribute Are Records Located?

Suppose documents are partitioned by \`orderId\` while queries filter by \`customerId\`. A secondary index can help the DBMS find records quickly without a full scan. However:

- Every index consumes storage space.
- Inserting/updating/deleting data usually requires updating the index.
- An index on a low-cardinality field may be ineffective for certain queries.
- In distributed systems, indexes may be shard-local or globally designed depending on the product; this scope affects query routing.

**An index does not replace a partition key.** A query that uses an index very effectively within each shard may still have to touch many shards if the target shard cannot be determined up front.

### 6.3. Replication: How Many Copies Exist and Which Copies Serve Reads/Writes?

Replication maintains multiple copies to improve fault tolerance and potentially scale read capacity. It is not synonymous with sharding: each shard can have multiple replicas.

~~~mermaid
flowchart LR
    K["Data partitioned by shard key"] --> S1["Shard A"]
    K --> S2["Shard B"]
    S1 --> A1["Replica A1"]
    S1 --> A2["Replica A2"]
    S2 --> B1["Replica B1"]
    S2 --> B2["Replica B2"]
~~~

Having replicas does not immediately imply that reads are strongly consistent. You must examine whether the product uses synchronous or asynchronous replication, whether there is a leader, how quorums are chosen, where reads are routed, and how it behaves during network partitions. Reading from a lagging replica can return stale data, even though its logical organization is identical to the primary copy.

## 7. Storage Structures: Why Identical Logical Data Still Has Different Performance

### B-Trees and Tree-Based Structures

Balanced tree structures support key lookups and ordered range scans. Writes may modify data or index pages, and the engine uses buffers or logs to support durability. Details depend on the product, configuration, and storage engine.

### LSM-Trees and Sequential Writes

Some systems write first to a log/memory table, then flush to sorted files and later merge multiple files (**compaction**). This organization can suit write-heavy workloads, but introduces different trade-offs:

- Multiple reads or auxiliary structures may be needed to locate data across files.
- Compaction consumes CPU and I/O, which can cause latency spikes.
- Tombstones represent deletions before space is actually reclaimed.
- Write amplification, read amplification, and space amplification must be measured.

One cannot assume “NoSQL = LSM-tree” or “SQL = B-tree”. Both are **storage engine details**; each product may choose different structures or combine multiple techniques.

### Same Query, Different Physical Execution Paths

For the request “retrieve the 20 most recent events of device D-17”:

1. One design may read a contiguous range sorted by \`(deviceId, eventTime)\`.
2. Another design may read a secondary index on device and time and then fetch the records.
3. A third design may have to scan multiple partitions, filter, re-sort the data, and return only the final 20 results.

All designs return the **same logical result**, yet differ in disk reads, participating nodes, network transfer volume, and latency. This is precisely why the data model must be distinguished from physical access paths.

## 8. End-to-End Example: An IoT Temperature Telemetry Platform

A platform ingests events from devices and needs to support:

~~~text
Q1: Retrieve the latest temperature of device D-17.
Q2: Retrieve all measurements of D-17 from 08:00 to 09:00.
Q3: Compute the hourly average temperature over 30 days.
~~~

### 8.1. Logical Model

Each measurement is an immutable event with the following fields:

~~~json
{
  "eventId": "evt-901",
  "deviceId": "D-17",
  "measuredAt": "2026-11-14T08:15:03Z",
  "temperatureC": 29.3,
  "quality": "OK"
}
~~~

Additional rules must be defined: is \`eventId\` globally unique, can a device resend an event on network errors, are two measurements allowed to share the same \`measuredAt\`, can late-arriving data be backfilled, are negative temperatures valid, and how long must events be retained?

These are **logical and business** questions. The data can be represented as documents, wide-column rows, or records in a time-series system while preserving the same meaning.

### 8.2. A Physical Organization Option

With high load and queries typically by device/time, one can evaluate an organization like:

~~~text
partitionKey: (deviceId, dateBucket)
sortKey:      (measuredAt, eventId)
payload:      temperatureC, quality

dateBucket = YYYY-MM-DD in UTC time
~~~

Including \`eventId\` in the sort order can disambiguate measurements with the same timestamp. When viewing one hour of D-17, the DBMS can read the corresponding key range; if the time span crosses two days, the application or query layer must read two buckets. This mechanism depends on how the engine stores ordered data and supports range queries.

The design should be tested against realistic load:

- If a device produces too many events in a day, a daily bucket may become too large.
- If an hourly bucket is added, a one-week query will have to merge many more buckets.
- If a few devices send most of the events, partitions can still become hot.
- If Q3 is queried frequently, pre-aggregating hourly averages into a separate projection can save the cost of re-reading raw data.
- If data is only retained for 30 days, TTL/retention and physical space reclamation must be specified.

### 8.3. Separating an Additional Projection for Q1

Q1 only wants the latest temperature, whereas Q2 needs history. You can additionally maintain:

~~~text
latestByDevice["D-17"] = {
  measuredAt: "2026-11-14T08:15:03Z",
  temperatureC: 29.3
}
~~~

**Logically**, this is state derived from the event stream. **Physically**, it can live in a key–value store, a separate table, or a cache. If events arrive out of order, you must not simply overwrite \`latestByDevice\` by **arrival order**; you need to compare measurement timestamps, handle identical timestamps, and define a rule for choosing the newest record.

If the projection is updated asynchronously, Q1 may lag behind raw data. The system must define an acceptable lag and how to rebuild the projection on drift. This is a trade-off between efficient physical queries and observable consistency.

### 8.4. If the Database Product Changes, Does the Logic Change?

You can keep the definition “a device measurement at time T has value V” intact when migrating from a document database to a time-series database. However, you must rebuild partitioning, indexes, retention, queries, and aggregation pipelines for the new storage mechanism.

Conversely, if you change the logical structure from “each record is one measurement” to “each document holds an array of all measurements for the day”, the read/write API, handling of late-arriving data, concurrent writes, and document size limits can all change. That is no longer merely a physical change.

## 9. Second Example: Customer and Order Relationships

Requirements:

- Look up an order by ID;
- List a customer's orders from newest to oldest;
- Update order status;
- Preserve the exact purchase price for reconciliation.

Two logical models can be considered:

**Model L1 — Order as an independent aggregate.**

~~~text
Customer(customerId, name, ...)
Order(orderId, customerId, createdAt, status, items[])
~~~

Advantages: an order has its own lifecycle, status, and identity; orders can be updated by ID. Listing by customer requires an appropriate index or projection.

**Model L2 — Embed the order list inside the customer.**

~~~text
Customer(
  customerId,
  name,
  orders: [Order, Order, ...]
)
~~~

L2 may seem convenient for a customer profile screen, but order history can grow indefinitely, a single customer may have concurrent writes, and an order needs to be processed independently. This is a **problem of choosing logical aggregate boundaries**, before discussing SSDs or replicas. One can choose L1 together with a list projection to avoid an unboundedly growing document.

Keeping L1, physical choices such as **an index on \`(customerId, createdAt)\`**, **shard key**, **replica count**, and **cache configuration** can be changed to meet performance targets, usually without changing the \`Order\` shape returned to the application. Some changes, such as changing the shard key, still require data migration, operational effort, and query compatibility checks.

### Separating Decisions in Table Form

| Design statement | Primary layer | Why? |
| --- | --- | --- |
| Every order has a unique \`orderId\` | Logical | Identity and business constraint |
| \`items[]\` resides inside \`Order\` | Logical | Structural choice and update boundary |
| \`nameAtPurchase\` preserves the name at purchase time | Logical | Historical semantics and data correctness |
| Use an index on \`customerId, createdAt\` | Physical | Optimize access path and sorting |
| Shard by \`customerId\` | Logical/physical intersection | Key appears in schema while determining distribution |
| Place three replicas across different availability zones | Physical/deployment | Fault tolerance and replica placement |
| Update order list projection via events | Both layers | Adds a logical read view and a physical sync mechanism |

## 10. Common Misconceptions

### “Each document will be stored as one JSON file”

A document is the **representation unit exposed by the API**. The DBMS may use binary encoding, pages, segments, and separate index files. The JSON format in examples is only for human readability.

### “Having a \`userId\` field means data will live on the same shard per user”

Only if the partitioning strategy actually uses \`userId\` (or an appropriate key) and the implementation guarantees it. A field inside a document does not automatically become a partition key; an index on that field does not by default determine where data is stored either.

### “Creating an index solves data sharding”

Indexes help locate data by attribute. Sharding determines data distribution. A query with an index that cannot be routed to a specific shard may still have to fan out to many shards.

### “Changing the storage engine means changing the business model”

Not necessarily. The same set of logical entities and APIs can run on different storage engines. However, changing the engine can change transactional guarantees, query capabilities, syntax, and performance; therefore, equivalence must be verified per product.

### “Embedding data is a purely physical optimization”

In document modeling, embedding data changes the structure seen by the application and often changes the update boundary. Thus it is a **logical decision influenced by access patterns**, even when the goal is to reduce physical reads.

### “Replication means data is always up to date”

Replicas serve fault tolerance and/or read scaling. Consistency level depends on how writes and reads are performed, configuration, network failures, and the product. If the business requires read-your-writes, you must verify how the DBMS guarantees that property.

### “Same NoSQL type means identical physical tuning”

Two document databases can differ in indexing, transactions, sharding, or storage layout. Two wide-column databases can differ in file organization, replication, and partition limits. You should not copy configuration verbatim from one product to another simply because they share the same model label.

## 11. Design Workflow from Logical to Physical

### Step 1 — Describe Data and Business Invariants

Identify entities, identifiers, attributes, relationships, and rules that must not be violated: an order cannot have negative quantities, an event must not be counted twice, each booking has a clear lifecycle. State which data is the source of truth and which data can be rebuilt.

### Step 2 — Write Access Patterns Before Choosing Indexes and Shards

For each query, record filter keys, range conditions, sorting, pagination, expected record count, frequency, and required latency. Similarly, describe write operations: modifying one object or multiple objects, whether there is contention, and whether the new value must be read back immediately.

Example:

~~~text
GET /orders/{orderId}
GET /customers/{customerId}/orders?before=...&limit=20
POST /orders/{orderId}/cancel
~~~

### Step 3 — Choose Logical Structures and Aggregate Boundaries

Decide whether to use nested documents, references, event records, vertices/edges, or key–value pairs. Account for size growth, record lifecycle, and which parts of data are updated together. Do not embed an unbounded list just to eliminate one query.

### Step 4 — Map to the Product's Physical Mechanisms

Determine primary/partition keys, sort/clustering keys, indexes, TTL, replication, storage engine, and caching suited to the product's actual capabilities. Anticipate multi-shard reads, hot keys, projection synchronization, and updates/deletes.

### Step 5 — Measure the Execution Path, Not Just the API

Test with realistic data and key distributions: p50/p95/p99 latency, write latency, cache hit ratio, number of partitions/shards read, I/O, index size, replica lag, network traffic, and compaction time. If a query is slow, diagnose whether the cause is the logical model, a missing index, an unsuitable shard key, or infrastructure limits before changing the entire architecture.

### Step 6 — Verify Correctness and Resilience

Rehearse concurrent writes, retries, duplicate events, schema changes, single-node failures, backup/restore, and projection rebuilds. Physical optimization is only meaningful if it still protects the logical invariants established up front.

## 12. Decision Classification Exercise

Determine whether each of the following decisions is primarily **logical**, **physical**, or **at the intersection of the two layers**, and explain why:

1. An event has \`deviceId\`, \`measuredAt\`, \`temperatureC\`; a single measurement is not allowed to have two different \`eventId\` values representing the same source event.
2. Store each order as one document containing \`items[]\`.
3. Distribute documents across shards using a hash of \`tenantId\`.
4. Build a secondary index on \`status, createdAt\`.
5. Place replicas across three availability zones.
6. Build an additional \`ordersByCustomer\` projection from the order source.
7. Sort measurements within a partition by timestamp.
8. Change the format of \`customerAddress\` from a string to an object.

**Suggested Answers:**

| Item | Classification | Explanation |
| --- | --- | --- |
| 1 | Logical | Event semantics, identity, and data rules |
| 2 | Logical | Object structure and aggregate boundary operated on by the application |
| 3 | Physical, with key at the intersection | Data distribution method using an attribute with logical meaning |
| 4 | Physical | Auxiliary structure to accelerate queries |
| 5 | Physical/deployment | Replica placement and fault tolerance |
| 6 | Intersection | Adds a logical data view, requiring a physical maintenance/synchronization mechanism |
| 7 | Physical, with key at the intersection | Storage ordering serving range queries on a logical attribute |
| 8 | Logical | Change to the data structure contract read/written by the application |

## Conclusion

The **logical model** answers “what the data is, how it relates, how the application accesses it, and what must be protected.” **Physical organization** answers “how the DBMS places, sorts, locates, replicates, and stores those bytes.” In NoSQL, the boundary between the two layers can intersect at partition keys, clustering keys, and query-driven projections, yet the two questions must still be analyzed separately.

Good design starts from business semantics and access patterns, then chooses logical structures, maps them onto the product's physical capabilities, measures performance, and verifies correctness. A document, key–value, wide-column, or graph representation **does not automatically guarantee** a specific storage layout or performance profile; it is the mapping from logical to physical that determines the actual cost of operations in practice.
