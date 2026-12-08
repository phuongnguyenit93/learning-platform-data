# Querying a Key Range and Limiting the Number of Output Elements

A product management system may need to list every product code from 1000 to 1999 in ascending order. A calendar system may need events within a time window, displaying only 20 events per page. These are **range queries** combined with an output **limit**. A Binary Search Tree (BST) supports this kind of query thanks to its ordering invariant across entire left and right subtrees.

The crucial point is that a BST does not need to traverse every node to filter a range. We can travel to the lower boundary, skip branches guaranteed to lie outside the range, and then traverse in order until exceeding the upper boundary or returning enough elements. For a balanced tree, the query can achieve **O(log n + r)**, where n is the number of nodes and r is the number of results actually returned.

This lesson belongs to the **Binary Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on **invariants, operations, and time/space complexity**. The material below clarifies range query contracts, branch pruning, output limits, pagination, result counting, and safe implementation.

## 1. What Is a Range Query?

Given a BST storing key–value pairs, a range query retrieves nodes whose keys fall within an interval defined by a lower bound and an upper bound.

For example, with keys:

~~~text
10, 20, 25, 30, 40, 50, 60, 70
~~~

A closed-range query from 20 to 50 returns:

~~~text
20, 25, 30, 40, 50
~~~

We commonly denote:

- Closed interval [low, high]: includes both endpoints.
- Open interval (low, high): excludes both endpoints.
- Half-open [low, high): includes `low`, excludes `high`.
- Half-open (low, high]: excludes `low`, includes `high`.

Example with `low = 20` and `high = 50`:

| Interval type | Result |
| --- | --- |
| [20, 50] | 20, 25, 30, 40, 50 |
| (20, 50) | 25, 30, 40 |
| [20, 50) | 20, 25, 30, 40 |
| (20, 50] | 25, 30, 40, 50 |

**Clearly define whether endpoints are inclusive or exclusive.** If the API and UI disagree on equality, results right at the boundaries will be missing or duplicated.

### 1.1. Empty and Inverted Intervals

If `low > high`, the interval contains no elements under standard ordering. If `low = high`:

- `[low, high]` can contain only that exact key.
- `[low, high)`, `(low, high]`, and `(low, high)` are all empty.

An API may return an empty list for an invalid range or raise an error if `low > high`. Either is acceptable as long as the contract is published consistently.

### 1.2. Keys Must Be Ordered

A BST relies on a stable comparator to decide which key is smaller, equal, or greater than another. Range queries must use **that exact same comparator**.

For example, if a BST is sorted by creation time yet a range query compares by name, the tree cannot prune correctly. If using a composite key like `(score, id)`, the range must be interpreted under the key pair's comparator, not by arbitrarily comparing only `score` at some steps.

## 2. The BST Invariant Enables Pruning Out-of-Range Branches

A unique-key BST maintains:

- Every key in the entire left subtree of node k is smaller than k.
- Every key in the entire right subtree of node k is greater than k.
- Both subtrees also satisfy the BST invariant themselves.

Consider the tree:

~~~text
                   40
                 /    \
               20      60
              /  \    /  \
            10   30  50   70
                /
               25
~~~

Query `[20, 50]`:

- The subtree containing 10 lies under 20's left branch, so 10 < 20: everything below the lower bound can be skipped.
- Node 20 lies in the range: take.
- Nodes 25, 30, and 40 lie in the range: take.
- Node 50 lies in the range: take.
- Node 60 and its entire right subtree are greater than 50: skip.

Result in ascending order:

~~~text
20, 25, 30, 40, 50
~~~

We do not need to visit nodes 10, 60, or 70 when the search path and bounds allow pruning them.

### 2.1. Pruning Rules at Node k

For the closed interval `[low, high]`:

- If `k < low`, every key in the left subtree is smaller than k, so **the entire left subtree and k itself** lie outside the range. Only examine the right subtree.
- If `k > high`, every key in the right subtree is greater than k, so **the entire right subtree and k itself** lie outside the range. Only examine the left subtree.
- If `low <= k <= high`, emit k and examine both subtrees, as each may contain keys in the range.

For open/half-open intervals, the node-inclusion condition checks boundary flags as well. However, the branch-skipping rule still rests on every key in that branch lying strictly to one side of k.

### 2.2. Why Traverse Inorder?

Inorder traversal (left → node → right) on a BST produces keys in ascending order. Therefore, starting from the first key satisfying the lower bound, we can yield results in order and stop once exceeding the upper bound.

This is the basis for limiting output elements: **once `limit` results have been retrieved, there is no need to traverse the rest**.

## 3. Output-Sensitive Complexity

Let:

- n: total number of nodes in the BST.
- h: tree height, measured in edges.
- k: number of nodes actually inside the range.
- r: number of nodes returned after applying the limit; r <= k.

A good range query algorithm:

1. Descends from the root to the first position that can satisfy the lower bound: cost O(h).
2. Traverses in-range nodes in inorder: cost O(r).
3. Stops upon exceeding the upper bound or reaching `limit`.

Therefore:

\[
T(n)=O(h+r).
\]

With a balanced BST, h = O(log n), so:

\[
T(n)=O(\log n+r).
\]

This is **output-sensitive complexity**: the cost depends on how many results must be emitted, not solely on total stored elements.

### 3.1. Empty Result Case

If the range contains no matching keys, r = 0. On a balanced tree, the algorithm still must walk to the boundary to confirm the range is empty, typically costing O(log n), not O(1).

### 3.2. Unbalanced BST

A plain BST can skew into a chain, so h = O(n). Then:

\[
O(h+r)=O(n+r)=O(n)
\]

since r <= n. To guarantee O(log n + r) range queries, you need a balanced BST such as an AVL or red-black tree, or an ordered map with logarithmic height guarantees.

### 3.3. Output Emission Cost Is Unavoidable

If a query returns r records, producing or transmitting r records inherently requires at least Omega(r) work in standard models. No structure can return all r results in O(log n) time when r exceeds log n.

Hence, O(log n + r) is a sound target for range queries on balanced trees.

## 4. Limiting the Number of Output Elements

A range query might match thousands or millions of nodes. APIs often accept a **limit** parameter to cap the number of returned items.

Example:

~~~text
range(low=100, high=999, limit=20)
~~~

The query returns at most the first 20 keys in ascending order. If the range has 7 matches, it returns 7; if 1000 matches, it returns 20.

Let L be the limit and k be the total matching nodes. The number of returned nodes is:

\[
r=\min(k,L).
\]

When L is non-negative, the complexity of a limited query is:

\[
O(h+\min(k,L)).
\]

For a balanced tree:

\[
O(\log n+\min(k,L)).
\]

**Limit caps output size and traversal within the result region**, but does not eliminate the cost of finding the starting point. Thus `limit = 1` does not make every range query O(1): the tree still has to locate the first node satisfying the lower bound.

### 4.1. Zero and Negative Limits

An API should define:

- `limit = 0`: return an empty list/iterator immediately without traversing the tree.
- `limit > 0`: return at most `limit` elements.
- `limit < 0`: raise a parameter error, unless the API has a documented special convention.

Do not silently interpret a negative limit as "unlimited," because a caller bug could turn a small query into a massive scan.

### 4.2. Limit Is Not the Total Match Count

Suppose a range has 200 keys and `limit = 20`. The API returns 20 records, which does not mean there are only 20 matches in total. To indicate whether more data remains, you can:

- Return an extra `has_more` flag.
- Return a `cursor` for the next page.
- Return a total count if the system can compute it at acceptable cost.

Avoid always counting the entire range just to serve the first page if low latency is the goal.

## 5. Implementing a Range Iterator with Open/Closed Bounds

A straightforward approach uses recursion and prunes branches by `low`/`high`. However, a very deep skewed tree can exceed Python's recursion limit. The example below uses an **explicit stack** and iterative inorder, avoiding Python's call stack.

The code restricts keys to types comparable under a consistent ordering, using integers as an example. A dedicated sentinel represents unbounded endpoints, since `None` could be a valid key in a more general design.

~~~python
_UNBOUNDED = object()


def iter_range(
    root,
    low=_UNBOUNDED,
    high=_UNBOUNDED,
    *,
    include_low=True,
    include_high=True,
    limit=None,
):
    """Yield (key, value) in ascending order within the range."""
    if limit is not None:
        if type(limit) is not int or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        if limit == 0:
            return

    if low is not _UNBOUNDED and high is not _UNBOUNDED:
        if low > high:
            return
        if low == high and not (include_low and include_high):
            return

    stack = []
    node = root
    emitted = 0

    # Walk toward the first key that can satisfy the lower bound.
    while node is not None or stack:
        while node is not None:
            can_be_answer_or_later = (
                low is _UNBOUNDED
                or node.key > low
                or (include_low and node.key == low)
            )

            if can_be_answer_or_later:
                stack.append(node)
                node = node.left
            else:
                # node is below low, or equal to low when excluded.
                # Everything to the left is even smaller.
                node = node.right

        if not stack:
            break

        node = stack.pop()

        # Ascending inorder: once past the upper bound, stop completely.
        if high is not _UNBOUNDED:
            above_high = (
                node.key > high
                or (node.key == high and not include_high)
            )
            if above_high:
                break

        # Do not emit if lower bound is still violated.
        meets_low = (
            low is _UNBOUNDED
            or node.key > low
            or (include_low and node.key == low)
        )

        if meets_low:
            yield (node.key, node.value)
            emitted += 1
            if limit is not None and emitted >= limit:
                return

        node = node.right
~~~

### 5.1. How the Stack Works

The initial loop does not push every node onto the stack. It navigates to the **first node that could be a result**:

- If `node.key > low`, `node` can satisfy the lower bound; push `node` and continue left to look for a smaller key that is still `>= low`.
- If `node.key < low`, the entire left subtree is guaranteed smaller than `low`; skip the left branch and go right.
- If `node.key == low` with an open lower bound, `node` is excluded and everything to its left is smaller than `low`; go right.
- If `low` is unbounded, walk to the leftmost node just like standard inorder.

Thereafter, each pop retrieves the next node in ascending order. Once a key exceeds `high`, every subsequent key is also larger, so we can stop.

### 5.2. Usage Example

~~~python
class Node:
    def __init__(self, key, value=None):
        self.key = key
        self.value = value
        self.left = None
        self.right = None


root = Node(40, "forty")
root.left = Node(20, "twenty")
root.right = Node(60, "sixty")
root.left.left = Node(10, "ten")
root.left.right = Node(30, "thirty")
root.left.right.left = Node(25, "twenty-five")
root.right.left = Node(50, "fifty")
root.right.right = Node(70, "seventy")

assert list(iter_range(root, 20, 50)) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (40, "forty"),
    (50, "fifty"),
]

assert list(iter_range(root, 20, 50, include_low=False)) == [
    (25, "twenty-five"),
    (30, "thirty"),
    (40, "forty"),
    (50, "fifty"),
]

assert list(iter_range(root, 20, 50, include_high=False)) == [
    (20, "twenty"),
    (25, "twenty-five"),
    (30, "thirty"),
    (40, "forty"),
]

assert list(iter_range(root, 20, 50, limit=2)) == [
    (20, "twenty"),
    (25, "twenty-five"),
]

assert list(iter_range(root, 35, 35)) == []
assert list(iter_range(root, 35, 35, include_low=False)) == []
assert list(iter_range(root, 80, 100)) == []
assert list(iter_range(root, 0, 100, limit=0)) == []
~~~

### 5.3. Why Is an Iterator Memory-Efficient?

Using a list comprehension to gather all results can take O(k) auxiliary space. An iterator only keeps the path stack and yields one item at a time as the caller consumes it; auxiliary space is O(h).

When the caller only requests the first 20 elements, the iterator stops after 20 results. Remaining elements in the interval never need to be materialized into a list.

Note: if the caller runs `list(...)` on the iterator, all results are still materialized and take O(k) memory. The memory benefit applies when the caller streams items or stops early.

## 6. Descending Queries

Some APIs need results from largest key to smallest, such as most recent events or descending leaderboards.

You can use **reverse inorder**: right → node → left. Then:

- Locate the first node `<= high`.
- Emit keys in descending order.
- Stop when below `low` or upon reaching `limit`.

Do not fetch all ascending results and reverse the list if you only need a top descending page; that may traverse and buffer all k matches even for a small `limit`.

With a descending iterator, complexity is likewise O(h+r) time and O(h) auxiliary space.

## 7. Pagination: Offset vs. Cursor

`limit` is often part of pagination. There are two common approaches.

### 7.1. Offset Pagination

Example:

~~~text
range(low=100, high=999, offset=40, limit=20)
~~~

Meaning: skip the first 40 matches, then return the next 20 matches.

With a simple inorder iterator, the cost must walk through `offset + limit` matches after finding the lower bound:

\[
O(h+offset+limit).
\]

For the first page, `offset = 0`, so there is no skipping overhead. Deep pages, however, become slow even when returning only 20 records.

Offset also suffers when data mutates between requests. If a new key is inserted before the offset position, items on later pages can be duplicated or skipped.

### 7.2. Cursor/Keyset Pagination

Cursor pagination uses **the last key of the previous page** as a bookmark. For example, page 1 returns:

~~~text
20, 25, 30
cursor = 30
~~~

The next page queries keys **greater than 30** within the same range and takes at most 3:

~~~text
35, 40, 45
cursor = 45
~~~

On a BST, we jump straight to the strict successor/lower bound after `cursor`, then continue inorder. Each page costs roughly:

\[
O(h+limit).
\]

On a balanced BST, that is O(log n + limit), independent of how many pages have already been read unlike offset.

### 7.3. The Cursor Must Include the Full Sort Key

If sorting by a single key, the cursor can be the last key. If sorting by multiple fields, e.g., `(createdAt, id)`, the cursor must store **the entire pair** so ordering is stable and records sharing a timestamp are not skipped.

Never store only the timestamp if multiple records can share the same creation time. The next query filters using composite key **greater than cursor** under the index's comparator.

### 7.4. Data Changes Between Pages

A cursor does not create a snapshot by itself. If inserts, deletes, or updates happen between two page fetches, results can still shift:

- Newly inserted keys greater than `cursor` can appear on later pages.
- Deleted keys will no longer be returned.
- If a record's sort key moves from before `cursor` to after `cursor`, it may appear again.
- If it moves from after `cursor` to before `cursor`, it may not appear in the current scan.

If you need to paginate over a consistent dataset, use a **snapshot/version**, an appropriate transaction, or a fixed timestamp per the system contract.

## 8. How Do Offset, Cursor, and Limit Differ?

| Parameter | Role | Cost impact |
| --- | --- | --- |
| `low`/`high` | Defines the key domain | Locates bounds and prunes branches |
| `include_low`/`include_high` | Controls endpoint inclusion | Alters boundary comparisons |
| `limit` | Caps returned results | Caps traversal inside the result region |
| `offset` | Skips initial results | May traverse many skipped matches |
| `cursor` | Resumes after/before a bookmark key | Can seek directly inside the BST |
| `order` | Ascending or descending | Selects inorder or reverse inorder |

**Limit does not replace offset/cursor.** Limit specifies at most how many items a page holds; cursor/offset specifies where the page starts.

## 9. Counting Elements in a Range

Sometimes an API only needs the count of keys in a range without loading the full records.

With a basic BST, the simple method walks the range and increments a counter, taking O(h+k) time and O(h) auxiliary space since results are not buffered.

This can be accelerated by augmenting nodes with **`subtree_size`**: each node stores the number of nodes in its rooted subtree.

\[
size(v)=1+size(v.left)+size(v.right).
\]

If the BST is balanced and updates metadata accurately after insert/delete/rotation, we can compute:

- `rank(q)`: number of keys smaller than q.
- `upper_rank(q)`: number of keys smaller than or equal to q.
- `count([low, high]) = upper_rank(high) - rank(low)` for a closed interval.

Each rank follows a single path from the root and uses `subtree_size` to add an entire subtree without visiting individual nodes. On an augmented balanced tree, `rank` takes O(log n), making range counting O(log n) as well.

**Without `subtree_size`, do not claim O(log n) range counting** merely because a BST is ordered. The metadata must be maintained and verified.

### 9.1. Rank Using `subtree_size`

Suppose node v has left subtree size L:

- If `q <= v.key`, continue searching left.
- If `q > v.key`, every key in the left subtree and v itself are smaller than q; add L+1 and go right.

Total cost is O(h). Balanced trees yield O(log n).

With duplicate keys, rank must specify whether it counts distinct keys smaller than q, entries smaller than q, or the start/end position of the equal group. Composite keys make the semantics unambiguous.

## 10. Large Results: Materialize, Stream, or Return IDs?

Range queries can produce very large outputs. There are three common API styles:

1. **Materialized list:** return all results in a list. Easy to use, yet takes O(k) memory and O(h+k) time.
2. **Iterator/stream:** yield items as the caller reads. Query-side memory can stay O(h), enabling early termination and limits.
3. **Page response:** return a bounded batch with `next_cursor`/`has_more`. Ideal for network APIs and UIs.

Returning full heavy records is not always desirable. If the caller only needs keys, return keys or IDs and fetch details on demand. For table rendering, project only needed fields to reduce I/O and serialization.

### 10.1. Does Exact `has_more` Require Reading One Extra Item?

If `limit = 20`, after emitting 20 items we do not yet know whether a 21st item exists without probing further. Two strategies exist:

- **Fetch `limit + 1`:** read up to 21 items. Return the first 20; if a 21st exists, set `has_more = true`.
- **Probe iterator:** after returning 20, attempt one more read. If it succeeds, set `has_more = true`; keep `cursor` at the 20th item so the next page resumes after it.

Fetching `limit + 1` determines whether a next page exists without counting the entire range. Cost remains O(h+limit) on a balanced BST.

## 11. Clear API Design

A clean range API should document:

~~~text
range(
    low,
    high,
    include_low=True,
    include_high=True,
    limit=None,
    after=None,
    order="asc"
)
~~~

Not every system needs every parameter. Some guidelines:

- If using a cursor, specify whether the cursor itself is excluded. Typically the next page uses strictly-after so the last item of the previous page is not repeated.
- If `low`/`high` and `cursor` are both provided, state clearly that the effective interval is the intersection of the constraints.
- If `order = desc`, the cursor condition should be strictly-before.
- If `limit` is omitted, the API may return an unbounded iterator or require an explicit limit to prevent runaway queries.
- If `low > high`, choose either empty result or error and document it.
- If comparators cannot compare heterogeneous types, validate inputs before traversal.

### 11.1. Request/Response Example

~~~json
{
  "low": 100,
  "high": 999,
  "includeLow": true,
  "includeHigh": false,
  "limit": 20,
  "after": 135,
  "order": "asc"
}
~~~

Sample response:

~~~json
{
  "items": [
    {"key": 140, "value": "item-140"},
    {"key": 150, "value": "item-150"}
  ],
  "nextCursor": 150,
  "hasMore": false
}
~~~

This is only an illustrative contract. In real systems, a cursor may need to be an opaque token encoding a composite key, index version, traversal direction, or snapshot info; never trust a client-supplied cursor without validating/verifying it.

## 12. Trade-offs Against Other Structures

| Structure | Ordered range query | Limit/pagination | Remarks |
| --- | --- | --- | --- |
| Hash map | Typically requires O(n) scan, then sorting k matches if needed | Limit caps output, yet still needs full scan to find matches | Optimized for exact lookup |
| Unbalanced BST | O(h+r), worst-case O(n) | Cursor works well if position found in O(h) | h can be O(n) |
| AVL/red-black tree | O(log n+r) | Cursor/keyset naturally follows successor | Guarantees logarithmic height |
| Sorted array | O(log n+r) with binary search | Slice/page by index is convenient | Middle insert/delete is O(n) |
| B+ tree / database ordered index | Seek first page then scan contiguous keys | Efficient cursor/page | Suited for large data, storage pagination |
| Heap | No general range order | Limit only pops successive priority items | Optimized for min/max, not sorted map |

If data rarely changes and queries dominate, a sorted array can be simple. If updates and range queries are both frequent, a balanced BST or ordered index is more appropriate. If only top-priority extraction is needed, a heap may be better.

## 13. Common Mistakes

1. **Traversing the entire tree then filtering** even though BST enables pruning. This degrades range queries to O(n) even for tiny ranges.
2. **Checking only the current node without exploiting the subtree invariant.** Skip entire branches guaranteed outside the range.
3. **Confusing closed and open intervals.** Boundary keys equal to `low`/`high` get accidentally included or dropped.
4. **Stopping immediately at a key greater than `low`.** Smaller keys still `>= low` may lie in the left subtree; go left to locate the first boundary.
5. **Not stopping once past `high`.** Ascending inorder guarantees all later keys also exceed `high`.
6. **Applying `limit` after building the full list.** Output is capped, yet time and memory are not saved.
7. **Thinking `limit = 1` implies an O(1) query.** You still need O(h) to locate the starting point.
8. **Using large offsets for deep pagination.** Can traverse many skipped matches.
9. **Cursor holding only part of a composite sort key.** Can repeat or skip records sharing the primary sort value.
10. **Ignoring data mutations between pages.** A cursor does not automatically provide a snapshot.
11. **Claiming O(log n+k) range queries on an arbitrary BST.** The formula depends on height h; a balanced tree is required for logarithmic time.
12. **Claiming O(log n) range counting on a basic BST.** Requires `subtree_size` or suitable metadata.
13. **Using recursion on very deep skewed trees without checking the call stack.** Iterative iterators are safer.
14. **Leaving `low > high`, negative limits, or unbounded ranges unspecified.** Ambiguous APIs cause bugs or oversized queries.

## 14. Testing Edge Cases

With key set `{10, 20, 25, 30, 40, 50, 60, 70}`, test:

| Query | Expected result |
| --- | --- |
| [20, 50] | 20, 25, 30, 40, 50 |
| (20, 50) | 25, 30, 40 |
| [20, 50) | 20, 25, 30, 40 |
| (20, 50] | 25, 30, 40, 50 |
| [35, 35] | Empty if key 35 is absent |
| [30, 30] | Only 30 |
| (30, 30] | Empty |
| [80, 100] | Empty |
| [0, 100], limit 1 | 10 |
| [0, 100], limit 0 | Empty |
| [0, 100], limit 3 | 10, 20, 25 |
| `low > high` | Empty or error per contract |

Test further:

- Empty tree.
- Single node.
- Left-skewed and right-skewed BSTs.
- Boundary matching the root key.
- Boundary falling between two keys.
- Range covering the entire tree.
- Range with zero matches.
- Limit larger than match count.
- Cursor at the exact last key of a page and cursor no longer present in the tree.
- Data inserted/deleted between two pages.
- Descending queries if supported by the API.

## 15. Example Tests for Iterator and Limit

~~~python
def keys(items):
    return [key for key, _ in items]


assert keys(iter_range(root, 20, 50)) == [20, 25, 30, 40, 50]
assert keys(iter_range(root, 20, 50, limit=1)) == [20]
assert keys(iter_range(root, 20, 50, limit=3)) == [20, 25, 30]
assert keys(iter_range(root, 20, 50, include_low=False)) == [
    25, 30, 40, 50
]
assert keys(iter_range(root, 20, 50, include_high=False)) == [
    20, 25, 30, 40
]
assert keys(iter_range(root, 100, 200)) == []
assert keys(iter_range(root, 0, 100, limit=0)) == []
~~~

To test early stopping, count how many times the iterator yields or how many nodes are visited using an instrumented version. With `limit = 3`, the algorithm must not traverse the rest of the range merely to build a list and slice it.

## 16. Practice Exercises and Hints

**Exercise 1.** A BST contains keys `[10, 20, 25, 30, 40, 50, 60]`. List the results of `[20, 50]`, `(20, 50)`, `[20, 50)`, and `(20, 50]`.

*Hint:* Respectively `[20,25,30,40,50]`, `[25,30,40]`, `[20,25,30,40]`, `[25,30,40,50]`.

**Exercise 2.** A balanced BST has n nodes and a range query returns k results. Why is the cost O(log n+k) rather than just O(log n)?

*Hint:* It takes O(log n) to locate the boundary, and then O(k) to visit/emit each result.

**Exercise 3.** An API receives `limit = 0`. What behavior is reasonable and why should it avoid starting tree traversal?

*Hint:* Return empty immediately. No elements need to be emitted, so there is no need to locate the starting point.

**Exercise 4.** With `limit = 20` and `offset = 10000`, why can a page be slow? Which part does a cursor fix?

*Hint:* Offset must skip 10000 matches. A cursor lets you seek directly to the position after the bookmark key in O(h), then fetch 20 results.

**Exercise 5.** An index is sorted by `(createdAt, id)`. A cursor stores only `createdAt`. What bug can occur?

*Hint:* Multiple records can share `createdAt`; the next page can miss or duplicate records. The cursor needs `id` as well to identify a unique position.

**Exercise 6.** When can `count([low, high])` take O(log n) instead of O(h+k)?

*Hint:* A balanced BST augmented with `subtree_size` and `rank`. Compute `upper_rank(high) - rank(low)`.

**Exercise 7.** What does `[35, 35]` with both bounds closed return if the tree contains key 35? What if the lower bound is open?

*Hint:* The closed interval returns the single node 35; if the lower bound is open, it returns empty.

**Exercise 8.** Why does a range iterator use O(h) auxiliary space while a result list uses O(k)?

*Hint:* The iterator only holds the inorder path stack; the list must store all k generated key–value pairs.

**Exercise 9.** An unbalanced BST has height n-1 and a range query returns 5 results. Can O(log n+5) be guaranteed?

*Hint:* No. Finding the boundary costs O(h)=O(n); a balanced tree is required to guarantee logarithmic time.

**Exercise 10.** Design the next-page continuation condition using a cursor for ascending and descending queries.

*Hint:* Ascending uses `key > cursor`; descending uses `key < cursor` under the same comparator, combined with the initial `low`/`high` bounds.

## 17. Key Takeaways

- A **range query** retrieves keys inside an interval; the API must clearly specify open/closed boundaries and `low > high` behavior.
- A BST uses its ordering invariant to **prune entire branches** guaranteed outside the range.
- Inorder traversal produces ascending results; once exceeding `high`, traversal can stop.
- For a tree of height h returning r results, a limited range query typically takes **O(h+r)**; a balanced BST gives **O(log n+r)**.
- With `limit = L`, the result count is `r = min(k,L)`; balanced cost is **O(log n+min(k,L))**. Limit caps output yet still requires locating the boundary.
- Iterators allow element-by-element processing with O(h) auxiliary space; building a full list takes O(k) space.
- Offset pagination may traverse skipped results; cursor/keyset pagination seeks past a bookmark key and scales much better for deep pages.
- A cursor must store the full sort key, especially with composite keys; cursors do not automatically create snapshots when data changes.
- O(log n) range counting requires metadata such as `subtree_size` and `rank`; basic BSTs must traverse matches to count them.
- Logarithmic formulas require a balanced BST; skewed BSTs have h = O(n).

An effective range query is not simply "filtering keys between two numbers." It exploits the **BST invariant to locate boundaries, skip irrelevant branches, and traverse only the results that need to be returned**. Combined properly with `limit` and `cursor`, we control work, memory, and latency even for queries spanning large ranges.
