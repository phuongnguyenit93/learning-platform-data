# Page-based search cost in B-trees and B+ trees

When data is larger than main memory, the dominant cost of a search operation is often not the number of comparisons but the number of data pages that must be read from storage. A binary search tree may require many scattered node accesses; if each node resides on a different page, the search path triggers many page reads. B-trees and B+ trees reduce those reads by placing many keys and many child pointers within the same page.

A B-tree allows keys and records or record pointers to appear in both internal nodes and leaf nodes. A B+ tree keeps separator keys in internal nodes, while records or pointers to records are stored in the leaves; leaves are typically linked together for ordered scans. Because internal nodes of a B+ tree do not carry full record payloads, they usually have a larger fanout, which can reduce tree height. In return, searching for a key in a B+ tree always traverses down to a leaf to retrieve the record.

To analyze accurately, we must separate page transfers (I/Os) from CPU comparisons, compute fanout from page size and key/pointer sizes, and then examine tree height, caching, range searches, and how record data is laid out. This lesson builds that model and uses numerical examples to estimate search cost in B-trees and B+ trees.

## 1. Learning Objectives

After this lesson, you can:

- Explain the external-memory I/O model and why pages are the unit of cost.
- Distinguish page read counts from in-node comparison counts.
- Compute approximate fanout from page, key, pointer, and header sizes.
- Explain why B-trees and B+ trees have height logarithmic in the fanout.
- Distinguish how records are stored in B-trees versus B+ trees.
- Estimate I/Os for a single-key search.
- Compute the cost of scanning a key range in a B+ tree.
- Analyze the effects of caching, buffer pools, and locality.
- Distinguish index page read cost from data page read cost.
- Recognize assumptions that can alter I/O bounds.

## 2. External-Memory I/O Model

### 2.1. Pages as the Data Transfer Unit

In the basic RAM model, we typically count operations per element. However, when data resides on an SSD, HDD, or another storage tier, the system usually reads and writes in blocks or pages.

Let:

- \(P\): size of one page, in bytes.
- \(M\): buffer pool capacity, measured in number of pages.
- \(N\): number of indexed records or keys.
- \(B\): maximum number of elements that can fit in one page, if all elements have the same size.

Reading one page from storage into memory counts as one read I/O. Writing one page counts as one write I/O. In read-only search analysis, we mainly count the number of pages that must be read.

Here \(P\) is the page size in bytes. In some external-memory literature, \(B\) is used for the number of elements per block; one must check the convention before substituting symbols into formulas.

### 2.2. Why Not Count Only Comparisons?

Suppose an algorithm performs 20 comparisons, but each comparison requires reading a different page. It can cause 20 I/Os.

Another algorithm performs 100 comparisons across a few pages already loaded into RAM. It may cause only 3 I/Os.

When page read latency is much greater than an in-memory comparison, the second algorithm can be significantly faster despite doing more comparisons.

Therefore, it is necessary to report separately:

\[
\text{I/O cost}=\text{number of pages transferred},
\]

and:

\[
\text{CPU cost}=\text{number of comparisons, computations, and control operations}.
\]

### 2.3. Page Reads and Cache Hits

If the target page is already in the buffer pool or cache, the algorithm does not need to read it from the storage device during that access. A simple model distinguishes:

- Cache hit: accessing a page already in memory.
- Cache miss: having to read a page from storage.
- Dirty page: a page that has been modified and may need to be written back when evicted from cache.

Cold I/O analysis usually assumes pages on the search path are not yet in cache. Real system analysis must account for hit probabilities, replacement policies, and pinned or permanently retained pages.

## 3. How Do B-Trees and B+ Trees Store Data?

### 3.1. B-Tree

A B-tree is a balanced multiway search tree. One node can hold multiple sorted keys and multiple pointers to child nodes. In the variant that stores records directly, a key along with its record or record pointer can reside in either an internal node or a leaf node.

If a node contains keys:

\[
k_1<k_2<\cdots<k_r,
\]

then it has at most \(r+1\) child pointers. Key ranges are partitioned by the keys in the node:

- The first child contains keys smaller than \(k_1\).
- The i-th middle child contains keys between two consecutive separator keys.
- The last child contains keys larger than \(k_r\).

Searching compares the target key against the keys in the node, then chooses a branch or stops if the record is found directly inside the node.

### 3.2. B+ Tree

A B+ tree is also a balanced multiway search tree, but cleanly separates two roles:

- Internal nodes contain separator keys and pointers to child nodes.
- Leaf nodes contain data keys along with records or pointers to records.
- Leaf nodes are typically linked sequentially to each other.

A separator key in an internal node may be copied from a key in a leaf. Therefore, a key appearing in an internal node is not necessarily where the corresponding record is stored.

When searching for a key in a B+ tree, the algorithm traverses internal nodes down to a leaf node, and then checks the key at the leaf. Even if a separator key equals the query key, the algorithm still descends to the leaf according to the tree's routing convention.

### 3.3. Structural Comparison

| Feature | B-tree | B+ tree |
|---|---|---|
| Keys in internal nodes | Yes | Yes, as separator keys |
| Data records | Can be in internal nodes and leaves | In leaves |
| Successful key search | Can stop at an internal node or leaf | Descends to a leaf |
| Internal nodes hold record payloads | Possible | Usually not |
| Internal node fanout | Can be lower if payloads are large | Usually higher |
| Ordered scan | Possible via tree traversal | Convenient via leaf links |
| Range search | Requires in-order tree traversal | Usually efficient via sequential leaf scan |

Specific implementations may use variations in record pointers, duplicate keys, key compression, and leaf linking. When computing fanout, the actual layout of the implementation must be used.

## 4. Computing Fanout from Page Size

Fanout is the maximum number of child branches of an internal node. The larger the fanout, the more key intervals each tree level partitions.

### 4.1. B-Tree Internal Node Layout

Suppose an internal node page has:

- A header of size \(H\) bytes.
- Each key occupying \(K\) bytes.
- Each record pointer or payload reference occupying \(D\) bytes.
- Each child node pointer occupying \(C\) bytes.

If the node has r keys and r+1 child pointers, an illustrative layout requires:

\[
H+r(K+D)+(r+1)C\le P.
\]

It follows that:

\[
r(K+D+C)\le P-H-C.
\]

The approximate maximum number of keys is:

\[
r_{\max}
=
\left\lfloor
\frac{P-H-C}{K+D+C}
\right\rfloor.
\]

The maximum number of children is:

\[
F_B=r_{\max}+1.
\]

This formula is only a simple layout model. If a node stores a slot array, checksum, prefix compression, sibling pointers, or other metadata, those must be included in H or each entry's size.

### 4.2. B+ Tree Internal Node Layout

A B+ internal node only needs separator keys and child pointers in the basic model:

\[
H+rK+(r+1)C\le P.
\]

Therefore:

\[
r_{\max}^{+}
=
\left\lfloor
\frac{P-H-C}{K+C}
\right\rfloor,
\]

and:

\[
F_{B^+}=r_{\max}^{+}+1.
\]

Because it does not store record payloads in internal nodes, \(F_{B^+}\) is usually larger than the internal node fanout of a B-tree with large payloads.

### 4.3. Leaf Capacity

For a leaf node, suppose each entry consists of a K-byte key and an R-byte record pointer. If the page has header H and other overhead is ignored, the approximate maximum number of entries is:

\[
L=
\left\lfloor
\frac{P-H}{K+R}
\right\rfloor.
\]

If records are stored directly inside leaves, replace R with the record payload size. If records have variable length, capacity is no longer a fixed integer; average size or byte-level analysis must be used.

### 4.4. Example Fanout Calculation

Suppose:

- Page size is \(P=4096\) bytes.
- Header uses \(H=64\) bytes.
- Separator key is \(K=16\) bytes.
- Child pointer is \(C=8\) bytes.
- Record reference is \(D=8\) bytes.

For a B-tree internal node:

\[
r_{\max}
=
\left\lfloor
\frac{4096-64-8}{16+8+8}
\right\rfloor
=
\left\lfloor\frac{4024}{32}\right\rfloor
=125.
\]

Maximum fanout:

\[
F_B=126.
\]

For a B+ internal node:

\[
r_{\max}^{+}
=
\left\lfloor
\frac{4096-64-8}{16+8}
\right\rfloor
=
\left\lfloor\frac{4024}{24}\right\rfloor
=167.
\]

Maximum fanout:

\[
F_{B^+}=168.
\]

This is an example calculation using an assumed layout. Real trees may have lower fanout due to partially full pages, metadata, compression, variable-length keys, or split policies.

## 5. Tree Height and Pages on the Search Path

### 5.1. Balanced Tree

B-trees and B+ trees maintain all leaf nodes at the same depth. Each internal node has a child count bounded above by the maximum fanout and bounded below by a minimum occupancy level, except for special cases at the root.

Let:

- \(F_{\max}\): maximum fanout.
- \(F_{\min}\): minimum fanout of a non-root internal node.
- \(h\): number of edges from root to leaf.
- \(N\): number of indexed keys or records.

A full tree can hold a number of keys growing exponentially in \(F_{\max}\) with h. Conversely, minimum occupancy guarantees the number of keys still grows at least exponentially in \(F_{\min}\). Therefore:

\[
h=\Theta(\log_{F}N)
\]

when minimum and maximum fanouts are of the same order F.

Under the common half-full split rule, minimum fanout is a constant fraction of maximum fanout, so this can be written concisely as:

\[
h=O(\log_F N).
\]

Here F must represent actual or guaranteed occupancy fanout, not only maximum fanout in a full page.

### 5.2. Why Does Large Fanout Reduce Height?

Each tree level multiplies the number of partitioned key intervals. If each node has around 100 branches, just a few levels can cover millions of keys.

A binary search tree has fanout 2 and base-2 logarithmic height. A B/B+ tree has much larger fanout, so height in pages is dramatically smaller.

The key point is not reducing the number of comparisons to the number of levels, but packing many comparison decisions into a single page that has already been read.

### 5.3. Root and Occupancy

The root is usually allowed to have fewer children than other internal nodes. If the tree has only one root node that is also a leaf, height is 0 edges yet a search still needs to read one page if the page is not in cache.

When computing exact height, one must handle separately:
- Empty tree.
- Root that is simultaneously a leaf.
- Root having at least two children when the tree has multiple levels.
- Minimum occupancy of non-root nodes.

For asymptotic analysis, these exceptions change only constant factors.

## 6. I/O Cost of Searching for a Single Key

### 6.1. Cold Search

Suppose:

- The root is not yet in the buffer pool.
- Each node resides on a separate page.
- No page on the search path is pre-cached.
- The search proceeds from root to leaf.

If the tree has h+1 page levels on the root-to-leaf path, the number of page reads is:

\[
\boxed{Q_{\mathrm{read}}=h+1.}
\]

Since \(h=\Theta(\log_F N)\), we have:

\[
\boxed{Q_{\mathrm{read}}=\Theta(\log_F N).}
\]

This is the page-read I/O count for a cold search path in the basic model.

### 6.2. B-Tree

In a B-tree, if the key is found in an internal node, the algorithm can stop before reaching a leaf. If the key is not in the tree, or resides in a leaf, the search path may proceed to a leaf.

Therefore:

- Successful searches can use fewer than h+1 pages.
- Unsuccessful searches usually need to reach a leaf to determine the interval containing the key.
- The worst-case bound remains \(O(\log_F N)\) I/Os.

### 6.3. B+ Tree

In a B+ tree, records reside in leaves. Searching for a key must follow separator keys down to a leaf and check there.

In the cold case:

\[
Q_{B^+}=h+1
\]

page reads, when counting both the root page and the leaf page.

If the root page is retained in cache, reads from storage drop by one. If several upper levels are also cached, we pay I/O only for pages that incur cache misses.

### 6.4. Comparing Point Searches

| Scenario | B-tree | B+ tree |
|---|---|---|
| Key resides in an internal node | Can stop early | No; continues down to leaf |
| Key resides in a leaf | Reads path to leaf | Reads path to leaf |
| Key does not exist | Usually descends to leaf | Descends to leaf |
| Worst-case I/O bound | \(O(\log_F N)\) | \(O(\log_F N)\) |
| Internal node fanout | Can be lower due to payloads | Usually higher |

One cannot conclude which tree always uses fewer I/Os for every successful query. A B-tree can stop early; a B+ tree usually has higher fanout and advantages for range queries. Actual workloads and layouts must be compared.

## 7. CPU Cost Inside a Page

A single page read can bring in dozens or hundreds of keys. Once the page is in RAM, the algorithm must locate the key position inside the node.

If a node has F branches:

- Linear scan can use \(O(F)\) comparisons.
- Binary search within the key array can use \(O(\log F)\) comparisons.
- Some implementations use SIMD search or cache-aware layouts to reduce constants.

If using binary search inside each node, the total number of comparisons has the bound:

\[
O(h\log F)=O(\log N)
\]

when F is treated as an appropriate parameter and \(h=\Theta(\log_F N)\).

The I/O count remains the number of pages along the path, roughly h+1 when cold. Thus, a tree can reduce I/Os by increasing F while increasing the number of keys to compare inside each page. In practice, both costs matter, though I/O usually dominates when data does not reside in RAM.

## 8. Range Search in a B+ Tree

A range search retrieves all keys in the interval:

\[
[\ell,r].
\]

B+ trees are convenient because keys are sorted in the leaves and leaves are linked sequentially.

### 8.1. Finding the Starting Position

First, locate the first key not less than \(\ell\). The cost to descend from the root to the first leaf is:

\[
O(\log_F N)
\]

I/Os in the cold case.

### 8.2. Scanning Consecutive Leaves

Let:

- \(L\): maximum number of entries or typical capacity of one leaf page.
- \(k\): number of result keys to return.

If entries lie consecutively in the leaves and each leaf holds about L entries, the number of leaf pages to scan is on the order of:

\[
O\left(1+\left\lceil\frac{k}{L}\right\rceil\right).
\]

Adding the path to locate the first position:

\[
\boxed{
Q_{\mathrm{range}}
=
O\left(
\log_F N+\left\lceil\frac{k}{L}\right\rceil
\right).
}
\]

This formula omits certain details regarding the offset of the first entry and the partial final leaf; those alter only a constant or add one page.

### 8.3. Why Do Leaf Links Matter?

Without leaf links, after finishing one leaf, the algorithm might have to return to the root to find the next leaf or perform a more complex tree traversal.

Leaf links allow moving sequentially to the next leaf page. This creates spatial locality and enables prefetching subsequent pages.

### 8.4. Range Scan Example

Suppose:

- The tree has \(N=10^8\) keys.
- Each leaf holds about \(L=200\) keys.
- The query returns \(k=10\,000\) keys.

The approximate number of leaf pages to scan is:

\[
\left\lceil\frac{10\,000}{200}\right\rceil=50.
\]

Total cost also adds the I/Os to descend from the root to the starting leaf. If the tree has around 4 page levels on the search path, total index pages read is roughly 54 in the ideal example.

This figure is an estimate based on assumed leaf capacity and height; entry distribution, occupancy, and caching can change the result.

## 9. Index Pages and Data Pages

Finding a key in an index does not necessarily finish the query. If leaves store pointers to records residing in a separate heap file or data table, the system must also read the pages containing the records.

### 9.1. Clustered Index

In a clustered index, data record order closely matches index key order. Nearby keys usually point to records located on a small number of consecutive data pages.

When scanning a range of k records, the number of data pages can be close to:

\[
O\left(\left\lceil\frac{kR}{P}\right\rceil\right)
\]

where R is average record size, if records are packed nearly full per page and distributed contiguously.

### 9.2. Unclustered Index

In an unclustered index, records can be scattered across many data pages. Even though keys are scanned sequentially across index leaves, each record pointer can lead to a different page.

In the worst case, k result records can cause up to k separate data page reads, or fewer if multiple records share a page or cache retains pages.

Therefore, total I/O of a range query can consist of:

\[
Q_{\mathrm{total}}
=
Q_{\mathrm{index}}
+
Q_{\mathrm{data}}.
\]

One should not report only index leaf scan cost when the application actually needs to retrieve the payload of each record.

## 10. Effects of Cache and Buffer Pool

### 10.1. The Root Is Usually Cached

The root page is accessed in every search. Consequently, database management systems usually keep the root page and possibly several upper levels in the buffer pool.

If the root is always in cache, cold I/O for a search decreases by about one page. If the top two levels are in cache, only lower levels need to be read from storage.

Let \(c\) be the number of cached upper levels and \(h+1\) be total page levels; a simple model is:

\[
Q_{\mathrm{miss}}\approx\max(0,h+1-c).
\]

This is a fixed-cached-levels model. In practice, cache hits can vary by query and workload.

### 10.2. Working Set

If the frequently accessed set of pages fits in the buffer pool, most searches can be cache hits. If the working set is larger than memory, the system must replace pages and incur I/Os.

Therefore, the same B+ tree can have very different actual I/O counts depending on:

- Concurrent user count.
- Query key distribution.
- Query repetition rate.
- Buffer pool size.
- Page replacement policy.
- Operating system and device cache state.

### 10.3. Caching Does Not Change Tree Height

Tree height is a structural property. Caching changes how many times pages must be read from storage in a given workload, not the number of levels along the search path.

Therefore one must distinguish:

- Number of pages logically accessed.
- Number of pages physically read.
- Cache hit count.
- Actual I/Os after operating system and device coalescing or read-ahead.

## 11. Locality and Read-Ahead

B/B+ trees are designed so that each node is roughly one page, allowing a single I/O to bring many keys into RAM.

### 11.1. Spatial Locality

Keys within a node are stored close together. After reading the page, the algorithm can compare against many keys without reading another page.

In a B+ tree, consecutive leaves contain consecutive key ranges. Range scans can exploit pages that are logically adjacent and often nearby in storage layout.

### 11.2. Temporal Locality

If a page is accessed repeatedly within a short period, keeping it in the buffer pool avoids re-reading from disk.

The root page and nodes near the root usually have higher access frequency than leaves, so retaining them in cache is beneficial.

### 11.3. Prefetching and Sequential I/O

When scanning consecutive leaves, the system can request prefetching of the next page. A sequential I/O stream is usually more efficient than many small random reads.

However, leaf links guarantee only logical order. If pages become fragmented on storage, physical sequentiality can be worse. One must examine how the system allocates and maintains pages.

## 12. Choosing Page Size and Fanout

Increasing page size P generally allows storing more keys, increasing fanout, and reducing height. However, larger pages also have downsides.

### 12.1. Benefits of Large Pages

- More keys and pointers per node.
- Larger fanout.
- Can reduce tree levels.
- Sequential scans can read more records per I/O.

### 12.2. Costs of Large Pages

- Each cache miss reads more bytes.
- Can waste bandwidth if only one key is needed.
- Fewer pages fit in the buffer pool if total memory is fixed.
- Updating a small part may still require writing an entire page.
- Large nodes can increase in-page search cost and memory management overhead.

Page size should match the device, workload, key size, and buffer pool capacity. There is no single optimal value for all systems.

### 12.3. Long Keys and Fanout

If keys grow from 8 bytes to 64 bytes, each page holds fewer keys. Fanout drops and the tree can become taller.

Systems may use prefix compression, short separator keys, or compression techniques to increase entries per page. However, compression requires decoding cost and can affect updates.

## 13. Successful Searches, Unsuccessful Searches, and Query Distribution

### 13.1. Unsuccessful Search

Searching for a nonexistent key must identify the interval where the key would be inserted. In a B/B+ tree, this usually requires descending to an appropriate leaf.

Therefore, unsuccessful searches usually traverse the full root-to-leaf path and have bound:

\[
O(\log_F N)
\]

I/Os.

### 13.2. Successful Search in a B-Tree

In a B-tree, a key may be found in an internal node. If keys near the root have high query probability, average time can be lower than the height bound.

If queries are distributed uniformly over keys, key depths and per-level occupancy determine the average page count. It cannot be deduced accurately solely from N and maximum fanout.

### 13.3. Successful Search in a B+ Tree

A B+ tree always descends to a leaf to retrieve the record. Hence, for a balanced tree and the same cache state, the number of index levels accessed for a successful search is nearly constant with height.

This is a favorable property for performance predictability and range scan support.

## 14. Update Costs Related to Searching

Although the focus is on searching, remember that insertion and deletion operations must also locate the target page first.

### 14.1. Insertion

An insertion typically:

1. Finds the leaf containing the new key position.
2. Inserts the entry if space remains.
3. If the page is full, splits the page and updates the separator key in the parent.
4. May continue splitting up to higher levels.

Initial page-search cost is \(O(\log_F N)\) I/Os. If splits occur, additional I/Os arise to read/write affected pages.

### 14.2. Deletion

Deletion also locates the key position and removes the entry. If occupancy falls below threshold, the tree may borrow entries from a sibling or merge pages. These operations incur additional I/Os and parent node updates.

### 14.3. Why Cannot Search Cost Be Used as Total Update Cost?

A search only reads along a path. Insertions and deletions can write multiple pages, split or merge, and update metadata. Update I/O bounds must separately count pages read and written, as well as split/merge probabilities under the workload.

## 15. Comprehensive Example: Estimating Index Search Cost

Suppose a table has \(N=50\,000\,000\) keys. A B+ index uses 8 KiB pages, average key size 12 bytes, child pointers 8 bytes, and header 64 bytes.

The approximate maximum fanout of an internal node is:

\[
F=
1+
\left\lfloor
\frac{8192-64-8}{12+8}
\right\rfloor.
\]

We have:

\[
F=1+\left\lfloor\frac{8120}{20}\right\rfloor
=407.
\]

Suppose minimum occupancy of a non-root internal node is roughly half of maximum fanout, giving minimum fanout near 203. The number of levels needed to cover 50 million keys when full can be estimated using a base-few-hundred logarithm; actual height depends on occupancy and distribution.

A cold search needs to read one page per level from root to leaf. If the root and one upper level are held in cache, read I/Os from the device drop accordingly.

If a range search returns 20,000 keys and each leaf page holds about 300 entries, the approximate number of leaf pages scanned is:

\[
\left\lceil\frac{20\,000}{300}\right\rceil=67.
\]

Add the pages along the path to the starting leaf. If records must be fetched from the data table, add data I/Os; a clustered index usually has better locality than an unclustered index.

This is an estimate from a simple layout, not a substitute for real system measurements. Average key size, compression, occupancy, caching, and record placement all affect the outcome.

## 16. Process for Analyzing Page-Based Search Cost

When evaluating a B or B+ index, one can follow these steps:

**Step 1: Specify the storage model.**

State page size P, buffer pool capacity, and I/O unit.

**Step 2: Specify node layout.**

Measure sizes of header, keys, child pointers, record payloads, and metadata.

**Step 3: Compute fanout and leaf capacity.**

Use the inequality that total entry size does not exceed P.

**Step 4: Specify occupancy.**

State guaranteed maximum and minimum fanouts, handling the root separately.

**Step 5: Estimate height.**

Use key count N and fanout to compute the number of page levels.

**Step 6: Identify query type.**

Single-key search, unsuccessful search, range search, or full ordered scan.

**Step 7: Count index pages.**

Count pages on the root-to-leaf path and scanned leaves.

**Step 8: Add data pages.**

If leaves contain only record pointers, add data pages that must be read.

**Step 9: Account for caching and locality.**

Distinguish cold I/O, cache hits, random reads, and sequential reads.

**Step 10: Report I/O and CPU separately.**

State pages read/written, in-page comparisons, and assumptions.

## 17. Common Mistakes

- **Counting keys as I/Os.** One page contains many keys; I/O is counted by page.
- **Using maximum fanout to claim worst-case height.** Minimum occupancy must be considered.
- **Forgetting the root page.** A cold search path usually must read the root too.
- **Claiming B+ trees can stop at internal nodes.** B+ trees store records in leaves and must descend to a leaf.
- **Claiming B-trees always use fewer I/Os than B+ trees.** B-trees can stop early, yet their fanout can be lower.
- **Ignoring payload size.** Records or record pointers in B-tree nodes reduce fanout.
- **Using the same formula for every layout.** Headers, slot arrays, variable-length keys, and compression alter capacity.
- **Counting only index pages.** Queries fetching records may also read data pages.
- **Confusing leaf scanning with record scanning.** Unclustered indexes can cause many random data I/Os.
- **Ignoring caches.** Logically accessed pages differ from pages that must be read from the device.
- **Assuming leaf links guarantee contiguous physical placement.** They guarantee logical order; fragmentation can still occur.
- **Reporting only I/O and omitting CPU.** High-fanout nodes require searching among many keys.
- **Using search bounds for inserts/deletes.** Splits, merges, and page writes create additional cost.
- **Failing to state cold vs. warm search assumptions.** Results can differ greatly when the buffer pool retains upper levels.

## 18. Self-Check Exercises

### Exercise 1: B+ Tree Fanout

A page has \(P=4096\) bytes, header \(H=64\), keys \(K=16\), and child pointers \(C=8\) bytes. Under the basic layout, what is the approximate maximum fanout?

**Solution.**

Maximum number of keys:

\[
r=
\left\lfloor
\frac{4096-64-8}{16+8}
\right\rfloor
=167.
\]

Fanout is:

\[
F=r+1=168.
\]

### Exercise 2: Search I/O

A tree has 5 page levels from root to leaf. How many page reads does a cold search require in the model where each level resides on one page?

**Solution.** 5 pages must be read, one per level. If the root is already cached, 4 reads from storage remain.

### Exercise 3: Height

Why does increasing fanout usually reduce tree height?

**Solution.** Each node can partition the key set into more intervals. The number of covered keys grows exponentially with fanout across levels, so fewer levels are needed.

### Exercise 4: B and B+

How does the primary difference in record storage location affect successful searches?

**Solution.** A B-tree can store records in internal nodes and thus can stop early. A B+ tree stores records in leaves and must descend to a leaf. However, B+ internal nodes usually hold more keys because they do not carry record payloads.

### Exercise 5: Range Scan

A B+ leaf holds about 250 keys. A query returns 5,000 consecutive keys. Approximately how many leaf pages must be scanned?

**Solution.**

\[
\left\lceil\frac{5000}{250}\right\rceil=20
\]

leaf pages, plus pages to locate the starting position if not included in the 20 pages.

### Exercise 6: Clustered and Unclustered

Why can the same range query cost more data I/Os when the index is unclustered?

**Solution.** Record pointers may point to scattered data pages. Each record can cause a different page read, whereas a clustered index usually packs nearby records into fewer pages.

### Exercise 7: Root Cache

A tree has 6 page levels on the search path. If the top two levels already reside in the buffer pool, at most how many page reads from the device does a cold search on the remaining levels require?

**Solution.** 4 remaining levels must be read, assuming those pages are not yet cached.

### Exercise 8: Reduced Fanout

If keys in a node double in size while page size stays the same, what can happen?

**Solution.** Each page holds fewer keys and pointers, so fanout decreases. Tree height can increase and each search may require more I/Os.

### Exercise 9: Index and Data Pages

A query finds 100 record pointers at an index leaf. Can one conclude that total I/O is only the number of index pages read?

**Solution.** No. Data pages containing the records must also be read. I/O count depends on whether records share pages or are scattered, cache level, and data layout.

## 19. Conclusion

B-trees and B+ trees reduce search cost on large data by storing many keys and pointers in a single page. Page size, key size, payload, and pointers determine fanout; fanout together with occupancy determines height. In the cold search model, the number of page reads along a root-to-leaf path is of order \(O(\log_F N)\).

B-trees can stop at internal nodes when a key is found, whereas B+ trees always descend to a leaf. B+ trees typically have higher internal node fanout and support efficient range queries via sequentially linked leaves. When a query needs to retrieve records, data page read cost must be added; clustered and unclustered indexes can produce vastly different costs.
