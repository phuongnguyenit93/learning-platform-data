# Distinguishing Logical Data, Index Structures, and Physical Storage Formats

When working with NoSQL, developers often see a JSON document, a key–value pair, or a row with columns and easily assume that is how the database stores data on disk. In reality, **what the application sees** differs from **the structures used for fast lookup**, and also differs from **how the storage engine encodes, writes, compresses, and recovers data**.

Three layers must be distinguished:

1. **Logical data:** the entities, attributes, relationships, keys, states, and invariants defined by the business domain.
2. **Index/access structures:** auxiliary mappings or structures that speed up queries by key, range, array member, keyword, location, vector, or relationship.
3. **Physical storage formats:** bytes, record encoding, pages, blocks, files, segments, SSTables, journals, caches, compression, and recovery mechanisms managed by the storage engine.

Because this topic sits in the **Storage and Durability** chapter, we must also ask: when an API returns success, how durable is the data, can an index replace the source of truth, does deleting a document immediately erase every byte in backups, and why is replication not synonymous with backup?

This article uses MongoDB, Cassandra/ScyllaDB, Redis, Lucene-based search engines, and DynamoDB as illustrations. Actual behavior depends on **the product, version, topology, storage engine, and configuration**. Do not infer physical implementation details of a managed service if the provider's documentation does not publish them.

## 1. Looking at the Same Product Across Three Layers

Suppose an e-commerce application manages a product:

~~~json
{
  "_id": "p100",
  "tenantId": "t01",
  "sku": "MOUSE-01",
  "name": "Wireless Mouse",
  "status": "ACTIVE",
  "priceMinor": 2999,
  "currency": "USD",
  "tags": ["wireless", "mouse"],
  "attributes": {
    "color": "black",
    "warrantyMonths": 24
  }
}
~~~

| Layer | Question | Illustration |
|---|---|---|
| Logical data | Which product, what do fields mean, which invariants must hold? | Product `p100`, price 2,999 minor units, belonging to tenant `t01` |
| Index | Which search keys lead to the product? | `(tenantId,sku) -> p100`; tag `wireless -> p100` |
| Physical | Where do the bytes reside and how are they recovered? | BSON/binary encoding, index pages, journal, cache, compressed files |

The application might call:

~~~javascript
db.products.find({
  tenantId: "t01",
  status: "ACTIVE",
  tags: "wireless"
});
~~~

The logical result must remain unchanged even if the database adds or switches indexes, or if the storage engine rewrites files during compaction. Conversely, changing the physical encoding must never silently turn the price from 29.99 USD into 2999 USD. That is the boundary between the **business contract** and **implementation details**.

## 2. Conceptual Diagram from Application to Storage Media

~~~mermaid
flowchart TD
    A["API: Product, Order, Event"] --> B["Logical model and query"]
    B --> C["Query planner / access path"]
    C --> D["Indexes: tree, hash, postings, LSM"]
    C --> E["Record or projection to read"]
    D --> F["Storage engine"]
    E --> F
    F --> G["Cache, page, block, file, segment"]
    F --> H["Journal / WAL / commit log"]
    G --> I["Disk / managed storage"]
    H --> I
    F --> J["Replication and recovery"]
~~~

This diagram illustrates possible components and **does not guarantee the execution order of every engine**. Some systems store records in trees, some use memtables/SSTables, some keep state primarily in RAM and write snapshots/AOF, and some managed services hide the entire byte layout. Different engines can optimize the same logical query through completely different paths.

A key point: **indexes and primary data may belong to the same storage engine while serving different roles**. If an index is lost, it can be rebuilt from the authoritative source; if the source is lost, you cannot automatically recover the full data from the index alone.

## 3. Logical Data Is More Than a JSON Document

The logical model answers: *what entities does the application have, what do the fields mean, and what are the valid states?*

| NoSQL model | Logical unit | Example |
|---|---|---|
| Key–value | Key, value, optional expiry | `session:u42 -> {...}` |
| Document | Document with ID, nested fields, arrays | `Product {_id,variants[]}` |
| Wide-column | Partition key, clustering columns, column values | `events_by_device(deviceId,time)` |
| Graph | Vertices, edges, properties, direction | `Account -[:USES]-> Device` |
| Time-series | Tags, timestamp, measurement | `temperature(device,t,value)` |
| Search | Document, text fields, and search contract | `name,description,category` |
| Vector | Embedding, similarity metric, and metadata | `embedding[768],tenantId` |

Examples:

- `priceMinor=2999` only has the right meaning when you know the minor unit and `currency`.
- `status="DELETED"` may represent a soft delete, not necessarily physical record deletion.
- `expiresAt` defines business expiration; TTL cleanup may run with a delay.
- `tenantId` defines data scope; an index on tenant does not replace authorization.
- An array `variants[]` may have a "two conditions on the same element" rule, which differs from two conditions satisfied by any two separate elements.

Even when a database accepts flexible schemas, the application still has a **logical schema**: field names, types, semantics, constraints, and data lifecycle.

## 4. Logical Model, Index, and Physical Layout Are Three Separate Decisions

A Product may need three access paths:

1. Fetch details by `_id`.
2. Filter by `tenantId + status + tag`.
3. Search by keywords in name/description.

A design might keep the **Product document as the canonical source**, create compound/multikey indexes for filtering, and synchronize a search projection with an inverted index for full-text search. The storage engine determines pages, caches, journals, compression, and how data is stored according to configuration.

~~~text
Business requirements
    ↓
Logical model / invariants / schema
    ↓
Access patterns / indexes / projections
    ↓
Storage engine, RAM, files, logs
    ↓
Measure correctness, latency, durability, and cost
~~~

A query that returns the right data without an appropriate index can still be slow. A very fast index cannot fix a broken business invariant. A durable storage engine does not automatically ensure a search projection sees changes immediately.

## 5. Serialization Is Not the Whole Physical Format

The application sends:

~~~json
{"_id":"p100","priceMinor":2999,"status":"ACTIVE"}
~~~

This is JSON representing the data. However, JSON sent over the network or shown when debugging does not mean the file on disk literally contains that exact JSON string.

| Representation layer | Purpose | Examples |
|---|---|---|
| API/driver serialization | Data exchange | JSON, BSON, Protobuf, RESP |
| Record encoding | Engine-specific encoding of values/metadata | BSON, binary row/value encoding |
| Physical storage | Organization of files, pages, segments, and logs | B-tree pages, SSTables, RDB/AOF, Lucene segments |

MongoDB uses BSON for documents, but WiredTiger files are not "one JSON file per document." Redis stores key–value data using memory-optimized structures and can persist via RDB/AOF. Cassandra uses memtables/commit logs/SSTables. A search engine can break a JSON document into postings, stored fields, and doc values.

**JSON size is not RAM or disk size.** Actual bytes used can differ due to numeric types, metadata, compression, padding/fragmentation, index entries, caches, replicas, and snapshots. When comparing sizes, always state which layer you are measuring.

## 6. A Logical Index Maps Search Keys to Records

An index on `tenantId,sku` can be visualized as:

~~~text
("t01","MOUSE-01") -> p100
("t01","KB-01")    -> p101
("t02","MOUSE-01") -> p202
~~~

At the implementation layer, the index value may point to a record ID, primary key, segment position, or another structure; **not every index points to a fixed byte offset on disk**. Indexes help with:

- Exact-key lookups.
- Range queries and ordered scans.
- Membership in arrays/sets.
- Full-text search via terms/postings.
- Specialized geospatial, graph, or vector search.

Secondary indexes usually store only the indexed fields and reference information; when returning fields not present in the index, the engine may **FETCH the underlying record**. A query is covered by an index when the required predicates and projection satisfy the engine's capabilities.

A unique index can enforce uniqueness within its corresponding scope, but it cannot by itself enforce conditions such as "non-negative inventory" or "a Reservation can only be confirmed once." Those require conditional writes or transactions at the logical layer.

## 7. B-tree/B+tree: Ordered Structures

The B-tree/B+tree family and balanced variants keep keys in order, typically through multi-way nodes/pages. You can picture it as:

~~~text
                [30 | 60]
               /    |     \
          [10,20] [40,50] [70,80]
~~~

This diagram only illustrates ordering, not the exact byte layout or node types of a specific engine.

Ordered structures are useful for:

- Equality: `sku="MOUSE-01"`.
- Range: `priceMinor BETWEEN 2000 AND 5000`.
- Sorting and pagination when key order aligns.
- Seeking to a cursor position and scanning forward.

An engine may use tree structures for both primary records and secondary indexes, yet the two structures serve different roles. A query via a secondary index may require an extra step to read the record. Updating an indexed field requires maintaining the index, making writes more expensive even while reads become faster.

Do not assume "B-tree" means every JSON document always sits contiguously in order on SSD: caching, page splits, record identifiers, compression, and file management make the physical story more complex.

## 8. Hash Indexes and Hash Lookups

A hash structure uses the hashed value of a key to locate a bucket/entry:

~~~text
hash("session:u42") -> entry -> session value
hash("session:u43") -> entry -> session value
~~~

This fits **exact-key lookups**. A standard hash table does not maintain key order, so it does not natively support range queries or sorting like an ordered tree. Redis and many key–value systems may use hash structures in RAM while using **different persistence mechanisms** on disk.

A very fast `GET` operation does not prove the value has been written durably, that the key lives in a separate file, or that range scans can be optimized. "In-RAM lookup structure" and "durable storage format" are two distinct layers.

## 9. Inverted Index: Storing Term-to-Document Relationships

For searchable data:

~~~text
p100: "wireless mouse"
p101: "wireless keyboard"
p102: "gaming mouse"

Postings:
  wireless -> {p100,p101}
  mouse    -> {p100,p102}
  keyboard -> {p101}
  gaming   -> {p102}
~~~

A query `wireless AND mouse` can intersect posting lists and then rank results. A real search engine also stores positions, term statistics, doc values, stored fields, and other codec/index structures.

**An inverted index does not by default contain enough of the source document for business recovery.** If the index is deleted while the Product source remains, it can be rebuilt. If the Product source is lost and only postings remain, fields like price, status, or notes may be gone. Some search systems allow storing `_source`/stored fields, but you must verify the configuration, contents, and limits before treating them as a recovery source.

## 10. Multikey Index: One Logical Record Creates Multiple Index Entries

Document:

~~~json
{"_id":"p100","tags":["wireless","mouse","bluetooth"]}
~~~

An index on `tags` in MongoDB can become **multikey**, because one document contributes index keys for each array element:

~~~text
bluetooth -> p100
mouse     -> p100
wireless  -> p100
~~~

Query:

~~~javascript
db.products.createIndex({ tenantId: 1, tags: 1 });

db.products.find({
  tenantId: "t01",
  tags: "wireless"
});
~~~

Such an index speeds up membership lookups, but increases the number of index entries and the cost of adding/removing elements. With arrays of objects, an index does not replace query semantics: if you need **the same variant** to be black and have `stock >= 3`, use `$elemMatch`, not two independent dotted conditions that could match two different elements.

This is a clear example: one logical document can generate many entries at the index layer, and each entry has its own physical storage representation managed by the engine.

## 11. LSM-Tree: Data Written Across Multiple Layers

Another family of storage engines uses a **Log-Structured Merge-tree (LSM-tree)** approach or variant. Instead of immediately forcing in-place updates inside a data file, the typical flow is:

1. Receive a mutation and write recovery information according to the **commit log/WAL** policy.
2. Apply the change to an in-RAM structure such as a **memtable**.
3. When conditions are met, flush the memtable into an ordered and usually immutable file, such as an **SSTable**.
4. On read, combine data from the memtable and relevant SSTables according to version/timestamp rules.
5. **Compaction** merges files/versions and reclaims unneeded data according to policy.

~~~text
             WRITE
               |
        Commit log / WAL
               |
            Memtable
               |
             FLUSH
               v
       Immutable SSTables
          /    |    \
         L0   L1    L2       (illustration only)
               |
           COMPACTION
               |
       Merged / rewritten files
~~~

Not every LSM engine organizes levels by the same rules. There are size-tiered, leveled, universal, and other strategies. **The exact ordering of log, memtable, flush, and ACK is a product-contract detail**, not a universal standard you can infer from the diagram.

### 11.1. One Key Can Still Have Multiple Physical Versions

Suppose:

~~~text
T1: product:p100.status = ACTIVE
T2: product:p100.status = INACTIVE
T3: DELETE product:p100
~~~

At a given moment, the old version, new version, and deletion marker may reside across different SSTables/memtables. Readers must resolve the valid **logical** result by version/timestamp, while older physical files may persist until compaction and retention allow cleanup.

This explains why a successful `UPDATE` or `DELETE` does not mean old bytes were immediately overwritten in place.

## 12. Page, Block, Segment, SSTable, and File Are Physical Concepts

| Unit/structure | Typical role | Not synonymous with |
|---|---|---|
| **Page** | Unit of tree management, caching, or I/O | A single document |
| **Block** | Engine unit of compression/encryption/read-write | A JSON response |
| **Segment** | A generation of data/index, usually nearly immutable | A tenant |
| **SSTable** | Sorted/immutable file belonging to an LSM engine | A single CQL table |
| **Data file** | Engine pages/records/metadata | A JSON file you can edit by hand |
| **Index file** | Keys/pointers/postings or auxiliary structures | The entire original dataset |
| **Log/journal** | Recovery data governed by policy | Long-term backup |
| **Manifest/metadata** | Describes files, schema/engine state | Business records |

A large document may span multiple storage units depending on the engine; many small documents may share a single page or block. Compression makes disk byte counts differ from logical sizes; temporary files during compaction/merging also cause transient disk usage spikes.

Storage engine files must never be edited manually. Always use the appropriate APIs, backup/restore tools, and operational procedures to avoid corrupting metadata and index/data consistency.

## 13. What Do WAL, Journal, and Commit Log Protect?

A core question of the **Storage and Durability** chapter is: *if the application has already received a write success response, but data pages have not been flushed yet, will a power loss lose that write?*

A common technique is **write-ahead logging**: the engine records the information needed for crash recovery in a log under ordering and sync rules. On restart, the system can replay changes that were durably logged according to its contract.

~~~text
API sends write
   |
Validate / conditional update / transaction
   |
Modify RAM state, write recovery log
   |
ACK point per write concern / sync policy
   |
Data pages/SSTables flushed or checkpointed later
   |
Old logs pruned per retention/checkpoint
~~~

This is a conceptual diagram. **Not every ACK waits for fsync**; some configurations ACK before the log is truly durable on storage capable of surviving power loss. You must check product documentation, write concern, replica policy, and storage device guarantees.

### 13.1. A WAL Is Not a Business Event Log

| WAL/journal | Event sourcing / business event log |
|---|---|
| Primary goal: storage engine crash recovery | Goal: replay business changes/projections |
| Format managed by the engine | Event schema such as `OrderCreated`, `PaymentCaptured` |
| Retention often tied to checkpoints/compaction | Retention driven by business requirements |
| May record physical/logical mutations | Records what happened in the business domain |
| Not by itself a long-term audit source | Can serve as the canonical source when architecture specifies |

A WAL does not replace backups; a Kafka topic carrying business events does not automatically protect all database pages, indexes, and log state.

## 14. Flush, Checkpoint, Fsync, and Compaction Are Different

- **Cache/buffer:** holds data/index pages or records in RAM.
- **Flush:** moves data from an in-memory structure/buffer to a lower storage tier.
- **Checkpoint:** records/marks an engine state from which consistent recovery can proceed per implementation.
- **fsync or durable sync:** requests synchronizing writes down to a storage layer with corresponding guarantees; the actual outcome also depends on the OS, hardware, and cloud provider.
- **Compaction:** merges/rewrites files or segments, cleans up eligible old versions/tombstones, and optimizes layout.
- **Index rebuild:** reconstructs index structures from the authoritative data source through an operational process.

A flush can happen before or after another compaction stage; compaction continues long after the API has ACKed. Never equate "flushed" with "durable across every failure." Always clarify which layer was flushed to, whether data/logs were synced, which replicas acknowledged, and whether the failure model is process loss, node loss, zone loss, or region loss.

## 15. MongoDB: BSON Documents, Indexes, and WiredTiger

Applications see documents through the MongoDB driver. With the **WiredTiger** storage engine, data and indexes are managed via tree/page structures, cache, journal/checkpoints, and configured compression.

Example:

~~~javascript
db.products.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "uq_tenant_sku" }
);

db.products.find({
  tenantId: "t01",
  sku: "MOUSE-01"
}).explain("executionStats");
~~~

A plan may use `IXSCAN` to find record references and then `FETCH` the main document. For queries eligible for a **covered index**, the engine can return fields without fetching the full document, though not every indexed query is covered.

MongoDB does not store each document as a separate JSON file. Record encoding, files/pages, compression, and the journal belong to the storage engine, not the JSON API contract.

### 15.1. Durability Level of an ACK

In a replica set, write concerns such as `w:1` or `w:"majority"` together with the journaling option `j` and related settings govern when a write is acknowledged. Avoid saying:

- "If the primary ACKed, the write can never be lost on failover."
- "Majority ACK means every replica already has the record."
- "Enabling the journal means every write survives every kind of zone outage."

Actual guarantees depend on the combination of write concern, journaling, majority settings, topology, and failure model. Read the documentation for your exact version and run recovery tests aligned with your RPO target.

## 16. Cassandra/ScyllaDB: Logical Partitions and Physical SSTables

A CQL table:

~~~sql
CREATE TABLE events_by_device_day (
    device_id text,
    day date,
    occurred_at timestamp,
    event_id uuid,
    metric_value double,
    PRIMARY KEY ((device_id, day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

Logical meaning: each partition holds a device's events for one day; clustering columns support time-ordered reads within the partition. Query:

~~~sql
SELECT occurred_at, event_id, metric_value
FROM events_by_device_day
WHERE device_id = 'd42'
  AND day = '2026-11-14'
LIMIT 20;
~~~

The physical path typically involves the commit log, memtables, SSTables, caches, compaction, and auxiliary structures. A CQL row does not mean one row lives in a separate file.

~~~text
Mutation -> Commit log + Memtable -> Flush -> SSTables
                  |                             |
                  +----------- Read ------------+
                                                |
                                           Compaction
~~~

The partition key locates data according to the cluster's distribution model, but **one partition does not mean one SSTable**. Many partitions can share one file; one partition can span multiple SSTables before compaction.

### 16.1. Bloom Filters Are Not a Data Source

Some LSM engines use **Bloom filters** to avoid reading files that do not contain a key. A Bloom filter can have false positives ("might contain" when absent); a valid Bloom filter must not produce false negatives for keys it was built to represent.

It is a **read-acceleration auxiliary structure**, not a source containing enough data to reconstruct a row. Tuning Bloom filter memory/I/O should be guided by workload and metrics, not simply toggling a feature.

### 16.2. Secondary Indexes and Storage Engines Cannot Be Inferred from SQL

Cassandra/ScyllaDB provide different secondary index mechanisms depending on product and version. Do not assume "`CREATE INDEX` means a B-tree just like MongoDB" or "having an index makes every query on any column fast." Partitioning, index type, filter predicates, and compaction determine actual cost.

## 17. Redis: Key–Value Logic, RAM Encoding, and RDB/AOF

Redis provides logical data types:

~~~redis
SET session:u42 "{\"state\":\"ACTIVE\"}" EX 600
HSET product:p100 name "Wireless Mouse" status "ACTIVE"
SADD tag:wireless p100 p101
ZADD leaderboard 100 u42
~~~

In RAM, Redis uses data structures and **internal encodings** optimized by type and size; encodings can evolve across versions. It does not mean each key has a corresponding physical file.

Redis offers configurable persistence mechanisms such as:

| Mechanism | Role | Risks to verify |
|---|---|---|
| **RDB** | Point-in-time snapshot of state | Changes after the latest snapshot can be lost without another mechanism |
| **AOF** | Append-only log of operations for replay/recovery per policy | Fsync policy, file health, and data-loss window |
| **Replication** | Maintains copies on other nodes | Replica lag, failover, and ACK do not guarantee durability on all nodes |
| **Eviction** | Removes keys under RAM pressure per policy | Keys can be lost even before TTL expires |

An `INCR` command or script may be atomic within a single Redis server, yet that **does not by itself guarantee durability across node/region failures**. Redis is well suited for many regenerable caches; if used as an important transactional source, you must verify that persistence, replication, and recovery meet your RPO/RTO.

### 17.1. Observing Redis Across Layers

~~~redis
TYPE product:p100
MEMORY USAGE product:p100
OBJECT ENCODING product:p100
INFO memory
INFO persistence
~~~

`TYPE` reports the logical type. `MEMORY USAGE` reports Redis RAM footprint; it **is not the JSON byte size or RDB/AOF file size**. `OBJECT ENCODING` shows an actual internal encoding at call time and may be restricted by ACLs or managed services.

## 18. DynamoDB: API and Index Contract, Not Guessing Internal Files

DynamoDB is a managed service providing logical items, primary keys, `GetItem`, `Query`, `UpdateItem`, GSI/LSI, and consistency/transaction, backup, or PITR features by contract.

~~~json
{
  "PK": "TENANT#t01",
  "SK": "PRODUCT#p100",
  "name": "Wireless Mouse",
  "status": "ACTIVE",
  "tags": ["wireless", "mouse"]
}
~~~

A GSI can serve queries by status or category. However, **a GSI is not a guarantee that users can observe or assume a specific B-tree file or SSTable underneath the service**.

Distinguish:

- The API partition key is a logical key for distribution/access, not a filename.
- GSIs and LSIs have their own consistency scope, update behavior, and cost.
- `FilterExpression` filters after reading by key/index; it does not turn an arbitrary attribute into an index lookup.
- Service backup/PITR must be evaluated by retention windows, restore behavior, and RPO/RTO, not guessed from not managing disks yourself.

With managed databases, **verifiable contracts** are the basis for design: key/query semantics, consistency, transaction scope, durability, backups, and quotas.

## 19. Lucene/Search Engines: Segments and Inverted Indexes

A search document:

~~~json
{
  "productId": "p100",
  "name": "Wireless Mouse",
  "description": "Bluetooth optical device",
  "priceMinor": 2999
}
~~~

A search engine may store:

- **Inverted postings:** term → document IDs/positions.
- **Stored fields/source:** fields retained to return in responses as configured.
- **Doc values:** columnar structures for sorting/aggregating on suitable field types.
- **Segments:** nearly immutable index units merged over time via segment merging.
- **Recovery log/translog:** supports crash recovery depending on the system and configuration.

Updating a search document can create new versions/segment entries and mark the old version invalid, rather than modifying one file in place. Deletes and updates may have to wait for merging/retention to reclaim disk space.

### 19.1. Refresh, Durability, and Replication Are Different

- **Search visibility/refresh:** can queries see the new document yet?
- **Durability:** after a power loss, will ACKed writes recover?
- **Replication:** when a shard/node fails, how far have replicas caught up?

An index refresh is not automatically an fsync; a replica ACK does not automatically mean search queries on every node have refreshed. Never collapse all three properties into "indexed successfully" if the business requires exact freshness guarantees.

## 20. Indexes Do Not Automatically Replace the Source of Truth

Suppose Product has:

~~~javascript
{
  _id: "p100",
  name: "Wireless Mouse",
  tenantId: "t01",
  priceMinor: 2999,
  notes: "internal",
  tags: ["wireless","mouse"]
}
~~~

An index `{tenantId:1,tags:1}` usually does not contain `name`, `priceMinor`, and `notes`. If only index entries remain, the application cannot assume the full document can be recovered.

| Component | Typically authoritative source? | Can be rebuilt from |
|---|---|---|
| Product transaction record | Potentially yes, by design | Backups, replicas, or appropriate event logs |
| Secondary index | No | Product data |
| Search projection | Usually no | Product source + pipeline |
| Product cache | Usually no | Database/source |
| Analytics aggregate | Usually no | Raw events/source if retained |
| Event stream in event sourcing | Potentially yes | Event backups/retention per architecture |

If the source is corrupted, a fast index cannot replace **backups and restore capability**. If the index is corrupted while the source remains intact, it can be rebuilt via a monitored, replayable process.

## 21. From API Update to Recoverable Data

A logical update command:

~~~javascript
db.products.updateOne(
  {
    _id: "p100",
    tenantId: "t01",
    version: 7
  },
  {
    $set: { status: "INACTIVE" },
    $inc: { version: 1 }
  }
);
~~~

Separate eight questions:

1. **Logic:** does the record have `version=7` and is the state transition allowed?
2. **Indexes:** do indexes containing `status` or `version` need updating?
3. **RAM:** which pages/records/memtables/caches are modified?
4. **Recovery:** what information is written to the WAL/journal/commit log?
5. **ACK:** which write concern/sync condition causes the client to receive success?
6. **Replicas:** which nodes/regions have received or durably persisted the write as required?
7. **Physical files:** what data is flushed, checkpointed, or compacted later?
8. **Backups:** which snapshot/PITR contains the result if the entire cluster is lost?

Getting `matchedCount=1` reflects a **logical write per the driver contract**, not a guarantee that every data page reached SSD or every replica has a copy. Durability must be evaluated against write settings and the failure model.

### 21.1. The Crash Window

~~~text
T1: Client sends update
T2: Engine receives/applies change
T3: Recovery log reaches durable milestone per policy
T4: Client receives ACK
T5: Data pages/SSTables are checkpointed/flushed
T6: Replicas and backups reach their own milestones
~~~

This diagram only highlights questions to check; **it does not describe a fixed ordering for every engine**. Some configurations ACK before sync, some wait for journal/replicas, and some steps run in parallel. When testing power loss at T2/T4/T5, draw conclusions from the actual contract, not from the diagram.

## 22. Durability, Replication, Consistency, and Availability

| Property | Question | Misconception |
|---|---|---|
| Durability | What crashes do ACKed writes survive? | ACK means every file has been fsynced |
| Replication | How many copies exist and how far does ACK wait? | Having 3 replicas means zero data loss |
| Consistency | Which version do reads on other nodes observe? | Having replicas means fresh reads everywhere |
| Availability | When a node or link fails, does the system still serve traffic? | Durable implies always online |

A system with a durable local WAL can still go offline if that node dies. A system with replicas that ACKs writes before replicating to enough nodes can lose writes on failover. A search projection may stay healthy yet return stale results due to refresh lag.

Operational targets must specify:

- **RPO:** maximum acceptable data loss after an incident.
- **RTO:** maximum acceptable time to restore service.
- **Read freshness:** freshness/consistency level needed by each API.
- **Write acceptance:** log/replica conditions required before ACK.
- **Failure model:** process crash, node loss, zone loss, region loss, corruption, or accidental deletion.

No single "fastest" configuration fits all goals. Write latency, availability during network partitions, storage footprint, and cost all involve trade-offs.

## 23. Snapshots, Backups, and PITR Are Not Replication

**Replicas** primarily serve redundancy and failover within designed conditions. An accidental `DELETE` can replicate to every replica, so replication does not replace backups.

| Mechanism | Useful against | Does not automatically solve |
|---|---|---|
| WAL/journal | Certain crashes before data-page flush | Loss of all storage or long-term historical recovery |
| Replication | Node failure, availability per topology | Replicated accidental deletions |
| Snapshot | State at point in time T | Changes after T without logs |
| Independent backup | Restore after corruption/operator error within retention | Low RTO without prior drills |
| PITR | Recovering to a point within the log retention window | Points outside retention |
| Index rebuild | Rebuilding indexes when source is intact | Loss of primary data source |

A snapshot on a sharded cluster does not necessarily produce a business-consistent state across all shards without an appropriate backup protocol. After a restore, search/cache/analytics projections may need rebuilding or replaying; do not assume they automatically align with the restored source.

You must **run restore drills**, verifying records, index rebuilds, permissions and encryption keys, schema versions, actual RPO, and time to resume serving traffic. Seeing "backup job success" alone does not prove RTO compliance.

## 24. Logical DELETE and Physical Bytes Have Different Lifecycles

A command:

~~~javascript
db.products.deleteOne({
  _id: "p100",
  tenantId: "t01"
});
~~~

can make Product disappear from acknowledged logical queries. Yet old bytes may still exist in pages/segments, journals, replicas, snapshots, or backups depending on retention.

In an LSM engine, `DELETE` may write a **tombstone** so older versions in other SSTables are not returned. Compaction later reclaims them when safe. In a page-oriented engine, space may be marked reusable rather than shrinking files immediately. In a search index, merging may be the step that reclaims space after old documents are marked non-live.

~~~text
T0: Product exists
T1: DELETE commits; queries no longer return Product per contract
T2: Cache/search projection reflects deletion
T3: Compaction/merge reuses or reclaims file space
T4: Old snapshots/backups expire past retention
~~~

T1–T4 can be separated by significant time. Never use a successful `DELETE` response to claim all physical copies have vanished.

### 24.1. Tombstones and Stale Replicas

If a replica still holds an older record, deletion markers must be retained in accordance with repair/replication/retention mechanisms to avoid resurrecting deleted data. Therefore, compaction and tombstone cleanup must follow system semantics rather than arbitrary "free disk space" actions.

## 25. TTL Has Three Layers of Meaning

Suppose a session has `expiresAt = 10:00 UTC`:

1. **Business:** from 10:00 onward, the session is no longer valid for use.
2. **Database logic:** the record becomes expired/eligible for cleanup per the engine's TTL contract.
3. **Physical:** pages/SSTables/logs/backups holding old bytes are reclaimed later per policy.

MongoDB example:

~~~javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);
~~~

TTL cleanup is not a timer guaranteed to delete down to the exact microsecond. Authentication code must still check the deadline; an expired Reservation must not simply have its record deleted under the assumption that another document's quota pool automatically replenishes. You need explicit state transitions and compensating actions under an appropriate consistency mechanism.

Redis, DynamoDB, and Cassandra have different TTL semantics and background reclamation; verify the exact version and configuration instead of assuming all "TTL" means the same thing.

### 25.1. Deleting Sensitive Data

If data must be erased to satisfy applicable contracts or regulations, account for the primary source, indexes, caches, search projections, replicas, logs, backups/snapshots, and encryption key management. A single `DELETE` command is not proof that bytes are wiped across all layers; procedures require explicit scope, retention rules, and verifiable execution evidence.

## 26. Logical, Index, RAM, and Disk Sizes Are Not Equal

A 2 KiB JSON document does not prove its SSD cost is 2 KiB.

| Metric | Meaning |
|---|---|
| Serialized size | Byte count of JSON/BSON or wire format |
| Logical record size | Values recorded by app/engine before certain compression |
| Index size | Entries, pages, postings, auxiliary segments |
| Cache/resident memory | RAM holding data/indexes/metadata |
| Physical disk | Data files, compression, fragmentation, logs/temp files |
| Replicated storage | Capacity across nodes/regions |
| Backup/snapshot | Recovery copies per retention |
| Network payload | Request/response and protocol overhead |

A general way to think about it:

\[
\text{Storage footprint} \approx
\text{data}+\text{index}+\text{log/metadata/temp}
+\text{replica/backup}
\]

This is not a formula for directly summing every dashboard metric, since some metrics already include others. Compression can make disk usage smaller than serialized data; multiple indexes or multikey indexes can make index size very large. A compaction/merge pass can also require **temporary free space** to write new files before removing old ones.

## 27. Read, Write, and Space Amplification

- **Write amplification:** one logical change causes the engine to write more bytes/operations due to journals, indexes, flushes, and compaction.
- **Read amplification:** one logical query must inspect multiple pages, index entries, SSTables, or remote requests.
- **Space amplification:** extra bytes must be retained due to old versions, tombstones, indexes, metadata, fragmentation, and compaction.

~~~text
One logical update:
  -> write recovery log
  -> update page/memtable
  -> update secondary indexes
  -> later flush/checkpoint
  -> later compaction/merge
  -> replicate and back up per policy
~~~

A "write amplification" metric measured on a single node's disk is not the same as total replication bytes across the cluster; always state the measurement scope.

Adding indexes can lower read p95 while raising write p99 due to index maintenance. LSM compaction generates background I/O that can sometimes increase tail latency if disk headroom is tight. Never evaluate a database solely with a warm-cache single `GET`.

## 28. Reading via an Index May Still Require Reading the Source Record

Query:

~~~javascript
db.products.find(
  {
    tenantId: "t01",
    status: "ACTIVE",
    tags: "wireless"
  },
  {
    name: 1,
    priceMinor: 1
  }
).limit(20);
~~~

Conceptual flow:

~~~text
Query planner
   |
Index seek / scan
   |
Index keys from RAM or disk
   |
Candidate record IDs
   |
FETCH source document if needed
   |
Residual filter, sort, projection
   |
Response over network
~~~

Some queries are covered by an index, some still require `FETCH`, and some do not use an index because selectivity is too low. Cold cache versus warm cache produces very different physical I/O even for the exact same logical query.

Inspect the query plan and metrics:

- Which index was chosen and what are the key bounds?
- Keys examined, documents examined, and `nReturned`.
- Is there a `FETCH` or a separate blocking `SORT`?
- Cache hit/miss, disk I/O, remote shard fan-out.
- p50/p95/p99 under realistic load and data distribution.

**Having an index does not mean all projected fields live inside the index or always reside in RAM.**

## 29. Observing Each Layer in a Hands-On Environment

### 29.1. MongoDB

~~~javascript
// Logical layer.
db.products.findOne({ _id: "p100" });

// Declared indexes.
db.products.getIndexes();

// Access path.
db.products.find({
  tenantId: "t01",
  status: "ACTIVE",
  tags: "wireless"
}).explain("executionStats");

// Data/index/storage stats.
db.products.stats({ scale: 1024 });
~~~

Metrics `size`, `storageSize`, and `totalIndexSize` reflect different aspects. `size` typically relates to logical data size, `storageSize` reflects allocated storage per engine, and `totalIndexSize` reports index size; check exact definitions for your version rather than treating them as three measurements of the same thing.

### 29.2. Redis

~~~redis
TYPE product:p100
MEMORY USAGE product:p100
OBJECT ENCODING product:p100
INFO memory
INFO persistence
~~~

`TYPE` shows the logical type, `MEMORY USAGE` reports RAM cost, and `OBJECT ENCODING` reports the internal encoding. `INFO persistence` reflects persistence state, not proof that a specific individual request is durable under your failure model. Managed services/ACLs may restrict inspection commands.

### 29.3. Cassandra/ScyllaDB

~~~sql
SELECT occurred_at, event_id, metric_value
FROM events_by_device_day
WHERE device_id = 'd42'
  AND day = '2026-11-14'
LIMIT 20;
~~~

You can inspect SSTable count, compaction backlog, read/write latency, tombstone scanning, and disk usage via server metrics or tools like `nodetool` in appropriate environments. Do not look for "the physical file of row d42," because a single partition can span multiple SSTables.

## 30. Experimenting with the Same Logical Data and Multiple Indexes

A **hypothetical dataset for designing a lab exercise**:

- 1 million Product documents, averaging 5 tags, with 1% having over 100 tags.
- 50 tenants, with one large tenant accounting for 40% of the data.
- 90% `GET` by ID, 8% filter by tenant/status/tags, 2% price range queries.
- Some products change tags/status frequently.

Procedure:

1. Define the logical query results before measuring.
2. Run queries before adding an appropriate secondary index; record the plan and latency.
3. Create compound/multikey indexes matching access patterns; measure reads and writes under the same workload.
4. Record logical data size, index size, physical/storage metrics, and cache memory.
5. For LSM/search engines, observe again after flush/compaction/merge.
6. Delete a batch of records; compare logical count with physical space before and after cleanup.
7. Test restart/crash/failover in a test environment and verify against the write ACK policy.
8. Drill backup/restore and measure RPO/RTO.
9. Record version, topology, data seed, indexes, persistence policy, concurrency, and metrics for reproducibility.

Never rely on a single `du -sh` or `countDocuments` alone. A disk size measurement does not prove logical correctness; a query latency number does not prove durability.

## 31. Common Misconceptions

| Misconception | Reality |
|---|---|
| A JSON document is a JSON file on disk | Engines use their own encoding, pages, and file layouts |
| An index is a complete backup | Indexes usually do not contain enough source data |
| An index entry always points to a fixed byte offset | It may point to record IDs, pages, postings, or segments depending on the engine |
| B-tree means all records sit sequentially on SSD | Caches, page layouts, and multiple indexes are involved |
| LSM only has one active SSTable | Memtables and multiple SSTables/versions can coexist |
| WAL is a business event log | WAL serves crash recovery; event logs serve business logic |
| ACK means fsync and all replicas received the write | Depends on write concern, sync policy, and topology |
| Having replicas removes the need for backups | Accidental deletes or corruption can propagate to replicas |
| DELETE immediately erases every byte | Tombstones, merges, and snapshots/backups have retention periods |
| TTL is a precise business timer | Background cleanup can lag |
| Compaction is free | It consumes I/O, CPU, temp space, and can impact tail latency |
| Index size equals logical data size | Index entries, encoding, and compression differ |
| Bloom filters store data for recovery | They only help test possible membership |
| Search refresh equals fsync | Visibility is different from durability |
| Managed databases let you guess internal file layouts | Rely only on published contracts and documentation |
| An index guarantees fast p99 | Must consider selectivity, plans, caches, and workload |

## 32. Exercises and Self-Check Questions

### Exercise A — Classifying the Three Layers

Given: Product JSON, index `{tenantId:1,tags:1}`, WAL file, BSON encoding, SSTable, B-tree page, Redis hash, RDB snapshot, Lucene postings, and a cross-region backup.

1. Classify each item as logical data, index/access structure, physical representation, or durability/backup.
2. Why does BSON record encoding not describe the entire WiredTiger file layout?
3. If the `tags` index is lost while the Product source remains intact, how can it be recovered?
4. If only postings remain and the Product source is lost, which fields might be missing?
5. How can a Redis hash be both a logical type and have physical internal encodings?

### Exercise B — Writes and Deletes

1. Trace the path from API `UPDATE` through RAM, indexes, recovery log, and ACK for a chosen engine.
2. Describe the data-loss window if a process/node crashes immediately after ACK under a specific configuration.
3. Calling `DELETE` reduces the logical count; can you conclude file bytes shrink immediately?
4. Why must tombstones be retained long enough relative to replica repair?
5. In an accidental deletion, why can replication not replace PITR?

### Exercise C — Comparing Technologies

1. Distinguish BSON documents/B-tree indexes and WiredTiger pages in MongoDB.
2. Distinguish logical partitions, memtables, SSTables, and compaction in Cassandra.
3. What two durability approaches do Redis RDB and AOF handle?
4. What access path does a DynamoDB GSI expose, and what does it not expose about files?
5. How do inverted postings, search refresh, and segment merge differ?

### Exercise D — Designing Benchmarks and Recovery Drills

1. Measure tag queries before and after adding a compound/multikey index.
2. Record keys/docs examined, p95/p99, write latency, and index/storage sizes.
3. Test warm vs. cold caches and explain the I/O difference.
4. Practice restoring the source and rebuilding the search projection via replay.
5. Set RPO/RTO targets for an Order system and a regenerable cache; compare configurations.

### Self-Check

1. How do the three layers differ in responsibility?
2. Why is JSON not synonymous with files on SSD?
3. How do hash indexes and ordered-tree indexes differ on range queries?
4. How does a multikey index create multiple index entries for one document?
5. Why can an LSM key still have multiple physical versions?
6. How does a WAL differ from event sourcing and backups?
7. Can flush, fsync, checkpoint, and compaction substitute for one another?
8. Does a MongoDB index always contain enough fields to answer a query without `FETCH`?
9. Does a Cassandra partition key mean one file per partition?
10. If Redis commands are atomic, is that enough for durability across failovers?
11. Does search refresh mean a write has been durably persisted?
12. Which different failures do replicas and PITR protect against?
13. Why can logical `DELETE` and physical space reclamation be far apart in time?
14. Does TTL replace business expiration rules?
15. How do JSON size and index/disk/RAM sizes differ?
16. How does write amplification usually change when adding indexes?
17. Can a Bloom filter be used to recover a record?
18. Which metrics beyond latency should you inspect in a query plan?
19. Why must you test restores rather than only checking backup job status?
20. What conditions must be known before calling a write "durable"?

## 33. Summary: Design by Logic, Access by Index, Protect at the Physical Layer

**Logical data** defines Product, Order, Event, and the invariants the application must uphold. **Indexes** make lookups by key, range, array, keyword, or relationship feasible at acceptable cost. **Physical storage formats** govern how records and indexes are encoded, paged, compressed, logged, compacted, replicated, and recovered.

A JSON document is not necessarily a JSON file; a fast index does not replace backups; an ACKed write must still be judged by write concern, sync policy, and replication. `DELETE` and TTL change logical visibility under contract—they do not prove all physical byte copies have vanished immediately.

A systematic approach: **identify the authoritative data source → specify invariants and queries → choose indexes/access paths → understand engine ACK and retention guarantees → measure read/write amplification alongside p95/p99 → drill RPO/RTO and reconciliation**. When the three layers are cleanly separated, a NoSQL system can deliver correct business results, run efficiently, and recover reliably from real-world failures.




