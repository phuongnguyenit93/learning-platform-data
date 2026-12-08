# B+-Trees from the Perspective of a Device-Stored Index

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we select data structures based on invariants, required operations, and time and space costs. In the **External-Memory Data** chapter, the B+-tree is a key structure for building indexes on datasets larger than RAM. The central idea when viewing a B+-tree as a storage-device index is organizing the tree by **pages** so that each node read fetches many keys and pointers in a single data transfer.

B+-trees commonly appear in database management systems, key-value stores, and some filesystems. They support key lookups, range searches, and ordered data traversal with low device-access counts.

## 1. Why Are External-Memory Data Structures Needed?

When data fits completely in RAM, cost is usually described in comparisons, assignments, or processing steps. With data on SSDs or hard disks, an operation may have to wait to read or write an entire data page. Page transfer time is typically much larger than the time to compare a few keys already in RAM.

Therefore, we must distinguish two types of cost:

- **CPU cost:** comparing keys, finding positions within a node, computing indices, and updating pointers.
- **I/O cost:** the number of pages that must be read from the device into RAM or written from RAM back to the device.

The external-memory I/O model typically uses two parameters:

- M: internal memory (RAM) capacity available to the algorithm.
- P: size of a page or data transfer block between device and RAM, in bytes.

One page read counts as one I/O, regardless of how many keys the page holds. The goal of index design is to reduce the number of pages accessed while using each page to hold many related items.

For example, if a tree node holds only one key and one pointer, searching millions of records may have to traverse many levels. If each page holds hundreds of keys and pointers, one page read eliminates many search branches at once. This is why external-memory search trees are typically wide and shallow.

## 2. Structure of a B+-Tree

A B+-tree is an ordered, balanced search tree consisting of two kinds of nodes:

- **Internal node:** holds separator keys and pointers to child nodes. It guides searches to the correct branch.
- **Leaf node:** holds data entries sorted by key. Leaves are usually linked in ascending order to support range scans.

Several core invariants:

1. All leaf nodes are at the same depth. Paths from the root to any leaf have the same number of levels.
2. Keys within each node are sorted in ascending order.
3. Separator keys in internal nodes partition the key domain into disjoint intervals corresponding to subtrees.
4. All index data entries reside at the leaf level. Internal nodes only store routing information.
5. Non-root nodes usually must maintain a minimum utilization, typically around half of capacity depending on the B+-tree variant's convention.

High-level shape:

~~~text
                       [ 40 | 70 ]             root page
                      /     |     \
                     /      |      \
          [10,20,30] -> [40,50,60] -> [70,80,90]
             leaf 1       leaf 2        leaf 3
                 leaves linked in key order
~~~

In the example, the separator keys are 40 and 70. We use the convention that each separator key is the **smallest key of the right subtree**. Thus:

- The first pointer leads to keys smaller than 40.
- The second pointer leads to keys from 40 up to strictly less than 70.
- The third pointer leads to keys 70 and above.

Separator conventions can differ across implementations, yet what matters is that searches and split/merge operations remain consistent with the chosen convention.

### How Does a B+-Tree Differ from a B-Tree?

In a B-tree, keys and records can appear in both internal nodes and leaf nodes. In a B+-tree, the leaf level holds all data entries; internal nodes store only separator keys and pointers. Because internal nodes do not have to reserve room for record payloads, they can generally hold more branches. Linked leaves also make scanning a key range natural.

For a database index, a leaf entry may be a `(key, record_location)` pair, or it may hold the full record if it is a clustered index. Hence, "data resides only at the leaves" refers to index data entries; full records may be stored directly in the leaves or on separate data pages depending on index type.

## 3. How Is a B+-Tree Page Laid Out?

Devices typically transfer data in pages. Thus, a B+-tree node is usually designed to fit one fixed-size page or a small number of pages. Actual page size depends on the system; 4 KiB or 8 KiB are common examples, not mandatory rules.

An internal node page may contain:

~~~text
+------------------------------------------------------+
| Header | key count | K1 | K2 | ... | Kt              |
+------------------------------------------------------+
| Child0 | Child1 | Child2 | ... | Childt              |
+------------------------------------------------------+
~~~

If there are t separator keys, the internal node has t + 1 child pointers. Pointers refer to child pages, usually identified by a page ID or logical address assigned by the page manager.

A leaf page may contain:

~~~text
+------------------------------------------------------+
| Header | entry count | entry1 | entry2 | ... | entryq|
+------------------------------------------------------+
| previous leaf page ID | next leaf page ID            |
+------------------------------------------------------+
~~~

Each leaf entry typically consists of a key and reference information to the record. In a secondary index, the reference may be an RID (record identifier) or the record's primary key. In a clustered index, row data may be organized directly in key order at the leaf level.

The header may hold node type, current key count, node level, page ID, version information, or page management metadata. Specific details vary by system. Some implementations use a slot array to support variable-length entries; thus, actual capacity depends on both byte count and internal page management structures.

### Capacity and Branching Factor

Let:

- P be the number of bytes in a page.
- Hᵢ be the header bytes of an internal node.
- k be the average bytes of a separator key.
- p be the bytes of a page pointer.

If an internal node has at most F pointers and F - 1 keys, the approximate capacity bound is:

\[
H_i + Fp + (F-1)k \le P
\]

Which gives the maximum branching factor:

\[
F \le \left\lfloor \frac{P-H_i+k}{p+k} \right\rfloor
\]

For a leaf page, if each entry consists of a key, record reference, and average slot overhead s, the maximum capacity L satisfies:

\[
H_l + L(k+r+s) \le P
\]

where Hₗ is the leaf page header and r is the size of the record reference. This formula is a simplified model; variable-length keys, prefix compression, slot directories, and other metadata change actual capacity.

We see that F and L increase when pages are larger, keys are shorter, or references are smaller. Longer keys mean fewer entries per page, lower fanout, and potentially taller trees. This is why key size is an important decision when designing indexes.

## 4. Why Is Tree Height Small?

Suppose each internal node has on average F children and each leaf holds on average L entries. If the tree has N data entries, the number of leaf pages is roughly N/L. Each level above reduces the number of pages to manage by roughly a factor of F.

If the tree has H page levels from root to leaf, we have the approximate relation:

\[
N \approx L \cdot F^{H-1}
\]

Therefore:

\[
H \approx 1 + \log_F(N/L)
\]

This is an estimate when nodes have the assumed average fill level. When analyzing worst-case bounds, one must use the minimum guaranteed capacity for non-root nodes.

Illustrative example with a 4 KiB page:

- Internal node header: 64 bytes.
- Average separator key: 16 bytes.
- Page pointer: 8 bytes.

Then the approximate maximum pointer count is:

\[
F = \left\lfloor \frac{4096-64+16}{16+8} \right\rfloor = 168
\]

Suppose each leaf entry has a 16-byte key, 8-byte RID, and 4-byte slot; leaf header is also 64 bytes:

\[
L = \left\lfloor \frac{4096-64}{16+8+4} \right\rfloor = 144
\]

With one million data entries, the number of leaf pages at maximum fullness is roughly 6,945. If internal nodes can manage about 168 child pages, one internal level of roughly 42 pages suffices to point to all leaves; one root page can point to those internal pages. The illustrative tree has roughly three page levels: root, internal level, and leaves.

Actual numbers are usually higher because pages are not always full, keys may be longer than assumed, and systems leave space for updates. Nonetheless, the example shows that large fanout allows an index to hold very many records with few page reads.

## 5. Searching a Key: Each Level Is One Page Routing Step

To find key x, start from the root page:

1. Read the root page if it is not already in cache/buffer.
2. Find the position of x in the sorted sequence of separator keys.
3. Select the pointer corresponding to the interval containing x.
4. Read the child page and repeat until reaching a leaf.
5. Search for x among the leaf entries. If the leaf holds an RID, use the RID to read the corresponding record when needed.

With the convention that a separator key is the smallest key in the right subtree, we pick the pointer via the first position of a separator key strictly greater than x, equivalently using `upper_bound` on the separator key array. If x equals a separator key, we go to the right subtree.

If multiple records share the same key value, the index must define how to order and locate them. A common approach is using a composite key like `(key_value, RID)`, where the RID distinguishes records with equal key values. As a result, leaf order is deterministic and search can route to the exact entry. If an index stores non-unique keys without a tie-breaker component, finding all matching records must also handle duplicate values spanning multiple leaf pages.

Pseudocode:

~~~text
find_leaf(root_page, x):
    page = read_page(root_page)

    while page is internal:
        i = upper_bound(page.separators, x)
        page = read_page(page.children[i])

    return page


find_record(root_page, x):
    leaf = find_leaf(root_page, x)
    i = lower_bound(leaf.keys, x)

    if i < leaf.entry_count and leaf.keys[i] == x:
        return leaf.entries[i]
    return NOT_FOUND
~~~

Within a single node, locating the key position can use binary search, taking O(log F) comparisons. Yet when data is on a device, page reads are usually the dominant factor. If the tree has H levels, one search needs at most about H page reads when no pages are cached. The root page and upper-level pages are usually kept in the buffer pool or page cache, so an actual query may only have to read the leaf page from the device.

The I/O complexity for a key search is:

\[
O(\log_F N)
\]

With large F, the number of levels grows very slowly with N. If a secondary index yields an RID, reading the base record may incur one extra I/O or many random I/Os. If the query only needs columns already in the index (a covering index), the system can return results straight from the leaf and avoid reading base data pages.

## 6. Range Queries Exploit Links Between Leaves

A major advantage of B+-trees is that leaves are linked in key order. To retrieve keys in the interval [a, b]:

1. Use standard search to reach the first leaf that could contain a.
2. Find the first position with key not less than a.
3. Read entries in order within the leaf.
4. At the end of the leaf, follow the `next` pointer to the next leaf.
5. Stop upon hitting a key greater than b or reaching the end of the leaf chain.

Pseudocode:

~~~text
range_scan(root_page, a, b):
    leaf = find_leaf(root_page, a)
    i = lower_bound(leaf.keys, a)

    while leaf exists:
        while i < leaf.entry_count:
            entry = leaf.entries[i]

            if entry.key > b:
                return

            if entry.key >= a:
                emit(entry)

            i = i + 1

        if leaf.next_leaf is null:
            return

        leaf = read_page(leaf.next_leaf)
        i = 0
~~~

If the result has K entries and each leaf page holds about L entries, the number of pages to read is roughly:

\[
O(\log_F N + K/L)
\]

The first part is the cost of finding the starting leaf; the second part is the number of leaf pages scanned to fetch results. This is a strength of B+-trees compared to structures optimized only for equality checks.

Leaf links are logical links in key order. Two logically consecutive pages do not necessarily sit adjacent on the storage device. If pages are placed nearby, sequential reading can be more efficient; if they are scattered, the system still reads one page at a time, though physical access costs may differ.

With a clustered index, records are physically ordered close to key order, so range queries generally read data efficiently. With a non-clustered secondary index, returned RIDs can point to many scattered data pages; the cost of fetching records can be substantially larger than scanning the index itself. Query executors sometimes sort or batch RIDs to reduce random reads.

## 7. Insertion and Page Splitting

When inserting a new key, we locate the appropriate leaf and insert the entry at the right position to preserve order.

If the leaf page has space, the operation can complete by updating the page. If the page is full, we must split:

1. Insert the new entry into a temporary ordered sequence.
2. Divide the entries into two leaf pages according to the split policy.
3. Update `next` and `previous` links of the affected leaves.
4. Copy the smallest key of the right leaf up to the parent node as a separator key.
5. If the parent node is full, continue splitting internal nodes and pushing separator keys upward.
6. If the root overflows, create a new root with two pointers to the two split halves of the tree.

For example, a leaf with capacity of three entries:

~~~text
Before insertion:
[10, 20, 30]

Insert 25, temporary page:
[10, 20, 25, 30]

After split:
[10, 20]  ->  [25, 30]

Separator key 25 is added to the parent node.
~~~

For leaves, the separator key is copied up to the parent and remains in the right leaf because it is an actual data key. When splitting an internal node, a separator key is pushed up to the parent according to B+-tree split rules; pointers are divided into two groups so each new node governs its exact key range.

Page splits can increase write counts: the old page is updated, a new page is written, and the parent node must also change. If splitting propagates to the root, tree height grows by one level. Still, thanks to capacity bounds and balancing, height grows slowly with entry count.

## 8. Deletion, Borrowing, and Merging Pages

When deleting a key, we find the leaf containing it and remove the entry. If the page still has enough entries to meet the minimum threshold, we simply write back the page and possibly update a separator key if the smallest value in a subtree changed.

If a page falls below the minimum (*underflow*), the tree can restore invariants in two ways:

- **Borrowing or redistribution:** take one or more entries from a sibling page with the same parent. Then update the separator key in the parent.
- **Merging:** if borrowing cannot satisfy the minimum bound, merge two adjacent pages into one, update leaf links if they are leaves, and remove the separator key and redundant pointer from the parent.

If the parent node also underflows after removing the separator key, rebalancing can propagate upward. If the root ends up with only one child, the old root can be discarded and the child becomes the new root, reducing tree height by one level.

The minimum threshold is usually set near half capacity for non-root nodes. The root has its own rule: it can have fewer children than normal internal nodes, and when the tree has only a single leaf, that leaf itself is the root.

In some systems, deletions may be performed using tombstones or marking entries invalid to clean up later. This reduces immediate update work, yet increases the need for reorganization and can leave pages with wasted space.

## 9. Maintaining a Durable Index on a Device

A B+-tree stored on a device must guarantee that its pages still form a valid tree after a process crash or power loss. A page split typically involves multiple writes: new page, old page, parent node, and possibly the root. If only part is written before stopping, the tree can lose links or point to incomplete pages.

Storage systems usually employ a durability mechanism such as write-ahead logging (WAL), shadow paging, or copy-on-write. The general idea is to write sufficient recovery information before publishing structural changes, or create a new version and atomically switch the root reference safely. Specific mechanisms depend on the database system.

Additionally, the page manager must address:

- **Buffer pool/page cache:** keep frequently used pages in RAM, especially the root and upper levels.
- **Page ID and free-space management:** stable page identifiers, allocating new pages, and reusing freed pages.
- **Latches and concurrency locks:** protect pages when multiple threads search or update concurrently; updates may require locks across multiple levels.
- **Checksums and page verification:** detect corrupted pages or invalid reads.
- **Concurrent splits/merges:** ensure search threads still route accurately while page structure is changing.

These mechanisms do not alter the logical invariants of a B+-tree, yet determine whether the index can be used safely in a real storage system.

## 10. Which Queries Suit a B+-Tree?

A B+-tree is suitable when an application needs one or more of the following operations:

- Finding records by key using equality.
- Finding all keys within a range, such as timestamps from start of day to end of day.
- Retrieving records in ascending/descending order and supporting key-based pagination.
- Maintaining an updatable index as data is inserted or deleted.
- Searching by a prefix of a multi-column index when column order and query predicates match.

A B+-tree is not the optimal choice for every query type. If only equality checks are needed and ordering is unnecessary, a hash table may be more suitable. If data is small and fits entirely in RAM, an in-memory search structure can be simpler. If queries involve full-text search, approximate search, or vector search, specialized index structures may be needed.

With multi-column indexes, key order matters. For example, an index on `(customer_id, created_at)` supports filtering by `customer_id`, followed by a `created_at` range within each customer. A query filtering only `created_at` without constraining `customer_id` may not gain the full benefit of that key ordering.

## 11. Factors Affecting Performance

**Page size.** Larger pages typically increase fanout and reduce height, yet may read more bytes for queries needing only a small entry. Overly large pages also raise write cost when updating a single entry.

**Key length.** Long keys reduce the number of separator keys in internal nodes and entries in leaves. Short surrogate keys or order-preserving prefix compression can be considered.

**Fill factor.** Nearly full pages save space when data rarely changes, yet split easily under new insertions. Leaving free space reduces split frequency in write-heavy workloads.

**Data clustering.** With a clustered index, range scans can read record pages in roughly nearby order. With a secondary index, following RIDs to base records can generate many random reads.

**Caching.** If the root and upper levels usually reside in RAM, the I/O cost of a search is primarily reading the leaf page. Thus, counting logical levels alone is not enough; measure cache hits, page reads, and page writes.

**Key distribution.** Monotonically increasing sequential insertions often concentrate on one side of the tree. Some systems adapt split and fill-factor strategies to avoid wasting pages or creating a hotspot on the rightmost edge.

## 12. Comparison with Other Index Structures

| Criterion | B+-tree | Hash table | Sorted array |
|---|---|---|---|
| Key lookup | Good, proportional to tree levels | Good on average for equality | Good with binary search |
| Range query | Good thanks to ordering and leaf links | Not directly suitable | Good with contiguous scan |
| Ordered traversal | Natural | No key ordering | Natural |
| Insert / delete | Involves split, merge, or redistribution | Involves collision handling and resizing | May require shifting many entries |
| Suitability for large on-disk data | Very suitable | Depends on variant; hard for range queries | High update and maintenance cost |

B+-trees balance lookups, range queries, and updates. Hash tables can lower key-lookup cost yet do not provide key ordering. Sorted arrays support search and scanning well, but inserts/deletes are typically expensive when data is large and stored across pages.

## 13. Initial Bulk Loading and Index Verification

If an index must be built from a large existing dataset, inserting keys one by one can cause many reads, writes, and page splits. **Bulk loading** is usually more efficient:

1. Sort entries by key.
2. Pack entries into leaf pages in order, maintaining a target fill factor.
3. Link leaf pages in key order.
4. Build internal node levels from separator keys and pointers to the level below.
5. Repeat until a single root page remains.

Building bottom-up exploits sorted order and reduces intermediate tree updates. After creation, the system should verify invariants:

- Keys on each page are properly sorted.
- Key ranges of subtrees do not overlap and match separator keys.
- All paths from root to leaf have the same depth.
- Leaf pages are linked in proper order with no skipped pages.
- Every referenced page ID is valid and no links point to freed pages.
- Entry counts and capacity bounds on each page follow implementation rules.

One can also verify by scanning all leaves to confirm global order, then comparing results against search queries on a sample set of keys.

## Conclusion

When stored on a device, a B+-tree is a page-oriented index with high fanout. Internal nodes hold separator keys and page pointers; leaf nodes hold data entries sorted by key and are usually linked together. Because the tree stays balanced with many branches per page, searches require page reads logarithmic in entry count; range queries begin with a single leaf lookup and scan consecutive leaves. Insertions and deletions maintain structure through splitting, borrowing, merging, and updating separator keys. Final performance also depends on page size, key length, fill factor, record placement, caching, and durability mechanisms.
