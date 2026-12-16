# Classifying Data by Shape, Volume, and Lifecycle

> **Chapter:** Problem Analysis  
> **Scope:** Data Oriented Programming (DOP) — analyzing data before choosing models, structures, and processing approaches.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Classify data by **shape**: scalar values, records, homogeneous collections, hierarchical data, relational/graph data, and sparse or dense data.
2. Estimate **cardinality and volume**: whether data is bounded or grows continuously, typical and peak sizes, and uniform vs. skewed distributions.
3. Describe the **data lifecycle**: where data is created, who owns it, when it is read and updated, whether it is mutable or append-only, how long it lives, and how it is retired.
4. Combine all three perspectives to identify access patterns, constraints, and risks before selecting data structures or storage strategies.
5. Explain how data classification affects contracts, transformations, state management, memory layout, and performance.

## 2. Why Classify Data Before Designing?

A requirement like "store sensor state" or "manage objects in a game" is not enough to choose a data structure. Two systems storing floating-point numbers can have vastly different characteristics:

- One device sends a few configuration values, each changing only when an administrator updates it.
- A cluster of devices sends millions of measurements per minute; old data is almost never modified and must be queried by time range.

Both contain floating-point numbers, yet they differ in quantity, write frequency, read pattern, retention period, and tolerance for data loss. Using the same storage and processing approach can cause excessive memory consumption, difficult queries, or missed latency targets.

In Data Oriented Programming, classifying data is an analysis step that answers concrete questions:

- **Shape:** What fields does an element contain? Are elements homogeneous? Are there nested or cross-linked relationships?
- **Volume:** How many elements exist now, how many are expected in the future, and what is the plausible maximum?
- **Lifecycle:** How is data created, read, updated, shared, retained, and disposed of?
- **Access pattern:** Which components read which fields, in what order, and at what frequency?

The three axes—shape, volume, and lifecycle—are relatively independent. You cannot infer lifecycle from shape alone: a list might be a rarely changing configuration list or an ever-growing event stream. Nor can you infer volume from a type name: a collection might hold a handful of elements or billions of elements.

## 3. First Axis: Data Shape

**Data shape** describes how data is logically structured: number of fields, field types, homogeneity, nesting depth, and relationships between elements.

### 3.1. Scalar Values

A scalar is a single value not broken down into subfields within the model under consideration, for example:

- Integer: retry count, status code.
- Float: temperature, coordinate.
- Boolean: whether a device is active.
- String: identifier, name.
- Timestamp: when an event occurred.

A scalar may still need domain rules. For example, temperature is a floating-point number, yet it must not be `NaN` or infinity; retry count is a non-negative integer. Primitive data types alone do not fully describe meaning and invariants.

### 3.2. Structured Records

A record groups meaningful fields together:

```ts
type SensorReading = {
  sensorId: string;
  measuredAt: string;
  temperatureC: number;
  humidityPercent: number;
};
```

A record fits when fields describe a single entity or event together. You must specify which fields are required, which may be missing, units of measurement, default values, and cross-field relationships.

For example, `temperatureC` and `humidityPercent` belong to the same measurement. If they can arrive from two different timestamps, the model should represent two separate events or carry separate timestamps; merging them into a single record without clarifying timing produces data that looks valid but is semantically wrong.

### 3.3. Homogeneous Collections

A homogeneous collection holds multiple elements sharing the same shape and contract:

```ts
type SensorReading = {
  sensorId: string;
  measuredAt: string;
  temperatureC: number;
};

type ReadingBatch = readonly SensorReading[];
```

Examples: lists of measurements, order line items, or particle positions in a simulation. This shape is convenient when applying the same transformation across all elements: filtering, mapping, aggregating, sorting, or batch processing.

However, "same type" does not mean all elements share the same values, magnitude, or valid state. Specify whether ordering is meaningful, whether duplicates are allowed, and which operations must preserve order.

### 3.4. Heterogeneous Collections and Tagged Unions

A heterogeneous collection can hold multiple element variants. For example, an activity stream containing login, payment, and cancellation events:

```ts
type Activity =
  | {
      kind: "login";
      userId: string;
      occurredAt: string;
    }
  | {
      kind: "payment";
      orderId: string;
      amountVnd: number;
      occurredAt: string;
    }
  | {
      kind: "cancellation";
      orderId: string;
      reason: string;
      occurredAt: string;
    };
```

The discriminator field `kind` tells consumers how to interpret the rest of the record. This is a **tagged/discriminated union**. When processing, branch on the event kind and define behavior when encountering new or unsupported variants.

If the data is stored as an array of variant objects, every traversal may need to inspect the type tag. If a task only processes payment events, you can filter or partition them before computing. That decision depends on query frequency, data size, and conversion cost.

### 3.5. Hierarchical / Nested Data

Hierarchical data represents parent–child relationships:

```json
{
  "department": "Engineering",
  "teams": [
    {
      "name": "Platform",
      "members": ["A12", "B34"]
    },
    {
      "name": "Data",
      "members": ["C56"]
    }
  ]
}
```

Nested structures are natural when reading or writing a complete unit such as a JSON document or configuration tree. However, if you need to query members belonging to multiple teams, aggregate across all teams, or update an individual member independently, deep nesting can lead to multi-level traversals or hard-to-control updates.

Consider:

- Maximum depth and the possibility of cycles.
- Whether a child element can belong to multiple parents.
- Whether operations typically act on the entire tree or on a single node.
- Whether concurrent updates to different branches are required.

### 3.6. Relational and Graph Data

When an element links to many other elements, data can be modeled with join tables, adjacency lists, or graph structures.

For example, a social network: users can follow many users and be followed by many users. This is a many-to-many relationship. A simple tree cannot represent this relationship without duplicating data or introducing auxiliary references.

Key questions:

- Is the relationship one-to-one, one-to-many, or many-to-many?
- Are pathfinding or multi-hop neighbor traversals required?
- Are edges directed or undirected? Do they carry weights or attributes?
- Can links change frequently?
- Must references always point to existing elements, or are dangling/deferred references tolerated?

### 3.7. Dense and Sparse Data

- **Dense:** most positions in the domain hold values. For example, an image grid where nearly every pixel is recorded.
- **Sparse:** only a small fraction of positions hold non-default values or links. For example, an interaction matrix where each user interacts with only a tiny fraction of all users.

Using a large array to store sparse data wastes memory on cells holding no useful information. Sparse structures such as lists of index–value pairs, hash tables, or adjacency lists can reduce memory, though sequential or indexed access often requires extra work.

There is no fixed percentage threshold separating dense from sparse. Evaluate domain size, per-value storage cost, index overhead, and query patterns.

### 3.8. Logical Shape Is Not Physical Layout

A `SensorReading[]` type describes a list of records logically. It does not specify whether fields sit contiguously in RAM, objects are individually allocated, or data is stored column-wise.

One logical model can be physically represented in several ways:

- A list of records in application memory.
- Relational tables with keys and indexes.
- Contiguous columns in an analytical format.
- Typed arrays for numeric loops.
- JSON records in a document store.

This is a crucial boundary: shape analysis clarifies structure and meaning; choosing a layout requires additional knowledge of access patterns and platform characteristics.

## 4. Second Axis: Count, Cardinality, and Volume

**Cardinality** usually refers to the number of distinct values or elements in a collection or attribute domain. In system analysis, we also specify dataset element count, relationship count, and byte volume. These quantities are related but not synonymous.

For example:

- There are 10 million measurement records.
- There are only 500 distinct sensor IDs.
- Each record has an average size of 80 bytes.
- Each sensor generates an average of 20,000 records per day.

Record count, sensor count, and record size are three distinct numbers. They cannot be replaced by a vague remark like "big data".

### 4.1. Distinguishing Element Count from Attribute Cardinality

Suppose a transaction table has 5 million rows:

| Attribute | Distinct Values (Example) | Meaning |
| --- | ---: | --- |
| `transactionId` | Nearly 5 million | Almost every row has its own ID |
| `countryCode` | 30 | Number of countries with transactions |
| `status` | 5 | Number of transaction statuses |
| `customerId` | 800 thousand | Number of customers appearing |

Attribute cardinality affects indexing, grouping, compression, and partitioning. For example, grouping by 5 statuses produces few groups; grouping by transaction ID creates nearly one group per row and is usually unhelpful for aggregation.

### 4.2. Bounded vs. Unbounded Data

A dataset can fall into several growth categories:

- **Small bounded:** configurations, status code lists, fixed catalogs.
- **Bounded but growing:** user accounts, orders, registered devices.
- **Growing with time:** logs, events, sensor measurements.
- **Large domain but sparse:** link graphs, interaction matrices, spatial coordinates.
- **Active window:** data retained for the last 24 hours or last 30 days.

For continuously growing data, define policies for partitioning, long-term archiving, deletion/anonymization, compression, aggregation, and late-arriving data. An in-memory array cannot grow indefinitely; a database table likewise needs retention and operational strategies.

### 4.3. Do Not Estimate Averages Alone

During design, inspect at least:

- **Typical:** element count and size under normal conditions.
- **Expected peak:** high load from seasons, campaigns, or peak hours.
- **Burst spikes:** volume arriving in a short interval.
- **Distribution:** uniform, skewed toward a few keys (*skew*), or heavy-tailed with rare values.
- **Growth rate:** new elements per second, day, or month.
- **Read/write ratio:** how many reads occur per update.

For example, a system with 1 million users might receive 40% of its requests from the most active 1% of users. System-wide averages hide hot-key bottlenecks. If all requests for one customer are processed sequentially on the same partition, a hot key can cause congestion even when total load remains within expectations.

### 4.4. Rough Memory Estimation

An initial estimate:

\[
\text{Raw size} \approx
\text{element count} \times \text{average size per element}
\]

With 2 million records, each containing numeric data and an identifier averaging 64 raw bytes:

\[
2.000.000 \times 64 = 128.000.000 \text{ bytes}
\]

That is roughly 128 MB in decimal units, before counting padding, pointers, metadata, indexes, replicas, buffers, and runtime management overhead. Actual memory usage can be significantly higher, especially for objects with many small allocations.

For data streams, estimate raw throughput:

\[
\text{Bytes/second} \approx
\text{events/second} \times \text{bytes/event}
\]

For example, 10,000 events/second averaging 200 bytes/event equals about 2 MB/second of raw data. Multiplied by retention period, replication factor, and overhead, required capacity grows quickly. This is a rough calculation to raise questions and establish budgets—not a substitute for measurement.

### 4.5. Volume Shapes Limits and Strategies

Small, bounded volumes can use simple lists, load everything into memory, and validate directly. Large or continuously growing data may require:

- Pagination instead of loading everything at once.
- Streaming or batch processing.
- Indexes or partitioning by key/time.
- Sparse structures for large domains with few populated entries.
- Input size limits and protection against abnormal data growth.
- Backpressure policies when production rate exceeds consumption rate.

Volume alone does not dictate a single structure. One million elements read sequentially differ from one million elements looked up randomly; the same volume under different access patterns may call for different organizations.

## 5. Third Axis: Data Lifecycle

The **data lifecycle** describes the journey of data from creation through retention, transformation, sharing, long-term archiving, and eventual deletion or replacement.

A useful lifecycle description answers: who creates the data, who owns it, who may read/write it, how it changes, whether old versions must be kept, and what ends its lifecycle.

### 5.1. Immutable, Mutable, and Append-Only Data

| Lifecycle Type | Characteristics | Example | Common Handling |
| --- | --- | --- | --- |
| **Immutable after creation** | Published values are never modified | Finalized invoice records, config versions | Create a new version on change; link to prior versions if needed |
| **Mutable** | One or more fields update over time | Shopping cart state, current position | Define owner, update rules, and synchronization |
| **Append-only** | New records are appended; old ones are not edited in normal flow | Audit logs, payment events | Append new events; fix errors via compensating events or adjustment workflows |
| **Ephemeral** | Exists only during a task or short window | Request buffers, intermediate results | Bound capacity, expire, or release after use |
| **Derived** | Computed from other sources, reproducible by rules | Daily revenue totals, cached results | Identify source, computation timing, and refresh strategy |

These categories are not strictly mutually exclusive. An event can be both immutable and append-only; an aggregated summary can be derived data yet retained long-term for queries.

### 5.2. Source of Truth and Derived Data

A **source of truth** is the authoritative location or record defining official state. Derived data is computed from that source to speed up queries or serve another purpose.

For instance, total paid orders for a day can be computed from payment events. If you store this total as a counter, you must know:

- Which events are counted, and how duplicate events are handled?
- When an event arrives late or is canceled, how is the counter adjusted?
- Can the counter be rebuilt from the raw source data?
- Is the result immediately consistent or eventually updated?

Without a clearly defined source of truth, multiple copies of state can contradict one another, leaving no clear place to fix discrepancies.

### 5.3. Ownership and Mutation Rights

A critical part of the lifecycle is defining which component is allowed to modify data.

- A module may own state and expose public update functions.
- Other modules receive only immutable snapshots or query results.
- A queue may transfer message ownership to a consumer upon receipt.
- A buffer may belong exclusively to one worker during processing.

Clear ownership prevents two components from mutating the same structure without synchronization rules. It also clarifies when data can be freed, reused, or overwritten.

In languages with type-level ownership support, the compiler can enforce certain rules. In other environments, API conventions, copying, read-only references, locks, or corresponding synchronization mechanisms are needed.

### 5.4. Read/Write Frequency and Lifespan

Lifecycle is more than "mutable or not". Describe:

- Is data created once or continuously?
- Is it read-heavy, write-rare, or continuously written?
- Are updates done in-place or by creating new versions?
- Must readers see the latest state, or is slightly stale data acceptable?
- Must the history of every change be preserved?
- Does data live for milliseconds, hours, years, or per legal/business requirements?

For instance, a cache may be read millions of times while living only a few minutes; audit data may be read rarely yet retained for years. High read frequency does not imply frequent updates.

### 5.5. Event Lifecycle vs. Current State

An **event** records what happened at a point in time: `PaymentAuthorized`, `OrderShipped`, `SensorMeasured`. A **state** describes the current situation: an order is in transit, or a sensor's current temperature.

These two views serve different purposes:

- Event logs preserve history and support auditing, replay, or analytics.
- Current-state records enable fast lookups of the latest situation.
- A system can maintain current state by applying events in an appropriate order.

If storing both, define how to recover if the state projection breaks, how to handle duplicate events, arrival order differing from occurrence order, and late-arriving events. Not every application needs Event Sourcing; use it only when the benefits of history and replay justify operational cost.

### 5.6. End of Lifecycle: Archiving, Retention, and Deletion

For each data category, define:

- Retention period and expiration conditions.
- Whether data is moved to cold storage, aggregated, or anonymized after a cutoff.
- When deleting an entity, how related data, replicas, caches, and indexes are handled.
- Whether audit evidence or history must be kept for business or regulatory needs.
- How long deleted data remains recoverable from backups.

Deleting a record from the primary table does not necessarily remove it from logs, replicas, caches, or analytics systems. The lifecycle must cover every place the data passes through.

## 6. Combining the Three Axes to Describe a Data Type

Avoid documenting data merely by type names like "number array" or "order object". A solid description combines shape, volume, lifecycle, and access patterns.

| Data Type | Shape | Volume | Lifecycle | Notable Access Pattern |
| --- | --- | --- | --- | --- |
| Service configuration | Small, versioned record | Small, bounded | Read-heavy, changes on deploy/admin action | Read whole record or look up by key |
| Order line items | Homogeneous records within an order | Small to moderate per order | Created at checkout; usually stable once finalized | Read/write per order; sum across lines |
| Sensor measurements | Homogeneous event records | Continuously growing, partitioned by time/device | Append-only; retained per policy | Continuous writes; queried by device and time range |
| Simulation position state | Multiple numeric components | Can be very large, usually bounded per session | Continuously updated, lives for simulation session | Bulk scans of fields every frame |
| Follow relationships | Graph or adjacency list | Large user domain, varying edge count per node | Frequent edge additions/removals | Neighbor lookups, multi-hop traversals |
| Audit logs | Multi-variant events | Continuously growing | Append-only, long retention | Sequential writes; queried by time/entity |

The table shows that a single system typically holds multiple data groups. There is no need to force all data into one storage model or one update rule.

## 7. Case Study: Sensor Monitoring System

A system receives temperature and humidity measurements from many sensors. Instead of starting with "SQL or NoSQL?", we analyze the data first.

### 7.1. Defining Shape

Each measurement is a homogeneous event:

```ts
type Measurement = Readonly<{
  deviceId: string;
  measuredAt: number;
  temperatureC: number;
  humidityPercent: number;
}>;
```

Rules to publish:

- `deviceId` is non-empty and must reference a registered or authorized device.
- `measuredAt` is a timestamp following a unified convention, e.g., Unix epoch milliseconds.
- Temperature and humidity must be finite numbers.
- Humidity lies within 0–100%.
- Decide whether duplicate or late-arriving records are accepted.

The `Measurement[]` array is the logical shape for a batch. Over the network, it may be JSON; for analytical storage, it may be converted into columns.

### 7.2. Estimating Volume

Suppose there are 4,000 sensors, each sending one measurement every 10 seconds:

\[
4.000 \div 10 = 400 \text{ events/second}
\]

In one day:

\[
400 \times 86.400 = 34.560.000 \text{ events/day}
\]

If the average raw size is 100 bytes, daily raw volume is approximately 3.456 GB in decimal units. This excludes indexes, replicas, metadata, compression, and overhead. If reporting frequency doubles, event count and raw volume double as well.

Also plan for burst spikes: devices lose connectivity and backfill thousands of buffered records at once. The 400 events/second average does not capture peak load during reconnection.

### 7.3. Describing Lifecycle

- **Creation source:** sensor devices.
- **Ingestion point:** gateway or API authenticating devices and validating data.
- **Nature:** measurements are events; append-only in normal flow.
- **Queries:** retrieve data by device and time range; compute per-minute/per-hour averages.
- **Retention:** raw data kept for a defined window; aggregated data may be kept longer.
- **Derived data:** average temperatures, extreme values, threshold alerts.
- **Late data:** define the window during which aggregated results may be updated.

### 7.4. Choosing Task-Appropriate Processing

A pipeline could look like:

```mermaid
flowchart TD
    A["Devices send measurements"] --> B["Authenticate and validate contract"]
    B --> C["Normalize timestamps and units"]
    C --> D["Write events in batches"]
    D --> E["Aggregate by device / time range"]
    E --> F["Store derived results"]
    D --> G["Time-series raw data store"]
```

Several design decisions follow:

- Data arrives in batches, so the API needs batch size limits and backpressure.
- Time-range queries suggest partitioning or indexing by timestamp and device.
- Append-only events preserve clear history; aggregates can be recomputed while raw sources remain.
- If aggregated records must update when late events arrive, processing rules must specify the window and recomputation method.
- There is no need to load months of history into RAM just to display the most recent hours.

## 8. From Data Classification to Structures and Processing Strategies

Classification does not automatically pick a structure, but it narrows the choices.

| Observed Characteristic | Structures/Strategies to Consider | Questions to Verify |
| --- | --- | --- |
| Few elements, sequential iteration | Simple array or list | Are key lookups needed? |
| Frequent lookups by unique key | Map/hash table or index | Are keys stable, evenly distributed, and unique? |
| Membership check only (present/absent) | Set or bitmap | Is the key domain small enough for a bitmap to be efficient? |
| Dense numeric data, sequential processing | Contiguous arrays, typed arrays, SoA | Which fields are read together? |
| Sparse data over a very large domain | Index–value pairs, sparse set, adjacency list | Is index overhead lower than the saved memory? |
| Time-ordered writes, windowed reads | Time partitioning, append log, stream processing | How must late events and expiration be handled? |
| Change history required | Event log or versioning | Are state replay and auditing required? |
| Repeated tasks over entities sharing components | Batch processing; possibly consider ECS | What are the component query and dynamic update costs? |

### 8.1. Tying Data Structures to Operations

Do not pick a structure just because its domain name sounds fitting. Describe the primary operations:

- **Full traversal:** needs sequential order and contiguous data.
- **Key lookup:** needs an index, hash table, or search structure.
- **Frequent insertions/deletions:** examine update cost and reference stability.
- **Head/tail access:** a queue or deque may fit.
- **Multi-hop relational queries:** graph structures and edge indexes may be required.
- **Columnar aggregation:** column-oriented layout can reduce data read.
- **Recent-window traversal:** a *ring buffer* can bound memory when old history is no longer needed.

A structure that is fast for one operation may be slow for another. Identify the representative operation set and their relative weights.

### 8.2. Connecting to AoS, SoA, ECS, Batch, and SIMD

When data has many homogeneous elements processed in loops:

- **AoS** (Array of Structures) may suit operations using many fields of the same element.
- **SoA** (Structure of Arrays) may suit tasks scanning a few fields across many elements.
- **ECS** helps when the system has many entities with changing component sets and systems processing component groups.
- **Batch processing** reduces orchestration overhead and encourages sequential access.
- **SIMD** can process multiple elements in one instruction if data, algorithm, compiler, and hardware permit.

The three classification axes generate hypotheses: homogeneous, high-volume data that is repeatedly scanned with a session-scoped lifecycle is a candidate for contiguous arrays or SoA. Still, measure real performance and include conversion, update, synchronization, and maintenance costs.

## 9. Data Description Template for a Problem

When receiving a new requirement, write a short profile for each data group. The following fields work well in design documents:

| Description Field | Questions to Answer |
| --- | --- |
| Name and meaning | What concept or event does the data represent? |
| Shape | Scalar, record, collection, nested, graph, sparse, or dense? |
| Contract | What are required fields, types, units, value domains, and invariants? |
| Cardinality | How many elements? How many distinct keys? |
| Volume | Typical size, maximum, growth rate, and burst peaks? |
| Creation source | User, service, device, or internal computation? |
| Owner | Which component holds update and release authority? |
| Lifecycle | Immutable, mutable, append-only, ephemeral, or derived? |
| Access | Who reads/writes, which fields, in what order, at what frequency? |
| Retention | Kept how long, deleted/anonymized/migrated under what conditions? |
| Correctness | How are duplicates, late arrival, missing fields, out-of-order data, and errors handled? |
| Performance | Latency, throughput, memory, and allocation budgets? |

Example short profile:

```text
Name: Measurement
Meaning: A single sensor measurement emitted at a point in time
Shape: Homogeneous record
Cardinality: ~34.56 million records/day
Volume: Grows over time; backfill spikes when devices reconnect
Lifecycle: Append-only in raw data store; aggregates are derived data
Access: Batch writes; reads by deviceId and time range
Invariants: Consistent units, valid timestamp, humidity from 0 to 100
Retention: Raw data per retention window; aggregates kept longer
Risks: Duplicates, late arrival, burst spikes, and device clock skew
```

This profile helps teams align on assumptions before picking technologies. When assumptions shift, you can update them deliberately and assess the impact on contracts, storage, transformations, and operations.

## 10. Common Mistakes

| Mistake | Why It Causes Problems | How to Fix |
| --- | --- | --- |
| Describing data only by language types | Types omit units, bounds, counts, and lifecycles | Document contracts and invariants alongside operational traits |
| Calling every collection a "list" | Ignores uniqueness, ordering, relationships, and distribution | Identify needed operations: list, set, map, graph, or sequence |
| Estimating only with average element counts | Misses burst peaks, hot keys, and clustered arrivals | Measure percentiles, peak load, and distribution by key/time |
| Keeping all data forever | Storage size, cost, and data risk grow unchecked | Define retention limits, storage tiers, and deletion workflows |
| Directly mutating every copy of state | Easily creates conflicting states | Define source of truth and update ownership |
| Using sparse structures for every collection | Indexing and lookup may cost more than saved memory | Compare density, domain size, and access patterns |
| Switching to SoA/ECS before understanding workload | Adds complexity and conversion cost without guaranteed speedup | Profile real tasks and optimize proven bottlenecks |
| Conflating events with current state | Loses history or leaves state reconstruction unclear | Clarify history needs, current state, and synchronization rules |

## 11. Self-Check Exercises

### Exercise 1 — Three-Axis Classification

A delivery tracking app stores vehicle locations, trip statuses, and delivery events. Describe the shape, volume, and lifecycle for each data group. Which group grows continuously? Which group needs the latest state?

### Exercise 2 — Identifying Cardinality

A table has 20 million records containing `eventId`, `deviceId`, `eventType`, and `region`. The distinct value counts are 20 million, 2,000, 8, and 12 respectively. Which attribute has the highest/lowest cardinality? What does this suggest for grouping or indexing?

### Exercise 3 — Choosing for Sparse Data

A grid map measures 100,000 × 100,000 cells, yet only 0.01% of cells contain objects. Name two representations worth considering. What else must you know about access operations before choosing?

### Exercise 4 — Lifecycle Analysis

An order has a current status and a history of status transitions. Identify the source of truth, which data can be append-only, which data is derived, and how to handle a status-transition event that arrives late or duplicated.

### Exercise 5 — Volume Estimation

A service receives 2,500 events/second, averaging 240 bytes each. Estimate raw data volume in one hour and one day using decimal units. List at least three overhead items to add when planning storage.

<details>
<summary>Answer Hints</summary>

- **Exercise 1:** Vehicle location can be a mutable state record, bounded by active vehicles and updated continuously; trip status is a record with valid states transitioning on events; delivery events are append-only records growing over time. Location requires latest state; event history is retained per policy.
- **Exercise 2:** `eventId` has the highest cardinality (20 million); `eventType` has the lowest (8). Grouping by event type yields few groups; indexing should consider selectivity, query frequency, and update cost—not cardinality alone.
- **Exercise 3:** You can use a dense matrix or store a list of coordinate–object pairs / hash table. You need to know whether arbitrary single-cell lookups are frequent, whether full-grid scans occur, how density changes, and whether range queries are needed.
- **Exercise 4:** Transition history can be an append-only log; current status can be a derived projection or a record updated by rules. Use unique event IDs to detect duplicates; define ordering by version or business timestamp and a recomputation policy for late arrivals.
- **Exercise 5:** Per second: 600,000 bytes. Per hour: 2.16 GB. Per day: 51.84 GB of raw data. Add overhead for indexes, metadata, replicas, logs, buffers, compression/decompression, and derived data.

</details>

## 12. Key Terms to Remember

- **Data shape:** logical structure, fields, and relationships among elements.
- **Cardinality:** the number of distinct elements or distinct values in the set under consideration; always specify what set is being measured.
- **Data volume:** quantity of data measured by element count, bytes, generation rate, or retention duration.
- **Dense data:** most positions in the domain hold values.
- **Sparse data:** only a small fraction of positions hold values or links.
- **Lifecycle:** the journey of creating, using, updating, retaining, and retiring data.
- **Immutable:** created values are never edited; changes are represented by new values or versions.
- **Mutable:** data is updated in place during its lifecycle.
- **Append-only:** new entries are appended without modifying old entries in normal flow.
- **Source of truth:** the authoritative data source defining official values/state.
- **Derived data:** data computed from one or more other sources.
- **Ownership:** responsibility and authority over reading, updating, sharing, or releasing data.
- **Access pattern:** how data is read/written by key, order, range, and frequency.
- **Skew:** load or count concentrated in a subset of keys/groups rather than evenly distributed.

When analyzing a problem from a data perspective, describe **what shape the data has, how much of it exists, and how it lives** before deciding how to store or process it. Combining those three axes with access patterns helps select suitable contracts, structures, and transformations while pointing out where performance measurement and strict state management are needed.
