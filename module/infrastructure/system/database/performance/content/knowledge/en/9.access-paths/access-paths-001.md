# Data Pages, Row Storage Organization, and the Path from Key to Record

## 1. Why Understand Data Access Paths?

When a SQL query searches for a record, the database management system must turn a logical condition such as `user_id = 42` into a sequence of physical operations: locating the page containing the lookup key, identifying the record's position within the page, reading the required data, and checking whether the record is visible in the current transaction. This sequence of operations is called the data access path.

Performance depends heavily on the number of pages that must be touched, the likelihood that those pages are already in memory, the degree of data contiguity, the number of times the engine must go from an index to a data page, and the amount of data read compared to the amount of data the query actually needs. A query returning only a few rows can still be slow if each row forces the system to perform a random read on a different page.

In database performance tuning, understanding data pages and row storage organization helps explain why the same SQL statement can run fast with one index yet slow with another; why sequential scans are sometimes better than index lookups; why covering indexes reduce table accesses; and why data updates can cause page splits, fragmentation, or increased I/O.

This lesson covers page-based storage concepts, record layouts, heap and clustered organization, the path from a key through a B-tree or hash to a record, the buffer pool, and the factors to measure when choosing an access path. Page sizes, byte structures, record addressing methods, and specific terminology vary across DBMSs; the diagrams below describe general principles.

## 2. Data Pages as the Unit of Storage and I/O

### 2.1. From Logical Tables to Physical Pages

In SQL, we work with tables, rows, and columns. At the storage layer, the DBMS typically groups data into pages (or blocks) of fixed size or manages storage in page units. A large table consists of many pages; pages may be grouped into extents, segments, partitions, or equivalent allocation units depending on the platform.

The page is a critical unit because the DBMS usually reads, writes, manages cache memory, and synchronizes data at the page level. When a query needs a row, the system typically must bring the page containing that row into the buffer pool before accessing the record's contents. Therefore, cost depends not only on the number of rows returned, but also on the number of pages to read and how those pages are distributed.

Page size is a property of the DBMS and its configuration. You should not assume every database uses the same size, or that one page always holds a fixed number of rows. A page can hold many small rows, a few wide rows, or have out-of-row data stored in a separate area.

### 2.2. Slotted Page Layout

A common way to organize a row-storage page is using a header, a data area, and a slot directory. Conceptual diagram:

```text
+--------------------------------------------------+
| Page header: page type, management info, ...     |
+--------------------------------------------------+
| Slot directory                                   |
| slot 0 -> offset of row A                        |
| slot 1 -> offset of row B                        |
| slot 2 -> offset of row C                        |
+--------------------------------------------------+
|                                                  |
| Free space                                       |
|                                                  |
+--------------------------------------------------+
| Row C                                            |
| Row B                                            |
| Row A                                            |
+--------------------------------------------------+
```

The slot directory stores the positions or locating information for records within the page. Thanks to this indirection layer, the DBMS can move records inside the page to consolidate free space while maintaining a stable row identifier at the page-and-slot level, depending on the system's mechanism.

The header may contain page management information, status, checksums, or data supporting transaction mechanisms. Free space is reserved to support inserts and updates. Records are typically laid out from one end, while the slot directory grows from the other end or follows an equivalent layout.

This is a common model rather than a guarantee that every engine uses this exact structure. Different DBMSs organize records, slots, page headers, and data areas differently; you should consult the documentation or internal tools of the specific engine to inspect the byte-level layout.

### 2.3. Fixed-Length and Variable-Length Records

A row may contain fixed-length columns such as integers and datetimes, or variable-length columns such as strings, JSON, and binary data. Rows with multiple variable-length columns typically require metadata to determine the offset or length of each value. `NULL` values may also be represented using a bitmap or a separate metadata structure.

Some large data types may be stored outside the main record (out-of-row, overflow, or LOB storage). When a query only reads small columns, the DBMS can avoid loading the entire large payload if the storage format and execution plan allow it. If the query requests a LOB column, it may require additional page accesses or visits to another storage region.

Row width affects page density. The wider the rows, the fewer rows a page can usually hold, which increases the number of pages that must be read for the same number of records. When designing tables or queries, consider reading only the required columns rather than fetching every column by default.

## 3. Record Identifiers and Locating Positions Within a Page

### 3.1. Row Locator

When an index points to a row in a heap, it needs to store row location information (a row locator or bookmark). This identifier may consist of a page number and slot number, a row identifier (RID), a tuple identifier (TID), a logical address, or the key of a clustered structure depending on the DBMS.

A row locator is typically not a fixed byte address of the record. If the record is moved within the page, the slot directory or mapping layer can be updated so the identifier still locates the right row. The exact mechanism depends on the engine and affects how updates, row movement, and index maintenance are handled.

### 3.2. From Page ID to Row Slot

Once the page is known, the DBMS needs to locate the record inside the page. With the slotted page model, the slot number leads to the row's offset. The engine then reads the record's metadata to determine boundaries and interpret the required columns.

You can think of a row locator as a `(page_id, slot_id)` pair. For example, `(page 812, slot 6)` points to the 6th slot in page 812. This is an illustrative example; actual row locator formats may differ and may contain additional version-check or partition information.

### 3.3. Record Visibility in Transactions

In systems supporting MVCC (multi-version concurrency control), a single physical location may hold record versions created or updated at different points in time. When reading, the DBMS must check which version is visible according to the current transaction's snapshot and isolation rules.

Therefore, finding the right page and slot does not automatically mean the row will be returned. The engine may need to inspect version metadata, transaction IDs, deletion flags, or a visibility map depending on the mechanism. Some covering indexes may still require a row visibility check step before returning results.

## 4. Row Storage Organization Approaches

### 4.1. Heap Organization

A heap is a row storage method in which the physical order of rows is not maintained according to any specific sort key. The DBMS tracks pages with available space or uses allocation structures to find insertion spots. When data is inserted, a row can reside on any suitable page according to the allocation strategy.

The advantage of a heap is relatively flexible row insertion because key order does not need to be maintained across the entire structure. A full table scan can traverse the allocated pages. However, finding a row by key usually requires a secondary index pointing to a row locator, or scanning many pages if no suitable access path exists.

A heap does not mean data is arranged completely randomly on disk; the engine can still allocate by extent, write in contiguous regions, or leverage caching. The concept simply means no physical order is maintained according to a specific clustered key.

### 4.2. Clustered Organization

In some DBMSs, a clustered index or clustered organization sorts or organizes rows according to a clustering key. The leaf pages of the structure may store the data rows directly, or use an equivalent mechanism leading to the rows. Searching by the clustering key and scanning a key range can achieve better locality because rows with nearby keys tend to reside near each other in the storage structure.

Clustered organization can eliminate the lookup step from a secondary index to a heap, but it incurs the cost of maintaining order. Inserting a key into the middle of an existing range may require a page split or data movement. Updating the clustering key may force the row to relocate. Secondary indexes in some engines must also carry the clustered key as the row locator, increasing secondary index size when the clustered key is wide.

Not all DBMSs share the same concept of a clustered index. For instance, some engines organize tables as a clustered B-tree, some allow specifying clustering as a physical property, while some heap-oriented systems do not maintain a continuous clustered index in this manner. You need to understand the exact behavior of the platform you are using.

### 4.3. Comparing Heap and Clustered Organization

| Aspect | Heap | Clustered organization |
|---|---|---|
| Row order | Not maintained by a specific key | Organized by clustering key or rule |
| Row insertion | Flexible, placed on pages with free space | May need to maintain position by key |
| Key lookup | Usually requires a secondary index or scan | Can go directly through the clustered structure |
| Range scan | Depends on secondary index and row locations | Can leverage key-based locality |
| Key update | Usually does not move row solely due to regular key change | May relocate the row or cause splits |
| Maintenance cost | Concentrated in the heap and secondary indexes | Additional cost to maintain order and secondary index locators |

There is no single optimal choice for every workload. Consider common read queries, insert/update patterns, key size, scan ranges, and maintenance costs.

## 5. The Path from Key Through a B-tree to a Record

### 5.1. Conceptual B-tree/B+ Tree Structure

A B-tree or B+ tree index organizes keys in sorted order for efficient searching, comparisons, and range scans. The structure typically consists of:

- **Root page:** the starting point of a search.
- **Internal pages:** contain separator keys and pointers to child pages.
- **Leaf pages:** contain index keys and information leading to rows, or the row data itself depending on the index type.

Leaf pages in a B+ tree are typically linked together to support sequential scans in key order. Tree height grows slowly with the number of keys because each internal page can point to many child pages.

### 5.2. Index Lookup on a Heap

Suppose the `users` table is stored as a heap and has a B-tree index on `user_id`. Query:

```sql
SELECT user_id, email
FROM users
WHERE user_id = 42;
```

If the index does not cover the `email` column, the conceptual path may be:

```text
SQL predicate: user_id = 42
          |
          v
       Root page
          |
          v
     Internal page(s)
          |
          v
        Leaf page
   key=42, row locator
          |
          v
    Heap data page
          |
          v
       Row slot
          |
          v
  Check visibility / return email
```

First, the engine traverses from the root through internal pages to the leaf page containing key 42. The leaf entry provides the row locator. Next, the engine accesses the heap page, locates the corresponding slot, checks whether the row version is visible, and reads the `email` column.

This path may require multiple page accesses: the B-tree pages and the heap page. If the heap page is not yet in the buffer pool, the engine may have to read it from storage. If many searched keys are scattered across many heap pages, access can turn into expensive random I/O.

### 5.3. Lookup via a Clustered Index

If a clustered structure stores rows at the leaf pages ordered by `user_id`, a key lookup can lead directly to the leaf page containing the record. In that case, an extra lookup step to a separate heap is not necessarily needed. For queries reading many consecutive rows by key, the rows can exhibit better locality.

However, this does not mean every clustered index returns data without additional page accesses. Some engines have separate locator or overflow structures; wide rows may store data off-page; MVCC may require visibility checks. Always inspect the execution plan and actual metrics.

### 5.4. Scanning a Key Range

Consider the query:

```sql
SELECT user_id, email
FROM users
WHERE user_id >= 1000 AND user_id < 2000;
```

A B-tree can locate the first matching leaf, then traverse consecutive leaf pages until exceeding the upper bound. If the needed rows have good locality, a range scan can reduce positioning overhead and take better advantage of sequential reads compared to many independent lookups.

The number of rows in the range and the columns to be returned determine whether the index remains a good choice. If the key range returns most of the table and requires many columns not present in the index, a table scan may be cheaper than a series of lookups.

## 6. Access Paths Through Other Index Types

### 6.1. Hash Index

A hash index uses a hash function to map a key to a corresponding bucket or storage region. Conceptually, it suits equality comparisons on the key, but it does not provide key ordering to support range scans like a B-tree. Hash collisions can cause a single bucket to hold multiple entries requiring further checking.

Hash index support, data type limitations, scaling behavior, and crash durability depend on the DBMS. You should not choose a hash index solely because a query has an equality predicate; B-trees also handle equality well and generally support ranges, ordering, and many other query patterns.

### 6.2. Covering Index and Index-Only Access

A covering index contains all the columns needed to filter, join, or return the query's results. When this applies, the engine can retrieve data directly from the index leaf without going back to the main data page for each row.

For example, if a query searches by `user_id` and only returns `email`, an index consisting of key `user_id` and auxiliary column `email` can cover the query. The mechanism for adding auxiliary columns varies by DBMS; some platforms use `INCLUDE`, while others store columns in the leaf in different ways.

Index-only access can reduce data page reads, but a wider index consumes more storage space, reduces key density on leaf pages, and increases write and cache maintenance costs. Some engines still need to check visibility or visit the table in certain cases. Measure actual heap/table fetches rather than relying solely on the plan operator name.

### 6.3. Composite Index

A composite index contains multiple columns in a defined order. Column order affects prefix searching, range scans, and sorting capabilities. With an index `(tenant_id, created_at)`, a query filtering on `tenant_id` and bounding `created_at` can typically utilize both parts of the key. A query filtering only on `created_at` may not use this structure effectively depending on the engine and statistics.

Choosing column order requires examining actual query predicates, selectivity, access patterns, sort orders, and other queries sharing the same index. Do not simply put the highest-NDV column first while ignoring query patterns, equality predicates, range predicates, and ordering requirements.

## 7. Buffer Pool: Is the Page in Memory or Must It Be Read from Storage?

### 7.1. Logical Reads and Physical Reads

The buffer pool (or buffer cache) holds data and index pages that have been read into memory. When a query needs a page, the engine checks whether that page is already in the cache.

- **Logical read/buffer hit:** the query retrieves the page from the memory buffer. This is still a page access and consumes CPU, though it does not necessarily trigger storage read I/O.
- **Physical read/buffer miss:** the page is not in the cache, so the system must read it from the storage layer. Latency depends on the device, I/O queues, OS or storage caches, network, and many other factors.

A query with many logical reads and few physical reads can still consume significant CPU due to traversing many pages or processing many records. Conversely, a small number of random physical reads can cause high latency if storage is slow or I/O load is high.

Metric names and counting methods vary across DBMSs. Some systems count logical reads per buffer pin/fetch, while others expose buffer hits, page reads, read-ahead, or other indicators. Read the metric definitions before comparing them.

### 7.2. Locality and Access Patterns

Sequential access reads pages in nearby order or in streams that storage can serve efficiently. Random access jumps across many non-contiguous pages. Modern storage devices can narrow the gap compared to traditional spinning disks, yet locality still affects caching, read-ahead, seek/positioning counts, and I/O management overhead.

If a query looks up 10 keys located on 10 different pages, it may require multiple page accesses. If a query scans 10,000 consecutive rows within a page region with good locality, the system can prefetch and stream-process them more efficiently. The number of rows returned is not enough to predict cost; page count and access patterns matter greatly.

### 7.3. Read Amplification

Read amplification is a situation where the system must read or process significantly more data than the query actually needs. An example is a query returning 100 rows that must traverse thousands of pages or perform many lookups. Causes may include an unsuitable index, non-sargable filter predicates, scattered data, wide rows, or a query requesting too many columns.

To evaluate it, compare rows returned against rows examined, logical/physical page reads, key lookup/heap fetch counts, and intermediate data volume. An index might reduce the number of scanned index pages while still causing thousands of heap accesses; you must look at the entire path.

## 8. Inserts, Updates, Page Splits, and Fragmentation

### 8.1. Full Pages and Page Splits

When inserting a key into a B-tree, if the leaf page has room, the engine can place the new entry on that page. If the page lacks sufficient space, the engine may have to split the page (page split) or use another page allocation and linking strategy. Splits increase write work, can create additional pages, and affect the locality of subsequent scans.

With clustered organization, inserting a key into the middle of a key range may require a split to preserve order. With a heap, inserts generally find a page with free space per the allocation mechanism; however, secondary indexes can still split when entries are added.

### 8.2. Fill Factor and Reserve Space

Some DBMSs allow leaving a percentage of free space on pages when creating or rebuilding an index. This reserve space helps reduce splits during future inserts or updates, especially for workloads inserting keys into the middle of pages.

A lower fill factor increases the number of pages that must be stored and can increase read I/O; a higher fill factor saves initial space but can cause splits to occur more frequently. The appropriate value depends on key sequentiality, write ratio, update patterns, and data growth rates. You should not choose a fill factor based on a single default number for every index.

### 8.3. Fragmentation and Locality

Fragmentation can refer to a state where pages in key order are no longer physically close to one another or contain excessive inefficient empty space. The exact meaning and fragmentation metrics vary across DBMSs and storage types.

Fragmentation does not always slow queries down noticeably, especially on storage with different access characteristics or when data mostly resides in cache. Before rebuilding/reorganizing an index, identify the type of fragmentation, index size, scan ratio, physical read count, and write/maintenance costs. Index maintenance also consumes I/O, CPU, and log space, and can impact concurrency.

## 9. Page Locks, Latches, and Transaction Locks

To read or modify a page in the buffer pool safely, the engine needs mechanisms to synchronize access to internal structures. Some systems use latches or page latches to protect a page for a brief duration while reading/writing in-memory structures. Transaction locks, on the other hand, protect data correctness and isolation according to transactional semantics.

These two mechanisms serve different purposes. A query may wait on a lock because another transaction holds a lock on a row or data range; it may also wait on a latch because multiple threads are concurrently accessing or modifying an internal page. Wait event names and implementations vary by engine.

If you observe waits related to page latches or buffer contention, identify the hot page or structure, concurrency level, insert/update patterns, and write-concentrated indexes. If you observe lock waits, find the lock-holding transaction, access order, and transaction duration. Increasing connection counts or changing the access path without identifying the contention type may fail to resolve the root cause.

## 10. Example: Tracing an Access Path and Evaluating Performance

Suppose the `orders` table has 50 million rows. The application frequently runs two queries:

```sql
-- Query A: fetch a single order by primary key
SELECT order_id, customer_id, status
FROM orders
WHERE order_id = 900001;

-- Query B: fetch orders for a customer within a time range
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 1200
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-01 00:00:00';
```

Query A is an equality lookup on a unique key. If `order_id` is a clustered key or a suitable B-tree index, the engine can traverse a few tree pages to reach the record. If a secondary index points to a heap, an additional data page read may be needed. If the pages are already in the buffer pool, the access may not require any physical read.

Query B filters on two columns and can return multiple rows. A composite index `(customer_id, created_at)` can support finding the customer prefix and scanning the time range. If the query returns other columns not present in the index, the engine may have to look up each row in the table. If a customer has a very large number of orders, the lookup count can be high; a range-based or table scan plan may be cheaper depending on the fraction of data needed.

To choose an optimization approach, collect:

| Metric | Question to answer |
|---|---|
| Estimated/actual rows | Are the optimizer's row estimates close to actuals? |
| Logical reads | How many pages did the query touch in the buffer pool? |
| Physical reads | How many pages had to be fetched from the storage layer? |
| Key lookup/heap fetch | How many times did execution go back from an index leaf to a data page? |
| Buffer hit ratio and cache state | Do pages usually reside in memory or must they be read from storage? |
| Row width | How wide is each row, and are there large or overflow columns? |
| Wait events | Is the query waiting on I/O, locks, latches, or other resources? |
| Actual elapsed/CPU time | How do latency and CPU consumption change? |

If Query A needs very few pages yet remains slow, examine physical read latency, lock/latch waits, and visibility checks. If Query B triggers many heap fetches, evaluate whether a covering index makes sense, how much wider the index becomes, and the resulting write cost. If logical reads are high, examine whether pages can be reduced via indexing, earlier filtering, or reading fewer columns.

## 11. Access Path Investigation Workflow

1. **Identify the workload.** Select critical queries, execution frequency, parameter distribution, rows returned, and read/write ratio.
2. **Read the execution plan.** Note scans/seeks, joins, key lookups, heap fetches, index-only access, estimated/actual row counts, and loop counts.
3. **Understand the storage organization.** Determine whether the table is a heap, clustered organization, partitioned, or another structure; understand the row locator and index types used.
4. **Measure pages and I/O.** Collect logical reads, physical reads, read-ahead, buffer hits, temp I/O, and storage wait times if provided by the DBMS.
5. **Check locality and density.** Examine page counts, row width, fragmentation, page splits, fill factor, and key concentration.
6. **Check synchronization.** Distinguish between lock waits, latch/page contention, and I/O waits. Identify hot resources or pages if present.
7. **Formulate a hypothesis.** For example: a secondary index causes too many heap lookups; an index is too wide; a query scans too many pages due to missing filter predicates; a clustered key causes frequent splits; intermediate data is too large.
8. **Test one controlled change.** Consider modifying an index, adding covering columns, adjusting key order, or rewriting predicates to enable a suitable access path or improve locality.
9. **Re-measure and check write impact.** Compare under the same scenario, data, and load state; also check insert/update speed, index size, logging, locks/latches, and related queries.

Do not draw conclusions solely from the plan changing from a table scan to an index seek. Inspect total page counts, lookup counts, and actual execution time. An index seek can still be expensive if it leads to a huge number of scattered reads.

## 12. Common Mistakes When Reading Access Paths

- **Assuming each row is one I/O:** multiple rows can share the same page; the engine reads the page into the buffer and processes multiple rows in memory.
- **Treating page size as identical across all engines:** page size and physical layout depend on the DBMS, version, and configuration.
- **Equating a heap with completely random data:** a heap does not maintain key order, yet allocation and caching can still create locality.
- **Assuming a clustered index is always faster:** clustered organization benefits certain query patterns but increases the cost of maintaining order and writes.
- **Ignoring table lookups:** a secondary index may find keys quickly yet still have to read heap pages for every row.
- **Assuming covering indexes are free:** wide indexes consume storage, increase write costs, and can reduce leaf page density.
- **Equating logical reads with physical reads:** logical reads still consume CPU; physical reads depend on cache and storage.
- **Confusing locks with latches:** these two mechanisms protect different things and must be investigated according to the actual wait type.
- **Rebuilding indexes on a schedule without measuring:** maintenance has a cost and is only useful when fragmentation genuinely impacts the workload.
- **Optimizing only read queries:** new access paths and indexes can slow down inserts, updates, and deletes.

## 13. Self-Check Exercises

**Exercise 1.** A B-tree index on a heap locates the required key and returns a row locator. Why might the query still have to read an additional data page?

*Hint:* Because the leaf entry only contains the key and the row locator; if the query needs columns not present in the index, the engine must access the heap page, find the slot, and check record visibility.

**Exercise 2.** A query returns 200 rows via an index seek but performs 200 heap fetches across 200 different pages. Which metrics should be checked to evaluate whether this is a bottleneck?

*Hint:* Check logical/physical reads, cache hits, time per read, row width, number of columns to return, locality, and the feasibility of using a covering index. Also account for write costs and size if adding columns to the index.

**Exercise 3.** A table is organized by an ascending clustered key. A workload that randomly inserts keys into the middle of the range frequently encounters page splits. Why does this happen and what can be investigated?

*Hint:* The target page may already be full; splits create additional pages and update the tree structure. Check insert key distribution, page split rate, fill factor, fragmentation, and write costs.

**Exercise 4.** A query has many logical reads but very few physical reads. Does this prove the query is efficient?

*Hint:* No. Caching avoids storage reads, but the query may still traverse too many pages, consume CPU, and create read amplification. Inspect page counts, rows examined, CPU time, and the access path.

## 14. Key Takeaways for Optimization

Data pages are a fundamental unit for understanding storage, the buffer pool, and I/O. Records are located within pages using the DBMS's mechanism; an index can lead directly to a row, lead to a row locator in a heap, or provide enough columns that the query does not need to revisit the table. Heap and clustered organizations produce different characteristics for inserts, scans, and locality.

When analyzing a query, trace the path from the key predicate to the index pages, row locator, data page, and record check step. Then compare page counts, logical/physical reads, lookups, timing, caching, and wait events. A good access path must fit both read and write workloads, reduce actual work, and be verified through measurement under comparable conditions.
