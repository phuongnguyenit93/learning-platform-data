# Range Queries on a B+ Tree

An order management system often needs all orders created within a time window; a price index needs to return products priced from 100,000 to 300,000 VND; a database needs every record whose key falls between two values. These queries do not merely ask "does key x exist?"—they ask for **all keys inside an ordered interval**. With a **B+ tree**, we can locate the starting position by descending from root to a leaf, then sequentially scan linked leaves until exceeding the upper bound.

B+ trees excel at range queries because data is stored in order at leaf nodes, internal nodes keep separator keys for routing searches, and leaves are usually connected as a linked list. After locating the first leaf that could hold the lower bound, retrieving subsequent records does not return to the root for each key. For disk-backed indexes, sequential leaf-page scanning also exploits locality and cuts random I/O.

This lesson belongs to the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity for selecting appropriate structures. This lesson focuses on locating the lower bound, scanning across leaves, handling boundaries and duplicate keys, and distinguishing CPU cost from page reads.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe B+ tree structure and the distinct roles of internal nodes, leaf nodes, and links between leaves.
2. Explain why a range query consists of two phases: **finding the starting leaf** and **scanning leaves sequentially**.
3. Distinguish lower bound, upper bound, closed intervals, open intervals, and half-open intervals.
4. Use separator keys in internal nodes to route to the proper subtree.
5. Trace a range query using an example spanning multiple leaf pages.
6. Analyze CPU complexity O(log n + k) and I/O in terms of tree levels and scanned leaf pages.
7. Handle duplicate keys using unique identifiers or composite keys so boundaries do not drop records.
8. Understand how range queries behave on multi-column indexes and the leftmost-prefix rule.
9. Recognize the impact of concurrent updates, snapshots, and leaf pointers during a scan.
10. Choose B+ trees when applications require ordered queries or scanning key intervals.

## 2. How Does a B+ Tree Store Data?

### 2.1. Internal Nodes Route, Leaves Hold Records

A B+ tree is an ordered multiway search tree. A common organization:

- **Internal nodes:** store separator keys and pointers to subtrees. They help decide which branch to descend into.
- **Leaf nodes:** store data keys in order along with values or pointers to corresponding records.
- **Leaves at the same depth:** every root-to-leaf path has the same number of levels, giving the tree balanced height.
- **Leaf links:** leaf nodes are connected in key order, usually with a pointer to the next leaf; some implementations also include a backward pointer to the previous leaf.

A simple example:

~~~text
                    [20 | 40]
                   /    |    \
                  /     |     \
                 v      v      v
             [5,10,15] [20,25,30,35] [40,45,50,60]
                 |          |             |
                 +--------->+-------------+
                    next-leaf links
~~~

In the diagram, the root node holds separator keys 20 and 40. Records reside inside leaves. Horizontal links allow moving from the first leaf to the next without returning to the root.

### 2.2. Separator Keys and Routing Convention

To keep examples consistent, this lesson uses the convention:

> Each separator key in an internal node is the smallest key of the subtree immediately to its right.

For a root with separators [20, 40]:

- First child holds keys less than 20.
- Second child holds keys from 20 to less than 40.
- Third child holds keys from 40 upward.

When searching for key x, we pick the child according to the count of separators **less than or equal to x**. Thus if x = 20, we go to the child to the right of separator 20 to reach the leaf starting with 20. One way to implement this is an operation equivalent to **upper_bound** on the separator array.

Some B+ tree implementations use a different separator convention, such as the largest key of the left child. Then comparisons and child selection change accordingly. What matters is that **separator definition and routing rules match**.

### 2.3. Why Are Leaves Linked Together?

Suppose one leaf contains keys [5, 10, 15], and the next contains [20, 25, 30, 35]. Once the first leaf is read, the next record in global order sits at the start of the second leaf.

Without leaf links, an algorithm could still find the next leaf by climbing back up parent nodes and descending into the next branch. However, that operation is more complex and may require extra navigation steps. Next-leaf pointers turn range scanning into sequential accesses.

Leaf links **do not replace** internal nodes. We still descend from root to locate the starting point; only then do we use leaf links to continue scanning.

## 3. Range Queries and Bound Types

A range query has two endpoints:

- L: lower bound.
- U: upper bound.

The result set depends on whether each endpoint is inclusive or exclusive.

| Notation | Condition on key k | Common name |
| --- | --- | --- |
| [L, U] | L ≤ k ≤ U | Closed interval |
| (L, U) | L < k < U | Open interval |
| [L, U) | L ≤ k < U | Half-open, includes lower bound |
| (L, U] | L < k ≤ U | Half-open, includes upper bound |

Example with keys [10, 20, 30, 40, 50]:

- [20, 40] returns 20, 30, 40.
- (20, 40) returns 30.
- [20, 40) returns 20, 30.
- (20, 40] returns 30, 40.

In APIs, explicitly expose two flags include_low and include_high, or provide distinct function names. Never just name a function range without defining endpoint inclusivity.

### 3.1. Lower Bound Is a Starting Position, Not Necessarily an Existing Key

If L = 18 while a leaf has keys 5, 10, 15, the lower-bound position inside the leaf is right after 15. The first matching record may sit in the **next leaf**.

Therefore, the algorithm must:

1. Find the leaf that can contain the lower bound.
2. Find the first position satisfying L inside that leaf.
3. If the leaf ends before any qualifying record is found, move to the next leaf.
4. Continue until exceeding U.

Never assume the lower bound is always an existing key.

### 3.2. Empty Range Cases

If L > U, the interval has no elements under a total order and the function can return an empty list immediately without touching the tree.

If L = U:

- Interval [L, L] can only return records with key equal to L.
- (L, L), [L, L), and (L, L] are all empty because at least one endpoint excludes L.

For special key types such as floating-point NaN or comparators without a total order, normalize/reject beforehand; standard interval comparisons cannot be applied blindly.

## 4. Range Query Algorithm: Two Phases

### 4.1. Phase 1 — Descend from Root to Starting Leaf

Locate the leaf that can contain the first key not less than L:

- At each internal node, inspect separators and pick the child.
- Repeat until reaching a leaf node.
- Inside the leaf, locate the lower-bound position via binary search.

If the query has an open lower bound (L, ...), take the first position **strictly greater than L** instead of greater than or equal to L.

### 4.2. Phase 2 — Scan Leaves in Order

From the starting position:

- Read remaining records in the current leaf in ascending order.
- Upon reaching the end of the leaf, follow the next-leaf pointer.
- Start from the first element of the next leaf.
- Stop immediately when the first key violates the upper bound.
- If no key exceeds the upper bound, continue to the end of the leaf chain.

### 4.3. Pseudocode

~~~text
RANGE_QUERY(root, L, U, include_low, include_high):
    if root is empty or L > U:
        return empty list

    leaf = FIND_LEAF_FOR_LOWER_BOUND(root, L)

    if include_low:
        i = LOWER_BOUND(leaf.keys, L)  # first position key >= L
    else:
        i = UPPER_BOUND(leaf.keys, L)  # first position key > L

    result = []

    while leaf exists:
        while i < key count in leaf:
            k = leaf.keys[i]

            if include_high and k > U:
                return result

            if not include_high and k >= U:
                return result

            append record at i to result
            i = i + 1

        leaf = leaf.next
        i = 0

    return result
~~~

The algorithm does not look up each key by returning to the root. It locates once, then walks consecutive leaves.

### 4.4. Why Stop When Hitting a Key Exceeding the Upper Bound?

Keys inside each leaf are sorted ascending; leaves are also linked in global order. When hitting k > U in a closed-upper interval or k ≥ U in an open-upper interval, every subsequent key is no smaller than k. Thus no remaining record can fall inside the query range. Early termination is safe.

## 5. Step-by-Step Query Example

Consider a B+ tree with three leaves:

~~~text
                    [20 | 40]
                   /    |    \
                  v     v     v
             [5,10,15] [20,25,30,35] [40,45,50,60]
                  |          |             |
                  +--------->+-------------+
~~~

Execute closed range query [18, 47].

### 5.1. Finding the Starting Leaf

- From root [20, 40], since 18 < 20, take the first child.
- First leaf is [5, 10, 15].
- Lower bound of 18 in this leaf lands after 15, i.e., index 3.
- The leaf has no elements from that index onward, so follow next-leaf to the second leaf.

### 5.2. Scanning Leaves

| Leaf | Keys examined | Decision |
| --- | --- | --- |
| [5, 10, 15] | No keys from lower bound onward | Move to next leaf |
| [20, 25, 30, 35] | 20, 25, 30, 35 | Take all |
| [40, 45, 50, 60] | 40, 45 | Take; stop when hitting 50 > 47 |

Result:

~~~text
[20, 25, 30, 35, 40, 45]
~~~

We do not need to re-search 20, 25, 30, 35, 40, 45 from the root. One tree descent and one leaf-link scan suffice.

### 5.3. Changing Inclusivity

With the same data:

| Query | Result |
| --- | --- |
| [20, 40] | 20, 25, 30, 35, 40 |
| (20, 40] | 25, 30, 35, 40 |
| [20, 40) | 20, 25, 30, 35 |
| (20, 40) | 25, 30, 35 |
| [18, 20] | 20 |
| (18, 20) | None |

Changing open/closed bounds mainly affects the starting index in the leaf and the stopping condition at the upper bound; the two-phase structure stays identical.

## 6. Illustrative Implementation in Python

A full B+ tree implementation with splits, merges, redistribution, parent pointers, and page management is quite long. The snippet below focuses on the **range-scan mechanism**, assuming the tree is already built properly and leaves are linked accurately.

### 6.1. Minimal Node Structures

~~~python
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass


@dataclass
class Leaf:
    keys: list[int]
    values: list[str]
    next: Leaf | None = None


@dataclass
class Internal:
    # Each separator is the smallest key of the child to its right.
    separators: list[int]
    children: list[Internal | Leaf]
~~~

Assumptions of the example:

- Keys are unique integers.
- Each leaf has strictly increasing keys.
- Leaves have non-overlapping key ranges and share the same depth.
- Separators equal the smallest key of the right child.
- children has length len(separators) + 1.
- next links follow ascending key order.

### 6.2. Finding the Leaf Containing Lower Bound

~~~python
def find_leaf(root: Internal | Leaf, target: int) -> Leaf:
    node = root

    while isinstance(node, Internal):
        # A separator equal to target belongs to the right child.
        child_index = bisect_right(node.separators, target)
        node = node.children[child_index]

    return node
~~~

Under the convention where a separator is the smallest key of the right child, bisect_right ensures keys equal to a separator go to the right child. If a system uses a different separator convention, change routing accordingly.

### 6.3. Scanning Closed/Open Ranges

~~~python
def range_query(
    root: Internal | Leaf | None,
    low: int,
    high: int,
    *,
    include_low: bool = True,
    include_high: bool = True,
) -> list[tuple[int, str]]:
    if root is None or low > high:
        return []

    leaf = find_leaf(root, low)

    if include_low:
        index = bisect_left(leaf.keys, low)
    else:
        index = bisect_right(leaf.keys, low)

    result = []

    while leaf is not None:
        while index < len(leaf.keys):
            key = leaf.keys[index]

            if include_high:
                if key > high:
                    return result
            else:
                if key >= high:
                    return result

            result.append((key, leaf.values[index]))
            index += 1

        leaf = leaf.next
        index = 0

    return result
~~~

Here, bisect_left finds the first position with key ≥ low; bisect_right finds the first position with key > low. The two functions handle closed and open lower bounds cleanly.

### 6.4. Building an Illustrative Tree

~~~python
leaf1 = Leaf(
    [5, 10, 15],
    ["five", "ten", "fifteen"],
)

leaf2 = Leaf(
    [20, 25, 30, 35],
    ["twenty", "twenty-five", "thirty", "thirty-five"],
)

leaf3 = Leaf(
    [40, 45, 50, 60],
    ["forty", "forty-five", "fifty", "sixty"],
)

leaf1.next = leaf2
leaf2.next = leaf3

root = Internal(
    separators=[20, 40],
    children=[leaf1, leaf2, leaf3],
)

assert range_query(root, 18, 47) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (35, "thirty-five"),
    (40, "forty"),
    (45, "forty-five"),
]

assert range_query(root, 20, 40) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (35, "thirty-five"),
    (40, "forty"),
]

assert range_query(
    root, 20, 40, include_low=False, include_high=False
) == [
    (25, "twenty-five"),
    (30, "thirty"),
    (35, "thirty-five"),
]

assert range_query(root, 100, 200) == []
assert range_query(root, 40, 20) == []
~~~

This is a small in-memory model to make the algorithm clear. A real B+ tree must also manage pages, split full nodes, merge/redistribute on deletion, persist durably, and update leaf pointers consistently.

## 7. Proof of Correctness

The argument splits into three parts.

### 7.1. Starting Leaf Does Not Miss Valid Keys

Separator rules ensure descending from the root picks the subtree whose key domain contains the lower-bound insertion point. Even if low falls between two existing keys, the tree routes to the leaf holding low's insertion position.

Inside the leaf, binary search returns the first position matching the lower-bound condition:

- Closed interval: first key ≥ low.
- Open interval: first key > low.

Thus every key preceding this position is smaller than or equal to low accordingly and does not belong to the interval.

### 7.2. Scanning Linked Leaves Preserves Global Order

B+ tree invariants guarantee:

- Keys inside each leaf are ascending.
- Every key in the next leaf is no smaller than keys in the previous leaf.
- Next links follow key order.

Therefore, after finishing the remainder of the starting leaf, stepping through next-leaf visits every subsequent key in global order without skipping intermediate pages.

### 7.3. Stopping Exactly at Upper Bound

Upon encountering the first key exceeding the upper bound, all subsequent keys are greater than or equal to that key. They also exceed the upper bound and cannot belong to the result. Stopping does not miss any valid key.

Combining all three parts: locating the exact first position, scanning all subsequent keys sequentially, and stopping at the first out-of-range key. Hence the algorithm returns the exact, complete set of matching records in ascending order.

## 8. Complexity: CPU and I/O Are Two Different Measures

B+ trees are usually designed for disk pages or storage blocks. Therefore we must analyze both **CPU processing steps** and **page reads**.

Let:

- n: total number of keys/records in the tree.
- k: number of returned records.
- F: maximum fanout, i.e., maximum children of an internal node.
- B: maximum records a leaf page can hold.
- h: number of levels from root to leaf.

For a reasonably filled tree, h is O(log_F n).

### 8.1. Cost to Locate the Leaf

Descending from root to leaf traverses h internal nodes. If separators are searched with binary search inside each node, CPU comparisons are:

\[
O(h\log F)=O(\log n).
\]

Regarding I/O, each internal node typically resides on one page; if pages are not cached, the descent needs roughly:

\[
O(\log_F n)
\]

page reads to reach the leaf.

### 8.2. Cost to Scan Leaves

If each leaf holds at most B records and non-root leaves stay filled to at least a constant fraction of B, a query returning k consecutive records touches leaf pages on the order of:

\[
O\left(1+\left\lceil\frac{k}{B}\right\rceil\right).
\]

The 1 accounts for the starting page, even when the interval has no results or the lower bound lies near the end of the page. If a structure allows very sparse leaves with no minimum occupancy bound, the k/B term no longer suffices; one must directly count the leaf pages actually traversed.

### 8.3. Total Cost

In CPU processing steps, using binary search inside nodes:

\[
O(\log n+k).
\]

In disk page reads:

\[
O\left(\log_F n+1+\frac{k}{B}\right).
\]

If k is large, Ω(k) output cost is unavoidable since the program must emit k results. If results are streamed via a cursor rather than collected into a list, auxiliary memory can stay within a few pages; if materializing a full list, output memory is O(k).

### 8.4. Why Is Leaf Scanning Better Than Searching Each Key from Root?

If the result has k keys, searching each key independently could repeat the root-to-leaf path k times. I/O cost could approach O(k log_F n) without cache hits.

Range scan locates the initial path once and reads subsequent leaves sequentially. I/O cost drops to around:

\[
O(\log_F n+k/B).
\]

This is why B+ trees are especially suited for range queries and range scans in databases.

## 9. Duplicate Keys: Do Not Lose Records at Page Boundaries

Earlier examples assumed unique keys. In databases, multiple records can share the same key value: multiple orders on the same day, multiple students with the same score, or multiple products at the same price.

### 9.1. One Value Can Appear Across Multiple Leaves

When a full leaf splits, records with the same key can end up on two different pages if duplicate keys are permitted. If a lower-bound lookup goes to a page in the middle of the duplicate group, it can miss records equal to low residing on an earlier leaf.

Therefore, with duplicate keys, merely using the business value as a separator and picking an arbitrary leaf is insufficient. We need a rule to locate the **first position of the entire equal-key group**.

### 9.2. Simple Solution: Composite Key

A common approach extends the key into a pair:

\[
(index\_key,\ unique\_record\_id).
\]

Example of orders on the same day:

~~~text
(2026-11-30, order-001)
(2026-11-30, order-002)
(2026-11-30, order-003)
(2026-12-01, order-004)
~~~

Key pairs follow lexicographical order: compare date first, and if tied, compare ID. Because ID is unique, every record gets a distinct position in a total order.

To query dates within [L, U], construct two boundary keys:

- Lower bound: (L, smallest ID by convention).
- Upper bound: (U, largest ID by convention).

In real implementations, avoid arbitrary string sentinels; define a proper boundary-key type or tuple comparison with a well-ordered sentinel.

### 9.3. Alternative: Locate the First Leaf of the Duplicate Group

A B+ tree can support duplicate keys directly if the lower-bound search guarantees routing to the **leftmost leaf capable of containing that key**, then scanning all records matching the key before stopping. This requires separators, split policies, and routing rules designed consistently together.

Composite keys often simplify identification, pagination, and cursors because each record has a unique order.

## 10. Multi-Column Indexes and the Leftmost-Prefix Rule

B+ trees are frequently used to index multiple columns, for example:

~~~text
(customer_id, created_at, order_id)
~~~

Lexicographical ordering of a composite key means:

1. Compare customer_id first.
2. If tied, compare created_at.
3. If still tied, compare order_id.

Such an index well supports queries like:

- A specific customer and time range: customer_id = X AND created_at BETWEEN L AND U.
- A prefix on customer_id.
- A range on the composite tuple when leading columns are appropriately fixed.

However, it does not necessarily efficiently serve queries filtering solely on created_at across all customers, because keys are grouped by customer_id first. This rule is commonly known as the **leftmost-prefix rule** in multi-column index design.

### 10.1. Composite Key Ordering Example

~~~text
(customer_id, created_at)

(10, 2026-11-01)
(10, 2026-11-15)
(10, 2026-11-30)
(20, 2026-11-02)
(20, 2026-11-20)
~~~

Querying customer_id=10 and dates from 11-10 to 11-30 is a contiguous segment in index order. Yet 11-15 for customer 10 and 11-02 for customer 20 are not placed next to each other in global date order.

Thus, for efficient range queries, choose column order according to actual filtering and sorting patterns of the application.

## 11. Reverse Range Queries and Variants

### 11.1. Descending Scans

If leaves are doubly linked (prev and next), we can locate the upper bound first and scan backward:

1. Descend from root to the leaf that can contain U.
2. Find the last position satisfying the upper bound.
3. Scan backward in the leaf, then follow prev to the previous leaf.
4. Stop when keys fall below the lower bound.

If only next links exist, one could return ascending results and reverse the list in memory, but that takes O(k) memory and is unsuitable when streaming large results.

### 11.2. Top-k Within a Range

To fetch the first k records in an interval, locate the lower bound and scan until:

- k records have been collected, or
- the upper bound is exceeded, or
- leaves run out.

There is no need to scan the whole range if k is small. This underpins many ORDER BY key LIMIT k queries.

### 11.3. String Prefix Queries

With lexicographically ordered string indexes, certain prefix queries convert into key intervals. For instance, strings starting with prefix P usually lie in a contiguous lexicographical range if encoding and collation align.

However, the upper bound of a prefix is not always as simple as appending an arbitrary character. You must compute the prefix successor per the specific encoding/collation rules, or use a range/prefix operator supported by the database. Never assume UTF-8 byte order always matches every linguistic collation rule.

## 12. Cursors and Pagination

### 12.1. Offset Pagination

A query like:

~~~sql
SELECT *
FROM orders
ORDER BY created_at, order_id
LIMIT 50 OFFSET 100000;
~~~

can force the system to step through or skip very many records before returning the requested page. A B+ tree helps locate the ordered starting point, yet large offsets can still cause substantial scanning work.

### 12.2. Keyset Pagination

An alternative uses the last key of the previous page as a cursor:

~~~sql
SELECT *
FROM orders
WHERE (created_at, order_id) > (:last_created_at, :last_order_id)
ORDER BY created_at, order_id
LIMIT 50;
~~~

With a matching index on (created_at, order_id), the database can seek right past the cursor key and scan the next 50 records. The composite key guarantees a stable order when multiple records share the same created_at.

Keyset pagination typically suits rapidly changing data and deep pages, though semantics when records are inserted/deleted between page fetches still depend on the database's isolation level and snapshot.

## 13. Concurrent Updates and Leaf-Chain Consistency

Range scans traverse multiple leaf pages. In a concurrent system, a leaf may split, merge, or move while a query is running.

Database implementations coordinate mechanisms such as:

- **Short-term latches/locks** to protect page structure while reading or updating pointers.
- **MVCC/snapshots** to determine which record versions a query is allowed to see.
- **B-link trees or high-keys/right-links** in some designs to re-find the right page under concurrent splits.
- Rules for handling cursors when pages change, avoiding skipped or duplicated records.

The next-leaf pointer in educational diagrams conveys sequential scanning. It does not solve concurrency by itself. Applications should never read internal database page pointers outside supported transaction/cursor APIs.

### 13.1. How Do Snapshots Affect Results?

Suppose a query is scanning from day 1 to day 30:

- Another transaction inserts a record on day 15.
- Another transaction deletes a record on day 20.
- The current query may or may not see these changes depending on isolation level.

If a point-in-time consistent view is required, run the query under an appropriate transaction/snapshot. The B+ tree provides ordered storage and search; **transaction isolation** determines which version of the data is observed.

## 14. When Is a B+ Tree the Right Choice?

A B+ tree fits when an application needs:

- Exact key lookups alongside browsing neighboring keys.
- Range queries on IDs, timestamps, prices, scores, or other ordered fields.
- Retrieving data in ORDER BY order.
- Fetching min/max, predecessor/successor, or the next page of records.
- Storing large on-disk indexes with high fanout and low tree height.
- Supporting efficient range scans instead of random per-record reads.

Practical examples:

| Problem | How a B+ tree index helps |
| --- | --- |
| Orders by timestamp | Fetch orders within a date range |
| Products by price | Fetch products from low price to high price |
| Logs by timestamp | Scan events inside a time window |
| Students by score | Find scores in a segment or top-k |
| Account IDs | Find a range of IDs in order |
| Multi-column tables | Query by index prefix and range on next column |

If only exact key lookups are needed without ordering, a hash index may fit better. If data is static in RAM, a sorted array and binary search can be simpler. Choose based on **query patterns and storage costs**, not merely the structure's name.

## 15. Common Mistakes When Writing Range Queries

**Mistake 1 — Searching every key from the root.** Repeating the descent for each result inflates I/O; find the first leaf once and follow next-leaf.

**Mistake 2 — Assuming the lower bound always exists.** Lower bound is the first valid insertion position, which may sit between keys or at the end of a leaf.

**Mistake 3 — Failing to advance to the next leaf when starting position hits leaf end.** Can skip all results starting on the subsequent page.

**Mistake 4 — Confusing lower bound and upper bound.** Closed intervals start at first key ≥ L; open intervals start at first key > L.

**Mistake 5 — Stopping wrongly at the upper bound.** For closed upper bound, stop only when k > U; for open upper bound, stop when k ≥ U.

**Mistake 6 — Using the wrong separator convention.** Under min-of-right-child separators, keys equal to separator must branch right; under another convention, routing changes accordingly.

**Mistake 7 — Forgetting leaf links.** One can locate the next leaf via parent traversal, but cannot assume next exists unless the implementation maintains it.

**Mistake 8 — Missing duplicate keys at leaf boundaries.** Route to the leftmost leaf of the duplicate group or use a composite key with a unique ID.

**Mistake 9 — Using a multi-column index in the wrong column order.** An index on (a,b) does not automatically accelerate queries filtering only by b.

**Mistake 10 — Equating CPU complexity with disk I/O.** O(log n+k) CPU steps and O(log_F n+k/B) page reads measure two different costs.

**Mistake 11 — Materializing large results into a list needlessly.** If the caller can process records one by one, use a cursor/iterator to bound memory.

**Mistake 12 — Assuming leaf links automatically guarantee snapshots.** Transaction isolation and database synchronization are needed under concurrent updates.

**Mistake 13 — Failing to check empty intervals.** If L > U, return empty immediately. If bounds are equal, semantics depend on inclusivity flags.

**Mistake 14 — Computing prefix upper bounds while ignoring collation.** Byte order, Unicode normalization, and linguistic rules can differ.

## 16. Practice Exercises with Answers

Use the following leaves, with separator = smallest key of right child:

~~~text
Root separators: [20 | 40]

Leaf 1: [5, 10, 15]
Leaf 2: [20, 25, 30, 35]
Leaf 3: [40, 45, 50, 60]

Leaf 1 -> Leaf 2 -> Leaf 3
~~~

### Exercise 1 — Closed Range Query

Which keys does query [18, 47] return?

**Answer:** 20, 25, 30, 35, 40, 45. Lower bound 18 lands after 15 in the first leaf; scan continues across the next two leaves and stops at 50.

### Exercise 2 — Half-Open Interval

Which keys does query [20, 40) return?

**Answer:** 20, 25, 30, 35. Includes key equal to 20, stops before key equal to 40.

### Exercise 3 — Open Lower Bound

Which keys does query (20, 40] return?

**Answer:** 25, 30, 35, 40. Uses upper bound of 20 as starting position and includes key 40 at upper bound.

### Exercise 4 — Non-Existent Bounds

Does query [100, 200] need to scan from the beginning of the tree?

**Answer:** No. Follow separators to the last leaf, lower bound lands at the end of that leaf, leaf chain ends, and return empty. Depending on tree shape, it goes straight to the trailing region.

### Exercise 5 — Lower Bound at Leaf End

If lower bound lands after the last key of Leaf 1, what is the next step?

**Answer:** Advance to Leaf 1.next, reset starting index to 0, and continue scanning. Never conclude empty results just because the first leaf ended.

### Exercise 6 — Separator Rule

Separator 20 is the smallest key of the right child. When searching for exact key 20, which child is chosen?

**Answer:** The child to the right of separator 20. Routing counts separators less than or equal to key, equivalent to bisect_right.

### Exercise 7 — Stopping at Upper Bound

For interval [20, 40], does hitting key 40 stop immediately?

**Answer:** No. 40 is included; stop only when hitting a key greater than 40. For [20,40), stop when hitting a key greater than or equal to 40.

### Exercise 8 — I/O Cost

If each leaf holds at most B records and a query returns k consecutive records, what is the order of leaf pages read?

**Answer:** O(1 + ceil(k/B)), plus O(log_F n) pages to locate the first leaf.

### Exercise 9 — CPU vs. I/O

Why can we state both CPU O(log n+k) and I/O O(log_F n+k/B)?

**Answer:** CPU counts key comparisons and per-result work; I/O counts pages read. One page holds many keys, so page reads are smaller than returned record count.

### Exercise 10 — Duplicate Keys

Multiple orders sharing the same timestamp can span two different leaves. How do you distinguish each order and avoid dropping records at boundaries?

**Answer:** Use a composite key (timestamp, order_id) with unique order_id, or ensure lower-bound search locates the leftmost leaf containing that duplicate timestamp and scans the entire group.

### Exercise 11 — Multi-Column Index

Is index (customer_id, created_at) suited for querying one customer and a date range? Is it equally suited for querying solely by created_at across all customers?

**Answer:** Suited for fixed customer_id and a created_at range. Not similarly optimal for global created_at-only queries because ordering is grouped by customer_id first.

### Exercise 12 — Snapshot

During a range scan, another transaction inserts a record inside the interval. Is the current query guaranteed to see that record?

**Answer:** No. Visibility depends on transaction isolation level and snapshot; leaf links do not decide visibility on their own.

### Exercise 13 — Offset vs. Keyset

Why is keyset pagination on (created_at, order_id) usually more efficient than very large offsets on a B+ tree?

**Answer:** Keyset seeks directly past the last key of the previous page and scans the needed records; large offsets may skip past very many records before reaching the target position.

### Exercise 14 — Choosing a Structure

An application only checks whether an ID exists, needing neither order nor ranges. Is a B+ tree mandatory?

**Answer:** No. A hash map/index may be better suited for exact lookups. B+ trees shine when ordering, predecessor/successor, range scans, or paged indexes are needed.

## 17. Range Query Design Workflow

When designing range queries on a B+ tree, specify:

1. **Key ordering:** comparator, collation, encoding, and composite-key order.
2. **Both bounds:** low/high and whether each endpoint is inclusive.
3. **Separator convention:** whether separators represent min of right child or max of left child.
4. **Starting position:** lower bound or upper bound depending on closed/open lower bound.
5. **Scan mechanism:** next-leaf or prev-leaf and how empty pages/boundaries are handled.
6. **Duplicate keys:** unique keys, composite keys, or locating the leftmost leaf of a duplicate group.
7. **Result volume:** returning a list, iterator, or cursor to manage memory.
8. **Consistency:** transaction snapshots and behavior under concurrent splits/merges.
9. **Performance:** measure tree levels, leaf pages, returned records, cache hits, and actual I/O.
10. **Workload shape:** exact lookups, ranges, ORDER BY, pagination, or prefix queries.

A correct range query must maintain two invariants simultaneously: **the starting point never misses the first valid key** and **the leaf chain is scanned in exact global key order**. When both hold, stopping at the upper bound produces complete, accurate results.

## 18. Summary

Range queries on a B+ tree leverage two features: **internal nodes route via separators** and **leaf nodes store data in order, linked together**.

- First, descend from root to the leaf holding the lower-bound position of the lower endpoint.
- Inside the leaf, use binary search to locate the first element matching the closed or open bound.
- Then scan records in the leaf and follow next-leaf until exceeding the upper bound.
- Separators must follow a consistent routing rule; in this lesson, each separator is the smallest key of the right child and keys equal to a separator go right.
- With duplicate keys, ensure starting at the first record of the group or use composite keys with unique IDs.
- CPU typically costs O(log n+k); page reads are on the order of O(log_F n+1+k/B).
- Under concurrent updates, transaction snapshots and page synchronization govern observed results; leaf links alone do not handle concurrency.

B+ trees are especially valuable when data must be searched and traversed in order, particularly in database indexes. When designing queries, clarify bounds, key ordering, duplicate policies, and isolation semantics before optimizing comparisons or page reads.
