# Data Pages, Records, Buffers, and the Read/Write Path

## 1. Why does a database management system need pages and buffers?

A query statement typically expresses data in terms of tables, rows, and columns. However, storage devices do not read an SQL row the way an application sees it. SSDs and hard drives exchange data in block units; the operating system and database management system (DBMS) organize those blocks into structures suited for searching, updating, and protecting data.

A DBMS typically uses a **data page** as its unit of storage management and data exchange with the storage layer. A page can contain multiple **records**, page metadata, and structures for locating each record. When reading or modifying data, the DBMS loads the page into a buffer area, operates on the copy in RAM, and then decides when to write the modified page back to the device.

You can visualize the basic path as follows:

    Application / SQL statement
              |
              v
       Query executor
              |
              v
       Storage manager
              |
              v
       Buffer pool in RAM
              |
              | cache miss / page write
              v
       Data files and storage layer
              |
              v
       OS / storage device

Pages, records, and buffers are three complementary concepts:

- A page is the unit of organization and data transfer between memory and storage.
- A record is the unit representing an entity or a data row within a page.
- A buffer keeps actively used pages in RAM to reduce the number of device accesses.

This lesson explains page structure, how records are laid out in a page, how the buffer pool serves reads and writes, and the role of write-ahead logging (WAL) in ensuring transaction durability.

## 2. Data pages: the unit of storage organization

### 2.1. What is a page?

A **data page** is a fixed-size region of data used by a DBMS as its unit of storage management. Page size depends on the DBMS and configuration; systems may use sizes such as 4 KiB, 8 KiB, 16 KiB, or other values. You should not assume every DBMS uses the same size.

A data file can be divided into numbered pages. The DBMS uses a page identifier (page ID) or a pair such as file and page number to locate the right page. If pages have a fixed size, the relative offset of a page in the file can be calculated from the page number and page size, though the actual mapping depends on the file format and storage architecture.

For example, a table with millions of records can be stored across many pages. When a query needs a few rows, the DBMS only needs to load the relevant pages rather than reading the entire table into RAM.

### 2.2. Why use pages instead of reading individual records?

Pages provide an efficient working unit across multiple layers:

- Storage devices and operating systems typically handle data in blocks or regions; reading by page groups multiple records into a single access.
- The DBMS can manage buffer memory, locks, and dirty state at the page level.
- Index structures like B-trees can organize nodes as pages, enabling lookups in a small number of page reads.
- Writing a modified page can be scheduled and coordinated with the transaction log.

Reading a whole page may bring in some records that are not needed immediately. That is a trade-off between device access cost and the amount of data actually needed. If a query reads many rows sequentially, read-ahead can be beneficial; if a query only needs one random record, loading an entire page can still be an acceptable cost.

### 2.3. General structure of a page

Many DBMSs use a slotted-page layout to manage variable-length records. A page of this style typically includes:

- **Page header:** information such as page ID, page type, status, free space location, and management metadata.
- **Slot directory:** a list of entries pointing to the location or description of each record in the page.
- **Record area:** the region containing record contents.
- **Free space:** unused space reserved for new records or record size changes.

Simplified diagram, not to scale:

    +------------------------------------+
    | Page header                        |
    +------------------------------------+
    | Slot 1 | Slot 2 | Slot 3 | ...      |
    | (record offset / metadata)         |
    +------------------------------------+
    |                                    |
    |          Free space                |
    |                                    |
    +------------------------------------+
    | Record C                           |
    +------------------------------------+
    | Record B                           |
    +------------------------------------+
    | Record A                           |
    +------------------------------------+

The slot directory allows the DBMS to move records within the data area when reorganizing a page without necessarily changing every logical reference to the slot. Specific layouts vary between DBMSs; the diagram illustrates one common pattern.

When a record is deleted or updated, the DBMS may mark the slot invalid, leave free space, or reorganize the page. Therefore, free space size and slot count do not always directly reflect the number of visible rows in query results.

### 2.4. Page identifier and record location

The DBMS needs to locate both the page and the record. A physical identifier may include:

- File or relation identifier.
- Page number within the file.
- Record slot within the page.

The combination of file, page, and slot is often called a physical row identifier or RID in some systems. A primary key, by contrast, is a logical identifier defined by the data schema. The two identifiers serve different purposes: the primary key represents the business identity of the row, while the RID helps the DBMS find the row's current physical location.

After page compaction, record movement, or table reorganization, physical locations can change. Applications should rely on keys and the query interface provided by the DBMS rather than storing a record's physical address as a long-lived identifier.

## 3. Records: how a row is represented

### 3.1. Records and fields

A **record** is the data unit representing a row or entry in a storage structure. A record typically consists of fields corresponding to attributes such as customer ID, name, creation date, or balance.

For example, an accounts table might contain the row:

| account_id | owner | balance | active |
|---|---|---:|---|
| 1042 | An | 2500000 | true |

In storage, rows are not necessarily kept as delimited text. A DBMS may use a binary representation with data types, lengths, status bits, and metadata. An integer might be stored as a fixed number of bytes; a string might include a length prefix; NULL values must be distinguished from empty strings or the number 0.

### 3.2. Fixed-length and variable-length records

**Fixed-length records** have fields with known sizes. Calculating field offsets can be simpler, but space may be wasted if fields often hold short values.

**Variable-length records** allow fields such as strings or binary data to vary in size. The DBMS needs to store length or offset information to locate fields. Slotted pages support placing records of different sizes within the same page.

Some DBMSs store large values outside the main page (overflow or large object storage) and keep a reference inside the record. This keeps the main page from holding the entire large payload, though queries needing that field may incur additional reads.

### 3.3. NULLs, padding, and metadata

A record may contain a NULL bitmap to mark which fields have no value. NULL is not equivalent to 0, false, or an empty string; it represents a missing or unknown state according to DBMS and SQL semantics.

A DBMS may also use padding for data alignment, row status flags, record versions, or MVCC metadata. These details affect row size and how many records fit on a page.

### 3.4. Logical rows and physical records

A row seen by the application may be represented across multiple physical components: main row data, out-of-page large fields, index entries referencing the row, and version information. Conversely, one page can hold many rows.

Therefore, the number of rows in an SQL result does not tell you the exact number of pages that had to be read. A query may read index pages, data pages, and overflow pages; meanwhile, the buffer may already hold some pages in RAM so device access is not needed for every read.

## 4. Buffer pool: the page cache in memory

### 4.1. What is a buffer pool?

A **buffer pool** is a region of RAM managed by the DBMS to hold active data pages and index pages. When the executor needs a page, the storage manager looks for it in the buffer pool. If the page is already present, the DBMS can use the RAM copy immediately; if not, the DBMS must read the page from the storage layer into a frame in the buffer pool.

A **buffer frame** is a slot holding one page in the buffer. The DBMS typically maintains a lookup structure to map page IDs to corresponding frames. When no free frames remain, the DBMS must select a replaceable page to evict so it can load another.

The buffer pool reduces latency because RAM access is typically much faster than SSD or disk access. It also allows multiple queries to share hot pages such as index root pages or frequently accessed data pages.

### 4.2. Cache hits and cache misses

- **Buffer hit:** the needed page is already in the buffer pool. The DBMS avoids a read from the storage layer.
- **Buffer miss:** the page is not in the buffer pool. The DBMS must choose a frame, read the page into the buffer, and update management structures.
- **Dirty page:** a page in the buffer pool that has been modified relative to the copy stored on disk.
- **Clean page:** a page in the buffer without pending changes to write back.

A high hit ratio is usually beneficial, but it is not the sole metric for evaluating performance. A large table scan workload can lower the hit ratio; a query can still be fast if data is read sequentially efficiently. You should examine latency, physical read counts, dataset size, query type, and contention levels as well.

### 4.3. Pin count, latches, and frame management

While a query is using a frame, the DBMS must prevent the replacement policy from evicting that frame. A common mechanism is a **pin count**: a process increments the counter when it begins using a page and decrements it when finished. A pinned page is not chosen for eviction under normal rules.

The DBMS also uses **latches** or short-term locks to protect in-memory structures, such as the slot directory or frame table, from concurrent modification by multiple threads. Latches typically protect structural consistency for short durations.

Do not confuse a latch with a **transaction lock**. A transaction lock typically manages logical conflicts between transactions on rows, pages, or data objects; it may be held longer and participates in transaction isolation. A latch protects memory structures while an operation is executing. A system may need both.

### 4.4. Page replacement policies

When the buffer pool is full, the DBMS selects a frame to free. Common policies or strategies include:

- **LRU (Least Recently Used):** prioritizes evicting the page used least recently.
- **Clock / Second Chance:** uses a reference bit and a circular scan to approximate LRU with low overhead.
- **Partitioned or multi-list policies:** separates regions for different workload classes or uses frequency, page age, and access state.

Pure LRU can perform poorly on large table scans: a single scan can flush hot pages out of the buffer. A DBMS may use cache-pollution resistance strategies or buffer partitioning to mitigate this effect.

### 4.5. Dirty pages and background writes

When a query updates a record, the corresponding page in the buffer pool becomes a dirty page. The DBMS does not necessarily write that page immediately to the device. A background process can write dirty pages in batches, during a checkpoint, or when a frame needs to be freed.

Deferring writes helps coalesce multiple changes, reduces small writes, and lets transactions proceed faster. However, the DBMS must have a recovery mechanism to ensure a committed change is not lost on power failure or sudden process termination.

## 5. The read path

A read query may use an index or a table scan. Regardless of the execution plan, data is ultimately fetched from pages through the buffer pool.

### 5.1. Reading via an index

Suppose the accounts table has a B-tree index on `account_id` and the application runs:

    SELECT owner, balance
    FROM accounts
    WHERE account_id = 1042;

A typical path:

1. The optimizer chooses an index plan if estimated costs are favorable.
2. The executor requests the B-tree root page.
3. The buffer manager looks up the page ID in the buffer pool. On a hit, the page is used immediately; on a miss, the page is read into a frame.
4. The DBMS traverses branch pages down to the leaf page containing key 1042 or the appropriate key range.
5. The leaf page provides a reference to the row or contains the row data itself depending on the index type.
6. If a separate data page is needed, the DBMS requests that page through the buffer manager.
7. The DBMS checks the row version visible to the transaction's snapshot, extracts the `owner` and `balance` columns, and returns the result.

Conceptual diagram:

    Query by account_id
              |
              v
        B-tree root page
              |
              v
        Branch pages
              |
              v
        Leaf page / RID
              |
              v
        Data page
              |
              v
       Version visibility check
              |
              v
          Row result

An index can act as a covering index if it contains all columns needed by the query, avoiding a separate data page read in some cases. However, this depends on the index structure and query conditions.

### 5.2. Sequential reads or table scans

If a query needs most rows in a table, the DBMS may choose a sequential scan. The storage manager reads pages of the data region in order, often leveraging read-ahead to request subsequent pages before the query needs them.

A sequential scan can be more efficient than looking up an index and jumping to many scattered pages. The optimal plan depends on the number of rows to read, data dispersion, predicate selectivity, and estimated I/O cost.

### 5.3. Cache hits and misses during a single read

Suppose the B-tree leaf page is already in the buffer pool, but the data page is not:

- Looking up the leaf page is a buffer hit.
- Fetching the data page is a buffer miss.
- The DBMS requests reading the data page from storage, loads it into a frame, and returns a reference to the executor.
- A subsequent query accessing the same page can become a hit if the page remains in the buffer pool.

A buffer miss does not always mean the physical device must perform a read. The OS may hold the data in its page cache, or the device may have its own cache. From the DBMS's perspective, it still must request a read into the buffer pool, though lower layers may serve it faster than an actual physical media read.

## 6. The write path

Write operations are more complex than reads because the DBMS must maintain consistency, handle concurrency, and ensure durability when a transaction commits.

Consider the statement:

    UPDATE accounts
    SET balance = balance - 500000
    WHERE account_id = 1042;

A general path:

1. The DBMS identifies the index pages and data pages to access.
2. The pages are located in or loaded into the buffer pool.
3. The DBMS checks permissions, conditions, lock conflicts, and appropriate data versions.
4. The executor computes the new value and updates the record on the page in the buffer pool.
5. The page is marked dirty; the change is not necessarily written immediately to the data file.
6. The DBMS writes the necessary information to the write-ahead log (WAL).
7. When the transaction commits, the DBMS ensures the required log records, including commit info, are durably written according to configuration before confirming success.
8. The data page can be written to the device later, such as by a background writer or during a checkpoint.

### 6.1. Write-ahead logging (WAL)

**WAL** is the mechanism of writing log records before writing the corresponding data pages. The fundamental rule is that log information required to recover a change must be persisted durably before the data page containing that change is allowed to be written to durable storage.

The log may contain enough information to redo changes, undo changes, or both, depending on DBMS architecture. Logs are typically written sequentially to a dedicated log storage area, reducing overhead compared to randomly writing many data pages.

Diagram:

    Transaction updates row
              |
              v
      Modify page in RAM
              |
              +----------------------+
              |                      |
              v                      v
       Create WAL record       Page becomes dirty
              |
              v
       Write / flush WAL
              |
              v
      Record durable COMMIT
              |
              v
       Return success result
                                     |
                                     v
                             Write data page
                              later / checkpoint

The diagram illustrates the general principle. Exact commit details, group flush, log record types, and write ordering depend on the DBMS, sync mode, and storage configuration.

### 6.2. Why is WAL important?

Suppose a transaction has been confirmed as committed, but the data page is still only in RAM. If power is lost, the dirty page contents can vanish. Upon restart, the DBMS reads the WAL to determine which transactions committed and reapplies the necessary changes.

If a data page were written before its corresponding log became durable, the system could end up with modified data on disk without sufficient log information to recover consistently. The WAL rule prevents this dangerous ordering.

### 6.3. Commit, group commit, and durability

When a transaction commits, the DBMS typically needs to flush the log up to the relevant log sequence number (LSN) before returning confirmation, according to the configured guarantee level. Some systems support **group commit**: batching multiple transactions into a single flush to reduce the number of device sync operations.

Actual durability also depends on whether the storage layer genuinely guarantees data is persisted. The DBMS may use `fsync`, FUA, or equivalent flush commands via the OS and device. A storage controller with a volatile cache unprotected against power loss can undermine durability assumptions if it reports completion before data is safely persisted.

Therefore, durability configuration must match the characteristics of the device, controller, filesystem, and backup policy.

### 6.4. Checkpoints and dirty page flushing

A **checkpoint** is the process by which a DBMS records a recovery milestone and typically coordinates flushing dirty pages to storage to bound the amount of work needed during recovery. Checkpoints do not necessarily write every page in a single instant; many systems spread writes over time to reduce impact on running queries.

Background writer or page cleaner processes may write dirty pages ahead of a checkpoint. The DBMS must track page LSNs and WAL positions to ensure the write-ahead rule is still upheld.

## 7. Concurrency: multiple transactions sharing a page

Multiple transactions may read or modify the same page. The DBMS must protect page structures from corruption and ensure transactions see data according to the chosen isolation level.

### 7.1. Latches protect page structures

When a thread searches a slot or modifies page contents in the buffer pool, the DBMS can use a latch to prevent another thread from concurrently modifying structures in a way that corrupts data. Latches are typically held briefly around operations on in-memory structures.

### 7.2. Transaction locks protect data conflicts

Transaction locks coordinate logical conflicts between transactions. For example, two transactions updating an account's balance may require row or range locks to prevent lost updates or constraint violations. Locking policies depend on the isolation model and DBMS.

A transaction can hold a logical lock much longer than a latch. Therefore, the two terms should not be used interchangeably.

### 7.3. MVCC and record versions

Some DBMSs use **Multi-Version Concurrency Control (MVCC)** to keep multiple versions of a row. Read transactions can see the version matching their snapshot while other transactions create new versions.

MVCC reduces certain read/write conflicts, but the DBMS must manage old versions, when they can be reclaimed, and the associated storage space. Depending on the DBMS, version information may reside in data pages, undo space, or separate structures.

## 8. The buffer pool and the operating system cache

A DBMS runs on an operating system, so data can pass through multiple cache layers:

1. The DBMS buffer pool holds pages in internal format.
2. The OS page cache may hold file pages.
3. The storage device may have an internal cache.

If a DBMS uses standard buffered I/O, the same data may reside in both the buffer pool and the page cache, creating duplicate copies in RAM. Some DBMSs support direct I/O or other mechanisms to control page cache usage; this choice depends on the platform and synchronization requirements.

The two cache tiers have different policies and goals. The DBMS understands page IDs, transaction state, dirty pages, and WAL; the OS manages file and memory caches at the system level. Optimizing one tier without understanding the other can lead to inefficient RAM usage or hard-to-explain latency.

It is also important to distinguish the buffer pool from CPU caches. CPU caches hold cache lines containing data and instructions recently accessed by the CPU; the buffer pool holds DBMS data pages at the software level. They operate at different layers with different management units.

## 9. Factors affecting read and write performance

| Factor | Impact | Signals to examine |
|---|---|---|
| Page size | Larger pages hold more data but may read extra unneeded bytes | Pages read, query selectivity, bytes per row |
| Buffer hit ratio | Higher hits typically reduce I/O from DBMS to storage | Buffer hit/miss, working set, RAM pressure |
| Indexes | Reduce pages searched when selective conditions match | Execution plan, index and data page reads |
| Sequential scan | Can be efficient when most of a table is needed | Read-ahead, throughput, pages scanned |
| Dirty pages and WAL | Synchronous log writes can add commit latency; background writes affect I/O | WAL flush latency, checkpoints, background write rate |
| Latch/lock contention | Multiple threads accessing the same page or row may wait | Latch wait time, lock waits, deadlocks |
| Storage layer | Latency and flush capability affect both reads and durability | IOPS, throughput, latency, device queue depth |

A high buffer hit ratio alone does not prove a query is optimal. If a query scans too many pages in RAM, CPU consumption can still be significant. Conversely, a query with some buffer misses that reads sequentially on a fast SSD can still perform well.

When investigating issues, combine requested page counts, physical reads, I/O wait times, WAL latency, latch/lock waits, and the execution plan. Do not optimize based on a single isolated metric.

## 10. Common misconceptions

**"One data row is one page."** Typically a page holds many records; a large record can also reference data stored on other pages.

**"Reading a record only reads the exact bytes of that record."** The DBMS usually loads the entire containing page into the buffer pool. A query may also need to read index pages or overflow pages.

**"The buffer pool and page cache are the same thing."** The buffer pool is managed by the DBMS in internal page units; the page cache is managed by the OS at the file and memory-page level. Both can coexist.

**"Modifying a page in RAM means the data is durably saved."** Not necessarily. The page may still be a dirty page in the buffer pool. The DBMS needs WAL and proper flush procedures to protect committed transactions.

**"A successful commit means all data pages have been written immediately."** Many DBMSs only require the relevant log records to be durably saved per configuration; data pages can be written later. WAL enables recovering changes after a crash.

**"WAL and backups can replace each other."** WAL serves transaction recovery and recovery to a consistent point; backups provide data copies to restore when files are lost or corrupted. Resilient systems usually need both.

**"Latches and transaction locks are the same thing."** Latches protect in-memory structures for brief periods; transaction locks coordinate logical conflicts between transactions.

## 11. Connection to computer system foundations

The data path inside a DBMS illustrates how multiple foundational concepts work together:

- **Binary representation:** fields, lengths, NULL bits, and metadata are stored as bytes.
- **CPU and memory:** the CPU processes records in RAM; CPU caches and buffer pools reduce different types of latency at different layers.
- **Operating system:** the DBMS uses OS files, system calls, virtual memory, I/O, and synchronization primitives.
- **Storage:** data pages and WAL are written to devices via filesystems or storage interfaces.
- **Networking:** queries from remote applications traverse sockets and protocols before the DBMS executes storage operations.
- **Concurrency and distributed systems:** multiple transactions, processes, or nodes must coordinate state, locks, logs, and recovery.
- **Virtualization and containers:** runtime RAM, I/O, and CPU limits can affect buffer pool sizing and flush latency.

When a query is slow, trace its path: did the plan pick the right index; are the pages already in the buffer pool; is it waiting on device reads; is there latch or lock contention; are writes waiting on WAL flush or checkpoints? When a transaction is lost after a crash, examine the relationship between durable logs, data pages, and the recovery procedure.

Understanding pages, records, and buffers connects logical SQL statements to actual RAM, I/O, and storage operations, explaining both the performance and reliability of a database management system.
