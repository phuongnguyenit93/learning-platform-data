# B+ Trees and Storing Records at the Leaf Level

A database index can hold millions of keys. Using a binary search tree limits each node to at most two branches; even when balanced, search paths still span many levels. **B-trees** and **B+ trees** reduce levels by letting each node hold multiple separator keys and multiple pointers. A B+ tree further organizes data around a crucial principle: **records or references to records reside at the leaf level**, while internal nodes primarily keep separator keys for routing.

This design fits page-based (*page*) or block-based (*block*) storage. Reading a disk/SSD page carries significant cost; thus we want each index page to pack many keys and minimize page reads required to locate a record. Leaves are also linked in key order, making range queries and sequential scans efficient.

This lesson belongs to the **Multiway Trees** chapter in the data structures module. We will cover internal and leaf node structure, balance invariants, separator key conventions, search paths, leaf links, split/merge operations, I/O costs, and how B+ trees differ from B-trees.

## Learning Objectives

After this lesson, you will be able to:

- Explain why B+ trees use multiway nodes to reduce tree height and page reads.
- Distinguish **separator keys** in internal nodes from **keys and records** in leaf nodes.
- Describe the invariants: keys within nodes are sorted, child key domains do not overlap improperly, and all leaves share the same depth.
- Trace a search using a consistent separator convention.
- Explain the role of leaf links in range queries and sequential scans.
- Describe splitting on insertion, borrowing/merging on deletion, and updating separator keys.
- Analyze costs in terms of page I/O, fanout, leaf capacity, and returned record count.
- Recognize duplicate-key policies and distinguish storing full records from storing record pointers.

## 1. Why Do We Need Multiway Trees for External Storage?

In RAM, following a pointer is typically far cheaper than reading a page from storage. When data exceeds memory, a search operation may have to read many pages. If each node has only two children, the tree needs many levels; B+ trees increase **fanout** — the child count of an internal node — to reduce the number of levels.

Suppose an index node fits in one page and can hold at most F child pointers. In a balanced tree with large average fanout, the node count per level grows exponentially:

\[
1,\ F,\ F^2,\ F^3,\ldots
\]

Consequently, the number of levels needed to route to one of n keys is roughly:

\[
h=O(\log_F n).
\]

Here F is the fanout, not the total number of keys in the tree. Within a page, each separator key accompanies pointers so key count is usually one less than pointer count.

### Intuitive Example

~~~text
Binary BST:               Multiway B+ tree:

        40                         [20 | 40 | 60]
       /  \                      /    |    |    \
     20    60                 [10]  [30]  [50]  [70]
    / \   / \
  ...   ...                 Each internal node can route
                            to many child pages.
~~~

The illustration compares fanout only. In a real B+ tree, leaf nodes contain many more keys and records than a single entry in the diagram; a node can hold hundreds of pointers if page size and key size allow.

## 2. Overall Structure of a B+ Tree

A B+ tree has three main components:

1. **Root node:** starting point of every search. When the tree has only a single leaf page, that page is simultaneously the root.
2. **Internal nodes:** hold **separator keys** and pointers to child nodes. They help pick the proper key interval.
3. **Leaf nodes:** hold data keys alongside records or references to records. Leaves are commonly connected in key order.

~~~mermaid
flowchart TD
    R["Root / internal page<br/>separators: 30 | 50 | 70"]
    R --> L1["Leaf: 10, 20"]
    R --> L2["Leaf: 30, 40"]
    R --> L3["Leaf: 50, 60"]
    R --> L4["Leaf: 70, 80"]
    L1 -. "next" .-> L2
    L2 -. "next" .-> L3
    L3 -. "next" .-> L4
~~~

In the diagram, the root has three separator keys and four pointers. Leaves hold data keys. Dashed links are next-leaf pointers used for ascending key scans.

### Where Do Records Reside?

In the standard B+ tree layout:

- Internal nodes keep only **separators** and child pointers.
- Leaves keep **data entries**: keys with values/records, or keys with record addresses/IDs in another data page.
- A key may appear at both internal and leaf levels: the copy in the internal node only serves for routing; the data entry in the leaf is where the record is retrieved.

The third point is crucial: **a separator key is not a second data record**. It can be a copy of the smallest key in the right subtree, while record contents are managed at the leaf level.

## 3. B+ Tree Invariants

Details regarding minimum/maximum keys depend on how *order*, *degree*, page size, and fill policies are defined in each implementation. To avoid mixing conventions, this lesson uses the notation:

- F: maximum number of child pointers in an internal node.
- F−1: maximum number of separator keys in an internal node.
- L: maximum number of data entries in a leaf.

Core structural invariants:

1. **Keys are sorted ascending** within every internal node and every leaf.
2. **Child key domains** obey parent separators.
3. **All leaves sit at the same depth**, so any root-to-leaf path traverses the same number of levels.
4. **Non-root nodes must meet minimum occupancy** per the variant's rules; when underflowing on entries/pointers after deletion, borrow or merge is needed.
5. **The root has an exception rule** regarding occupancy; if an internal root has only one child left, height can shrink by promoting that child to root.
6. **Leaves are linked in key order**, if the implementation supports range scans via a leaf chain.
7. **Records/record references reside at leaves**; internal nodes keep routing information.

### Why Specify Occupancy?

If a node could hold just one key without a minimum bound, the tree could become very sparse, increasing height and wasting pages. Minimum occupancy ensures every internal node retains enough children so effective fanout does not degrade excessively.

Do not apply a single min-keys formula across all B+ tree literature: some books define order as maximum children, some use maximum keys, and some distinguish internal page capacity from leaf page capacity. Read the implementation's contract before calculating split/merge thresholds.

## 4. Separator Convention: Smallest Key of the Right Subtree

To trace searches consistently, this lesson adopts the convention:

> Each separator s_i in an internal node equals the **smallest key of its corresponding right subtree**.

With ascending separators s_1, s_2, ..., s_k, the node has k+1 subtrees:

- C_0 holds keys smaller than s_1.
- C_1 holds keys from s_1 up to smaller than s_2.
- ...
- C_k holds keys greater than or equal to s_k.

With unique keys, the intervals can be written:

\[
C_0: key<s_1
\]
\[
C_i: s_i\le key<s_{i+1}
\]
\[
C_k: key\ge s_k.
\]

When searching for key, we choose the **child to the right of the separator matching key**. Therefore, given a sorted separator array, the selected child index is:

\[
child\_index=upper\_bound(separators,key).
\]

In Python, this operation is `bisect_right`.

### Example

~~~text
Separators: [30, 50, 70]

Child 0: key < 30
Child 1: 30 <= key < 50
Child 2: 50 <= key < 70
Child 3: key >= 70
~~~

| Search key | Selected child | Reason |
|---:|---:|---|
| 12 | 0 | Smaller than 30 |
| 30 | 1 | Equals separator 30 so go right |
| 42 | 1 | Between 30 and 50 |
| 50 | 2 | Equals separator 50 so go right |
| 69 | 2 | Between 50 and 70 |
| 70 | 3 | Equals separator 70 so go right |
| 91 | 3 | Greater than 70 |

**The separator convention dictates boundary comparisons.** Some implementations store the largest key of the left child and use a different rule; never pick bisect_left or bisect_right arbitrarily without matching the tree's invariant.

## 5. Leaf Nodes Store Records or Record References

A leaf entry can take the form:

~~~text
(key, record)
(key, record_id)
(key, page_id, slot_id)
~~~

Depending on storage organization:

- **Clustered/primary index:** leaves may store entire rows or most row data, ordered by the index key.
- **Secondary/non-clustered index:** leaves typically store the index key plus a RID/row ID or pointer to the record's location in a data page.
- **Key-value store:** leaves can store keys and payloads/values directly.

Internal nodes do not need to carry record payloads; they only need separators and child pointers to guide the search to the right leaf. Consequently, an internal page can fit more separators without reserving space for large records.

### Distinguishing Duplicate Keys and Duplicate Records

Multiple records can share the same search key, such as multiple people with the same name or multiple transactions at the same timestamp. A clear policy is required:

1. Store all records sharing a key in a bucket/list on the leaf entry.
2. Use a composite key (search_key, unique_id) to establish a unique ordering.
3. Allow multiple entries with the same search_key and explicitly define how to find the first record, last record, and scan all matching records.

If duplicate keys can span a boundary between two leaves, the search algorithm must route to the first position capable of holding a duplicate and scan onward. You cannot blindly assume bisect_right at every separator finds the **first duplicate record**. The code example below assumes unique keys.

## 6. Linking Leaves: Why B+ Trees Excel at Range Scans

Leaves are usually linked in key order:

~~~text
[10, 20] -> [30, 40] -> [50, 60] -> [70, 80] -> None
~~~

When querying a range, say all keys from 25 to 65:

1. Find the first leaf that can contain key 25 via one descent from root.
2. Inside the leaf, locate the first position with key >= 25.
3. Read entries sequentially within the leaf.
4. Upon reaching the end of the leaf, follow the next_leaf pointer to the next leaf.
5. Stop when encountering a key > 65 or reaching the end of leaves.

There is no need to return to the root for each entry or each subsequent leaf.

~~~mermaid
flowchart LR
    Q["Range [25, 65]"] --> S["Search root -> leaf containing position 25"]
    S --> A["Leaf: 30, 40"]
    A --> B["next_leaf"]
    B --> C["Leaf: 50, 60"]
    C --> D["Stop before 70"]
~~~

### Range Query Cost

Let:

- h be the number of levels from root to the starting leaf.
- L be the maximum entries in a leaf.
- r be the number of result records.
- P_r be the number of leaf pages read to return the result.

A range scan typically costs:

- O(log_F n) page reads to reach the starting leaf.
- O(P_r) leaf page reads to scan the matching region.
- O(r) work to process returned entries.

If leaves are reasonably filled and results are contiguous, P_r is roughly O(1 + r/L). This is why a leaf chain is useful for BETWEEN queries, ordered prefix/range queries, and sequential scans.

If only a forward next-leaf pointer is stored, forward scans are convenient; if backward scans are needed, an implementation can add prev_leaf or use cursor/parent navigation. Not every B+ tree is required to use a doubly linked list.

## 7. Page Model and Fanout

Suppose an index page has capacity B bytes. An internal node needs to store:

- Header and metadata.
- F child page pointers, each taking P bytes.
- F−1 separators, each averaging K bytes.

Space estimate:

\[
H + F\cdot P + (F-1)\cdot K \le B,
\]

where H is header overhead. This is only a simple model; real implementations also involve a slot directory, prefix compression, alignment, variable-length keys, checksums, page IDs, and concurrency metadata.

With large fanout, height is small. For instance, if effective fanout is 200, a tree with tens of millions of keys may need only a few internal/leaf levels. Exact numbers depend on occupancy and key size.

### Internal Pages and Leaf Pages Have Different Capacities

Internal nodes mainly store separators and child pointers. Leaves store keys along with records or record references; payloads can be larger than separators. Therefore, implementations commonly have a leaf capacity L distinct from internal capacity F−1.

Do not use a single "order" number to deduce exact leaf record counts without knowing the page layout and entry type.

## 8. Educational Python Implementation: Internal Nodes and Leaf Nodes

The following example demonstrates structures and search/range-scan operations on a small pre-built tree. It uses the **smallest key of the right child** separator convention, unique data keys, and a singly linked leaf list.

~~~python
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass


@dataclass
class Leaf:
    keys: list[int]
    records: list[str]
    next_leaf: Leaf | None = None

    def __post_init__(self) -> None:
        if self.keys != sorted(self.keys):
            raise ValueError("Keys in leaf must be ascending")
        if len(self.keys) != len(self.records):
            raise ValueError("Each key must have one record")


@dataclass
class Internal:
    separators: list[int]
    children: list[Internal | Leaf]

    def __post_init__(self) -> None:
        if self.separators != sorted(self.separators):
            raise ValueError("Separators must be ascending")
        if len(self.children) != len(self.separators) + 1:
            raise ValueError("Child count must equal separator count + 1")


Node = Internal | Leaf


def find_leaf(root: Node, key: int) -> Leaf:
    node = root

    while isinstance(node, Internal):
        # Separator = min key of right child.
        # Equal to separator picks the right child.
        index = bisect_right(node.separators, key)
        node = node.children[index]

    return node


def find_record(root: Node, key: int) -> str | None:
    leaf = find_leaf(root, key)
    index = bisect_left(leaf.keys, key)

    if index < len(leaf.keys) and leaf.keys[index] == key:
        return leaf.records[index]
    return None


def range_records(root: Node, low: int, high: int) -> list[tuple[int, str]]:
    if low > high:
        return []

    leaf = find_leaf(root, low)
    index = bisect_left(leaf.keys, low)
    result: list[tuple[int, str]] = []

    while leaf is not None:
        while index < len(leaf.keys):
            key = leaf.keys[index]
            if key > high:
                return result
            result.append((key, leaf.records[index]))
            index += 1

        leaf = leaf.next_leaf
        index = 0

    return result


leaf0 = Leaf([10, 20], ["r10", "r20"])
leaf1 = Leaf([30, 40], ["r30", "r40"])
leaf2 = Leaf([50, 60], ["r50", "r60"])
leaf3 = Leaf([70, 80], ["r70", "r80"])

leaf0.next_leaf = leaf1
leaf1.next_leaf = leaf2
leaf2.next_leaf = leaf3

root = Internal(
    separators=[30, 50, 70],
    children=[leaf0, leaf1, leaf2, leaf3],
)

assert find_record(root, 50) == "r50"
assert find_record(root, 62) is None
assert find_record(root, 10) == "r10"
assert range_records(root, 25, 65) == [
    (30, "r30"),
    (40, "r40"),
    (50, "r50"),
    (60, "r60"),
]
~~~

### Reading the Code via Invariants

- Internal nodes have k separators and k+1 children.
- Leaves have an ascending key list, each key paired with a record.
- find_leaf uses `bisect_right`: if a key equals a separator, pick the right child.
- find_record uses `bisect_left` inside the leaf to find the exact key.
- range_records locates the starting leaf once, then follows next_leaf until exceeding the upper bound.

This is an **educational model**, not a complete B+ tree implementation. It does not handle insertion/deletion, duplicate keys, page splitting/merging, concurrency locking, or writing pages to disk. In a real system, pages are loaded into a buffer pool, pinned during access, and marked dirty when updated.

## 9. Insertion: Splitting Leaves and Pushing Separators to Parent

When inserting an entry into a leaf with room, insert in key order. If the leaf exceeds capacity L, a **split** is needed:

1. Partition entries into two groups in order.
2. Keep one group in the old leaf, allocate a new leaf for the remaining group.
3. Rewire next_leaf so leaf ordering does not break.
4. Push a separator to the parent. Under this lesson's convention, the pushed separator is the **smallest key of the new right leaf**.
5. If the parent exceeds capacity, split the internal node and keep pushing separators upward.
6. If the root splits, allocate a new root with two children; height increases by one level.

~~~text
Before leaf split (capacity 3):
Leaf: [10 | 20 | 30 | 40]   <- temporarily exceeds capacity

After split:
Old leaf: [10 | 20] -> New leaf: [30 | 40]

Separator pushed to parent: 30
~~~

In this example, 30 remains in the new leaf; the separator in the parent is a routing copy. The data record for key 30 stays at the leaf.

### Splitting an Internal Node Differs from Splitting a Leaf

- **Split leaf:** divide data entries; the separator is copied up to the parent while the entry remains in the leaf.
- **Split internal:** divide separators and pointers; a central separator is promoted up to the parent to separate the two new nodes. That central separator may no longer reside in either internal child after splitting.
- **Split root:** create a new root; only this case increases height.

Splitting details, middle element selection, and capacity thresholds depend on the implementation, but separator invariants and equal leaf depth must be preserved.

## 10. Deletion: Borrow, Merge, and Updating Separators

When deleting a leaf entry, if the leaf still satisfies minimum occupancy, just update the entry and update the separator if the leaf's smallest key changed.

If the leaf underflows on entries:

1. Try to **borrow/redistribute** from a sibling leaf under the same parent that has more than minimum entries.
2. When borrowing, move entries in order and update the parent's separator.
3. If unable to borrow, **merge** two adjacent leaves into one leaf; update next_leaf links.
4. Remove the corresponding separator and pointer from the parent.
5. If the parent underflows on pointers, continue borrowing/merging at the internal level.
6. If an internal root is left with only one child, make that child the new root and reduce height by one level.

~~~text
Borrow:
Left leaf: [10 | 20 | 30]    Right leaf: [40]
             |                            |
        Move appropriate entry across boundary,
        update separator in parent.

Merge:
Left leaf: [10 | 20] -> Right leaf: [30]
                 merge into [10 | 20 | 30]
                 drop one separator from parent
~~~

The borrow diagram shows the concept only; the direction of moving entries depends on which leaf underflows and which sibling has spare capacity. Never move an entry without updating the separator, or future searches may visit the wrong leaf.

## 11. Complexity: Separating CPU and I/O

B+ trees are usually evaluated by **page reads/writes**, not solely RAM comparisons.

Let:

- n: number of data entries.
- F: maximum/effective fanout of an internal node.
- L: capacity of a leaf.
- h: number of levels from root to leaf.
- r: number of records in a range scan result.

| Operation | CPU cost in model | Typical page cost |
|---|---:|---:|
| Search one key | O(h log F + log L) with in-node binary search | O(h) page reads |
| Insert one key | O(h log F + log L), excluding split propagation | O(h) reads and page writes on split |
| Delete one key | O(h log F + log L), excluding borrow/merge | O(h) reads and page writes on rebalance |
| Range scan r records | O(log F per level + r) approx. | O(h + P_r), P_r leaves read |
| Scan all data | Θ(n) | Θ(number of leaf pages) if sequential scan |

If effective fanout F is large, level count h is roughly O(log_F n). With an internal node holding at most F−1 separators, branch lookup can use binary search O(log F) CPU; some implementations use linear search because in-page key count is small or to optimize cache/vectorization.

**Do not equate O(log_F n) page reads with O(log n) comparisons.** One page read can contain many separators; the CPU may run multiple comparisons inside a page already in RAM.

### Range Scan

If each leaf holds L entries and leaves are fairly full, scanning r entries requires roughly O(1+r/L) leaf pages after locating the starting leaf. Total page I/O is near:

\[
O(\log_F n + r/L)
\]

in the ideal sequential scan case. If data is fragmented, leaves are sparse, or records must be fetched from separate data pages, actual I/O is higher.

## 12. How Does a B+ Tree Differ from a B-tree?

Both B-trees and B+ trees are multiway search trees with multi-key nodes using occupancy to keep height low. Common differences:

| Aspect | B-tree | B+ tree |
|---|---|---|
| Record location | Can be in internal nodes or leaves | Records/record references concentrated at leaves |
| Separator key | Can also be a data key | Routing copy; data entries sit at leaves |
| Successful search | Can terminate at internal nodes | Usually descends to leaf to retrieve entry |
| Leaf links | Not a mandatory feature in general definition | Usually present, aiding range scans |
| Internal fanout | Affected by records stored alongside keys | Can be larger since mainly storing separator + child pointer |
| Full ordered scan | May need multi-level tree traversal | Can follow sequential leaf chain |

Some books use slightly different naming and variants; go by the concrete layout. The core point of a B+ tree is that **all data entries reside at leaves and internal nodes handle routing**.

### Why Can Internal Nodes Achieve Higher Fanout?

If internal nodes also store large records, fewer entries fit on a page. By storing only separators and pointers, more separator/pointer pairs fit in a single page, increasing F and reducing height. This is a major reason B+ trees suit indexes on large datasets.

## 13. Separators Must Be Updated Properly

Under the convention separator = smallest key of the right child, when the smallest key in a leaf changes, the corresponding parent separator may need to change.

Example:

~~~text
Parent: separators [30 | 50 | 70]
Children:     C0     C1     C2     C3

C1 has [30, 40].
Delete 30 -> C1 becomes [40, ...].

The separator between C0 and C1 must reflect min(C1), i.e., 40,
if C1 remains the right child of that separator.
~~~

An implementation may optimize by updating only the nearest ancestor separator where the key domain changes; logically, invariants must hold across all levels.

When splitting a leaf, the new separator is the min of the right leaf. When merging two leaves, the separator between them is dropped from the parent. When borrowing, a separator may change because a leaf's minimum changed. Therefore **split/borrow/merge is not merely editing key lists**, but updating the entire associated routing path.

## 14. Implementation Concerns in Real Systems

### Page Pointers and Buffer Pool

Pointers inside internal nodes are typically page IDs or block IDs, not necessarily RAM pointers. When descending, the system looks up/loads pages from the buffer pool. If a page is cached, no physical I/O occurs; if not, a disk read may happen.

### Concurrent Updates

When splitting a leaf, another transaction might be searching or scanning across the leaf chain. Proper latches/locks, page versioning, B-link pointers, or concurrency protocols are needed so readers do not observe half-updated links. A data structures lesson describes invariants after operations complete; real systems must also define safe intermediate states.

### Durability and Recovery

A split may modify a leaf page, a new page, a parent page, and leaf links. If the system crashes mid-write, links could break or separators become inconsistent. Databases use write-ahead logging, copy-on-write, or other recovery mechanisms to ensure updates can be recovered.

### Key Size and Compression

Long keys reduce how many separators fit in an internal page, lowering fanout. Prefix compression or truncated separators can save space, provided they still partition key domains accurately. If keys are strings, comparison cost also depends on length and collation.

## 15. Common Mistakes

1. **Assuming internal nodes store full records.** In standard B+ trees, records/record references live at leaves.
2. **Assuming a separator is a separate record.** It is typically a routing copy of a key.
3. **Confusing key count with child count.** An internal node with k separators has k+1 children.
4. **Using the wrong separator convention.** If separator is min of right child, a key equal to separator must branch right.
5. **Swapping bisect_left for bisect_right without changing invariants.** Can pick the wrong child at boundaries.
6. **Forgetting to update leaf links after a split.** Range scans can skip or duplicate data.
7. **Assuming the leaf chain replaces the index tree.** It aids sequential scanning; finding the starting leaf still starts at the root.
8. **Forgetting all leaves must share the same depth.** Splits/merges must keep height uniform.
9. **Applying min occupancy from the wrong variant.** Order/fanout/capacity conventions vary across texts.
10. **Inserting a separator without keeping the entry in the leaf.** Records must still remain at leaves under the B+ model.
11. **Deleting a record without updating separators.** Searches may route into the wrong branch.
12. **Borrowing an entry without updating the parent.** Separators and child key domains must stay synchronized.
13. **Confusing leaf split with internal split.** Leaf separators are usually copied up to parent; middle internal separators are pushed up.
14. **Ignoring duplicate keys.** Duplicates can straddle leaf boundaries and require find-first / full-scan rules.
15. **Evaluating solely by comparison count.** Page I/O and buffer cache are central for external-memory trees.
16. **Assuming every leaf entry is a full payload.** Secondary indexes usually store a RID/record pointer.
17. **Equating B-trees with B+ trees.** Record location and leaf scanning differ.
18. **Assuming B+ trees perform identically across all workloads.** Key size, occupancy, caching, page splits, and access patterns all matter.

## 16. Self-Check Exercises

**Question 1.** An internal node has 4 separators. Under the B+ tree structure, how many children does it have?

**Question 2.** Under the separator = min key of right child convention, a node has separators [30, 50, 70]. Which 0-based child index must key 50 take? Why?

**Question 3.** Distinguish separator 30 in an internal node from key entry 30 in a leaf. Can both exist simultaneously?

**Question 4.** Why must all leaves of a B+ tree sit at the same depth? How does that support the height bound?

**Question 5.** A range query needs keys from 25 to 65. After locating the first leaf, how does the leaf chain avoid returning to the root?

**Question 6.** When splitting leaf [10, 20, 30, 40] into [10, 20] and [30, 40], which separator is promoted to the parent under the min-of-right-child convention? Is entry 30 removed from the leaf?

**Question 7.** Distinguish splitting a leaf from splitting an internal node. How are separators handled differently?

**Question 8.** When deleting the smallest key of a leaf, why might a separator in the parent need updating?

**Question 9.** If an internal node has at most F child pointers, what is its maximum number of separators? Why does high fanout reduce page I/O?

**Question 10.** What does a secondary index typically store at a leaf if it does not store the full row?

**Question 11.** Why can't bisect_right be used mechanically to find the first duplicate record when duplicate keys can span multiple leaves?

**Question 12.** Compare B-tree and B+ tree regarding record placement, internal fanout, and range scans.

**Question 13.** Why should search cost be analyzed by page reads alongside CPU comparisons?

**Question 14.** A split modified a leaf and created a new leaf, then crashed before updating the parent. What kind of system mechanism is needed to recover a consistent structure?

### Answer Hints

1. **5 children**, since k separators divide the key domain into k+1 intervals.
2. **Child index 2**: a key equal to separator 50 goes to the child right of that separator under min-of-right-child; bisect_right([30,50,70], 50) returns 2.
3. Separator 30 in an internal node only routes; entry 30 at the leaf stores the record or record reference. Both can coexist because the separator is a key copy.
4. Every root-to-leaf path has the same number of levels; combined with minimum occupancy and bounded fanout, this yields the O(log_F n) height bound.
5. Leaves are linked in key order; upon reaching the first leaf, follow next_leaf sequentially through pages holding subsequent keys.
6. Separator is **30**. Entry 30 remains in the new leaf; the separator is a routing copy in the parent.
7. Leaf splits partition data entries and copy the right leaf's min up to parent. Internal splits partition separators/pointers and promote the middle separator up to parent.
8. Because by convention the separator is the min of the right child; when the leaf's min changes, the boundary value must reflect the new domain.
9. At most **F−1 separators**. High fanout reduces levels, meaning fewer pages read to reach a leaf.
10. Typically the index key paired with a RID/row ID or a page/slot pointer to the record.
11. If duplicates span multiple leaves, branching right at a separator equal to the key can skip copies in an earlier leaf. A duplicate policy and routing to the first possible duplicate position are needed.
12. B-trees can store records in internal or leaf nodes; B+ trees concentrate records/references at leaves, leaving internal nodes for routing, often raising fanout and enabling leaf chains for range scans.
13. The CPU can compare many separators within a single loaded page; page reads are the major I/O cost and depend on height/fanout.
14. WAL, copy-on-write, or an equivalent transaction/recovery mechanism is needed to log and recover multi-page updates.

## Key Takeaways

**A B+ tree stores data entries at the leaf level**; internal nodes keep separators and pointers for routing. Under the smallest-key-of-right-child separator convention, keys equal to a separator follow the right branch. Leaves lie at the same depth and are commonly linked in key order, allowing range queries to descend from root to the starting leaf once and scan sequentially through the leaf chain.

High fanout keeps height around O(log_F n), reducing page reads. On insertion, leaf splits add a new separator to the parent; internal splits can push separators upward and root splits increase height. On deletion, borrow/merge must update separators, leaf links, and occupancy. Distinguish separator keys from record entries, B+ trees from B-trees, and CPU comparisons from page reads/writes.

In real systems, leaf records may be full payloads or RIDs/pointers to rows; duplicate keys, concurrency, buffer pools, and crash recovery all require dedicated policies. Understanding **leaf-level invariants and routing paths** forms the basis for reading or designing B+ tree indexes.
