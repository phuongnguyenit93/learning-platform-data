# Choosing Auxiliary Information Based on Supported Queries

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to select the right structure for each problem.  
> **Chapter:** Augmented Trees

## Learning Objectives

After this lesson, you will be able to:

1. Start designing an augmented tree from the query type the application needs to answer.
2. Select minimal metadata for counting, k-th element selection, range sums, threshold search, and interval overlap queries.
3. Distinguish metadata used for answering queries from metadata serving only tree balancing.
4. Identify combination operations, base values, and conditions for local metadata updates.
5. Recognize when to add subtree size, sum, min/max, max endpoint, weight, or max prefix.
6. Analyze the impact of duplicate keys, negative numbers, frequent updates, and query domains.
7. Compare augmented BSTs with prefix sums, Fenwick trees, and segment trees.
8. Plan testing to ensure metadata always matches tree contents.

## 1. Design from the question, not starting from a metadata field

A balanced search tree already supports key lookup, insertion, deletion, predecessor, successor, and ordered traversal. But when the application asks more complex questions, we need extra information to avoid traversing many nodes.

For example:

- “How many orders have an ID smaller than X?”
- “Which order is the 100th by creation time?”
- “What is the total transaction value in key range [L, R)?”
- “Which transaction is the first to make cumulative amount reach 1 billion?”
- “Which appointments intersect the time window [a, b]?”
- “In this subtree, what is the largest value?”

Each question requires a different kind of information. Do not add every conceivable field to every node. Every metadata field increases memory and the work required after insert, delete, update, or rotation.

Design rules:

1. Write down the exact query to answer.
2. Identify the minimal information sufficient to skip part of the tree or compute the answer.
3. Write the metadata formula from the left subtree, node data, and right subtree.
4. Define the empty-tree value.
5. Check whether the computation has constant cost.
6. Check whether metadata can be maintained after all structural changes.
7. Compare total update cost against query benefit.

## 2. Looking at queries by result shape

Queries can be categorized before choosing metadata:

| Query type | Example question | Information usually needed |
| --- | --- | --- |
| Count by key order | How many keys are smaller than x? | Subtree size |
| Select by order | What is the k-th element? | Subtree size |
| Aggregate over key range | Sum of values in [L, R)? | Subtree aggregate such as sum |
| Subtree extremum | What is the min/max of value? | Subtree min/max |
| Search by cumulative sum | First prefix reaching threshold? | Subtree weight or max prefix |
| Interval intersection | Does any interval overlap query? | Subtree max endpoint |
| Find a branch still able to satisfy | Can any subtree contain a candidate? | Metadata used as bound/pruning |

This is a starting point, not a rigid lookup table. One query may need multiple metadata fields, and one metadata field can serve multiple queries.

## 3. First, decide whether the tree needs augmentation at all

Not every query needs extra metadata.

| Query | Ordered BST already sufficient? | Extra metadata |
| --- | --- | --- |
| Exact key search | Yes | None |
| Find predecessor/successor | Yes | None |
| Traverse keys in ascending order | Yes | None |
| Count keys smaller than x | Not enough for O(log n) | Subtree size |
| Find the k-th element | Not enough for O(log n) | Subtree size |
| Sum values over key range | Must visit many nodes without aggregate | Subtree sum |
| Find interval overlapping query | Must visit many intervals without bound | Subtree max endpoint |

An unbalanced BST has height O(n). If the goal is O(log n), first guarantee height with an AVL, red-black tree, or suitable balanced structure. Metadata does not balance the tree on its own.

## 4. Counting and k-th element queries: store subtree size

If an application needs to know how many elements precede a key or needs to select the k-th element, the right metadata is the number of elements in the subtree.

### 4.1. Formula

~~~text
size(null) = 0
size(x) = size(x.left) + count(x) + size(x.right)
~~~

If each key appears once, count(x) = 1. If one node represents multiple records with the same key, count(x) is the number of records at that node.

### 4.2. Rank query

rank(x) returns the number of records with key smaller than x.

When visiting node v:

- If x <= v.key, go left.
- If x > v.key, all records in the left subtree and at v are smaller than x; add size(v.left) + count(v) and go right.

Each step descends one level. With a balanced tree, rank takes O(log n).

### 4.3. Select query

To select the k-th record in ascending order:

- If k <= size(left), go left.
- If size(left) < k <= size(left)+count(v), the result lies at v.
- If k > size(left)+count(v), go right with k -= size(left)+count(v).

The validity condition is 1 <= k <= size(root). With a balanced tree, select takes O(log n).

### 4.4. Application example

A leaderboard stores players by score. If every score is unique, subtree size allows fetching the k-th ranked player and computing a player's ranking position. If multiple players can share a score, you can:

- Store a count or bucket of players at the score node.
- Or use a composite key (score, player_id) to define a total order.

You must decide whether rank counts score levels or players. Those two questions require different counting rules.

## 5. Range aggregate queries over keys: store subtree aggregate

If you need sum, min, max, or another combination over keys in [L, R), you can store the aggregate of the entire subtree.

### 5.1. Subtree sum

For each node:

~~~text
total(null) = 0
total(x) = total(x.left) + value(x) + total(x.right)
~~~

We compute the sum of values of keys smaller than x by walking from the root:

~~~python
def total(node):
    return node.total if node is not None else 0


def prefix_total_less_than(node, key):
    result = 0

    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += total(node.left) + node.value
            node = node.right

    return result
~~~

The sum over the half-open key range [L, R) is:

~~~text
range_sum(L, R) =
    prefix_total_less_than(R)
    - prefix_total_less_than(L)
~~~

Two traversals along the tree height. With an AVL/red-black tree, the query is O(log n), assuming total is properly maintained.

If one node represents multiple records with the same key, value in the formula must be the sum of values in the bucket at the node, or the node must separately store bucket_sum. Then total(left) + bucket_sum(node) + total(right) remains a local formula.

### 5.2. Choosing the combination operation by question

| Query | Metadata | Empty-tree value |
| --- | --- | --- |
| Sum | sum(left) + value + sum(right) | 0 |
| Product | product(left) * value * product(right) | 1 |
| Min | min(min(left), value, min(right)) | +infinity |
| Max | max(max(left), value, max(right)) | -infinity |
| Bitwise OR | or(left), value, or(right) | 0 |
| GCD | gcd(gcd(left), value, gcd(right)) | 0 |

The combination operation should be associative so the whole-subtree result does not depend on how the tree is grouped after rotations. It need not be commutative: if inorder order matters, preserve the left ⊗ value ⊗ right order.

Note: taking the difference of two prefixes as in section 5.1 requires an operation with an inverse, such as addition over integers/reals. Min and max have no corresponding subtraction. Therefore, you cannot subtract prefix_min(L) from prefix_min(R) to get the min on [L, R). For range min/max, you need a recursive query combining metadata of subtrees wholly inside the segment, or a segment tree if the query domain is indices.

### 5.3. Min/max over a key range

Suppose the tree is ordered by key and each node stores subtree_min/subtree_max of the queried attribute. When querying [L, R):

1. Skip a subtree if its entire key domain lies outside [L, R).
2. If the entire subtree is known to lie inside [L, R), return subtree_min or subtree_max directly.
3. If the subtree only partially intersects the segment, descend and combine results of relevant parts.

To tell whether a subtree lies completely inside the segment, you can pass key bounds down from ancestors or store min_key/max_key of the subtree. On a balanced tree, a range query only needs to follow two boundary paths and take aggregates of completely covered subtrees. Without a way to recognize covered subtrees, queries may have to visit many more nodes.

With passed-down key bounds, consider a subtree with boundary domain [lo, hi):

- If hi <= L or R <= lo, the subtree lies outside the query and returns identity.
- If L <= lo and hi <= R, the entire subtree lies inside the query and returns metadata at its root.
- If it only partially intersects, continue querying left, current node, and right in exact inorder order.

For min, identity is +infinity; for max, identity is -infinity. This shows how whole-subtree metadata avoids visiting every node in the range.

### 5.4. Min/max by value differs from min/max by key

A BST already knows its smallest and largest keys by walking left/right. But if a query asks for the minimum value of another attribute—such as the order with the smallest amount in a subtree sorted by created_at—you need to store:

~~~text
subtree_min_amount(x) =
    min(amount(x),
        subtree_min_amount(x.left),
        subtree_min_amount(x.right))
~~~

This metadata can help prune when a query constrains amount. You must define the query precisely and how key conditions combine with amount conditions; a single min field does not automatically solve every two-dimensional query.

## 6. Searching by cumulative sum: subtree weight

Suppose each node has a non-negative weight. The application wants to find the element containing the k-th unit in a sequence where each element represents multiple units.

Example:

~~~text
Key:        A   B   C   D
Weight:     2   0   3   1
Prefix:     2   2   5   6
~~~

If k = 4, element C contains the 4th position.

### 6.1. Metadata to store

~~~text
weight_sum(null) = 0
weight_sum(x) =
    weight_sum(x.left) + weight(x) + weight_sum(x.right)
~~~

When selecting position k:

1. If k <= weight_sum(left), go left.
2. If weight_sum(left) < k <= weight_sum(left)+weight(x), choose the current node.
3. If larger, subtract weight_sum(left)+weight(x) from k and go right.

The conditions are that all weights are non-negative and 1 <= k <= weight_sum(root). If weight equals 0, the node holds no positions yet can still remain in the tree.

### 6.2. Application examples

- Select a product by cumulative inventory count.
- Sample a user by discrete probability weights.
- Find a quantile in coordinate-compressed frequency data.
- Select a task by the total work units it represents.

This is weighted select. If every weight equals 1, it becomes select based on subtree size.

### 6.3. Why must weight be non-negative?

The left/right traversal algorithm relies on non-decreasing prefix weight sums. With negative weights, a large sum in the left subtree can be offset by negative values later; the meaning of “k-th position” no longer holds.

If a problem genuinely asks for the first prefix whose sum reaches a threshold when negative numbers exist, storing only subtree total is not enough. You may also need to store max_prefix:

~~~text
total(x) = total(L) + value(x) + total(R)

max_prefix(x) =
    max(max_prefix(L),
        total(L) + value(x),
        total(L) + value(x) + max_prefix(R))
~~~

Here max_prefix considers non-empty prefixes; an empty tree uses -infinity. This metadata indicates whether the subtree has any prefix reaching the threshold after adding the offset sum before the subtree. Searching must pass the accumulated offset while descending. This is stronger metadata than subtree weight and serves a different query.

With offset being the sum of elements preceding the current subtree, the first element bringing the sum to target can be found as:

~~~python
def first_prefix_at_least(node, target, offset=0):
    if node is None:
        return None

    left_total = node.left.total if node.left else 0
    left_max = (
        node.left.max_prefix
        if node.left
        else float("-inf")
    )

    if node.left is not None and offset + left_max >= target:
        return first_prefix_at_least(
            node.left, target, offset
        )

    offset += left_total
    if offset + node.value >= target:
        return node

    offset += node.value
    return first_prefix_at_least(
        node.right, target, offset
    )
~~~

If no prefix reaches target, the function returns None. The tree must store accurate total and max_prefix; with a balanced tree, the search path has O(log n) nodes. max_prefix here is a **non-empty** prefix, so an empty subtree cannot satisfy the threshold on its own.

## 7. Interval intersection queries: subtree max endpoint

When storing time intervals, each node has [start, end] and the tree is ordered by (start, unique_id).

A query asks whether any interval intersects [q_start, q_end].

### 7.1. Metadata

Store the largest endpoint in each subtree:

~~~text
max_end(null) = -infinity
max_end(x) = max(
    end(x),
    max_end(x.left),
    max_end(x.right)
)
~~~

If left.max_end < q_start, every interval in the left subtree ends before the query and that branch can be skipped.

For closed intervals, two intervals [a, b] and [c, d] intersect when:

~~~text
a <= d and c <= b
~~~

If using half-open intervals [a, b), boundary conditions change; keep the convention consistent across the entire system.

### 7.2. Finding one intersecting interval

With a balanced interval tree:

1. If the interval at the current node intersects the query, return the node.
2. If the left subtree exists and left.max_end >= q_start, go left.
3. Otherwise, go right.

With a standard interval tree structure keyed by start, finding one intersecting interval follows a single path down the tree and takes O(log n) time when the tree is balanced.

### 7.3. When is max_end not enough?

If you need to list all intervals intersecting the query, finding one interval is insufficient. The algorithm must continue traversing branches that could still overlap while pruning via max_end. Cost depends on the number of visited branches and results; never assume every listing query is O(log n).

If the query adds other conditions such as event type, status, or owner, a single max_end may not suffice for pruning. Additional metadata, separate indices, or a multi-dimensional structure may be needed.

## 8. Extremum queries and pruning

Another query type does not ask for a sum, but seeks a candidate satisfying a condition.

For example:

- Find the order with the largest amount.
- Find the subtree with the smallest value not less than X.
- Find a node whose priority score exceeds a threshold.

If each node stores subtree maximum:

~~~text
subtree_max(x) =
    max(value(x), subtree_max(x.left), subtree_max(x.right))
~~~

When subtree_max(x) < threshold, the entire subtree x can be eliminated from searching for a candidate with value >= threshold.

Similarly, subtree minimum can prune a branch when subtree_min(x) > threshold in a query seeking value <= threshold.

If you just need any node with value >= threshold, you can follow a single path:

~~~python
def find_value_at_least(node, threshold):
    while node is not None:
        if node.subtree_max < threshold:
            return None

        if (
            node.left is not None
            and node.left.subtree_max >= threshold
        ):
            node = node.left
        elif node.value >= threshold:
            return node
        else:
            node = node.right

    return None
~~~

Because subtree_max guarantees the chosen branch has at least one candidate, the algorithm follows a single path and takes O(h), i.e., O(log n) if balanced. If the query adds a condition not reflected by subtree_max, the algorithm may have to try multiple branches; then a single-path bound no longer holds.

### 8.1. Metadata as upper/lower bounds

Metadata used for pruning must be a valid bound:

- An upper bound must never be smaller than the true maximum value in the subtree.
- A lower bound must never be larger than the true minimum value in the subtree.

If metadata is stale or under-updated, the algorithm can mistakenly prune a subtree containing the answer. Thus, metadata correctness is part of algorithm correctness, not merely a performance optimization.

## 9. From query to metadata: decision table

| Query to support | Suggested metadata | Key conditions | Cost on balanced tree |
| --- | --- | --- | --- |
| Count keys smaller than x | subtree size/count | Define duplicate-key handling | O(log n) |
| Select k-th element | subtree size/count | k lies in [1, total count] | O(log n) |
| Sum values in [L, R) | subtree sum | Addition can be maintained locally | O(log n) |
| Min/max value in subtree with known root | subtree min/max | Subtree is already identified | O(1) to read metadata |
| Min/max value over key range | subtree min/max and way to recognize covered subtrees | Min/max combine has no prefix subtraction | O(log n) when visiting only two boundaries and covered subtrees |
| Weighted selection | subtree weight sum | Non-negative weights; k <= total | O(log n) |
| First prefix reaching threshold with negatives | subtree total + max_prefix | Must store valid non-empty max prefix and offset | O(log n) |
| Find an interval overlapping query | subtree max_end | Tree sorted by start; consistent endpoint convention | O(log n) |
| Find a value >= threshold | subtree max | Metadata is valid bound with no extra filter | O(h), O(log n) if balanced |
| Find candidate with multiple conditions | Appropriate bounds/metadata | Bounds must safely prune branches | Can be O(n) if visiting many branches |

Reading a subtree's metadata may be O(1), yet determining which subtrees cover the query can still require O(log n) tree path traversals. Distinguish the cost of reading one field from the cost of completing the query.

## 10. Choosing an augmented tree or another structure?

Metadata is not always the best solution. Data structures should reflect the key domain, update types, and query shape.

| Workload | Structure to consider | Reason |
| --- | --- | --- |
| Dynamic keys needing rank/select and range scan | Augmented balanced BST | Preserves key order and dynamic updates |
| Static array, many range-sum queries | Prefix sum | O(n) preprocessing, O(1) query |
| Array with point updates and range sums | Fenwick tree | O(log n) update/query, compact structure |
| Array with multiple range-aggregate types | Segment tree | Combines metadata over ranges and supports updates |
| Dynamic data needing interval overlap | Interval tree | max endpoint helps pruning |
| Only exact lookup needed, no ordering | Hash map/set | O(1) average lookup |
| Need worst-case O(log n) by key | AVL/Red-black tree, optionally augmented | Height is guaranteed |

### 10.1. Augmented BST vs. Fenwick tree

A Fenwick tree suits cases where indices form a known discrete domain or can be coordinate-compressed, and queries focus on prefix/range sums. It does not natively provide predecessor/successor by arbitrary keys like a balanced BST.

An augmented BST suits cases where keys are dynamically added/deleted and ordering, rank, select, or key-based range scans are needed.

### 10.2. Augmented BST vs. segment tree

A segment tree stores aggregates over ranges of an index domain. It suits index-based or fixed-range queries and can hold multiple aggregates.

An augmented BST stores aggregates over subtrees of currently existing keys. It suits dynamically changing key sets or queries based on key order.

### 10.3. Do not augment if queries do not need it

If the application only needs exact key lookup, adding subtree sum, max_end, and count complicates insert/delete with zero benefit. Metadata must be justified by actual queries.

## 11. Trade-off between query speed and update cost

Every extra metadata field introduces at least three costs:

1. **Memory:** extra fields per node.
2. **Updates:** extra pull calculations after insert/delete/rotation or value updates.
3. **Implementation complexity:** more invariants and more opportunities for bugs.

If a node stores size, sum, min, max, max_end, and max_prefix, every pull must recompute all fields. This can still be O(1) if each field uses a fixed number of operations, yet code and tests grow more complex.

Add metadata based on measurable need:

- Query frequency.
- Cost of the query without metadata.
- Update frequency.
- Memory footprint per node.
- Number of metadata types to combine.
- Whether worst-case guarantees or average performance are required.

If a query runs rarely while metadata makes every update more expensive, traversing the tree at query time may beat continuously maintaining an index.

## 12. Validating metadata by query

A validator must recompute metadata from actual structure, without reusing the metadata field under test.

Example with size and sum:

~~~python
def validate_size_sum(node):
    if node is None:
        return 0, 0

    left_size, left_sum = validate_size_sum(node.left)
    right_size, right_sum = validate_size_sum(node.right)

    expected_size = left_size + 1 + right_size
    expected_sum = left_sum + node.value + right_sum

    assert node.size == expected_size
    assert node.total == expected_sum

    return expected_size, expected_sum
~~~

With max_end:

~~~python
def validate_max_end(node):
    if node is None:
        return float("-inf")

    left_max = validate_max_end(node.left)
    right_max = validate_max_end(node.right)
    expected = max(node.end, left_max, right_max)

    assert node.max_end == expected
    return expected
~~~

These validators take O(n) because they traverse the entire tree. They suit tests/debugging and need not run after every production query.

### 12.1. Cross-checking against a simple reference

For each augmented query, build a slow but trustworthy version:

- rank: traverse inorder and count keys smaller than x.
- select: traverse inorder and take the k-th element.
- range sum: visit all nodes, add value if key lies in [L, R).
- interval overlap: scan all intervals.
- weighted select: traverse sequentially and accumulate weight until reaching k.

Generate random data, interleave insert/delete/update and queries, and compare the augmented tree's results with the reference version. After each update, run the validator to catch bugs at the exact operation that introduced them.

## 13. Example choosing metadata for a scheduling system

Suppose a system stores appointments with:

~~~text
appointment_id
start_time
end_time
priority
owner_id
~~~

Queries:

1. Find appointment by appointment_id.
2. Find all appointments overlapping a time interval.
3. Find the appointment with highest priority.
4. Count appointments starting before a given time.

We can design:

- Hash map by appointment_id for exact lookup.
- Interval tree sorted by (start_time, appointment_id), storing max_end to find overlapping intervals.
- If global top priority is needed, use a heap or a tree with subtree max metadata depending on whether deletions/updates by another order are required.
- If counting appointments before time t is needed, store subtree size in the tree sorted by start_time.

Do not force every query into a single tree. A system can maintain multiple indices, each serving one query shape, at the cost of synchronizing them when appointments are added, edited, or deleted.

If start_time changes, the BST key changes, so the appointment must be deleted and reinserted in the interval tree. If only end_time changes, max_end can be updated along the path from that node up to the root.

## 14. Practical workflow for selecting metadata

When receiving a new query requirement:

1. Write down exact inputs and outputs, including duplicate-key and interval-boundary conventions.
2. Identify whether the query needs key order, aggregation, extrema, counting, selection, or pruning.
3. Try solving with existing structures and measure cost.
4. Choose minimal information that reduces branch visits or summarizes a subtree.
5. Write the metadata formula and empty-tree base value.
6. Check mathematical conditions: is combination associative, can weights be negative, are endpoints closed or half-open?
7. Identify every operation that alters metadata.
8. Compute pull cost and memory overhead.
9. Write an independent validator and reference query implementation.
10. Measure real workload before adding the next metadata field.

## 15. Common mistakes

1. **Choosing metadata before defining the query:** easily stores unused fields.
2. **Confusing size with height:** size counts nodes; height measures longest path length.
3. **Using subtree size for record counts when nodes group duplicate keys:** must store count or bucket size.
4. **Using subtree sum to find the k-th element:** sum does not replace count unless values represent frequencies.
5. **Using weighted select with negative weights:** prefix weights are no longer monotonic.
6. **Storing only subtree total for prefix threshold queries with negatives:** stronger metadata like max_prefix is needed to find the first crossing.
7. **Using max_end while sorting the tree by a key unrelated to start:** interval tree pruning rules no longer work as described.
8. **Using one metadata field for all-overlaps listing without analyzing visited branches:** finding one result and listing all are two different problems.
9. **Assuming key min/max means attribute min/max:** the two fields can differ.
10. **Ignoring non-commutative combinations:** inorder order must be preserved when combination is non-commutative.
11. **Not defining empty-tree identity:** pull can fail when a node lacks one or two children.
12. **Ignoring update frequency:** metadata increases cost per insert/delete.
13. **Maintaining redundant duplicate indices without reason:** increases memory and risk of desynchronization.
14. **Not checking metadata after rotation:** BST structure may be valid while augmented queries fail.
15. **Claiming O(log n) merely from having metadata:** you also need a balanced tree and a query algorithm visiting a bounded number of paths.

## 16. Practice exercises

**Question 1.** Why should augmented tree design start from the supported queries?

**Question 2.** Which metadata does the query “count keys smaller than x” need?

**Question 3.** How does the “k-th element” query use subtree size?

**Question 4.** If one node represents multiple records with the same key, how must the size formula change?

**Question 5.** To compute the sum of values over key range [L, R), what must be stored?

**Question 6.** Why does value min/max differ from key min/max?

**Question 7.** What condition on weights does weighted select require?

**Question 8.** If weights can be negative, why does selection by cumulative sum no longer work?

**Question 9.** To find the first prefix reaching a threshold when elements can be negative, what extra metadata besides total may be needed?

**Question 10.** How does an interval tree use max_end for pruning?

**Question 11.** Why is finding one interval overlapping a query different from listing all overlapping intervals?

**Question 12.** When is a Fenwick tree better suited than an augmented BST?

**Question 13.** When is a segment tree better suited than an augmented BST?

**Question 14.** Why does a tree with metadata still need AVL or Red-Black balancing for an O(log n) bound?

**Question 15.** Name three costs incurred when adding metadata.

**Question 16.** Where should a metadata validator compute expected values from?

**Question 17.** In a scheduling system, if start_time changes, what operation is needed on the interval tree?

<details>
<summary>Answer hints</summary>

1. Because metadata must serve a specific query; choosing upfront risks storing redundant or insufficient info.
2. Subtree size or total count.
3. Compare k with size(left); if exceeding left and node, subtract that amount and go right.
4. size(x) = size(left) + count(x) + size(right), where count is the number of records at the node.
5. Subtree sum; take prefix sum less than R minus prefix sum less than L.
6. BST sorts by key; value is another attribute that may not follow key order.
7. Weights must be non-negative and k must lie in [1, total weight].
8. Prefix sums can decrease, so branches cannot be eliminated via monotonic cumulative sums.
9. Subtree total and max_prefix (along with accumulated offset while descending).
10. If left subtree's max_end is smaller than query_start, every interval on the left ends too early and can be skipped.
11. Finding one result can follow a single path; listing all must visit every branch that could still contain results.
12. When the domain is discrete indices/coordinates and queries are mainly prefix/range sums with point updates.
13. When queries operate over index ranges and need multiple aggregate types or point updates.
14. Metadata does not bound height; a skewed tree still has O(n) paths.
15. Memory, update/pull overhead, and implementation/testing complexity.
16. Recompute independently from child structure and node data, without relying on the metadata field under check.
17. Delete the node under the old key and reinsert under the new key (start_time, appointment_id), while updating max_end.

</details>

## Key takeaways

Choose metadata from the queries: subtree size for rank/select; subtree sum or other combinations for range queries; subtree weight for non-negative weighted selection; max_end for interval overlap; min/max for pruning; total combined with max_prefix for certain threshold queries when negative values exist.

Metadata is only useful when the update formula is local, empty-tree values are clear, and every insert/delete/update/rotation preserves the invariant. To achieve O(log n), you also need a balanced tree and a query algorithm following a bounded number of paths. Compare update cost, memory, and real workload before adding a new field; sometimes prefix sums, Fenwick trees, segment trees, or hash maps fit better.
