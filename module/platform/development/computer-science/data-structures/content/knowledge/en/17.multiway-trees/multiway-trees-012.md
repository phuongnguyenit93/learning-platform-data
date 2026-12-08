# Comparing B-trees, B+ Trees, and Balanced Binary Trees

**B-trees**, **B+ trees**, and **balanced binary search trees** all store keys in order to support lookup, insertion, deletion, and ordered traversal. The biggest differences lie in **keys per node**, **where records are stored**, **how balance is maintained**, and **which memory model the structure targets**. Balanced binary trees typically fit in-RAM data; B-trees and B+ trees are designed to reduce accesses to large storage units such as disk pages or data blocks.

This lesson belongs to the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We compare node models and invariants across the three tree families, search mechanics, splits/merges on updates, range queries, height, CPU/memory/I/O costs, and selection criteria. The goal is to understand why multiple keys per node reduce levels, why B+ trees excel at sequential scans, and why AVL/Red–Black trees remain strong choices for many in-RAM maps and sets.

## 1. Three Tree Families Solving the Same Problem Differently

All three can store **(key, value)** pairs in key order. When searching for a key, each structure traces a path from root to a location that may hold the key. Traversing in order yields non-decreasing keys.

~~~text
Balanced binary tree               B-tree / B+ tree

          [30]                       [20 | 40 | 70]
         /    \                     /    |    |    \
      [10]   [50]                  C0   C1   C2   C3
      /  \   /  \
     ... ... ... ...

Each node: at most 2 children.     Each node: many keys and many children.
~~~

**Balanced binary search trees** keep one key (or key entry) per node and bound height using balance rules such as AVL or red–black invariants. **B-trees** and **B+ trees** pack many keys into one node, typically sized to fit a storage page; high fanout reduces the number of levels to read.

No structure is best in every scenario. You must know whether data sits in RAM or on disk, which operations dominate, whether range queries are needed, and the cost of a memory access versus a page read.

## 2. Balanced Binary Trees: AVL and Red–Black

A **balanced binary search tree** is a BST with extra rules keeping height at O(log n). Two common examples:

- **AVL tree:** the height difference between any node's two subtrees is bounded (usually at most 1). Strictly balanced, so lookups often take shorter paths; inserts/deletes may update heights and perform rotations.
- **Red–Black tree:** each node is colored red or black and obeys color invariants. Less strictly balanced than AVL while still guaranteeing O(log n) height; updates use recoloring and bounded rotations.

Each node typically holds one key, value, left/right pointers, and optional parent or balance metadata. A search compares against **one key per node** and branches left or right. In a balanced tree, nodes on a search path are O(log n). Inorder traversal visits every node in O(n) time and emits keys in order.

Strengths of balanced binary trees include a relatively compact structure, few pointers per node, and ordered operations like min/max, predecessor/successor, and range queries. The limitation is advancing into only one of two children per level; if data sits on disk, a deep search path may incur many page accesses.

## 3. B-tree: Multiple Keys in One Node

A **B-tree** is a balanced multiway search tree. A node stores an ascending list of keys and, if internal, a list of children.

~~~text
                    [20 | 40 | 70]
                   /     |     |     \
              [5|12] [25|31] [50|60] [80|95]
~~~

With k distinct keys in an internal node, there are **k + 1 children**. The keys in the node partition the value domain into k + 1 intervals. Search compares key against separators inside the node, then picks the child for the matching interval.

Unlike a B+ tree, **keys and records can reside directly in internal nodes**. If a key is found at any node, a B-tree can return immediately without descending to a leaf.

B-trees are commonly parameterized by **minimum degree t** or **order m**. The two terms follow different conventions; to avoid ambiguity, quantitative examples below use minimum degree t.

## 4. B-tree Invariants with Minimum Degree t

With t ≥ 2, a standard B-tree under the minimum degree definition has these bounds:

| Component | Keys | Children if internal |
| --- | ---: | ---: |
| Non-root node | Min t − 1 | Min t |
| Any node | Max 2t − 1 | Max 2t |
| Non-leaf root | Min 1 | Min 2 |
| Leaf root | From 0 to 2t − 1 | 0 |

Key invariants:

1. Keys within each node are sorted ascending.
2. Internal nodes have child count equal to key count plus one.
3. Child key intervals are partitioned by separators.
4. All leaves lie at the same depth.
5. Every non-root node meets the minimum limit; no node exceeds the maximum limit.

For instance, with t = 2, a node holds 1 to 3 keys (with the root permitted empty when the tree is empty); internal nodes have 2 to 4 children. When a node is full, insertion can **split the node** to make room.

## 5. B+ Tree: Data Concentrated at Leaf Nodes

A **B+ tree** is also a balanced multiway tree, but separates responsibilities more sharply:

- **Internal nodes:** hold separators and child pointers for routing.
- **Leaf nodes:** hold keys along with records or pointers to records.
- **Leaf links:** leaves are usually connected in order for sequential scanning.

~~~text
                    [20 | 40 | 70]        (internal node)
                   /     |     |     \
                  /      |     |      \
          [5,12] -> [20,31] -> [40,60] -> [70,95]
             (leaf nodes with next links)
~~~

The diagram uses the convention that each separator is the **smallest key of the right subtree**. Some B+ tree implementations use a different separator convention; what matters is that separator creation, interval bounds, and child selection stay consistent.

Under min-right:

- Left child has keys **less than** separator.
- Right child has keys **greater than or equal to** separator.
- If key equals a separator in an internal node, go to the **right child**.
- Actual data is confirmed at the **leaf**.

Consequently, B+ trees usually use upper bound at internal nodes for routing, followed by lower bound at leaves to locate records.

## 6. How Do B-trees and B+ Trees Differ?

| Criterion | B-tree | B+ tree |
| --- | --- | --- |
| Where data keys live | Can be in internal nodes and leaves | Records concentrated at leaves; internal nodes hold separators |
| Key found at internal node | Can terminate immediately | Usually continues down to leaf |
| Separator key | Is a data key in the node | Usually a boundary value derived from leaf data |
| Leaf links | Not a mandatory feature | Usually has next/prev links |
| Range scan | Can traverse in order via tree structure | Convenient via descending to first leaf then following leaf links |
| Internal fanout | Depends on key size plus co-located records | Often larger since holding only separators and pointers |
| Leaf record density | Not all records necessarily sit at leaves | All records reside at leaves |

**Do not assume B-trees lack range-query support.** B-trees can still traverse in order or find consecutive successors. B+ trees are typically more convenient and sequential because leaves are linked, avoiding returning to the root after each key when reading many consecutive records.

## 7. How Do Balanced Binary Trees and Multiway Trees Differ?

| Criterion | AVL / Red–Black | B-tree | B+ tree |
| --- | --- | --- | --- |
| Keys per node | Usually one key | Many keys | Internal holds many separators; leaves hold many records |
| Child count | At most 2 | Bounded by t | Bounded by fanout |
| Balance | AVL or red–black color rules | All leaves at same depth | All leaves at same depth |
| Height | O(log₂ n) | O(log_f n) | O(log_f n) |
| Exact lookup | Compare one key per node | Search in node then descend | Route at internal nodes, confirm at leaf |
| Range scan | Inorder/successor | Ordered traversal | Walk across leaf chain |
| Common setting | In-RAM data structures | Paged storage | Database indexes, storage engines |

The symbol **f** represents typical fanout used for height analysis. Never use log₂ n for all tree types: multi-child nodes sharply reduce tree levels.

## 8. Why Does High Fanout Reduce Height?

Suppose each internal node has roughly f children on average and the tree is balanced. After h levels, leaf positions grow exponentially in f. Therefore:

\[
h=O(\log_f n).
\]

Visual intuition, ignoring root and fill-level variations:

| Fanout f | Max branches growth per level |
| ---: | --- |
| 2 | Doubles branches each level |
| 16 | Multiplies branches by 16 each level |
| 100 | Multiplies branches by 100 each level |
| 200 | Multiplies branches by 200 each level |

If f = 100, a tree with millions of keys may need only a few levels. In a binary tree, each node has at most two children so the level count is much larger.

**Higher fanout is not unconditionally better.** Nodes must fit the target page or block size; if too large, in-node search cost, cache misses, and excess bytes read can increase.

## 9. RAM Access Model vs. Storage Page Model

In RAM, dereferencing a pointer to another node is far cheaper than reading a page from SSD/HDD. Nevertheless, scattered nodes can still suffer cache misses and pointer chasing.

In databases, a B-tree/B+ tree node is typically sized close to **one page**:

~~~text
An index page:
+-----------------------------------------+
| Header | Key 0 | Ptr 0 | Key 1 | Ptr 1   |
| Key 2 | Ptr 2 | ... | Key k | Ptr k     |
+-----------------------------------------+

Reading one page brings many separators into RAM
in a single I/O operation.
~~~

One page read costs far more than many CPU comparisons. Multiway trees therefore cut page reads by storing many separators in each page. In a B+ tree, internal nodes skip full record payloads and pack even more separators, boosting fanout.

That is why B-trees/B+ trees are not just BSTs with extra keys: **physical layout and I/O granularity** are central to the design.

## 10. Search: How Many Nodes Are Traversed?

### Balanced Binary Trees

Each level compares key against one key at the node. When balanced, height is O(log₂ n), so exact lookup takes O(log n) comparisons and node accesses.

### B-tree

At each level:

1. Locate key's position in the node's key list.
2. If matched, return the record.
3. Otherwise, pick a child based on the interval.

With k keys in a node, linear search takes O(k) and binary search takes O(log k). Levels are O(log_f n).

### B+ Tree

At each internal node, check separators and choose a child. Upon reaching the leaf, search data keys. Because records live only at leaves, searches generally traverse the full tree height even when key matches an internal separator.

**Separate comparisons from I/O:** binary search in a node can cut CPU comparisons; page reads depend mainly on tree levels and whether pages are already cached.

## 11. Insertion: Rotation or Split?

The three families restore balance differently:

| Structure | When insert causes imbalance/fullness | Fix |
| --- | --- | --- |
| AVL | Subtree height difference exceeds limit | Update heights and single/double rotate |
| Red–Black | Two consecutive red nodes or color conflict | Recolor and at most two rotations in insert fix-up |
| B-tree | Node full, no room for new separator | Split node and push median key to parent |
| B+ tree | Internal node or leaf full | Split node; update/push separator, records stay at leaves |

In balanced binary trees, a rotation modifies a small neighborhood of a few nodes. In B-trees/B+ trees, a split produces two nodes from one full node and may fill the parent; splits can **propagate up to the root**.

## 12. Splitting in a B-tree

By minimum degree t, a full node has **2t − 1 keys**. When inserting into a full node, the algorithm splits around the median key:

~~~text
Before split (t = 2):

             [10 | 20 | 30]

Split around middle key 20:

             20
            /  \
          [10] [30]
~~~

The median key **moves up to the parent**; the two halves become two child nodes. If the full node is the root, allocate a new root with one separator and two children, adding one level to tree height.

In a full B-tree, splits must preserve:

- Key order in both new nodes.
- Key intervals partitioned by the parent.
- Child count equal to key count plus one for internal nodes.
- Min/max key counts per t.
- Equal leaf depth.

An implementation may split before descending into a full child (top-down) or handle overflow after insertion (bottom-up); mechanical steps differ while the final state preserves the same invariants.

## 13. Splitting in a B+ Tree

In a B+ tree, **records do not move up to internal nodes** like a B-tree median. When a leaf is full:

1. Divide data entries across two leaves.
2. Keep data entries at leaves.
3. Add or update a separator in the parent to separate the two leaves.
4. Update next/prev links between leaves.

~~~text
Before:
Parent: [20]
          |
Leaf: [5, 10, 15, 20, 25] -> ...

After illustrative split:
Parent: [15 | ...]
          /       \
Leaf: [5,10] -> Leaf: [15,20,25] -> ...
~~~

The diagram illustrates the idea only; exact split points and separators depend on implementation capacity and conventions. Under min-right, the new separator is the **smallest key of the right leaf**.

If an internal node is full, it can also split and push a separator up to its parent level. Thus splits can propagate across multiple levels; if the root splits, allocate a new root.

## 14. Deletion: Borrowing Keys or Merging Nodes?

Deletion must also preserve minimum key counts and interval invariants.

### AVL / Red–Black

- Delete BST node according to order.
- Update height or color metadata.
- AVL may rebalance along the upward path.
- Red–Black applies deletion fix-up cases; logic is more involved than insert fix-up.

### B-tree

If a node drops below t − 1 keys after deletion, it **underflows**. It can:

- **Borrow (redistribute):** take a key from a sibling with spare capacity via the parent's separator.
- **Merge:** combine the node with a sibling and pull the separator down from the parent.
- If the parent also underflows after merging, repair upward.

### B+ Tree

Leaf underflow can borrow records from a sibling leaf or merge two leaves; then update the parent's separator. If an internal node runs short on keys/children, redistribute or merge according to B+ tree rules.

**Do not apply B-tree deletion verbatim to a B+ tree.** In a B+ tree, leaf records and internal separators serve distinct roles; borrowing/merging must update separators under min-right or the chosen convention.

## 15. Range Queries and Sequential Scanning

Suppose we want all keys in [low, high], matching q records.

### Balanced Binary Trees

Find the first node ≥ low, then follow successors until exceeding high. Cost is typically **O(log n + q)** in balanced trees.

### B-tree

Locate the first position in the interval, then traverse inorder through subsequent keys and subtrees. A stack/path is needed to climb back to ancestors; the structure does not require separate leaf links.

### B+ Tree

Locate the leaf containing the first key ≥ low, then scan entries in the leaf and follow next links. Stop when key > high.

~~~text
Range [25, 65]:

Root / internal
       |
       v
Leaf A [20, 31] -> Leaf B [40, 60] -> Leaf C [70, 95]
          take 31      take 40, 60       stop at 70
~~~

With a B+ tree, cost typically comprises O(h) index traversals to reach the starting leaf, plus leaf pages read and q records returned. If each leaf holds around L records, leaf pages scanned is roughly O(ceil(q/L)) when data is contiguous, excluding partial boundary pages. Leaf links cut repeated routing overhead across individual records.

## 16. Comparing Time, Space, and I/O Complexity

Let:

- n: number of keys or records.
- f: typical fanout of the B-tree/B+ tree.
- h: tree height.
- q: number of records returned in a range query.

| Operation | Balanced Binary Tree | B-tree | B+ tree |
| --- | --- | --- | --- |
| Exact lookup | O(log₂ n) | O(log_f n) nodes; plus O(log f) in-node comparisons if binary search | O(log_f n) nodes; confirm record at leaf |
| Insert | O(log n), rotations/recolors | O(log_f n) levels, cascading splits possible | O(log_f n) levels, leaf/internal splits |
| Delete | O(log n), variant-specific fix-up | O(log_f n) levels, borrow/merge | O(log_f n) levels, borrow/merge and separator updates |
| Full ordered scan | O(n) | O(n) | O(n), convenient via linked leaves |
| Range query | Usually O(log n + q) | Find start then ordered traversal | Find start leaf, scan leaves; O(h + q) in records plus page cost |
| Structure memory | O(n) nodes, few pointers each | O(n) data + multi-key/pointer metadata | O(n) leaf data + separators/pointers |
| Page I/O | Potentially many scattered node accesses | Few levels due to fanout | Few levels; sequential range scan across leaves |

Node/page expressions are asymptotic models. Real disk reads also depend on cache, page size, buffer pool, layout, node fill, and whether records sit outside index pages.

## 17. Examples of Choosing a Structure by Problem

### Case A: In-RAM Map, Frequent Single-Key Lookups and Updates

An application keeps a few hundred thousand objects in memory, needing key lookups, insert/delete, min/max, and ordered traversal.

**AVL or Red–Black trees** usually fit well. Each node holds one key, search paths are bounded by O(log n), and predecessor/successor operations are convenient. If ordering is unnecessary, a hash map can be simpler.

### Case B: Index on SSD/HDD

A database stores millions of records and searches by key. Each page read has major cost; fetching many separators in one page is an advantage.

**B-trees or B+ trees** usually beat binary BSTs because high fanout slashes levels and page accesses. B+ trees are especially widespread when range scans and leaf record storage are needed.

### Case C: Continuous Range Queries

A system needs all orders by created_at within a day, sorted chronologically.

**B+ trees** fit because they locate the starting leaf once and walk across subsequent leaves. Hash maps do not preserve time order; heaps do not directly support scanning every key inside an interval.

### Case D: Small Static Data with Sequential Iteration

If data fits in RAM, rarely changes, and is scanned sequentially often, a **sorted array** can be simpler with lower overhead than all three trees. Binary search runs in O(log n), scanning in O(n), though mid-array inserts may shift O(n) elements.

## 18. Implementation Factors Influencing Selection

### Key and Record Sizes

B-tree/B+ tree nodes target fixed page sizes. Long keys, large pointers, or records stored directly inside nodes reduce entries per page and lower fanout. B+ trees often raise internal fanout by storing only short separators and child pointers.

### Cache and Memory Layout

Binary trees may require chasing pointers across scattered nodes. A multi-key node stored contiguously can exploit cache better during in-node search. However, binary search still jumps across indices; for very small nodes, linear scan sometimes wins.

### Updates and Disk Writes

Splits/merges in B-trees/B+ trees can write multiple pages and update parents. Storage engines need logging, locks/latches, recovery, and concurrency control. In-RAM tree rotations touch only a few local pointers, though if persisted they still require consistent write mechanisms.

### Key Distribution

AVL/Red–Black trees guarantee height even under ascending inserts. B-trees/B+ trees likewise keep balance via splits/merges and equal leaf depth. All three require consistent comparators; mutating keys after insertion breaks ordering invariants.

## 19. Checking Invariants and Common Mistakes

### Structure Verification Checklist

| Tree type | Conditions to verify |
| --- | --- |
| AVL | BST order; node heights; balance factors within bounds; parent pointers |
| Red–Black | BST order; black root; black NIL; no red–red; uniform black-height |
| B-tree | Ascending keys; internal node with k keys has k+1 children; min/max bounds; valid child intervals; equal leaf depth |
| B+ tree | Ascending separators; matching child counts; intervals per separator convention; records at leaves; equal leaf depth; ordered leaf links |

### Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Treating B-tree and B+ tree record storage as identical | Search and split behave wrongly | Clarify which nodes store records |
| Thinking balanced binary trees have B-tree fanout | Misestimates levels/pages | Compare max children per node |
| Using O(log₂ n) for B-trees | Fails to reflect large fanout | Use O(log_f n) |
| Routing equality left in B+ min-right | Misses records in right child | Use upper bound in internal nodes |
| Promoting records to internal nodes when splitting B+ leaves | Loses records or breaks semantics | Keep records at leaves, update separators |
| Forgetting to relink leaf next after split/merge | Range scans skip or duplicate records | Update both prev and next |
| Thinking B-trees cannot run range queries | Overlooks inorder/successor traversal | Analyze actual traversal cost |
| Measuring only comparison counts | Ignores page I/O and cache | Measure page reads/writes alongside CPU |
| Picking the largest possible fanout | Nodes get oversized, in-node search slows | Design around page size and record layout |
| Forgetting duplicate-key rules | Separators and search diverge | Use unique keys, composite keys, or duplicate buckets |
| Skipping parent/child and leaf-depth checks | Tree is corrupt even if sample lookups pass | Validate all invariants |

### Choosing B-tree or B+ Tree?

- Choose **B-tree** when the data model and implementation want records stored in both internal nodes and leaves; finding a separator can terminate early.
- Choose **B+ tree** when you need key ranges / range scans, want lean internal nodes for higher fanout, and can scan data sequentially via leaf links.
- Choose a **self-balancing BST** when data fits primarily in RAM, nodes hold few keys, and ordered operations are needed.
- Choose a **hash map** when only exact lookups are required and neither ordering nor range queries are needed.

## 20. Selection Workflow and Self-Check Questions

When choosing among B-trees, B+ trees, and balanced binary trees:

1. **Identify where data lives:** RAM, SSD/HDD, or paged storage.
2. **Identify query patterns:** exact lookup, min/max, predecessor/successor, range scan, or full traversal.
3. **Determine node sizes:** keys, values, pointers, and page size govern fanout.
4. **Pick record placement:** internal nodes and leaves (B-tree), or concentrated at leaves (B+ tree).
5. **Pick balance mechanism:** AVL/Red–Black use height/color and rotations; B-trees/B+ trees use splits, borrows, and merges.
6. **Define duplicate keys and separators:** especially which branch equality takes.
7. **Compute costs in the real model:** CPU comparisons, levels, page I/O, caching, and returned record volume.
8. **Verify invariants after updates:** never test only a few successful lookups.

### Self-Check Questions

1. Why do AVL/Red–Black trees suit in-RAM maps while B-trees/B+ trees suit paged indexes?
2. How many children does a B-tree internal node with k distinct keys need?
3. With minimum degree t = 3, what are the minimum and maximum key counts of a non-root node?
4. Where does a B+ tree place records and what do internal nodes use keys for?
5. Under min-right separators, why must a key equal to a separator follow the right child?
6. Why can a B-tree finish searching upon hitting a key in an internal node while a B+ tree usually descends to a leaf?
7. Why does high fanout reduce tree levels and page accesses?
8. How does a B-tree split differ from a B+ tree leaf split in handling median/separator keys?
9. Why do leaf links make B+ trees convenient for range scans?
10. Balanced binary trees and B+ trees share similar asymptotic search expressions, yet how do their practical costs differ?
11. When can a sorted array outperform all three tree types?
12. Which invariants must be verified after inserting or deleting in each tree type?

**Key takeaways:** **AVL/Red–Black** are binary trees, typically holding one key per node and balancing via height/color with rotations. **B-trees** store many keys per node, with records allowed in both internal nodes and leaves; **B+ trees** concentrate records at leaves, use separators in internal nodes, and typically link leaves for range scans. High fanout lowers height to **O(log_f n)** and cuts page accesses, whereas balanced binary trees keep height **O(log₂ n)**. Choose based on **storage model, query types, page size, update costs, and required invariants**, rather than a single Big-O notation alone.
