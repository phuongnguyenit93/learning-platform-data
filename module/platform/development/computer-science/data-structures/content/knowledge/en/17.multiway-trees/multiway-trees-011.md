# Sizing Nodes for Storage Pages and I/O Cost

## 1. Why Does Node Size Affect Search Speed?

A multiway search tree groups multiple separator keys and child pointers into the same node. This design allows a single node read to choose among many key intervals. However, the number of keys and pointers in a node cannot grow arbitrarily: a node must be stored somewhere, usually inside a **storage page**.

When an index is larger than main memory, search must bring pages from storage into RAM. Each page read can cost far more time than many key comparisons. Therefore, the design question is not merely "how many keys does a node hold?" but also:

- How many bytes should a node occupy?
- Does the node fit within a storage page?
- How many keys and pointers can a page hold?
- What is the resulting fanout and how does tree height change?
- Do larger page sizes increase wasted data read or cache pressure?
- How much free space should be reserved for insertions without splitting immediately?

A node that is too small yields low fanout, tall trees, and potentially many page reads. A node that is too large can increase bytes read per access, consume RAM in the buffer pool, and make in-node insertions/deletions more expensive.

In the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson develops how to size nodes from page capacity, key size, and pointer size, and analyzes the impact on fanout, height, and I/O cost. These principles explain why B-trees and B+ trees are widely used for large indexes in databases and file systems.

**After this lesson, you will be able to:**

1. Distinguish page size, node size, and bytes actually used in a node.
2. Formulate node capacity from headers, keys, slots, and pointers.
3. Estimate maximum fanout and the number of separator keys a node can hold.
4. Explain the impact of node size on tree height and page reads.
5. Distinguish CPU cost, page I/O, read amplification, and write amplification.
6. Choose fill factor and node size suited to a workload while understanding the limits of estimation models.

## 2. Storage Pages and Tree Nodes Are Related Concepts

A **storage page** is the unit of data that a storage system or database management system reads/writes as a block. A page usually has a fixed size in a specific configuration, such as 4 KiB, 8 KiB, or 16 KiB.

A **tree node** is the logical unit of the tree structure. For disk-based B-tree/B+ tree indexes, a node is usually laid out to fit neatly inside one page. Thus, one node access can correspond to one page read if the page is not already cached.

The two concepts need not always be identical:

- A logical node can span multiple pages if too large, though that forfeits the "one node, one page read" benefit.
- A page can hold many small records or slots, yet is usually managed as a single allocation/read/write unit.
- A system may use different page sizes for data, indexes, logs, or different storage tiers.

In this lesson, we examine the common case: **an index node designed to fit in a single page**.

### 2.1. What Is Page I/O?

When accessing a node:

1. The CPU determines the address of the page holding the node.
2. If the page already resides in the buffer pool or cache, the system can read directly from RAM.
3. If not cached, the system requests storage to read the page into RAM.
4. Only then can the CPU process keys and pointers inside the page.

Reading a page from storage is called a **page read** or **page I/O**. Similarly, when updating a node, the system may mark the page dirty and flush it to storage at an appropriate time.

Consequently, saying a search takes 3 I/Os assumes pages along the search path are not cached and each node resides on a separate page.

### 2.2. Caching Changes Actual I/O

In a multiway tree, the root page and upper-level pages are accessed very frequently. They can be kept resident in RAM. Then a query does not necessarily re-read every page from storage.

Height analysis gives the maximum or traversed page count along a search path in a *cold cache* scenario. Physical storage reads can be lower due to caching, yet a shallower tree still reduces accesses and cache-management pressure.

## 3. Components Occupying Space in a Node

An index node typically contains the following components:

| Component | Role | Example size |
| --- | --- | ---: |
| Header | Node type, key count, flags, version, management info | Tens of bytes |
| Separator keys | Values used for search routing | 4, 8, 16 bytes or variable length |
| Slots/offsets | Locations of entries within page if data is non-contiguous | A few bytes per entry |
| Child pointers | Page ID or address of child node | 4 or 8 bytes |
| Per-entry metadata | Flags, length, comparison or version info | Design-dependent |
| Free space | Reserved for inserts, updates, and fragmentation | Remainder |
| Trailer/checksum | Integrity verification or page footer info | System-dependent |

Node size is not merely the sum of key sizes. You must account for header, pointers, slot directory, alignment, checksum, and space the system wants to keep free.

### 3.1. Internal Nodes and Leaf Nodes May Have Different Layouts

In a B-tree, internal nodes can hold keys and records; in a B+ tree, internal nodes mainly hold **separators and routing pointers**, while records or record pointers reside in leaves.

Therefore:

- Internal nodes typically hold many page pointers and separator keys.
- Leaf nodes can hold keys alongside row IDs, record pointers, or payloads.
- A key in a leaf can be larger than a truncated separator in an internal node.
- Capacities of internal and leaf nodes need not be equal.

When estimating fanout, specify whether you are computing **internal-node fanout** or the number of records fitting in a **leaf node**.

## 4. Node Capacity Formula with Fixed-Size Keys

Suppose an internal node has:

- `m` child pointers.
- `m-1` separator keys.
- Each pointer takes `P` bytes.
- Each key takes `K` bytes.
- Each slot or per-key metadata takes `S` bytes.
- Header and fixed overhead take `H` bytes.

Full node size under a simple model:

\[
B_{node}=H+mP+(m-1)(K+S).
\]

If the entire node must fit inside a page of `B` bytes, the condition is:

\[
H+mP+(m-1)(K+S)\le B.
\]

Solving for `m`:

\[
\boxed{m\le
\left\lfloor
\frac{B-H+K+S}{P+K+S}
\right\rfloor}
\]

Here `m` is the maximum number of children; the maximum number of separator keys is `m-1`.

### 4.1. Why Do `m` Children Need `m-1` Keys?

`m-1` separator keys partition the ordered axis into `m` intervals. Each interval needs one pointer to its corresponding subtree:

```text
               k1       k2       k3
                |        |        |
      C0 < k1 < C1 < k2 < C2 < k3 < C3

3 separator keys → 4 intervals → 4 pointers.
```

If a node has `m` children, it needs at most `m-1` keys to separate those intervals. Space formulas must count both item types according to this relationship.

### 4.2. Using Usable Space Instead of the Entire Page

Do not assume all `B` bytes are available for keys and pointers. Space may be needed for:

- Header and checksum.
- Slot directory.
- Free space for insertions and updates.
- Fragmentation or alignment padding.

We can define `U` as the maximum intended space for node contents after deducting fixed items, or apply a utilization factor `α`:

\[
U=\lfloor \alpha B\rfloor,\qquad 0<\alpha\le1.
\]

Then replace `B` in the formula with `U`, being careful not to subtract the header twice. A consistent approach is:

\[
H+mP+(m-1)(K+S)\le\alpha B.
\]

In the next example, `α` represents the maximum fraction of page capacity allocated to the whole layout, including the header.

## 5. Example: Estimating Fanout for a 16 KiB Page

Suppose an illustrative system uses 16 KiB pages:

- Page size `B = 16,384` bytes.
- Header and fixed overhead `H = 144` bytes.
- Each page pointer `P = 8` bytes.
- Each separator key `K = 16` bytes.
- Slot per key `S = 4` bytes.
- Target maximum utilization `α = 0.80` (80% of page).

Target capacity:

\[
U=\lfloor0.80\times16,384\rfloor=13,107\text{ bytes}.
\]

Condition:

\[
144+8m+(16+4)(m-1)\le13,107.
\]

Simplify:

\[
144+8m+20m-20\le13,107
\]

\[
28m+124\le13,107
\]

\[
m\le\frac{12,983}{28}\approx463.67.
\]

Thus:

- At most `m = 463` pointers.
- At most `m-1 = 462` separator keys.
- Used size per formula is `144 + 8×463 + 20×462 = 13,088` bytes, not exceeding the 13,107-byte target.

This is not a universal recommendation for all databases. It simply demonstrates layout calculation. Real systems may need more metadata, variable-length keys, larger pointers, page directories, checksums, or a lower fill ratio.

## 6. How Does Key Size Affect Fanout?

Keeping page size and pointer size fixed, larger separator keys mean fewer keys fit per node, reducing fanout.

Using the same setup:

- 16 KiB page.
- 144-byte header.
- 8-byte pointers.
- 4-byte slots.
- Up to 80% page utilization.

| Key size `K` | Bytes per separator incl. slot | Estimated fanout `m` |
| ---: | ---: | ---: |
| 4 bytes | 8 bytes | 810 |
| 8 bytes | 12 bytes | 648 |
| 16 bytes | 20 bytes | 463 |
| 32 bytes | 36 bytes | 295 |
| 64 bytes | 68 bytes | 171 |

Results are approximate under the same formula, assuming fixed keys and 8-byte pointers. When keys get longer, tree height can increase because fanout shrinks.

### 6.1. Truncated Separators and Prefix Compression

Some indexes do not need to store full keys in internal nodes. If keys are strings sharing common prefixes, the tree can store the shortest separator sufficient to distinguish intervals. For example:

```text
customer-000123
customer-000178
customer-000245
```

A truncated separator might only need the distinguishing prefix part, depending on comparison rules. Prefix compression packs more separators into a page, though keys must be decoded or compared in compressed format while preserving ordering.

Not every structure can compress separators arbitrarily. Compression must retain enough information to separate intervals and update cleanly on inserts/deletes.

## 7. Variable-Length Keys and Safe Estimation

For string keys, JSON paths, or composite structures, each key can take a different byte length. Formulas assuming a fixed `K` are only approximations.

There are three planning approaches:

1. **Worst-case sizing:** use the maximum allowed key length. Safe for capacity, though it can underestimate fanout if actual keys are short.
2. **Average/percentile sizing:** use average or 90th/95th/99th percentile lengths from representative data. Better reflects workload yet does not guarantee every combination fits a page.
3. **Variable-page layout:** store a slot directory and variable-length entries on the page, checking remaining bytes on each insertion. Split the page when space runs out.

If compression is used, measure compressed sizes on real data. Never rely on an assumed compression ratio for capacity guarantees.

### 7.1. Overflow Keys and Large Records

Some systems store large values outside index pages, keeping only short keys and payload pointers inside nodes. This stabilizes fanout, though queries needing the payload may incur extra I/O.

Distinguish therefore:

- I/O to locate the key in the index.
- I/O to read the record or payload after finding the key.

An index can have low height yet queries still incur high I/O if fetching many non-contiguous data pages.

## 8. From Fanout to Tree Height

Let `m` be a node's maximum child count. If the tree is nearly full, each level expands roughly by factor `m`. Search levels tend to decrease as:

\[
h=O(\log_m n).
\]

In a B-tree, non-root nodes must also meet a minimum child count. With minimum degree `t`, non-root internal nodes have at least `t` children and at most `2t` children; min keys is `t-1`, max is `2t-1`. Minimum occupancy bounds height logarithmically with a base tied to `t`.

### 8.1. Level Count Estimate

Suppose we need to branch to about one million regions:

| Fanout `m` | `ceil(log_m 1,000,000)` |
| ---: | ---: |
| 2 | 20 |
| 4 | 10 |
| 16 | 5 |
| 64 | 4 |
| 256 | 3 |

This is an illustrative calculation for a full tree, not the exact level count of a specific B-tree. B-trees have minimum occupancy, root exceptions, and varying leaf counts. The takeaway is that **higher fanout reduces levels via a larger logarithm base**.

### 8.2. Why Not Increase Fanout Indefinitely?

Fanout is bounded by page byte size. Increasing children means:

- More pointers.
- More separators.
- Potentially more metadata/slots.
- More data the CPU must inspect inside a node.
- Potentially fewer distinct pages fitting in the buffer pool or cache.

Choosing fanout is thus balancing tree levels against per-node processing cost.

## 9. I/O Cost of a Single Search

Assume:

- Each node fits inside one page.
- A query traverses one path from root to leaf.
- No page on the path is cached.

If the tree has `h` edges from root to leaf, the search path reads roughly up to `h+1` pages:

\[
\boxed{\text{Page reads}\approx h+1.}
\]

For a balanced B-tree/B+ tree, `h` is logarithmic in minimum fanout. Page reads remain very small even when total keys are huge.

### 9.1. Comparative Example

Suppose a balanced binary BST and a high-fanout multiway index each hold about 1 million keys. Purely for illustration:

- Binary BST might require around 20 levels.
- A multiway tree with fanout 100 might need around 3–4 levels under a nearly full branching model.

If each level corresponds to an uncached page, the difference in page reads can be substantial.

This is not an absolute comparison across implementations. Node layout, occupancy, caching, record size, and actual levels determine real I/O.

### 9.2. Root and Upper-Level Pages Are Often Cached

In a long-running index, the root and pages near the root are accessed by nearly every query. The system can keep them in RAM.

Then:

- Physical storage reads can be fewer than `h+1`.
- Logical node accesses can still be `h+1`.
- Cache hits do not eliminate CPU work to scan keys and pointers.

Performance analysis should separately track **logical page accesses**, **cache hits/misses**, and **physical read I/O**.

## 10. Read Amplification and Excess Bytes Read

**Read amplification** is the amount of data read relative to the useful data a query actually needs. If a query only needs one key yet reads an entire 16 KiB page, most bytes on that page may go unused for that query.

However, reading a whole page is not pure waste:

- Nearby keys can be used immediately for routing.
- The page can be reused by subsequent queries.
- One page read replaces many scattered small reads.

The downside is that overly large pages can cause random queries to read excessive unused bytes and reduce how many pages fit in RAM.

### 10.1. Point Lookups vs. Range Scans

- **Point lookup:** finding one specific key. Large pages can read much unnecessary data if locality is not leveraged.
- **Range scan:** reading a contiguous range of keys. Large leaf pages and leaf links can make sequential reading more efficient.

An optimal page size for range scans may differ from the optimal choice for highly random point lookups.

## 11. Write Amplification and Split Cost

Inserting into a non-full node may only rewrite one page after shifting keys and pointers. Yet if the node is full, the system may have to:

1. Allocate a new page.
2. Partition keys and pointers across the two pages.
3. Update the separator on the parent page.
4. If parent is full, split upward.
5. If root is full, allocate a new root.
6. Write modified pages and potentially write logs for recovery.

**Write amplification** describes how much data the system writes relative to the logical data the application updates. Inserting a single key can modify multiple pages, especially when splits propagate up to parents.

Larger page sizes make each write/split transfer more bytes. Yet higher fanout shrinks levels and can reduce how many parent pages update along a path. The trade-off depends on workload and the system's write mechanics.

### 11.1. Splits Do Not Happen on Every Insert

If a page has room, insertion updates only one leaf page and perhaps some metadata. Splits occur only when no more entries fit under the current layout. **Fill factor** and spare room help reduce split frequency right after index creation or bulk-loading.

## 12. Fill Factor and Spare Capacity

**Fill factor** is the percentage of page capacity filled at a given point or after index construction, as defined by the specific system.

For example, an 80% fill factor means initially targeting roughly 80% of usable space, leaving room for future updates. This is not a mandatory rule for all B-trees.

### 12.1. Random Insertion Workload

If new keys arrive at scattered positions across the tree:

- Free space across many leaf pages delays splits.
- A lower fill factor can reduce early splits.
- In return, total page count rises and effective fanout may drop.

### 12.2. Ascending Insertion Workload

If keys always increase:

- Inserts primarily hit the rightmost leaf page.
- Leaving space in all older pages helps little because new trailing pages are appended sequentially.
- Some systems employ append / right-edge insertion strategies for this pattern.

Thus, fill factor should be based on **key distribution and update direction**, rather than picking one generic ratio.

### 12.3. Minimum Occupancy Differs from Fill Factor

The two concepts are not identical:

- **Fill factor** is a utilization target at a moment or during index build.
- **Minimum occupancy** is a structural constraint keeping tree height and balance intact.

A B-tree can split a full node into children near the minimum permitted level. Leaving 20% free during bulk-load does not replace B-tree split/merge and occupancy rules.

## 13. Internal and Leaf Nodes Need Separate Calculations

In a B+ tree, internal nodes usually store only separators and child pointers. Leaves store keys and record info, and may also store next-leaf pointers.

Hence calculate two capacities:

### 13.1. Internal-Node Fanout

With `m` pointers and `m-1` separators:

\[
H_i+mP+(m-1)(K_i+S_i)\le U_i.
\]

Where:

- `H_i`: internal-node header.
- `P`: page pointer size.
- `K_i`: separator size.
- `S_i`: slot/metadata per separator.
- `U_i`: usable space of an internal page.

### 13.2. Leaf-Node Capacity

If a leaf holds `q` entries, each consisting of key, row pointer, and metadata:

\[
H_l+q(K_l+R+S_l)+L\le U_l.
\]

Where `L` is space for leaf links or dedicated metadata. Maximum entries:

\[
q\le\left\lfloor
\frac{U_l-H_l-L}{K_l+R+S_l}
\right\rfloor.
\]

Internal-node fanout determines how many child pages one level opens; leaf capacity determines how many records fit on each leaf page. Both jointly affect tree levels and total page count.

## 14. Page Size Affects the Buffer Pool and Cache

The buffer pool holds active pages in RAM. If each page is larger:

- Each cache frame takes more bytes.
- For the same RAM budget, the buffer pool holds fewer pages.
- One page read brings more data, favoring sequential access.
- Random access may read excessive unused data.

In CPU caches, storage page size is usually many times larger than a cache line. Large nodes may span many cache lines when searching for a separator. High fanout lowers levels yet increases work per level.

Therefore, never optimize solely for page I/O while ignoring:

- Cache hit rate.
- RAM allocated to the buffer pool.
- Concurrent query volume.
- Workload locality.
- Average bytes actually read per query.

## 15. Model for Sizing Nodes by Workload

Before selecting page size or node layout, characterize the workload:

| Question | Design impact |
| --- | --- |
| Fixed or variable-length keys? | Determines how capacity is estimated |
| Point lookups or range scans? | Balances read amplification and locality |
| High insert/delete rate? | Governs spare space and split cost |
| Ascending or random keys? | Affects leaf page distribution and splits |
| How much larger is data than RAM? | Determines importance of page I/O |
| Are root/upper pages well cached? | Affects actual storage reads |
| Are durability or logging required? | Affects write amplification |
| Are many consecutive records scanned? | Increases value of leaf links and dense leaf pages |

### 15.1. Initial Sizing Workflow

1. Choose the page unit based on the storage system and engine.
2. Define separate layouts for internal and leaf nodes.
3. Measure or bound sizes of keys, pointers, row IDs, and metadata.
4. Deduct header, slot directory, checksum, and fixed fields.
5. Choose fill factor based on expected update rate.
6. Compute fanout and leaf capacity.
7. Estimate height under minimum occupancy.
8. Estimate page reads for point lookups and range scans.
9. Measure split rate, cache hits, bytes read, and write volume on representative data.
10. Tune page size or layout if measurements reveal bottlenecks.

This is a design/evaluation workflow, not an automatic formula yielding a single optimal size.

## 16. Python Function to Estimate Fanout

The following code computes maximum children under a fixed-size key and pointer model. It uses a fill ratio to reserve capacity and verifies the node fits within target bounds.

```python
from math import floor


def estimate_internal_fanout(
    page_bytes,
    header_bytes,
    pointer_bytes,
    separator_bytes,
    slot_bytes,
    fill_ratio=0.80,
):
    if not 0 < fill_ratio <= 1:
        raise ValueError("fill_ratio must be in (0, 1]")
    if min(page_bytes, pointer_bytes, separator_bytes) <= 0:
        raise ValueError("Page, pointer, and separator sizes must be positive")
    if slot_bytes < 0:
        raise ValueError("slot_bytes cannot be negative")
    if header_bytes < 0:
        raise ValueError("header_bytes cannot be negative")

    usable = floor(page_bytes * fill_ratio)
    per_separator = separator_bytes + slot_bytes

    # H + m*P + (m-1)*(K+S) <= usable
    numerator = usable - header_bytes + per_separator
    denominator = pointer_bytes + per_separator
    max_children = floor(numerator / denominator)

    if max_children < 2:
        raise ValueError("Page does not have enough room for a valid internal node")

    used = (
        header_bytes
        + max_children * pointer_bytes
        + (max_children - 1) * per_separator
    )

    return {
        "max_children": max_children,
        "max_separators": max_children - 1,
        "usable_bytes": usable,
        "estimated_used_bytes": used,
        "remaining_bytes": usable - used,
    }


result = estimate_internal_fanout(
    page_bytes=16_384,
    header_bytes=144,
    pointer_bytes=8,
    separator_bytes=16,
    slot_bytes=4,
    fill_ratio=0.80,
)

print(result)
# {
#   'max_children': 463,
#   'max_separators': 462,
#   'usable_bytes': 13107,
#   'estimated_used_bytes': 13088,
#   'remaining_bytes': 19
# }
```

This function is strictly a **fixed-key estimator**. It excludes alignment, separate checksums, variable lengths, compression, complex page directories, fragmentation, or layout differences between internal and leaf nodes.

### 16.1. Verifying the Formula via Inequality

With the result above:

- `m = 463` totals 13,088 bytes, less than or equal to 13,107 bytes.
- Increasing to `m = 464` adds 28 bytes to 13,116 bytes, exceeding the target.

Thus `463` is the largest fanout under the stated assumptions.

## 17. Estimating Page Reads

Given tree height in edges `h`, a search traverses `h+1` nodes. If each node resides on one page:

```python
def cold_search_page_reads(height_edges):
    if height_edges < 0:
        return 0  # Empty tree.
    return height_edges + 1


print(cold_search_page_reads(0))  # 1 page
print(cold_search_page_reads(2))  # 3 pages
```

This function counts pages along the path when the cache is cold and each level is a distinct page. It does not model cache hits, prefetching, parallel I/O, or packing multiple nodes into one page.

### 17.1. Range Scan on a B+ Tree

For a range query returning `r` records, if each leaf page holds about `q` records and leaves are linked, approximate I/O cost includes:

- Pages along the path to the first leaf.
- Subsequent leaf pages to finish reading the result region.

An approximate model:

\[
O(\log_m n+\lceil r/q\rceil)
\]

page reads, ignoring boundary constants and assuming sequential leaf reads. If actual records reside on separate heap pages, additional data reads may occur.

## 18. Comparing Page Size Trade-offs

No single page size is optimal for every workload. The table summarizes common tendencies:

| Smaller pages | Larger pages |
| --- | --- |
| Fewer excess bytes read for random point lookups | Can raise fanout and shrink height |
| More pages for the same data | Fewer pages if capacity grows |
| Can increase levels and I/Os | Each read/write transfers more bytes |
| Buffer pool holds more distinct pages | Same RAM holds fewer pages |
| Splits transfer fewer bytes per page | Splits/page writes can move more bytes |
| May suit random workloads, small keys | May suit range scans or high-fanout needs |

These are tendencies, not absolutes. Compression, caching, hardware, concurrency, and exact layouts can shift outcomes.

## 19. Common Mistakes

### Mistake 1 — Equating page size with key size

A page holds header, keys, pointers, slots, metadata, and free space. You cannot divide page size by key size and call that fanout.

### Mistake 2 — Forgetting the `m` children and `m-1` keys relation

An internal node with `m` children needs `m-1` separators. Getting this count wrong breaks fanout estimates.

### Mistake 3 — Using the full page capacity

Headers, checksums, slot directories, alignment, and free space make usable space smaller than page size.

### Mistake 4 — Treating average key size as a guarantee

Variable-length keys can exceed the average. Without overflow/split handling, a node can exceed the page.

### Mistake 5 — Thinking maximum fanout dictates exact height

Height also depends on minimum occupancy, root exceptions, and key distribution. Use lower bounds on child counts for guarantees.

### Mistake 6 — Counting only CPU comparisons

For out-of-RAM data, page I/O can dominate cost. Separate comparison counts from page reads/writes.

### Mistake 7 — Assuming larger pages are always better

Large pages can increase read amplification, crowd out the buffer pool, and make splits transfer more bytes.

### Mistake 8 — Assuming smaller pages are always better

Small pages can lower fanout, increase tree height, and drive up page reads.

### Mistake 9 — Confusing fill factor with minimum occupancy

Fill factor is a utilization target; minimum occupancy is a structural constraint preserving tree height.

### Mistake 10 — Ignoring distinct leaf layouts

Leaf nodes may store row pointers, payloads, or leaf links. Leaf capacity need not match internal separator counts.

### Mistake 11 — Forgetting split propagation costs

A single insertion can modify multiple pages as splits propagate up. Account for related reads/writes and logging.

### Mistake 12 — Evaluating range scans like point lookups

Range scans read consecutive leaf pages; page size and leaf links affect locality differently than point lookups.

## 20. Self-Check Exercises

**Exercise 1 — Layout.** An internal node has `m` child pointers. How many separator keys does it need? Why?

**Exercise 2 — Computing fanout.** A page is 8,192 bytes, header 128 bytes, pointers 8 bytes, separators 12 bytes, and slots 4 bytes. Using at most 75% of the page, compute the maximum number of children per the lesson's formula.

**Exercise 3 — Changing key size.** Keeping other parameters fixed, if key size grows from 8 to 32 bytes, which direction does fanout shift? Explain.

**Exercise 4 — Page I/O.** A tree has height 3 edges, each node fits on one page, and cache is cold. At most how many pages does a search traverse?

**Exercise 5 — Caching.** If the root and the level right below it are already in the buffer pool, a search still traverses 4 nodes but how many device reads might it need if only one leaf page on the path is uncached?

**Exercise 6 — Fill factor.** Why might a random-insertion workload benefit from spare space in leaf pages? What is the trade-off?

**Exercise 7 — Internal vs. leaf.** Why shouldn't the same capacity formula be used for internal and leaf nodes in a B+ tree if their layouts differ?

**Exercise 8 — Range scan.** A query starts at the first leaf and returns 2,500 records; each leaf page holds 250 records. Ignoring partial boundary pages, roughly how many leaf pages are needed?

**Exercise 9 — Read amplification.** A point lookup needs only an 8-byte key yet reads a 16 KiB page. Why isn't the rest of the page necessarily completely wasted?

**Exercise 10 — Split.** When a leaf page is full, why might the parent page need updating? What happens next if the parent is also full?

**Exercise 11 — Page size.** State two potential benefits and two potential costs of increasing page size.

**Exercise 12 — Design choice.** One workload is mostly random point lookups with short keys and data larger than RAM. Another is mostly long range scans. What factors might lead to different page-size/fill-factor choices?

### Selected Answer Hints

- **Exercise 1:** `m-1` separators; they partition the ordered axis into `m` intervals, one per child.
- **Exercise 2:** target capacity `floor(0.75×8192)=6144`; formula `128 + 8m + 16(m-1) ≤ 6144`, giving `24m+112≤6144`, so `m≤251`; at most 251 children and 250 separators.
- **Exercise 3:** fanout drops because each separator occupies more bytes.
- **Exercise 4:** at most `h+1=4` pages.
- **Exercise 5:** possibly just 1 device read for the leaf page if upper pages on the path are cached.
- **Exercise 6:** free space delays splits at scattered locations; trade-off is underutilized pages and higher total page count.
- **Exercise 7:** leaf nodes also store row pointers/payloads and leaf links; headers and metadata may also differ.
- **Exercise 8:** roughly `ceil(2500/250)=10` leaf pages in a simple model.
- **Exercise 9:** neighboring keys may be used for routing or subsequent queries; reading one whole page sequentially can beat many tiny reads.
- **Exercise 10:** the parent needs a new separator to route to the two split pages; if the parent is full, splits can propagate up to the root.
- **Exercise 11:** benefits: higher fanout, lower height; costs: more excess bytes read, fewer pages in buffer pool, potentially costlier page writes/splits.
- **Exercise 12:** random point lookups care about read amplification and cache footprint; range scans benefit from dense leaf pages and sequential reads. Measure keys, cache, storage hardware, and update rates.

## 21. Key Takeaways

Sizing nodes starts from **page capacity and actual layout**: header, separator keys, slots, pointers, metadata, and free space. For an internal node with `m` children, `m-1` keys are needed; space formulas estimate maximum fanout. High fanout generally reduces height and page reads, yet large nodes read more bytes, occupy buffer-pool RAM, increase in-node work, and can make splits/writes costlier. Separate internal and leaf calculations, distinguish fill factor from minimum occupancy, and evaluate point lookups, range scans, cache hits, split rates, and write amplification on representative workloads. There is no universal optimal page size; the right choice matches storage pages, key sizes, memory, and real query patterns.
