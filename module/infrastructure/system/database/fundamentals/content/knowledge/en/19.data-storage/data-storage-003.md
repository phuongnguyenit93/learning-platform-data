# Buffers and the Relationship Between Memory and Storage Devices

An e-commerce application frequently reads product information, updates inventory, and writes orders. If every query had to wait to read individual data pages from an SSD or disk drive, latency would climb and the storage device would have to handle repeated identical requests. A DBMS uses an **in-memory buffer (buffer pool or buffer cache)** to retain actively accessed data pages, reducing how often it must re-read from storage devices.

However, data in RAM can vanish when power is lost or a process stops unexpectedly. Which pages does the DBMS keep in RAM, when does it write pages down to disk, how does it ensure committed transactions are not lost, and why can a query read data from memory even though the underlying data lives on an SSD?

This lesson belongs to the **Data Storage** chapter of the **DATABASE_FUNDAMENTALS** module. It connects database management systems, page structures, transactions, concurrency, indexing, and data warehouse operations. After this lesson, learners will be able to:

1. Describe the data path across CPU, RAM, OS caches, and storage devices.
2. Explain buffer pools, buffer frames, pages, cache hits/misses, dirty pages, and page replacement mechanisms.
3. Distinguish transaction log writes from data page writes, and understand the roles of WAL and checkpoints.
4. Recognize the effects of HDDs, SSDs, caches, and random vs. sequential access.
5. Read buffer statistics, recognize the limitations of cache hit ratios, and follow a performance investigation approach.

The concepts below represent a general model. Component names, page sizes, replacement algorithms, I/O paths, and observability mechanisms differ among PostgreSQL, MySQL/InnoDB, SQL Server, SQLite, and other DBMSs.

## 1. Why Does a DBMS Need a Buffer?

Suppose the `products` table has millions of records. An application continuously queries the prices of a popular set of products. If the DBMS had to read the same page from storage on every query, I/O wait time would repeat even when the data has not changed.

A **buffer** is a memory region used to hold data read from storage or modified data before writing it back. For page-based DBMSs, the buffer typically manages **data pages** or corresponding I/O units.

```mermaid
flowchart LR
    A["Application / SQL"] --> B["DBMS"]
    B --> C{"Page already in buffer?"}
    C -->|Yes: cache hit| D["Read from RAM"]
    C -->|No: cache miss| E["Read page from storage"]
    E --> F["Load into buffer pool"]
    F --> D
    D --> G["Return result / continue processing"]
```

If the required page is already in the buffer and still valid, the DBMS can use it without re-reading from storage. This is a **cache hit**. If the page is not present, the DBMS must load the page from the appropriate storage tier; this is a **cache miss** at the layer under consideration.

### 1.1. Key Benefits

- **Reduced physical I/O:** avoids repeatedly reading the same data from SSD/HDD while the page remains in memory.
- **Lower latency:** accessing RAM is typically far faster than accessing storage devices.
- **Write absorption:** the DBMS can modify pages in memory and flush them down to devices on a controlled schedule.
- **Exploiting locality:** queries often re-read the same data or read adjacent pages; keeping the working set in RAM improves efficiency.
- **Transaction coordination:** the DBMS can manage pages concurrently accessed by multiple transactions and coordinate safe writes.

A buffer pool does not eliminate I/O completely. When data exceeds buffer capacity, pages are evicted, or queries read cold regions, the DBMS still must access storage devices.

### 1.2. The Buffer Is Not the Final Durable Storage Location

Regular RAM is **volatile memory** that loses data on power loss. A page modified in RAM may not yet have been written down to data files. Therefore, the DBMS needs logging, synchronous I/O, and crash recovery mechanisms to uphold transaction guarantees.

You should not interpret “the query read data from the buffer” as “the data exists only in RAM.” Typically, pages are loaded from data files or created/modified in RAM, while the DBMS manages persisting durable state to storage.

## 2. Memory and Storage Devices in a Database System

Computers have multiple storage tiers with different speeds, capacities, costs, and volatility characteristics.

| Tier | Examples | General Characteristics | Role in DBMS |
| --- | --- | --- | --- |
| CPU registers | Registers | Extremely small, extremely fast, tied directly to CPU execution. | Holds operands and immediate execution state. |
| CPU cache | L1/L2/L3 | Smaller than RAM, reduces latency for CPU data/instruction access. | Hardware-managed cache lines; not the DBMS-managed buffer pool. |
| RAM | DRAM | Larger capacity than CPU cache, fast, typically volatile. | Holds buffer pool, query workspace memory, connections, and internal DBMS structures. |
| OS cache | Page cache / filesystem cache | RAM used by the operating system to cache file contents. | May hold read/written DB file pages depending on I/O path and configuration. |
| SSD | SATA SSD, NVMe SSD | Flash storage retaining data across power-off under device specs; lower latency than HDD in many workloads. | Stores data files, logs, indexes, and backups. |
| HDD | Magnetic disk drive | Large capacity, typically lower cost/GB, mechanical seek/rotational latency. | Can store data, logs, or backups; random access is usually more expensive than sequential. |
| Network/object storage | SAN, NAS, object storage | Accessed over network or service; latency and reliability depend on architecture. | Stores data, backups, archives, or DB files as supported by the architecture. |

### 2.1. Why Is RAM Fast Yet Unable to Replace SSD/HDD Completely?

RAM typically offers low latency, but:

- Cost per unit of capacity is higher than high-capacity storage tiers.
- Physical capacity is limited.
- Standard DRAM does not retain data across power loss.
- Many datasets exceed the server's RAM size.

Durable storage devices provide larger capacity and retain data when powered off, at the cost of higher access latency than RAM. A DBMS coordinates both: **storing data durably on storage devices while keeping active portions in memory for fast processing**.

### 2.2. CPU Cache, Buffer Pool, and Page Cache Are Not the Same

All three share the idea of “keeping a copy close to where it is used,” but their management scopes differ:

- **CPU cache:** hardware manages cache lines for fast CPU access to data/instructions.
- **DBMS buffer pool:** the DBMS manages data pages, dirty states, pinning, replacement, latches/locks, and log-write ordering rules.
- **OS page cache:** the operating system manages caching of file pages; it may participate in the DBMS I/O path depending on file access modes.

A system can have both a DBMS buffer pool and an OS page cache active simultaneously. You should not add their capacities blindly or assume every byte in the buffer pool represents a single unified system cache.

### 2.3. I/O Paths Depend on Architecture

In some configurations, a DBMS reads/writes files via standard I/O and leverages the OS page cache. Some systems support direct I/O or mechanisms to reduce double buffering. PostgreSQL commonly relies on the OS cache for data files in many setups; InnoDB manages its own buffer pool and can use platform-dependent I/O mechanisms; SQL Server uses its own buffer pool and I/O paths.

**There is no single I/O path true for every DBMS.** When analyzing performance, you must know the DBMS, operating system, filesystem, I/O settings, and device type.

## 3. Pages, Buffer Frames, and Buffer Pools

Many DBMSs organize data on disk into **pages**. A page is a logical unit of storage/read/write that the DBMS uses to organize data; exact size and format depend on the DBMS.

A **buffer frame** is a memory slot capable of holding one page. A **buffer pool** is the collection of frames and associated management structures.

```mermaid
flowchart TD
    A["Buffer pool in RAM"] --> B["Frame 0"]
    A --> C["Frame 1"]
    A --> D["Frame 2"]
    A --> E["Frame ..."]
    B --> P1["Page A"]
    C --> P2["Page B"]
    D --> P3["Page C"]
    E --> P4["Page ..."]
```

When the DBMS loads a page from storage, the page is placed into a frame. When it needs to load another page and no free frames remain, the DBMS must find a reusable frame according to its buffer management algorithm.

### 3.1. What Can a Data Page Contain?

A heap/table page may contain:

- A header describing the page, state, and management structures.
- A pointer/slot array identifying record locations.
- Tuples/records or portions of record data.
- Free space for inserts/updates depending on format.

An index page may contain keys, pointers, or navigation metadata depending on index type. Data pages and index pages have different internal layouts, yet both can be managed by the DBMS via the buffer mechanism.

### 3.2. Page Sizes Differ Across DBMSs

Common examples:

- PostgreSQL uses a default block size typically of **8 KiB** in standard builds; block size is fixed at build time.
- InnoDB typically uses a **16 KiB** default page size, though page size can be configured in some environments.
- SQL Server uses **8 KiB** data pages in its core storage architecture.
- SQLite supports per-database configurable page sizes within valid version/configuration limits.

These figures are typical examples, **not universal assumptions for every database**. When reading statistics or calculating memory, always use the actual page size of the running DBMS.

### 3.3. A Table Does Not Necessarily Fit in One Page

Large tables span many pages; a row can fit on one page or span auxiliary multi-page storage depending on the DBMS and data types. Indexes also span multiple pages. Thus, a query filtering a few rows may need to:

1. Read index pages to locate keys.
2. Follow pointers to data pages.
3. Load pages not yet in the buffer.
4. Read the required rows from those pages.

When the data is already resident in the buffer, those page reads can avoid device I/O for individual queries.

## 4. Cache Hit, Cache Miss, and Locality

When the DBMS needs a page, it checks buffer management structures to see whether the page is already in memory.

- **Cache hit:** the page is already present in the relevant buffer; the DBMS can access the in-memory copy if state and access permissions allow.
- **Cache miss:** the page is not in the buffer; the DBMS must load the page from storage or fetch it from another tier per the architecture.

### 4.1. Simple Example

Suppose Query A needs pages P1, P2, P3:

| Access # | Page Needed | State Before Access | Action |
| ---: | --- | --- | --- |
| 1 | P1 | Absent | Miss; read and load P1. |
| 2 | P2 | Absent | Miss; read and load P2. |
| 3 | P1 | Present | Hit; use P1 from RAM. |
| 4 | P3 | Absent | Miss; read and load P3. |
| 5 | P2 | Present | Hit; use P2 from RAM. |

In this five-access sequence, there are two hits and three misses. The illustrative hit ratio is:

\[
\text{Hit ratio} = \frac{2}{5} = 40\%
\]

This is only a toy example to illustrate the concept, not a comprehensive performance metric for a real DBMS.

### 4.2. Locality of Reference

Cache effectiveness usually relies on two forms of locality:

- **Temporal locality:** recently accessed data is likely to be accessed again soon—for example, pages containing popular products.
- **Spatial locality:** data near a recently read page is likely to be accessed next—for example, scanning consecutive pages of a table or index.

A workload with a repeatedly accessed set of pages that fits in the buffer pool tends to benefit greatly. If queries continuously scan regions larger than the buffer pool, many pages may be evicted before being reused.

### 4.3. Working Set

The **working set** is the set of data/pages a workload accesses frequently over a given time window. If the working set fits in available memory, hit ratios can be high and physical I/O decreases.

However, do not compare only total database size against RAM:

- A database can be huge while the workload touches only a small active portion.
- A workload may touch many distinct pages, pushing the working set beyond RAM.
- Indexes, data pages, query execution memory, and other processes also consume RAM.
- Data may reside in the OS page cache even when absent from the DBMS-managed buffer pool.

**Database size does not equal working set size**, and the buffer pool is not the server's entire RAM.

## 5. Reading Data: From Query to Storage Device

To run illustrative queries in a test database, create a simple products table:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
);

INSERT INTO products (product_id, product_name, current_price)
VALUES (7, 'Keyboard', 450000.00);
```

A query such as:

```sql
SELECT product_id, product_name, current_price
FROM products
WHERE product_id = 7;
```

can be executed via an index or a table scan depending on the execution plan. Conceptually, the read path involves:

1. The DBMS parses the query and selects an execution plan.
2. The plan requests one or more data/index pages.
3. The buffer manager looks up the page in the pool.
4. On a hit, the DBMS uses the page in RAM.
5. On a miss, the DBMS requests reading the page from storage via the I/O layer.
6. The page is loaded into a frame, management state is updated, and query execution proceeds.

```mermaid
sequenceDiagram
    participant Q as Query Executor
    participant B as Buffer Manager
    participant M as Buffer Pool (RAM)
    participant S as Storage
    Q->>B: Request page_id
    B->>M: Check page_id
    alt Page present
        M-->>B: Buffer hit
    else Page absent
        B->>S: Read page
        S-->>B: Page contents
        B->>M: Load into frame
    end
    B-->>Q: Grant access to page
```

This diagram shows the general logic; some DBMSs include additional cache layers, read-ahead, prefetching, asynchronous I/O, or other code paths.

### 5.1. Logical Reads and Physical Reads

In DBMS statistics:

- **Logical read** usually refers to reading a page via DBMS-managed memory/cache or logical page accesses as defined by the system.
- **Physical read** usually refers to fetching a page from the storage device or a lower I/O layer.

Exact definitions and counters vary across DBMSs. A logical read does not mean an SSD read; if the page is already in the buffer pool, the operation may be purely a RAM access.

### 5.2. Why Can the First Query Run Be Slower Than Subsequent Runs?

If the first query needs pages not yet in the buffer, the DBMS must load them. Subsequent runs can reuse pages still in the buffer, running faster.

However, the second run is not always faster:

- Pages may have been evicted between runs.
- Data may have changed or the query plan may differ.
- Cache layers and device conditions change.
- The query may be bottlenecked by CPU, locks, network, or sorting rather than I/O.

Do not use a single “warm cache” run to represent all scenarios. Benchmarks should specify cache state and measurement methodology.

## 6. Writing Data: Dirty Pages and Write-Back

When a transaction updates a row, the DBMS typically modifies the in-memory page copy first or as part of write management. A page modified relative to its stored copy on disk is called a **dirty page**.

Create an inventory table for the example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

INSERT INTO inventory (product_id, stock_qty)
VALUES (7, 10);
```

Example:

```sql
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7
  AND stock_qty >= 1;
```

If the page holding product 7 is in the buffer, the DBMS can modify the page in RAM and mark it dirty. The fact that the dirty page has not been flushed to the data file yet **does not automatically mean the transaction is uncommitted**; durability is protected by appropriate logging and recovery mechanisms.

### 6.1. Write-Through and Write-Back

Two general concepts:

- **Write-through:** updates are propagated to the storage tier synchronously per the cache write policy.
- **Write-back:** changes can be held in the cache/buffer and flushed down to storage later on a schedule.

Many DBMSs use buffered/write-back handling for data pages, paired with write-ahead logging or equivalent logging. This is a conceptual description; exact flushing, syncing, and durability guarantees depend on the DBMS and hardware.

### 6.2. Why Not Write Every Page Immediately After Each UPDATE?

Flushing a page on every single modification can cause:

- Many small, repetitive I/O operations.
- Rewriting the same page multiple times within a short span.
- Difficulty coalescing and sequentializing writes.
- Higher device-wait latency for transactions.

Buffering allows batching multiple updates to the same page before flushing, provided the DBMS guarantees recoverability and consistency if a failure occurs before the page is written.

### 6.3. When Must Dirty Pages Be Flushed?

The DBMS may write dirty pages when:

- The buffer needs a frame to load another page.
- Background writer processes proactively clean pages.
- A checkpoint requires persisting a portion of page state to disk.
- The DBMS prepares for shutdown or executes controlled maintenance.
- Buffer policies and memory pressure demand it.

Not every dirty page is written immediately at the moment a transaction commits.

## 7. Write-Ahead Logging: Logs Must Precede Data Pages

A core problem: if the DBMS reports a transaction commit succeeded while the modified data page resides only in RAM, power loss could wipe RAM contents. The DBMS needs a recovery mechanism to reconstruct committed changes.

For DBMSs using **Write-Ahead Logging (WAL)**, the general rule is:

> **Log records describing a change must be persisted durably before the corresponding data page is allowed to be written to storage.**

WAL enables the DBMS to use the log to recover changes after a crash instead of requiring every data page to be written on every commit.

### 7.1. Conceptual Flow

```mermaid
flowchart TD
    A["UPDATE: modify page in buffer"] --> B["Create WAL record describing change"]
    B --> C["Flush WAL up to required commit position"]
    C --> D["COMMIT acknowledged"]
    D --> E["Dirty page can be written to data file later"]
    F["Crash"] --> G["Read WAL and checkpoint"]
    G --> H["Recover database state"]
```

This simplified diagram explains WAL. Real sequences also depend on group commit, synchronous I/O, durability modes, replication, and the specific DBMS. Do not assume every transaction always triggers one isolated flush.

### 7.2. Commit Does Not Mean All Data Pages Have Flushed

In a WAL-based DBMS, after a successful commit, required log records may be durable while some data pages remain dirty in the buffer. If the system crashes, the DBMS uses logs to **redo** necessary changes and can **undo** uncommitted changes per its recovery design.

**Recovery details vary by DBMS:** PostgreSQL uses WAL in a redo-oriented fashion combined with MVCC visibility so uncommitted transactions are not treated as committed; InnoDB coordinates redo logs and undo logs for recovery/rollback. Therefore, do not describe all DBMSs as implementing the exact same undo/redo algorithm.

Therefore:

- **Commit durability** is tied to ensuring required logs/metadata are persisted per configuration.
- **Data page flush** is the process of writing data pages down to data files.
- The two are related, but do not necessarily happen at the same instant.

If log syncing is disabled or weakened, if storage devices do not honor flush commands, or if reduced-durability modes are enabled, durability guarantees change. Read the DBMS and hardware documentation rather than assuming guarantees solely because `COMMIT` returned success.

### 7.3. WAL Is Not a Backup

WAL enables recovery along a log sequence and checkpoints, but does not replace a backup strategy:

- Backups protect recoverability when the database or storage device is lost or destroyed.
- WAL supports transaction recovery and can enable point-in-time recovery when combined with a base backup and archived logs.
- You must verify log retention, archiving, restore testing, and storing backups in independent failure domains.

A system with WAL but without tested backups still risks unrecoverable data loss in major incidents.

## 8. Checkpoints and Background Page Flushing

A **checkpoint** is a milestone in the recovery mechanism that a DBMS uses to bound the amount of work required on restart and coordinate writing dirty data pages.

Conceptually:

1. The DBMS establishes a checkpoint point and associated log metadata.
2. Eligible dirty pages are written down to data files per the DBMS mechanism.
3. Checkpoint metadata is recorded so recovery knows up to what point state is synchronized.
4. During recovery, the DBMS can start from an appropriate checkpoint instead of scanning the entire log history from the beginning.

### 8.1. Checkpoint Is Not COMMIT

| Concept | Purpose |
| --- | --- |
| `COMMIT` | Confirms a transaction. |
| `CHECKPOINT` | Establishes a recovery milestone and coordinates page/log synchronization per DBMS strategy. |
| `FLUSH DIRTY PAGE` | Writes a modified page from the buffer down to storage. |
| `BACKUP` | Creates a copy of data for restoration when needed. |

A checkpoint can occur while many transactions are active. It does not imply that all those transactions have committed.

### 8.2. Checkpoints Too Frequent or Too Infrequent

Checkpoints and page writes incur I/O cost:

- Too frequent or bursty writes can create I/O pressure and slow active workloads.
- Too infrequent can increase the volume of logs processed during recovery and require more log space.
- Some DBMSs use continuous or fuzzy checkpoints to spread write activity over time.

No single checkpoint interval is optimal for all systems. Base tuning on log generation rate, storage write bandwidth, target recovery time, and DBMS configuration.

## 9. Buffer Management: Pinning, Dirty Pages, Replacement, and Eviction

A buffer pool has finite capacity. When a new page must be loaded and no free frames exist, the DBMS must find a page to evict from the buffer.

### 9.1. Common States

| State / Concept | Meaning |
| --- | --- |
| **Valid / resident** | The frame currently holds a valid page in the buffer. |
| **Pinned / referenced** | The page is actively in use by an operation; the frame cannot be arbitrarily reused. |
| **Dirty** | In-buffer content differs from the version stored on disk. |
| **Clean** | The page in the buffer has no pending changes needing flush per DBMS definition. |
| **Victim candidate** | A page considered for replacement to free a frame. |
| **Eviction** | Removing a page from the buffer to reuse its frame; if dirty, it must be safely written before reuse. |

Exact state names and implementations vary. The table describes common concepts, not a universal catalog schema across all DBMSs.

### 9.2. Dirty Pages Cannot Be Discarded Like Clean Pages

If the DBMS evicts a clean page, it can simply reload it from disk when needed. If a dirty page were evicted without safe persistence, changes on that page could be lost from the recovery path. Thus, the DBMS must:

1. Select a replaceable page.
2. If dirty, ensure required WAL records are flushed first per the WAL rule.
3. Write the page to appropriate storage.
4. Only then reuse the frame safely.

This is why dirty page management ties directly into WAL and checkpoints.

### 9.3. LRU and Approximate Replacement Algorithms

A well-known conceptual algorithm is **Least Recently Used (LRU)**: prioritize evicting the page unused for the longest time. However, database workloads involve large sequential scans, analytical queries, and concurrent access; pure LRU can have a single large scan flush useful working-set pages out of the buffer.

DBMSs may use approximations or variants:

- LRU-like clock sweeps / usage counters.
- Separate regions or lists for page types/workloads.
- Read-ahead and prefetching.
- Mechanisms to protect the working set or limit full-table-scan pollution.

Do not claim every DBMS uses pure LRU. Consult the documentation and metrics for the specific engine in use.

### 9.4. Pins and Latches

An operation reading or modifying a page must ensure the frame is not reclaimed mid-operation. DBMSs typically use reference counts/pins to keep a page resident during use, and **latches** or internal synchronization primitives to protect page/buffer structures against unsafe concurrent access.

**Latches are not the same as transaction locks:**

- A **latch** typically protects internal in-memory structures for short durations.
- A **transaction lock** coordinates logical access to data to enforce isolation and concurrency rules.

Terminology and implementations vary by DBMS. Understand the two distinct purposes and avoid using them interchangeably when reading documentation.

## 10. Buffer Pool, Queries, and Indexes

A query may need to read both index pages and data pages. Indexes can reduce the number of pages examined, yet they also consume buffer memory and generate I/O on updates.

### 10.1. Queries Using an Index

Create a minimal `orders` table and an index on `customer_id`:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 42, TIMESTAMP '2026-12-10 09:00:00', 'confirmed'),
    (1002, 43, TIMESTAMP '2026-12-10 10:00:00', 'draft');

CREATE INDEX idx_orders_customer
ON orders(customer_id);

SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 42;
```

The DBMS may read index pages to locate row positions, then read the corresponding heap/data pages. If those pages are already in the buffer, the query can avoid device I/O for them.

### 10.2. Index Scans Do Not Mean Low I/O in Every Case

If a predicate matches many rows scattered across many pages, the DBMS might have to read a large number of data pages after consulting the index. A sequential table scan can sometimes be more efficient.

Execution plans are chosen by the optimizer using statistics, cost models, configuration, and cardinality estimates. Buffer caching can alter estimated or actual I/O costs, but does not make every index scan the best choice.

### 10.3. Indexes Also Compete for Memory

Index pages are typically cached alongside data pages. Creating too many indexes causes:

- The buffer pool to hold additional index pages.
- `INSERT`/`UPDATE`/`DELETE` operations to maintain more index structures.
- Higher storage consumption and potentially greater write amplification.
- Potential benefits for specific read workloads at the expense of write workloads or tight memory budgets.

Select indexes based on queries and measurements; do not add an index merely because a column “looks important.”

## 11. SSDs, HDDs, and Access Patterns

Storage devices influence how a DBMS performs I/O, but do not eliminate the need for buffers.

### 11.1. HDDs: Mechanical Cost of Random Access

HDDs have spinning platters and mechanical read/write heads. Random access may require moving the head to another track; thus many small scattered operations typically take much longer than a sequential read of the same data volume.

Buffering, read-ahead, and I/O scheduling can help reduce costs, depending on workload and RAID/storage configuration.

### 11.2. SSDs: Lower Latency, Still Not RAM

SSDs use flash memory with no mechanical read/write heads. They generally handle random access much better than HDDs, yet:

- Latency remains substantially higher than RAM.
- Performance depends on interface (SATA/NVMe), controller, firmware, queue depth, and workload type.
- Flash writes involve erase blocks, garbage collection, and write amplification.
- Endurance, internal caches, and power-loss protection vary by device.

Do not assume all SSDs perform identically or that every write is durably protected simply because the device uses flash.

### 11.3. Sequential and Random Access

| Access Pattern | Example | Typical Characteristics |
| --- | --- | --- |
| Sequential | Scanning consecutive pages of a table. | Can leverage read-ahead and sustained bandwidth. |
| Random | Looking up many keys pointing to scattered pages. | Can generate many individual I/Os; SSDs handle this better than HDDs, but still incur cost. |

A large query can mix both patterns: random index lookups followed by scanning many data pages. The DBMS chooses plans based on estimates and device characteristics.

## 12. How Do Different DBMSs Manage Buffers?

Database management systems share similar goals while differing in naming, structures, and observability.

| DBMS | Commonly Referenced Components | Characteristics |
| --- | --- | --- |
| PostgreSQL | Shared buffers, OS page cache, WAL buffers | PostgreSQL maintains a shared buffer pool in shared memory; many setups also rely on the OS page cache. |
| MySQL/InnoDB | InnoDB buffer pool, redo log buffer | The buffer pool caches InnoDB data and index pages; the redo log supports recovery. |
| SQL Server | Buffer pool, buffer cache | Manages pages in memory; coordinates lazy writer, checkpoints, and the transaction log. |
| SQLite | Page cache / pager cache | The embedded SQLite library manages page caching per connection/database alongside journal/WAL mechanisms. |

### 12.1. PostgreSQL: `shared_buffers` and OS Cache

PostgreSQL uses **shared buffers** as a shared memory area across backend processes to cache data pages. The OS can also cache database file contents in the page cache. Therefore, a read may:

1. Hit in shared buffers.
2. Miss shared buffers but hit in the OS page cache.
3. Miss both layers and require device I/O.

This explains why PostgreSQL's block read counters do not necessarily equal physical reads from SSD/HDD: the OS may satisfy the request from the page cache.

### 12.2. MySQL/InnoDB: Buffer Pool

The InnoDB buffer pool caches table and index pages while managing dirty pages, replacement lists, and internal structures. When writing, InnoDB coordinates the redo log, page flushing, and checkpoints according to its engine design.

In MySQL, do not confuse the **InnoDB buffer pool** with the legacy query cache or application caches. Modern MySQL versions no longer include the legacy query cache; the buffer pool is InnoDB's storage page cache.

### 12.3. SQL Server: Buffer Pool

SQL Server uses a buffer pool to hold data and index pages. When a query needs a page, the Database Engine looks in the buffer pool or reads from storage. Memory management and background writer processes coordinate to free frames, flush dirty pages, and support checkpoints.

### 12.4. SQLite: Page Cache

SQLite is an embedded database library without a multi-process server/shared buffer pool architecture like PostgreSQL's. Its pager manages page caching per connection and coordinates with a rollback journal or WAL to preserve consistency.

**Never use configuration parameter names from one DBMS to configure another.** For example, `shared_buffers` is a PostgreSQL parameter; `innodb_buffer_pool_size` belongs to MySQL/InnoDB; SQL Server and SQLite have their own mechanisms.

## 13. Observing and Measuring the Buffer Cache

You cannot evaluate buffer behavior by feeling that a query “seems fast.” Identify which metrics are measured, the sampling window, and the workload.

### 13.1. PostgreSQL: Block Hit/Read Statistics

Example:

```sql
SELECT
    datname,
    blks_hit,
    blks_read,
    round(
        100.0 * blks_hit /
        NULLIF(blks_hit + blks_read, 0),
        2
    ) AS shared_buffer_hit_pct
FROM pg_stat_database
WHERE datname = current_database();
```

`blks_hit` and `blks_read` in database statistics reflect block accesses as defined by PostgreSQL. The ratio calculated here is the **hit rate within shared buffer statistics**, not the percentage of all reads served by RAM across the entire machine.

If shared buffers miss but the OS page cache hits, `blks_read` can still increment even though the physical disk did not actually read. Furthermore, counters accumulate since the last reset or startup; when evaluating, compare deltas over a measurement window rather than looking only at long-term totals.

### 13.2. PostgreSQL: Viewing Shared Buffers Size

```sql
SHOW shared_buffers;
```

This command reports the configured shared buffer pool size. It does not indicate total RAM usable for data caching, because the OS cache, work memory, backend memory, and other processes also consume RAM.

### 13.3. PostgreSQL: Viewing Pages in the Buffer (Optional Extension)

The `pg_buffercache` extension can inspect pages currently in shared buffers:

```sql
-- Requires appropriate privileges and the extension installed/allowed.
CREATE EXTENSION IF NOT EXISTS pg_buffercache;

SELECT
    c.relname,
    count(*) AS cached_pages
FROM pg_buffercache AS b
JOIN pg_class AS c
  ON c.relfilenode = b.relfilenode
WHERE b.reldatabase = (
    SELECT oid
    FROM pg_database
    WHERE datname = current_database()
)
GROUP BY c.relname
ORDER BY cached_pages DESC;
```

This query is an **illustrative example** only; it does not cover every tablespace, fork, partition, or catalog relationship case, and joining solely on `relfilenode` may not disambiguate all objects. The extension requires privileges and may not be available in managed environments.

### 13.4. MySQL/InnoDB: Inspecting the Buffer Pool

In MySQL you can inspect InnoDB status:

```sql
SHOW ENGINE INNODB STATUS;
```

Or query Performance Schema depending on version/configuration:

```sql
SELECT *
FROM performance_schema.global_status
WHERE VARIABLE_NAME LIKE 'Innodb_buffer_pool%';
```

Status variable names and detail levels vary by version. When analyzing, also inspect dirty pages, read requests, physical reads, pages made young/not young, and related metrics for your exact MySQL version.

### 13.5. A High Hit Ratio Does Not Guarantee a Healthy Workload

A very high hit ratio can be misleading:

- The workload may repeatedly read a small set in RAM yet still be slow due to CPU, locks, or network.
- A few large scan queries can cause high I/O even while the overall hit ratio looks healthy.
- Long-lived cumulative counters can mask a recent burst of misses.
- The DBMS cache hit rate does not capture OS cache hits directly.
- A high ratio does not reveal which pages are retained, whether dirty pages are piling up, or what I/O latency looks like.

Combine hit/read metrics, I/O latency, throughput, CPU, wait events, execution plans, buffer usage, and workload characteristics.

## 14. Tuning the Buffer and Associated Risks

Increasing the buffer pool can hold a larger working set, but **bigger is not always better**.

### 14.1. Factors to Consider Before Increasing

1. **Physical RAM:** leave memory for the OS, connections, sort/hash/work memory, background workers, and other services.
2. **Working set:** identify frequently accessed pages and whether the workload is stable.
3. **Current I/O:** are slow queries caused by storage reads, CPU, locks, network, or poor query plans?
4. **OS page cache:** does the DBMS rely on the OS page cache; is direct I/O or double caching involved?
5. **Write pressure:** are dirty pages and flush speed the bottleneck?
6. **Concurrency:** do many concurrent sessions increase non-buffer memory usage?
7. **Observability:** monitor hits/reads, evictions, dirty pages, latency, and OOM errors after changes.

### 14.2. Buffer Pool Too Small

When the buffer pool is too small for the working set:

- Pages are loaded and quickly evicted.
- Subsequent queries must reload the same pages.
- I/O and latency increase.
- Cache churn or thrashing may occur.

However, enlarging the buffer pool does not fix every root cause: missing indexes, unnecessary full table scans, or poor query plans can still generate heavy I/O.

### 14.3. Buffer Pool Too Large

If too much RAM is allocated to the DBMS buffer:

- The operating system may run short of memory and start swapping.
- Backends/connections and query-processing memory may starve.
- Co-located services on the same host suffer memory pressure.
- The OS page cache shrinks in setups that depend on it.
- Startup or recovery may take longer in certain situations.

**Swap is not an equivalent-performance extension of RAM.** A database system swapping heavily often suffers unpredictable latency spikes.

### 14.4. How to Test Changes Safely

- Record baseline configurations and metrics.
- Pick one change with a clear hypothesis.
- Test in staging or an appropriate maintenance window.
- Run representative workloads, covering warm/cold cache states per test goals.
- Compare percentile latencies, IOPS/throughput, CPU, memory, dirty pages, and lock waits.
- Monitor post-deployment and keep a configuration rollback plan ready if results degrade.

Never tune a buffer pool based on a single metric or a single test query.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “The buffer pool is the only durable storage location.” | The buffer is temporary memory; the DBMS still relies on data files, logs, and recovery mechanisms. |
| “A cache hit means the DBMS didn't read data.” | The DBMS still reads the logical page; it simply avoided fetching the page from a lower storage tier on that access. |
| “A cache miss always means a physical SSD read.” | It can miss the buffer pool yet hit the OS page cache or another cache layer. |
| “A transaction COMMIT means all data pages were written to data files.” | With WAL, required logs can be flushed first; data pages can be written later. |
| “A dirty page is corrupted data.” | Dirty simply means the in-memory page has changes compared to the stored copy and has not been flushed yet. |
| “ROLLBACK only changes state in RAM.” | The DBMS uses appropriate logs/undo/redo to ensure consistent state upon rollback and recovery. |
| “A checkpoint commits all transactions.” | A checkpoint is a recovery/page-sync milestone, not a `COMMIT`. |
| “The bigger the buffer pool, the faster the database.” | Must balance working set, OS RAM, workload, I/O, and other memory allocations. |
| “An index scan always uses less I/O than a table scan.” | If many scattered data pages must be read, a table scan can be cheaper. |
| “Every DBMS uses pure LRU.” | Many DBMSs use tailored variants/strategies for diverse workloads. |
| “Latches and locks are the same thing.” | Latches protect short-lived internal structures; transaction locks coordinate logical access per isolation rules. |
| “SSDs are fast so caching is unnecessary.” | SSDs remain slower than RAM in many cases; caching still lowers latency and I/O. |
| “Shared buffers are PostgreSQL's entire data cache.” | PostgreSQL can also leverage the OS page cache and other memory regions. |
| “A 99% hit ratio guarantees no I/O issues.” | Aggregate counters can hide slow queries or misses in specific workloads. |
| “Adding an index always speeds up reads with zero cost.” | Indexes consume disk space, buffer memory, and add write/maintenance overhead. |
| “Losing a dirty page guarantees committed data is lost.” | WAL and recovery are designed to reconstruct committed changes if durability settings honor the contract. |

## 16. Worked Practice Exercises

### Exercise 1 — Distinguishing Buffer and Storage

A table is 100 GB, and the buffer pool is 8 GB. Can we conclude only 8 GB of data is stored in the database?

**Answer:** No. The buffer pool is only a RAM cache; all data resides on storage devices while a subset of pages is held in memory.

### Exercise 2 — Cache Hit

A query needs page P1. P1 is already in the buffer pool and valid. Is this a hit or a miss? Does the DBMS need to read P1 from the SSD for this access?

**Answer:** This is a **cache hit** in the buffer pool; P1 does not need to be read from the SSD for that access.

### Exercise 3 — Buffer Miss Without Physical I/O?

PostgreSQL reports increased block reads. Can we conclude for certain that the SSD performed a physical read?

**Answer:** No. PostgreSQL can read via the OS page cache; block read statistics do not prove every read reached the physical device.

### Exercise 4 — Working Set

A database is 500 GB, but daily workloads mostly access 6 GB of pages. Available RAM for the DBMS and OS cache is ample. Must all 500 GB be cached?

**Answer:** No. Keeping the hot working set resident provides major benefits; the entire database does not need to fit in RAM.

### Exercise 5 — Dirty Page

After an `UPDATE`, a page is modified in RAM but not yet flushed. What is this state called?

**Answer:** A **dirty page**. The DBMS protects changes via logs and flushes pages to storage per its mechanisms.

### Exercise 6 — WAL

Why must a DBMS write log records before writing data pages under the WAL principle?

**Answer:** So that if a crash occurs before dirty data pages are flushed, the DBMS can use the log to recover required changes, especially committed transactions.

### Exercise 7 — COMMIT and Data Page Flush

A transaction has `COMMIT`ted successfully, yet a data page remains dirty in the buffer. Is this necessarily a bug?

**Answer:** No. With WAL, required logs can be made durable first while data pages are written later. Recovery uses the logs to guarantee committed state per durability settings.

### Exercise 8 — Checkpoint

Is a checkpoint the same as `COMMIT`?

**Answer:** No. `COMMIT` confirms a single transaction; a checkpoint aids recovery and page/log synchronization, and can occur while other transactions remain active.

### Exercise 9 — LRU

How can a sequential scan of millions of pages affect a buffer pool?

**Answer:** It can bring many pages into the cache and evict frequently used pages if the replacement policy does not limit scan impact. DBMSs may employ scan-resistant or read-ahead strategies.

### Exercise 10 — Indexes and Buffers

An index scan reads index pages and then 10,000 scattered heap pages. Is it guaranteed to be faster than a sequential table scan?

**Answer:** No. Scattered data page accesses can be costly; the optimizer compares cost against a sequential scan based on statistics and hardware parameters.

### Exercise 11 — Latches and Locks

What is the mechanism protecting a buffer frame's internal structure during internal operations usually called? Is it equivalent to a transaction lock?

**Answer:** Typically a **latch** or equivalent internal synchronization mechanism; it is not the same as a transaction lock coordinating logical isolation.

### Exercise 12 — Oversized Buffer Pool

A server has 32 GB of RAM. If the buffer pool is configured to take nearly all 32 GB while applications and the OS also need memory, what risks arise?

**Answer:** Memory pressure, swapping, OOM kills, or starved page cache/memory for backends and other services. Leave RAM headroom for the whole system.

### Exercise 13 — Hit Ratio

A database has a 99.9% shared buffer hit ratio, yet users report a slow report query. Why is the hit ratio alone insufficient to diagnose it?

**Answer:** The report might read a cold set of pages, run large scans, be bottlenecked by CPU/locks/network, or miss on a small but critical subset. Inspect execution plans, I/O latency, wait events, and time-windowed metrics.

### Exercise 14 — MySQL/InnoDB

Which InnoDB component holds frequently used data and index pages in RAM?

**Answer:** The **InnoDB buffer pool**. It is distinct from the redo log buffer, which serves logging and recovery.

### Exercise 15 — Sizing the Buffer

A system has a 2 TB database, 64 GB RAM, a hot working set of ~20 GB, and occasional analytical queries scanning large tables. Should buffer pool size be chosen solely from total database size?

**Answer:** No. Consider the working set, remaining RAM for OS/connections/query memory, impact of large scans, I/O latency, and actual workloads. Test configurations in staging and measure hits/reads, dirty pages, CPU, swap, and query times before tuning.

## 17. Buffer and Storage Operations Checklist

When investigating performance or configuring systems:

1. **Identify DBMS and version:** PostgreSQL, InnoDB, SQL Server, SQLite, or another engine?
2. **Understand cache layers:** are a dedicated buffer pool, OS page cache, and device cache involved?
3. **Determine page size:** use actual DBMS parameters rather than guessing from examples.
4. **Assess the working set:** which pages are accessed frequently, and does the workload shift by hour/day?
5. **Measure I/O:** logical reads, physical reads, latency, throughput, and queue depth per DBMS definitions.
6. **Check dirty pages:** background write rate, WAL/redo log activity, checkpoints, and flush pressure.
7. **Inspect queries:** execution plans, indexes, pages read, and selectivity.
8. **Monitor memory pressure:** OS RAM, swap, backends/connections, sorts/hashes, and other processes.
9. **Verify durability:** WAL/redo logs, fsync/flush behavior, power-loss protection on hardware, commit settings, and backups.
10. **Experiment systematically:** baseline, representative workload, warm/cold cache states, latency percentiles, and configuration rollback readiness.

## Key Takeaways

**Buffers allow a DBMS to keep frequently used data pages in RAM to reduce repeated storage accesses.** A cache hit indicates the page is already in the target buffer; a cache miss requires loading the page from the next tier, though not necessarily a physical SSD/HDD read if an OS cache is present.

**A modified page in the buffer is a dirty page.** The DBMS can write it to storage later while preserving durability through logging and recovery mechanisms. Under WAL, required logs are persisted before corresponding data pages flush; checkpoints support recovery but are not `COMMIT`s.

No single buffer pool configuration fits every workload. Evaluate **working set, page size, I/O, dirty pages, indexes, memory pressure, OS behavior, and device characteristics** together. Understanding the relationship between RAM and storage helps tune configurations appropriately, troubleshoot slow queries, and operate databases reliably.
