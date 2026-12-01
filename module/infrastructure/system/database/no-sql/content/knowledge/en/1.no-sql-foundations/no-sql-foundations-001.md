# What Is NoSQL and Why Do Multiple Data Models Exist?

## 1. From a Familiar Application to Questions About Data Storage

Suppose an e-commerce platform has the following features:

- Managing accounts, orders, payments, and inventory.
- Displaying a product catalog: phones have RAM and storage specs; clothes have sizes and materials; books have authors and publishers.
- Storing temporary shopping carts so users can return and continue shopping.
- Recording millions of views, clicks, and search actions for behavioral analysis.
- Recommending products based on relationships among customers, items, preferences, and interaction history.

We **can** start with a relational database management system (RDBMS) such as PostgreSQL or MySQL. Such a system still serves many large applications well when properly designed, indexed, and operated. However, each of the features above imposes a different data access pattern:

| Feature | Most Frequent Question | What the System Needs to Prioritize |
|---|---|---|
| Ordering and payment | Has this order been paid? Was inventory decremented accurately? | Transactions, constraints, and consistency |
| Product catalog | Fetch all information of a product for display | Diverse data, reading by a single entity |
| Shopping cart | What products are in user U's cart? | Fast key-based reads/writes, expirable |
| Interaction logs | What were user U's events on day D? | Continuous high-volume writes, time-range queries |
| Fraud detection | Which accounts share the same device and payment method? | Traversing multi-hop relationships |
| Search | Which products contain terms closely matching the query? | Full-text search, result ranking |

A single database engine is not always optimal for all of those access patterns. **The NoSQL mindset** starts by examining the data, queries, scale, consistency requirements, and operational constraints, and then choosing the storage model that fits each problem.

## 2. What Is NoSQL?

**NoSQL** is an umbrella term for a group of database management systems that do not use **the relational table model and table joins (JOIN)** as their primary way of organizing and accessing data. NoSQL systems typically provide models such as **key–value**, **document**, **wide-column**, and **graph**. Certain specialized engines for time-series or search are also commonly discussed within this ecosystem.

The name NoSQL comes from the phrase "Not Only SQL": SQL and relational databases remain useful, while other data shapes and query patterns may be better suited to other storage models. This is a **family of approaches and technologies**, not a single technical standard. Two databases both called NoSQL can differ greatly in data structures, query languages, transactions, and distributed capabilities.

We need to distinguish three concepts that are often conflated:

- **Data model**: how information is represented and linked, such as tables with foreign keys, JSON documents, key–value pairs, or vertex–edge graphs.
- **Query model**: how the application reads/writes, such as key lookup, attribute filtering, time-range scanning, or relationship traversal.
- **Implementation mechanism**: how the system stores data on disk, indexes, replicates, partitions data across machines, and recovers from failures.

A single technology can support multiple query patterns or data models. For example, a modern relational database can store JSON, index JSON, and partition data; conversely, some NoSQL systems support transactions and SQL-like query syntax. Therefore, the boundary between the two groups is **not absolute**.

### 2.1. Compared with the Relational Model

In the relational model, data is usually divided into tables representing entities and relationships:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    total_amount DECIMAL(12, 2) NOT NULL
);

SELECT c.name, o.id, o.total_amount
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE c.id = 42;
~~~

This design works very well when clear data constraints, multi-step transaction processing, and combining information from multiple tables are required. Normalization reduces unnecessary duplication: a customer's name is managed in one place rather than copied into every record.

With many NoSQL systems, data can be grouped by **the unit that the application usually reads or writes together**. For example, a product document directly contains the attribute set and variants needed for display:

~~~json
{
  "_id": "P100",
  "name": "Jacket",
  "category": "fashion",
  "attributes": {
    "material": "cotton",
    "style": "unisex"
  },
  "variants": [
    { "sku": "P100-M-BLACK", "size": "M", "color": "black" },
    { "sku": "P100-L-BLACK", "size": "L", "color": "black" }
  ]
}
~~~

The application can retrieve most of the information to display a product with a single document read. In return, if data is copied across multiple documents, synchronized updates can be harder. The difference lies in **how access patterns and required guarantees are optimized**, not in which model is always faster.

## 3. Problems Driving the Rise of NoSQL

### 3.1. Rapid Growth in Data Volume and Traffic

As the number of users, events, and requests grows, the system must handle many concurrent operations. There are two common scaling approaches:

- **Vertical scaling (scale up)**: using a more powerful machine with more CPU/RAM/disk.
- **Horizontal scaling (scale out)**: distributing work and data across multiple machines.

Some NoSQL systems, especially distributed key–value and wide-column stores, are designed with **sharding/partitioning** and **replication** built in from the start. This favors workloads that can be partitioned by key. For example, user events can be partitioned by the `(user_id, day)` pair and distributed across multiple nodes.

However, **NoSQL does not mean automatic infinite scaling**. A poorly chosen partition key can create a "hot partition" if too many writes hit a single node. Relational databases can also scale out through partitioning, replicas, or distributed solutions. The choice must be based on actual workload characteristics.

### 3.2. Heterogeneous and Rapidly Changing Data

Suppose a website sells many types of products. A `screen_size` field makes sense for TVs, `shoe_size` makes sense for shoes, but neither fits books. If we design a single table with hundreds of shared columns, many cells will be empty; if we split it into many auxiliary tables, product display queries can become complex.

**Document databases** allow each document to represent an entity with nested structures and its own attributes. This is especially useful for:

- Product catalogs with category-specific attributes.
- User profiles with optional settings.
- User-generated content with varied metadata.
- APIs that commonly exchange data in JSON format.

A "**flexible schema**" does not mean "no schema needed." The application still needs conventions for field names, data types, required fields, structure versions, validation rules, and data migration plans when changes occur.

### 3.3. Low Latency for Very Simple Operations

Shopping carts, login sessions, temporary verification codes, counters, or feature flags share a common trait: the application already knows an **identifier key** and only needs to retrieve or update the corresponding value.

Instead of designing multi-table queries for each operation, the **key–value** model organizes data as:

~~~text
session:token_abc  -> { userId: 42, expiresAt: ... }
cart:user_42       -> { items: [...], updatedAt: ... }
feature:checkout   -> enabled
~~~

Key lookups can be very fast, and many systems support **TTL (time to live)** to automatically expire temporary data. However, when you need to "find all carts containing product X" or "list sessions by multiple attributes," pure key–value stores are generally unsuitable without secondary indexes or additional structures.

### 3.4. Continuous Streams of Event Data

Applications tracking clicks, IoT devices, logs, or user behavior continuously write vast numbers of new events. Typical questions include:

- Fetch the 100 most recent events for user U.
- Read data from device D within time range T.
- Aggregate event counts by minute, hour, or day.

This is a **write-heavy, read-by-key-and-time-range** workload, which can be served well by a wide-column model or a time-series database. Time-based partitioning, retention policies, compression, and consecutive sample aggregation become more important than arbitrary JOIN capabilities.

### 3.5. Relationships Between Objects as the Core of the Problem

An anti-fraud system wants to find accounts sharing shipping addresses, devices, phone numbers, or payment methods. If it must traverse multiple relationship hops, the query can turn into a complex chain of self-JOINs.

**Graph databases** place entities and relationships at the center: accounts are vertices, devices are vertices, and "uses device" is an edge. A query can ask to "traverse from account A through devices to other accounts," or find a path between two entities. This model fits when **paths and connections** are the data to exploit, rather than merely looking up individual records.

### 3.6. Systems Operating Across Multiple Machines and Geographic Regions

In distributed services, network failures and machine failures must be expected. Designers need to answer:

- Is data replicated across multiple nodes or regions?
- If a node has not yet received the latest update, is it acceptable to read stale values briefly?
- When connectivity between node groups is lost, which operations will the system continue to serve?
- At what point is an update considered successful?

Many NoSQL systems offer choices around replication, consistency, and availability to suit large distributed problems. However, **there is no single consistency policy shared by all NoSQL databases**; policies can even vary per operation, table, or configuration.

## 4. Common Data Models and How They Solve Problems

### 4.1. Key–Value: When the Application Already Knows the Key

**Storage unit:** a key maps to a value. Depending on the product, the value can be a string, JSON, or a data structure such as a list, set, or hash.

~~~text
GET cart:user_42
    -> { "items": [{ "sku": "P100-M-BLACK", "quantity": 2 }] }

SET cart:user_42
    -> { "items": [{ "sku": "P100-M-BLACK", "quantity": 3 }] }
~~~

Options like Redis are commonly used for caching, sessions, carts, counters, and data requiring fast responses. Durability, value structures, expiration mechanisms, and eviction policies depend on configuration, so you cannot assume all data placed in a key–value store is as safe as durable transactional data.

**Best suited for:** key-based reads/writes, very high operation volumes, simple access structures.

**Poorly suited for:** ad-hoc multi-condition queries, JOINs, and multi-hop relationships.

**Design questions:** Is the key stable enough? Could the value grow too large? Does the data need to be kept permanently or can it expire?

### 4.2. Document: When an Entity Has Nested and Varied Data

**Storage unit:** a document, typically represented similarly to JSON; documents are organized into collections or equivalent structures. MongoDB is a prominent example.

~~~json
{
  "_id": "P200",
  "name": "Laptop",
  "brand": "ExampleBrand",
  "specifications": {
    "cpu": "8 cores",
    "ramGB": 16,
    "storageGB": 512
  },
  "tags": ["office", "portable"]
}
~~~

A document can hold nested field groups, arrays, and information that the UI typically needs to fetch together. Document databases usually support indexing and querying on fields inside the document, not just lookup by ID.

**Best suited for:** catalogs, CMS content, configurations, user profiles, aggregate-oriented data (a group of information commonly processed as a unit).

**Trade-offs:** embedding too much data can bloat documents; duplicating shared information across many documents increases update work; complex relationships may require multiple queries or linking mechanisms.

**Rule of thumb for embedding vs. referencing:** embed when related data is small, has a tightly coupled lifecycle, and is usually read together; reference when data is large, shared across many entities, or changes independently. This is a starting heuristic that must be tuned to actual queries and the capabilities of the specific engine.

### 4.3. Wide-Column: When Queries Are Driven by Partition Keys

**Storage unit:** data is organized around a partition key and clustering/sorting columns, suited for large record sets with predetermined query patterns. Apache Cassandra is a notable example.

An events table by user and day can be modeled as follows (illustrative syntax using Cassandra Query Language):

~~~sql
CREATE TABLE user_events (
    user_id text,
    event_day date,
    event_time timestamp,
    event_id uuid,
    action text,
    PRIMARY KEY ((user_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC);
~~~

In this example, the `(user_id, event_day)` pair determines the partition; `event_time` and `event_id` are the sorting keys within the partition. The question "recent events for user U on day D" matches that structure.

Conversely, a requirement like "find all events with `action = 'purchase'` across all users" is not efficiently supported by that design alone. You may need **another query-specific table**, an appropriate index, or a dedicated analytics engine.

**Best suited for:** large-scale distributed writes, activity logs, telemetry, data accessed by partition key and time order.

**Trade-offs:** tables must be modeled around queries; choosing the wrong partition key can cause load imbalance; JOINs and ad-hoc queries are generally not a strength.

**Terminology note:** wide-column/column-family stores like Cassandra are **different** from columnar analytical databases, which optimize scanning and aggregating columns over massive datasets.

### 4.4. Graph: When the Meaning Lies in the Connections

**Storage unit:** vertices (nodes) represent entities; edges (relationships) represent connections and can carry properties.

~~~text
(Account A) --USES_DEVICE--> (Device D)
(Account B) --USES_DEVICE--> (Device D)
(Account B) --USES_CARD----> (Card C)
~~~

A query describing accounts that share a device with A can be written in illustrative Cypher syntax:

~~~cypher
MATCH (a:Account {id: 'A'})-[:USES_DEVICE]->(d:Device)
      <-[:USES_DEVICE]-(other:Account)
RETURN DISTINCT other.id;
~~~

Systems such as Neo4j fit pathfinding, social networks, relationship-based recommendations, connected knowledge, and fraud pattern detection.

**Best suited for:** multi-hop traversals over continuously changing connections or relationships hard to express with a fixed number of JOINs.

**Trade-offs:** not necessarily the most economical choice for simple key lookups, high-volume logs, or tabular aggregations. Relational databases can still handle many relational problems very well, especially when join patterns are known and optimized.

### 4.5. Specialized Engines: Time-Series and Search

Not every specialized product fits neatly into a single NoSQL category, but they clearly illustrate **how specific problems lead to dedicated storage models**:

| Need | Common Model/Approach | Primary Access Pattern |
|---|---|---|
| Measuring temperature every second, CPU, latency, sensor data | Time-series databases like InfluxDB; some SQL systems also specialize in time-series | Filtering by device tags and time, interval aggregation, retention |
| Fuzzy product search, typo tolerance, document filtering and ranking | Search engines like Elasticsearch/OpenSearch | Inverted index, text analysis, relevance score |
| Analytical reporting over large datasets | Data warehouse, OLAP, or columnar engines | Scanning/aggregating many records, high dimensionality |

Here, the central question is not just "SQL or NoSQL?" but **what operations must the system perform, with what performance and characteristics?** A time-series system can use SQL; a search engine usually receives synchronized data from a transactional source rather than replacing the entire source.

## 5. Why No Single Model Is Optimal for Everything

### 5.1. Object-Oriented Reads and Relationship-Oriented Reads Have Different Costs

When a product page always needs the name, attributes, and variants, grouping them in one document can reduce query round-trips. When many orders reference the same customer, keeping customer info centralized in a relational table can reduce repeated updates. When traversing 5 levels of relationships, a graph can express the query more naturally.

**How you group data makes some queries cheap and other queries expensive.** Therefore, choosing a data model means choosing which access paths the application will optimize.

### 5.2. Both Normalization and Denormalization Have a Purpose

- **Normalization:** splits data to reduce duplication, clarify constraints, and prevent update anomalies. Very well suited for many relational transactional systems.
- **Denormalization:** stores redundant data or pre-groups parts frequently read together. It can speed up reads and simplify query paths, but synchronization must be managed when data changes.

For example, storing `product_name_snapshot` and `unit_price_at_purchase` in order line items is an intentional choice: an order must preserve information **at the time of purchase**, even if the product changes its name or price later. Conversely, storing 10 copies of "current inventory" without a clear synchronization mechanism easily leads to overselling.

### 5.3. Consistency, Availability, and Network Failures

In a distributed system, replicas may not update simultaneously. Several concepts need to be separated:

| Concept | Practical Meaning |
|---|---|
| **Strong consistency / linearizability** | Once a write operation completes, subsequent reads within the guarantee scope will see the latest value |
| **Eventual consistency** | If updates stop and the system continues operating normally, replicas will gradually converge to the same state |
| **Availability** | The system continues answering requests according to the guarantees of the model in use |
| **Partition tolerance** | The system is designed to handle communication loss between groups of nodes |

**The CAP theorem** states that when a network partition occurs, a distributed system cannot simultaneously guarantee both **linearizable consistency** (C in CAP) and **availability** (A as defined by CAP) for every request. CAP does not mean "you must pick two out of three at all times," nor does it prove that every NoSQL store prioritizes A.

Under normal network conditions, we also balance **latency** against **consistency level**. A system may allow selecting consistency levels per read/write operation or support strong transactions within a specific scope. You must read the documentation for the exact product and configuration.

**ACID** and **CAP** are also two different perspectives. ACID describes transactional properties (Atomicity, Consistency with business constraints, Isolation, Durability), whereas the C in CAP describes how data is observed across a distributed system. You should not conclude that "SQL = ACID, NoSQL = non-ACID." Many NoSQL systems have transactions, and the level of guarantee depends on mechanism, scope, and configuration.

### 5.4. Simplifying One Query Can Make Updates Harder

Suppose a product catalog stores the supplier's name inside every product document. The detail page reads quickly because no JOIN is needed. Yet when the supplier changes its name, the system must update many documents or accept temporary divergence.

This is a common trade-off among:

- **Read path**: number of steps and cost to answer a question.
- **Write path**: number of places and ordering required to update when data changes.
- **Consistency requirement**: how quickly replicas or duplicated data must converge.

A good design clearly answers all three rather than only measuring the read time of a single example.

## 6. Define the Problem First, Choose the Database Second

### Step 1: List the Actual Queries

Do not start with "we want to use MongoDB/Redis/Cassandra." Write down:

1. What data do users or services frequently request?
2. Is it ID lookup, multi-attribute filtering, relationship traversal, or time-range querying?
3. What are the read and write frequencies? Which queries sit on the direct user-facing response path?
4. Do you need full-text search, statistical aggregation, ranking, or batch processing?

For example: "Display the last 20 events for device T within one day" directly shapes the partition key design and sort order.

### Step 2: Clarify Data Constraints

Some requirements are strict:

- Do not charge twice for the same transaction.
- Do not allow negative inventory if business rules forbid overselling.
- An order can only transition through valid state flows.

Such requirements need transactions, atomic operations, conditional checks, or proper coordination, regardless of the technology label. Meanwhile, a product view counter lagging by a few seconds is usually acceptable.

### Step 3: Estimate Scale and Load Distribution

Estimate record counts, data size, growth rate, read/write ratio, concurrent users, latency targets (e.g., p95/p99), retention period, and operational costs. In particular, identify **hot keys** or cases where a single customer/device generates unusually heavy load.

### Step 4: Choose a Model Based on How Data Is Used

| If the focus is… | Consider… | Check further… |
|---|---|---|
| Multi-entity transactions, explicit constraints, flexible JOIN queries | Relational | Indexes, transaction isolation, partitioning, peak load |
| Fast key-based lookups, temporary data / TTL | Key–value | Persistence, eviction, value size, hotspots |
| Entities with many nested attributes, data often read together | Document | Indexes, multi-document updates, document size |
| Distributed event writes, reads by partition key and order | Wide-column | Partition/clustering key design, partition balance |
| Multi-hop relationship traversal, connectivity analysis | Graph | Traversal patterns, graph scale, write load |
| Time-based calculations, retention, and aggregation | Time-series | Resolution, downsampling, high-cardinality tags |
| Keyword search, ranking, text filtering | Search engine | Index sync latency, result freshness |

This table is a selection guide, **not a mandatory rule**. Many technologies have overlapping capabilities.

### Step 5: Evaluate the Cost of Maintaining Correctness

Does data need to be updated in multiple places? Is reading stale data acceptable? Are there mechanisms to detect and handle duplicate events, partial failures, retries, or replica conflicts?

You should only spread data across multiple systems when the benefits outweigh the costs of development, monitoring, security, backup, recovery, and synchronization. A well-indexed and well-partitioned RDBMS can be the simplest, most reliable choice for an early-stage system.

## 7. Architecture Example: Each Data Type Serves a Purpose

Consider a rapidly growing e-commerce application. A viable architecture could look like this:

~~~text
                     E-commerce Application
                              |
      +-----------------------+-----------------------+
      |                       |                       |
  Orders/Payments         Product catalog        Session/Cart
      |                       |                       |
  Relational DB           Document DB            Key–value
      |
      +---- emit business events -----> Event stream
                                             |
                               +-------------+-------------+
                               |                           |
                        Activity/Telemetry            Search index
                      Wide-column/Time-series         Search engine
~~~

This is an example of **polyglot persistence**: using more than one storage type because different parts of the system have different needs. Depending on complexity, the system can also add a graph database for recommendations or fraud prevention.

Ownership of responsibilities must be clear:

- **Orders/payments**: primary source of truth for transactions. Data must be business-consistent.
- **Catalog**: varied product descriptions, displayed by entity. Inventory can live in a component that guarantees separate atomic updates.
- **Cart**: fast per-user operations; design retention and recovery based on requirements.
- **Interaction logs**: high write volume, primarily queried by user or by time.
- **Search index**: built from source data; can lag slightly behind the primary source.

For example, when a product is renamed: the catalog system updates the source data, then emits an event to refresh the search index. For a brief window, the detail page may show the new name while search results still show the old name. If the business accepts this, asynchronous synchronization is reasonable. If data affects payments or legal constraints, stronger guarantees are needed.

A multi-database architecture is not a goal in itself. Each added system brings connections, monitoring, backups, access control, incident recovery, and procedures for handling partial updates. At small scale, a relational database with JSON columns, caching, and appropriate indexes may fully satisfy the requirements.

## 8. Common Misconceptions About NoSQL

**"NoSQL has no schema."** False. A schema can be enforced at the application layer, via database validators, by collection conventions, or through key structures. Failing to manage schema makes data hard to control and hard to evolve.

**"NoSQL is always faster than SQL."** False. Performance depends on queries, indexes, partitioning, data size, hardware, and configuration. A well-indexed JOIN query can outperform poorly structured data grouping; a key–value store can also slow down due to hot keys.

**"Using NoSQL means accepting inconsistent data."** False. NoSQL systems offer varying guarantee levels, and many support atomic operations or transactions. Specify the exact consistency requirement for each operation.

**"If you need big data, you must switch to NoSQL."** False. Large data volume alone does not dictate the model. Distributed relational systems, data warehouses, and specialized solutions can handle massive datasets.

**"A document database is just a place to dump arbitrary JSON."** Incomplete. Its value lies in how documents are accessed, updated, indexed, and organized as aggregates; flexibility must be managed intentionally.

**"Putting everything into one document avoids JOINs."** Dangerous. Documents can bloat, causing redundant writes, update conflicts, or difficulty handling many-to-many relationships.

**"NoSQL completely replaces relational databases."** False. RDBMS remains a strong choice for many transactional and reporting applications. The goal is choosing a design that fits the requirements, not chasing technology labels.

## 9. Self-Practice Scenarios

### Scenario A: Managing Sensor Measurement History

A factory receives data from 100,000 sensors. Each sensor sends temperature readings every 10 seconds. Operators frequently view a device's temperature chart for the last 24 hours, averaged by minute, and receive alerts when thresholds are exceeded.

**Thinking hints:** This is a time-stamped data stream with continuous writes, typically read by `device_id` and time range. Consider a time-series database or wide-column model, then determine retention, partitioning strategy, and aggregation plan. Real-time alerting rules may require a dedicated event-processing component.

### Scenario B: Ticket Booking System

Customers book the last ticket on a bus trip. Two people click buy almost simultaneously, yet the system must never sell the same seat twice.

**Thinking hints:** The focus is protecting the booking condition under concurrent access, not "whether the data is flexible." Transactions or conditional update mechanisms with proper atomicity are required. A relational DB is often the natural choice; if using NoSQL, you must prove it provides that guarantee.

### Scenario C: Detecting Fraudulent Accounts

The system needs to find accounts indirectly connected via devices, payment cards, and IP addresses within a limit of three relationship hops for risk analysis.

**Thinking hints:** Consider a graph database because the primary query is relationship traversal. Before choosing, determine the number of vertices/edges, traversal direction, update frequency, and how results will be explained. A well-designed relational system can still handle this if relationships and queries are simple enough.

## 10. Conclusion

NoSQL is **a collection of data model and database engine choices** developed to serve access patterns where relational tables are not always the most convenient fit: key-based lookups, flexible documents, distributed events, time-series, search, and multi-hop relationship networks.

Instead of asking "Is SQL or NoSQL better?", ask: **How does the application read and write data? Which invariants must never be violated? Along which dimension must it scale? What costs must the system pay in exchange for speed or flexibility?** Answering those questions is the foundation for choosing the right data model and building reliable systems.
