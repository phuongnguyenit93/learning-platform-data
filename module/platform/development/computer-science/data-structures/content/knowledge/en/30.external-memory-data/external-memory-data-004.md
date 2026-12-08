# Page-Aligned Node Design and Exploiting Sequential Scans

## Why Do External-Memory Data Structures Need Specialized Design?

Arrays, search trees, and hash tables are usually introduced under the assumption that data resides in RAM. When data is larger than main memory, programs must read and write data through storage devices. At that point, access cost depends heavily on the number of data transfers between storage and RAM, not just the number of CPU comparisons or computations.

Storage devices transfer data in blocks or pages. Consequently, reading a small element usually triggers loading the entire page containing that element. If a program repeatedly accesses scattered pages, I/O wait time can dominate processing time. Conversely, if one read brings in a lot of useful data and the program processes it consecutively, the I/O cost is amortized over many records.

In the data structures module, we learn to choose arrays, linked lists, trees, heaps, hash tables, and graphs based on operations along with time and space complexity. For external-memory data, one more question must be added: **how many pages must each operation read or write?** Designing page-sized nodes and organizing sequential scans are two key ways to reduce I/O counts.

## The External-Memory I/O Model

A simple commonly used model has three parameters:

- `N`: number of data elements or records.
- `B`: number of elements that fit in one I/O block/page.
- `M`: number of elements that can be held in main memory for simultaneous processing.

Reading or writing a single page counts as one I/O. Computations on data already in RAM are treated as free in basic I/O analysis. This model does not capture every characteristic of SSDs, HDDs, or distributed storage, yet helps compare data organizations.

If all `N` elements are read page by page, the required number of I/Os is approximately:

`ceil(N / B)`

Therefore, sequentially scanning all data has I/O complexity `O(N/B)`. Meanwhile, if every search must read a new page at a hard-to-predict location, one operation can cost nearly one I/O even when only a single record is needed.

We must distinguish two types of complexity:

| Metric | Question answered | Example |
|---|---|---|
| CPU time | How many comparisons and computations are needed? | Binary search inside a page takes `O(log B)` comparisons |
| I/O complexity | How many pages must be read/written? | Searching a page in a B-tree takes `O(log_B N)` I/Os |

An algorithm with few comparisons can still be slow if it causes many random page reads. Conversely, scanning many records can be efficient if they lie in pages read sequentially.

## Why Should a Tree Node Fit One Page?

In RAM, a binary tree node typically has two branches. For external-memory data, a binary tree can become too tall: each level may force the program to read a different page. B-trees and B+-trees solve this by storing many keys and many children in a single node.

A node sized close to one page allows a single I/O to load all keys and pointers needed at that level. Because each node has many branches, tree height drops significantly. If a node has an average branching factor `f`, height scales as `O(log_f N)` instead of `O(log₂ N)`.

Let `f` be roughly the maximum branching factor of a node. When pages are larger or each key and pointer is smaller, a node can hold more branches. However, one should not blindly maximize key count at all costs: a node also needs headers, metadata, free space for updates, error-checking info, and possibly variable-length data.

### Estimating a Node's Branching Factor

Suppose a page has size `P` bytes. An internal node stores:

- `p` pointers to child nodes, each pointer `c` bytes.
- `p - 1` separator keys, each fixed-size key `k` bytes.
- Header and metadata totaling `h` bytes.

The condition for the node to fit in one page is:

`p*c + (p - 1)*k + h <= P`

Which implies:

`p <= floor((P - h + k) / (c + k))`

For example, a page with `P = 4096` bytes, header `h = 64` bytes, and keys and pointers both `8` bytes long gives:

`p <= floor((4096 - 64 + 8) / 16) = 252`

An internal node can hold up to about `252` pointers and `251` keys under this simplified assumption. Actual numbers are usually lower due to memory alignment, slot directories, checksums, free space, variable-length keys, or system metadata.

If a tree has a branching factor around `200`, the number of levels needed to route to billions of keys is much smaller than in a binary tree. Each level can still require one I/O if the page is not cached, so reducing height usually provides a direct benefit.

### Visual Example of a Node

An internal node has separator keys in order:

~~~
+------------------------------------------------+
| Header | K1 | K2 | K3 | ... | Kt               |
+------------------------------------------------+
|  P0  |  P1  |  P2  |  P3  | ... | Pt           |
+------------------------------------------------+
~~~

If the search key is smaller than `K1`, follow `P0`; if it lies between `K1` and `K2`, follow `P1`; if larger than all keys, follow `Pt`. Keys inside a node are usually sorted so the branch can be found via binary search or a search strategy suited to the page size.

The diagram above only illustrates the relationship between keys and pointers. Actual byte layouts may interleave keys and pointers, use separate arrays, or use a slot directory to support variable-length records.

## Organizing Data Inside a Page

A page is the unit of I/O, yet how data is arranged inside a page affects search, update, and scan speed.

### Fixed-Size Records

If each key and pointer has fixed size, they can be stored in contiguous arrays. The location of the `i`-th element is computed directly from the start address and element size. This reduces metadata and suits sequential access or binary search.

For instance, a page with a `64`-byte header and `16`-byte entries holds at most `floor((4096 - 64)/16) = 252` entries. Once the page is read, the CPU can inspect keys in memory with no extra I/O.

### Variable-Size Records

Names, strings, composite keys, or payloads can vary in length. If records are concatenated directly without a position index, insertions or deletions may require shifting many bytes. A common approach is the **slotted page**:

- The header stores the slot count and the position of the free space region.
- The slot directory stores the offset and length of each record.
- Records are packed in the page's data area.
- Slots point to corresponding records, so a record's logical slot position stays stable even when data is compacted.

Illustration:

~~~
Start of page
+----------------------------------------+
| Header | Slot 0 | Slot 1 | Slot 2 | ... |
+----------------------------------------+
|                                        |
|           Expandable free space        |
|                                        |
+----------------------------------------+
| Record 2 | Record 1 | Record 0          |
+----------------------------------------+
End of page
~~~

When a record is deleted, the system can mark the slot free and reuse it later. When fragmentation breaks free space into small pieces, the page may need compaction: moving records to consolidate contiguous free space and updating offsets in the slot directory. Compaction costs CPU and rewrites the page, so it is typically done when space is needed for new allocations or under a maintenance policy.

### Maintaining Key Order and Reserving Free Space

In a search-tree node, keys must remain ordered. On a page with fixed-size keys, inserting a key may require shifting a slice of entries within the page. With variable-length keys, a slot directory separates logical order from physical byte offsets.

Pages are usually not packed completely full immediately after construction. Leaving a fraction of free space makes later insertions less likely to trigger page splits. The right fill level depends on workload: mostly-read data can build fairly full pages; data with frequent mid-range insertions needs more spare room.

## B-trees and B+-trees: Reducing I/O During Search

A B-tree is a multi-way search tree in which keys inside each node are sorted and subtrees correspond to key intervals. The tree stays balanced so all paths from root to leaf have the same length.

A B+-tree has a structure commonly found in database management systems and on-disk indexes:

- Internal nodes mainly hold separator keys and pointers to child nodes.
- Leaf nodes hold keys together with records or references to records.
- Leaf nodes are typically linked in key order to support range scans.

Keeping most lookup payload in leaves lets internal nodes hold more branches. Leaf links provide a sequential path once the first key of a range query has been located.

### Searching for a Single Key

The process of finding a key in a B+-tree:

1. Read the root page if it is not already in memory.
2. Find the matching key interval in the internal node.
3. Read the chosen child page and repeat until reaching a leaf.
4. Search for the key in the leaf page and return the record or reference.

If each node has average branching factor `f`, the number of tree levels scales as `O(log_f N)`. Thus, the I/O cost for a single-key search scales as `O(log_f N)` when pages along the path are not cached. If the root and top levels frequently reside in RAM, actual I/Os can be lower.

### Querying a Key Range

Suppose we need all keys in `[a, z]`:

1. Use the B+-tree to find the leaf page containing the first key not less than `a`.
2. Read the matching entries in that leaf page.
3. At the end of the page, follow the next-leaf pointer to read the next page.
4. Stop upon encountering a key greater than `z` or reaching the end of data.

If the result has `k` records and records are stored in order in leaf pages, the I/O cost scales as:

`O(log_f N + k/B)`

The first term is the cost of locating the starting page; the second term is the number of pages read to walk through the results. Scanning the entire leaf level costs `O(N/B)`.

The formula `O(log_f N + k/B)` assumes result data lies in sequentially scanned pages or can be retrieved directly from leaves. If leaves only contain record IDs pointing to records scattered across many data pages, fetching each record can incur many extra random I/Os. In that case, clustering data by key or using a covering index can help reduce cost.

## Why Are Sequential Scans Fast?

A sequential scan reads pages in physical order or along a page sequence that the storage system can access efficiently. When one page is read, subsequent pages are likely to be read ahead (read-ahead/prefetch), reducing wait times between processing steps.

Suppose `N` records need to be read, with `B` records per page:

- A sequential scan needs roughly `ceil(N/B)` page reads.
- Reading individual records from scattered positions can need up to `N` page reads in the worst case.
- If each page serves many queries or many consecutive records, the average cost per record drops sharply.

For example, suppose we need to read `1,000,000` records and each page holds `100` records. A sequential scan takes about `10,000` page reads. If every record forces reading a different page, reads can reach `1,000,000`. Both return the same number of records, yet the I/O volume differs enormously.

This is why external-memory structures try to group related elements onto the same page while providing sequential paths across pages.

### Exploiting Sequential Scans in B+-trees

Links between leaves allow the processor to move from the current leaf page to the next leaf page without returning to the root for each record. To scan faster:

- Prefetch a batch of upcoming leaf pages when the query is detected to continue in the same order.
- Process multiple entries on a page before switching to another page.
- Avoid random accesses to payloads if the required columns can be retrieved directly from the leaves.
- When base records must be loaded, batch record IDs by page to read in batches and reduce page switches.
- Use buffers to hold pages currently being scanned, avoiding re-reads when the processor accesses them again shortly.

Prefetching needs to predict access direction accurately. For queries that may stop early or jump across regions, prefetching too far ahead wastes bandwidth and memory on unused data.

## Building Indexes for Efficient Scanning

When creating a B+-tree from an existing large dataset, it can be built via bulk loading:

1. Sort the keys in order.
2. Pack consecutive entries into leaf pages according to the chosen fill factor.
3. Link leaf pages in key order.
4. Build internal nodes from separator keys and pointers to lower-level pages.
5. Repeat until a single root node is created.

Bulk loading avoids inserting keys one by one and repeatedly splitting and rebalancing nodes. It also creates leaf pages in order, favoring range scans and reducing initial fragmentation.

If data continues to be updated, the tree must handle insertions, deletions, and page splits. When a page fills up, the system can split it into two pages and update the separator key in the parent. Splitting a page can modify leaf links; this operation must maintain tree order and consistency.

A fill factor below `100%` reserves room for updates. Choosing too low a factor requires more pages and can increase tree height; choosing too high a factor causes frequent splits on updates. Choose based on the actual ratio of reads, inserts, and updates.

## Comparing Random Search and Sequential Scan

| Task | Organization | Typical I/O cost | When suitable |
|---|---|---:|---|
| Find one key | B/B+-tree with page-aligned nodes | `O(log_f N)` | Point queries needing fast lookup |
| Fetch a key range | Find first leaf then scan consecutive leaves | `O(log_f N + k/B)` if data is clustered | Range queries |
| Read entire dataset | Sequential page scan | `O(N/B)` | Reporting, aggregation, batch processing |
| Lookup many scattered keys | Multiple page locations | Can approach `O(q)` for `q` distinct pages | Point queries lacking locality |
| Sorted batch lookups | Sort query keys then scan matching data | Can reduce revisiting pages | Many independent queries on the same data |

These complexities are typical models, not guarantees of real-world runtime. Caches, page size, key length, fill factor, fragmentation, device speed, and data dispersion can all affect results.

## Common Design Mistakes

**Nodes much smaller than a page.** A single page can fit multiple nodes, yet each node is read separately. This wastes part of the loaded data and increases I/O counts.

**Nodes too large.** Large nodes reduce tree levels, yet increase bytes processed per read, raise cache pressure, and can make key lookup within a node CPU-expensive. Node size should match page size and device characteristics.

**Leaf index pointing to scattered data.** Leaf scans look sequential, yet each record ID leads to a random data page. Consider clustering, covering indexes, or batch reads.

**Not maintaining leaf links.** When range queries must return to the root to find the next page, navigation costs repeat. Leaf links allow continuing scans in order.

**Overfilling pages.** Having no free space causes insertions to split frequently and write many pages. Reserve space suited to the workload.

**Poorly tuned prefetching.** Prefetching too many pages for early-terminating queries wastes I/O. Read-ahead depth should reflect expected scan length and early-stop likelihood.

## Choosing Organization by Workload

Before designing, identify which operations consume most of the time:

- If most queries look up a single key, favor a multi-way index with page-sized nodes to minimize levels read.
- If a key range is frequently fetched, use an order-preserving structure that supports moving directly across leaf pages.
- If the whole dataset is frequently read, a sequential scan can beat traversing an index for every record.
- If many scattered keys are queried, batch them and sort by key or page to reuse each loaded page.
- If data is frequently updated, balance fill factor, split costs, key size, and page writes.

When measuring performance, log pages read/written, cache hit rate, page size, split counts, and scan duration. Measuring only CPU time can mask the true root cause of an I/O bottleneck.

## Conclusion

Page-aligned node design ensures each I/O brings back enough keys and pointers to process one level of a search structure. High branching factors make the tree shorter, reducing pages read during searches. Linking pages in order and placing related data nearby turns range queries from many random reads into sequential scans.

When choosing an external-memory data structure, consider in-RAM computation counts, page I/Os, access contiguity, and update costs together. A good design uses every page read to perform as much useful work as possible.
