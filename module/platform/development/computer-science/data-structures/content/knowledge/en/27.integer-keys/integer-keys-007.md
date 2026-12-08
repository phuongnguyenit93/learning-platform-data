# van Emde Boas Trees and Recursive Universe Decomposition

A **van Emde Boas tree** (*vEB tree*) is an ordered data structure for integer keys in a finite universe. For a key universe \(U=\{0,\ldots,2^w-1\}\), a vEB tree supports membership, predecessor, successor, insert, and delete in \(O(\log\log U)=O(\log w)\) time. It achieves this speed by splitting the key's bit representation into two halves and recursing on universes of roughly square-root size.

At each vEB node, the key universe is partitioned into **clusters**. The high bits determine which cluster holds a key; the low bits determine the position within that cluster. A **summary** structure tracks which clusters are currently non-empty. When searching for a predecessor or successor, the tree checks the remainder of the current cluster; if none is found, it queries `summary` to locate the next adjacent non-empty cluster.

An important trade-off is that a vEB tree uses \(O(U)\) space, depending on the entire key universe rather than only the number of stored elements. Hence, it is very fast when the integer universe is small enough, yet can waste memory if the universe is wide and data is sparse. X-fast tries and y-fast tries are alternative approaches for wide integer universes, with y-fast tries reducing space to \(O(n)\) expected.

This lesson belongs to the **Integer Keys** chapter of the data structures course. We will decompose the key universe into high/low bits, understand clusters and summary, trace predecessor/successor queries, construct insert/delete, analyze time and space, and compare against other integer-key structures.

## Learning Objectives

After this lesson, you will be able to:

- Define the key universe \(U=2^w\) and the role of bit width w.
- Explain how keys are decomposed into high and low parts.
- Compute `high(x)`, `low(x)`, and `index(high, low)`.
- Describe clusters and summary inside a vEB node.
- Explain why square-root recursion produces \(O(\log\log U)\) levels.
- Describe how to find minimum, maximum, membership, predecessor, and successor.
- Present the insert/delete logic and why `min`/`max` are stored at each node.
- Analyze \(O(U)\) space and trade-offs on sparse data.
- Recognize how to handle non-power-of-two universes and signed keys.
- Compare vEB trees with balanced BSTs, x-fast tries, and y-fast tries.

## 1. The Predecessor and Successor Problem on Integer Keys

Given a set S of distinct integer keys from a finite universe, common ordered queries include:

- **Membership:** Is x in S?
- **Minimum/maximum:** The smallest/largest key currently present.
- **Successor(x):** The smallest key in S greater than x.
- **Predecessor(x):** The largest key in S less than x.
- **Insert/Delete:** Add or remove a key.

Balanced BSTs support these operations in \(O(\log n)\), where n is the number of stored keys. However, when keys belong to a finite universe of bit width w, we can exploit the binary structure of keys directly to reach \(O(\log w)\), equivalent to \(O(\log\log U)\).

Since \(w=\log_2 U\), when U is very large, \(\log w\) can be substantially smaller than \(\log n\). For example, with a 32-bit universe, w=32 so the recursion depth is only about \(\log_2 32=5\). However, this speed comes with space overhead tied to U.

### Query Conventions

In this lesson:

- `successor(x)` is **strictly greater than** x.
- `predecessor(x)` is **strictly less than** x.
- If no matching element exists, the result is `None`.
- Set S contains no duplicate keys.

Some libraries define inclusive successor/predecessor (which may return x itself if x exists). When implementing, state the convention clearly and handle it with a membership check before calling strict queries.

## 2. Key Universe and Bit Width

Classical vEB trees usually assume a key universe of:

\[
U=\{0,1,\ldots,2^w-1\}.
\]

There are \(2^w\) possible keys, each represented in exactly w bits. For instance, w=4 gives U={0,...,15}; w=8 gives U={0,...,255}.

If keys lie in the interval [L,H], map them using an offset:

\[
x'=x-L,\qquad U'=H-L+1.
\]

Choose w such that:

\[
w=\lceil\log_2 U'\rceil.
\]

The vEB universe is padded to \(0,\ldots,2^w-1\); offset values from U' to \(2^w-1\) are invalid for the application and must be rejected. Compute offset and U' in a sufficiently wide type to avoid overflow.

### Example

The key universe [100, 129] has U'=30 values. We need w=5 because \(2^4<30\le2^5\). Key 117 maps to:

\[
x'=117-100=17=10001_2.
\]

The vEB tree processes value 17 in a 5-bit universe; the outer wrapper must still ensure only keys from 100 to 129 are accepted.

### Signed Keys

If keys are signed integers in a fixed range, shift or transform key ordering into an unsigned universe via a suitable offset or sign-bit transformation. Do not blindly cast negative numbers to unsigned while ignoring transformation rules, because arithmetic order may no longer match unsigned order. A straightforward, controllable approach is subtracting L in a wide type, checking bounds, and then converting to a w-bit unsigned integer.

## 3. Decomposing Keys into High and Low Parts

Suppose the universe has \(U=2^w\) values. Split w bits into two groups:

- High part (high): identifies the cluster.
- Low part (low): identifies the position within the cluster.

When w is even, each part has w/2 bits. When w is odd, split into two nearly equal widths. Let:

\[
lowerBits=\lfloor w/2\rfloor,\qquad
upperBits=\lceil w/2\rceil.
\]

Cluster size:

\[
lowerSize=2^{lowerBits},
\]

number of clusters:

\[
upperSize=2^{upperBits}.
\]

For key x:

\[
high(x)=\left\lfloor\frac{x}{lowerSize}\right\rfloor,
\qquad
low(x)=x\bmod lowerSize.
\]

Reconstructing the key:

\[
index(h,l)=h\cdot lowerSize+l.
\]

Thus, x is uniquely represented by the pair `(high(x), low(x))`.

### Example U=16

With w=4, split into 2 high bits and 2 low bits. There are 4 clusters, each holding 4 values:

| x | Binary | high(x) | low(x) |
|---:|---|---:|---:|
| 2 | 0010 | 0 | 2 |
| 5 | 0101 | 1 | 1 |
| 9 | 1001 | 2 | 1 |
| 14 | 1110 | 3 | 2 |

For example, x=11 has binary `1011`:

\[
high(11)=10_2=2,\qquad low(11)=11_2=3.
\]

Therefore, x=11 lies in cluster 2, position 3; \(index(2,3)=2\cdot4+3=11\).

~~~text
U = 16, lowerSize = 4, upperSize = 4

Cluster 0:  0  1  2  3
Cluster 1:  4  5  6  7
Cluster 2:  8  9 10 11
Cluster 3: 12 13 14 15

x = 11 -> high = 2, low = 3
~~~

The small Python functions below illustrate key splitting and joining. They perform only arithmetic mapping; cluster and summary structures are built in subsequent sections.

~~~python
def split_key(key, width):
    if width < 2:
        raise ValueError("width must be at least 2")
    if not 0 <= key < (1 << width):
        raise ValueError("key outside the universe")

    lower_bits = width // 2
    lower_size = 1 << lower_bits
    upper_size = 1 << (width - lower_bits)
    high, low = divmod(key, lower_size)
    return high, low, upper_size, lower_size


def join_key(high, low, upper_size, lower_size):
    if not 0 <= high < upper_size:
        raise ValueError("invalid cluster index")
    if not 0 <= low < lower_size:
        raise ValueError("invalid offset inside cluster")
    return high * lower_size + low


high, low, upper_size, lower_size = split_key(11, width=4)
assert (high, low) == (2, 3)
assert join_key(high, low, upper_size, lower_size) == 11
~~~

## 4. Structure of a vEB Node

A vEB node manages a universe of power-of-two size u. It stores:

- `min`: the smallest key in the node.
- `max`: the largest key in the node.
- `summary`: a vEB tree with universe `upperSize`, storing indices of currently non-empty clusters.
- `clusters`: child vEB trees, each managing universe `lowerSize`.

`min` is stored directly at the node instead of inside a cluster. This is a crucial optimization: every key other than `min` is decomposed and stored recursively in its corresponding cluster. `max` is also stored directly to answer maximum queries in O(1), yet the `max` key (if distinct from `min`) still resides inside a cluster.

### Example with Set {1, 4, 7, 11, 14}

In universe U=16:

- Cluster 0 is empty because key 1 is kept separately in the root's `min` field.
- Cluster 1 holds keys 4 and 7.
- Cluster 2 holds key 11.
- Cluster 3 holds key 14.
- Summary contains cluster indices {1,2,3}, the genuinely non-empty clusters.
- The root node stores `min=1` and `max=14`.

~~~text
                 vEB(U=16)
                min=1, max=14
                      |
          summary: vEB(U=4) -> {1,2,3}
             /       |       |       \
        cluster0 cluster1 cluster2 cluster3
          { }      {4,7}    {11}     {14}
       (min=1 is kept at the root node)
~~~

Key 1 is absent from cluster 0 because it is stored directly at the root node. Hence cluster 0 does not appear in `summary`; the remaining keys are stored recursively.

### Why Do We Need `summary`?

If we want `successor(x)` and the current cluster has no key larger than `low(x)`, we need to know the next non-empty cluster. `summary` solves this exact query over the universe of cluster indices. Finding a successor in `summary` is the same vEB problem on a smaller universe.

This is a two-level recursion: `clusters` search for a key within a slice of the universe; `summary` searches for the next slice.

## 5. Why Is Time O(log log U)?

Every step from a vEB node into `summary` or a `cluster` reduces the universe size from u to roughly \(\sqrt{u}\).

After one level:

\[
u_1\approx u^{1/2}.
\]

After two levels:

\[
u_2\approx u^{1/4}.
\]

After t levels:

\[
u_t\approx u^{1/2^t}.
\]

Recursion stops when the universe reaches size 2. We require:

\[
u^{1/2^t}\le2.
\]

Taking base-2 logarithms:

\[
\frac{\log_2 u}{2^t}\le1
\quad\Rightarrow\quad
t\ge\log_2\log_2 u.
\]

Thus the recursion depth is \(O(\log\log U)\). Since U=\(2^w\), we have:

\[
O(\log\log U)=O(\log w).
\]

Predecessor, successor, insert, and delete follow only a single recursive branch of this depth, achieving \(O(\log\log U)\).

### Base Case

When u=2, the universe contains only two keys 0 and 1. Neither `summary` nor child `clusters` are needed; `min` and `max` alone represent empty, single-element, or two-element states. If an application has U=1, handle it separately with a simple state.

## 6. Membership, Minimum, and Maximum

### Minimum and Maximum

The node stores `min` and `max` directly, so:

- `minimum()`: returns `min`.
- `maximum()`: returns `max`.

Both operations are O(1), without descending into clusters.

If the node is empty, both `min` and `max` are `None`.

### Membership

Before invoking recursive operations at the root node, the API must verify that the key lies in [0,u). Recursive calls receive `low(x)`, which always belongs to the respective cluster's universe.

To test x:

1. If the node is empty, return false.
2. If x equals `min` or `max`, return true.
3. If x is outside [0,u), return false.
4. If u=2, no other cases exist.
5. Compute h=high(x), l=low(x).
6. If cluster h is uncreated or empty, return false.
7. Recursively test l in cluster h.

Pseudocode:

~~~text
member(V, x):
    if V is empty:
        return false
    if x == V.min or x == V.max:
        return true
    if x < 0 or x >= V.u:
        return false
    if V.u == 2:
        return false

    h = high(x)
    l = low(x)

    if V.cluster[h] is empty:
        return false
    return member(V.cluster[h], l)
~~~

Each call shrinks the universe roughly by square root, so membership is O(log log U). If clusters are stored in a hash table instead of an array, include the corresponding lookup cost; classical vEB trees use an indexed cluster array.

## 7. Successor: Finding the Next Key

`Successor(x)` is the smallest key strictly greater than x.

Idea: first check whether a key greater than x can be found inside x's own cluster. If not, query `summary` for the next non-empty cluster, then take that cluster's `min`.

Steps:

1. If the node is empty or x≥max, there is no successor.
2. If x<min, the successor is `min`.
3. For u=2, if x=0 and `max=1`, the successor is 1; otherwise none.
4. Compute h=high(x), l=low(x).
5. If cluster h is non-empty and l is less than that cluster's `max`, the successor lies in cluster h. Call `successor` recursively and reconstruct with `index(h, lowResult)`.
6. Otherwise, find the next cluster via `successor(summary, h)`.
7. If `summary` has no next cluster, return the current node's `max`.
8. If cluster j is found, the successor is `index(j, cluster[j].min)`.

Pseudocode:

~~~text
successor(V, x):
    if V is empty or x >= V.max:
        return NONE
    if x < V.min:
        return V.min
    if V.u == 2:
        return 1

    h = high(x)
    l = low(x)

    if cluster[h] exists and l < cluster[h].max:
        y = successor(cluster[h], l)
        return index(h, y)

    j = successor(summary, h)
    if j is NONE:
        return V.max
    return index(j, cluster[j].min)
~~~

### Example

With S={1,4,7,11,14}, U=16, and query x=9:

- high(9)=2, low(9)=1.
- Cluster 2 holds key 11, which has low=3.
- Since 1<3, the successor lies inside cluster 2.
- Reconstructing gives `index(2,3)=11`.

Thus `successor(9)=11`.

If the current cluster contains no key larger than `low(x)`, `summary` finds the next non-empty cluster; that cluster's `min` is the closest successor because every key in an earlier cluster is smaller than every key in a later cluster.

## 8. Predecessor: Finding the Previous Key

`Predecessor(x)` is the largest key strictly less than x. The logic is symmetric to successor:

1. If the node is empty or x≤min, there is no predecessor.
2. If x>max, the predecessor is `max`.
3. For u=2, if both keys exist, the predecessor of 1 is 0.
4. Compute h=high(x), l=low(x).
5. If cluster h is non-empty and l is greater than that cluster's `min`, the predecessor lies in cluster h. Recurse and reconstruct with `index(h, lowResult)`.
6. Otherwise, find the previous non-empty cluster via `predecessor(summary, h)`.
7. If there is no previous cluster, return the current node's `min`.
8. If cluster j exists, the predecessor is `index(j, cluster[j].max)`.

Pseudocode:

~~~text
predecessor(V, x):
    if V is empty or x <= V.min:
        return NONE
    if x > V.max:
        return V.max
    if V.u == 2:
        return 0

    h = high(x)
    l = low(x)

    if cluster[h] exists and l > cluster[h].min:
        y = predecessor(cluster[h], l)
        return index(h, y)

    j = predecessor(summary, h)
    if j is NONE:
        return V.min
    return index(j, cluster[j].max)
~~~

With S={1,4,7,11,14} and query x=9:

- high(9)=2, low(9)=1.
- Cluster 2 has min=3, so no key in cluster 2 is smaller than low=1.
- `summary` finds the non-empty cluster before cluster 2, which is cluster 1.
- The `max` of cluster 1 is 7.

Thus `predecessor(9)=7`.

Both successor and predecessor traverse only O(log log U) recursion levels.

## 9. Insert: Adding a Key

When adding x to a vEB tree, we must preserve the invariants: `min` sits directly at the node; all keys other than `min` sit in their clusters; `summary` contains the exact indices of non-empty clusters.

Cases:

1. If the node is empty, set `min=max=x` and stop.
2. If x already exists, leave the set unchanged.
3. If x is smaller than `min`, swap x with `min`. The new smallest key stays at the node; x is now the old `min` and must be inserted into a cluster.
4. If u=2, update `max` and stop.
5. Compute h=high(x), l=low(x).
6. If cluster h is empty, insert h into `summary` and create cluster h.
7. Recursively insert l into cluster h.
8. Update `max` if x exceeds the current `max`.

Pseudocode:

~~~text
insert(V, x):
    if V is empty:
        V.min = V.max = x
        return

    if member(V, x):
        return

    if x < V.min:
        swap(x, V.min)

    if V.u == 2:
        V.max = x
        return

    h = high(x)
    l = low(x)

    if V.cluster[h] is empty:
        insert(V.summary, h)
        create V.cluster[h]

    insert(V.cluster[h], l)

    if x > V.max:
        V.max = x
~~~

Adding the new cluster to `summary` is essential: if a cluster is not marked, predecessor/successor queries in the parent node will skip it. Conversely, when a cluster becomes empty after deletion, its index must be removed from `summary`.

At each level there is only one non-trivial recursive call: if the cluster already has data, insert recurses into the cluster; if the cluster is empty, inserting into `summary` recurses while initializing the new cluster with its first element takes O(1). Thus the cost never branches into two recursive calls per level.

Each insert follows only one cluster path and optionally updates `summary` along that path. The recursion depth is O(log log U), so insert takes O(log log U) time.

## 10. Delete: Removing a Key

Deletion is more involved because `min` is stored separately. If `min` itself is deleted, we must take the smallest key from the first non-empty cluster to replace `min`.

Steps:

1. If x does not exist, make no change.
2. If the node has only one key (`min == max`), set the node to empty.
3. If u=2 and the node has two keys, delete one key and set the remaining key as both `min` and `max`.
4. If x equals `min`, find the first populated cluster via `summary.min`; retrieve `cluster[first].min`, reconstruct the full key, and promote it as the new `min`. The promoted key must then be deleted from that cluster.
5. Delete the `low` part of x from the corresponding cluster.
6. If the cluster becomes empty, remove its index from `summary` and release the cluster.
7. If x was the old `max`, update `max` to the `max` of the highest-indexed cluster in `summary`; if `summary` is empty, the new `max` is `min`.

Pseudocode:

~~~text
delete(V, x):
    if not member(V, x):
        return

    if V.min == V.max:
        V.min = V.max = NONE
        return

    if V.u == 2:
        remaining = 1 - x
        V.min = V.max = remaining
        return

    if x == V.min:
        first = V.summary.min
        x = index(first, V.cluster[first].min)
        V.min = x

    h = high(x)
    l = low(x)
    delete(V.cluster[h], l)

    if V.cluster[h] is empty:
        delete(V.summary, h)
        release V.cluster[h]

    if x == V.max:
        if V.summary is empty:
            V.max = V.min
        else:
            last = V.summary.max
            V.max = index(last, V.cluster[last].max)
~~~

In the pseudocode, `x` is replaced by the smallest key fetched from the cluster when deleting `min`. The algorithm then deletes this replacement key from the cluster because it has been promoted to the current node's `min` field.

Like insert, delete follows only one recursive path in `cluster` or `summary` at each level. Therefore, time is O(log log U).

Specifically, if the cluster still has elements after deletion, only the cluster delete recurses further. If the cluster just became empty, the cluster call terminates at the single-key base case and removing the index from `summary` is the sole remaining recursive call at that level.

## 11. Why Store `min` and `max` Separately?

Keeping `min` separate serves two roles:

- Returning minimum in O(1), without searching for the first cluster.
- When successor/predecessor steps outside a cluster's range, the node's `min` or `max` provides the boundary answer.

It also makes the u=2 base case very concise. A node can represent zero, one, or both elements using just `min`/`max`.

`max` is cached to return maximum in O(1) and handle cases where no subsequent cluster exists. In the classical implementation, `min` is excluded from clusters; `max` typically remains stored in a cluster unless it equals `min`. When `max` is deleted, we can look up the `max` of the last cluster in `summary`.

Without caching these fields, the algorithm could still find min/max by descending through `summary` and `clusters`, but boundary queries and update steps would become more complex.

## 12. Time Complexity Analysis

Each vEB call operates on a universe u. It performs O(1) work at the current node and makes at most one recursive call into a cluster or summary of universe size roughly \(\sqrt{u}\).

Hence:

\[
T(u)=T(\sqrt{u})+O(1).
\]

After t steps:

\[
u_t=u^{1/2^t}.
\]

Stopping when \(u_t\le2\) gives \(O(\log\log u)\) levels. Therefore:

| Operation | Time |
|---|---:|
| Minimum | O(1) |
| Maximum | O(1) |
| Membership | O(log log U) |
| Successor | O(log log U) |
| Predecessor | O(log log U) |
| Insert | O(log log U) |
| Delete | O(log log U) |

These bounds apply to a standard vEB tree over a power-of-two universe with O(1) indexed cluster access. If sparse clusters are stored in a hash map, add the expected hash map lookup cost.

### Comparing in Terms of w

Since U=\(2^w\), \(\log\log U=\log w\). For w=32, the tree has only about 5 recursion levels; for w=64, about 6 levels. Few levels do not imply small memory: the number of potential clusters and nodes still scales with U.

## 13. Memory Analysis

In the classical implementation, each node has one `summary` and up to \(\sqrt{u}\) child clusters, each managing universe \(\sqrt{u}\). Let S(u) be the memory slots required for the full structure:

\[
S(u)\le \sqrt{u}\,S(\sqrt{u})+S(\sqrt{u})+O(\sqrt{u}).
\]

For power-of-two U, the solution to this recurrence is O(U). Thus a standard vEB tree has:

\[
Space=O(U).
\]

This is its biggest limitation. If a universe has \(2^{32}\) keys yet stores only a few thousand elements, allocating across the entire universe can consume far too much memory. Variants that lazily allocate clusters or use sparse tables reduce practical memory on small datasets, though their overhead and bounds require separate analysis.

### Comparing by Element Count n

- vEB tree: O(U) space.
- x-fast trie: O(nw) space because each key has at most w prefixes.
- y-fast trie: O(n) expected space by storing only roughly n/w representatives in an x-fast trie and keeping the rest in buckets.

Therefore, a vEB tree suits moderate U or sufficiently dense universes; a y-fast trie is often more attractive when the universe is huge yet n is small relative to U.

## 14. Worked Example: Finding Predecessor and Successor

Given universe U=16 and set:

\[
S=\{1,4,7,11,14\}.
\]

We have w=4, `lowerSize=4`, and `upperSize=4`. Cluster partition:

| Cluster | Key Range | Present Keys |
|---:|---|---|
| 0 | 0..3 | empty (1 is held at root `min`) |
| 1 | 4..7 | 4, 7 |
| 2 | 8..11 | 11 |
| 3 | 12..15 | 14 |

`summary` contains {1,2,3}; the root node has `min=1` and `max=14`.

Query x=9:

\[
high(9)=\lfloor9/4\rfloor=2,\qquad low(9)=9\bmod4=1.
\]

- In cluster 2, key 11 has low=3, greater than low(x)=1. Thus successor lies in the current cluster and equals 11.
- Cluster 2 has no key smaller than low(x)=1. `summary` finds the non-empty cluster before cluster 2, which is cluster 1. The largest key in cluster 1 is 7, so predecessor equals 7.

Results:

- predecessor(9)=7.
- successor(9)=11.

The query does not sequentially scan 1, 4, 7, 11, 14. It checks only the current cluster and uses `summary` to jump to an adjacent cluster when necessary.

## 15. Comparing vEB Trees with Other Structures

| Structure | Membership | Predecessor/Successor | Insert/Delete | Space |
|---|---:|---:|---:|---:|
| Hash table | O(1) expected | Not directly supported | O(1) expected | O(n) |
| Balanced BST | O(log n) | O(log n) | O(log n) | O(n) |
| Binary trie | O(w) | O(w) | O(w) | O(nw) max |
| X-fast trie | O(log w) expected | O(log w) expected | O(w) expected | O(nw) |
| Y-fast trie | O(log w) expected | O(log w) expected | O(log w) expected/amortized | O(n) expected |
| vEB tree | O(log w) | O(log w) | O(log w) | O(U) |

A vEB tree gives time bounds in terms of key width rather than element count, at the cost of memory scaling with the entire universe. An x-fast trie achieves similar query times using prefix hash tables while using O(nw) space. A y-fast trie combines an x-fast trie with balanced buckets to achieve O(n) expected space.

Balanced BSTs are generally the simple, practical choice when the key universe is not small, or when storing arbitrary keys not restricted to a fixed universe.

## 16. Common Pitfalls

1. **Confusing U with n:** a vEB tree decomposes key universe U, not the stored element count.
2. **Forgetting to map keys via offset:** negative keys or non-zero-based universes must be safely shifted.
3. **Using wrong sizes for high/low:** `high` divides by `lowerSize`; `low` takes modulo `lowerSize`.
4. **Reconstructing keys in the wrong order:** `index(h,l)=h·lowerSize+l`.
5. **Failing to handle odd w:** high and low bit counts can differ by one bit.
6. **Forgetting to update summary:** an empty cluster still marked non-empty breaks predecessor/successor.
7. **Forgetting to add a new cluster to summary:** parent queries will skip the newly inserted key.
8. **Storing `min` inside a cluster like a regular key without adjusting algorithms:** many successor/delete steps rely on `min` being kept separate.
9. **Deleting `min` without promoting the first cluster's `min`:** the node can lose its smallest key or corrupt structure.
10. **Deleting the last cluster without updating `max`:** `maximum` can point to a deleted key.
11. **Failing to handle empty nodes and the u=2 base case:** cluster splitting does not apply at the smallest universe.
12. **Assuming O(log log U) time implies O(log log U) space:** standard vEB trees use O(U) space.
13. **Using vEB for a sparse 64-bit universe without considering memory:** a \(2^{64}\) universe cannot be eagerly expanded.
14. **Skipping offset validation before type conversion:** subtraction or casting may overflow.
15. **Using inclusive successor when strict semantics are required:** query boundary conventions must be consistent.

## 17. Self-Check Exercises

**Question 1.** For universe U=256, what is the key width w?

**Question 2.** For w=6, what are `lowerBits` and `upperBits`? How many clusters are there and how many keys does each cluster hold?

**Question 3.** For U=16 and x=11, compute `high(x)`, `low(x)`, and `index(high, low)`.

**Question 4.** Why must `summary` store the indices of non-empty clusters?

**Question 5.** If the current cluster has no successor larger than `low(x)`, how does `summary` help find the answer?

**Question 6.** Why is `predecessor(9)=7` and `successor(9)=11` for S={1,4,7,11,14}?

**Question 7.** Why does a vEB tree store `min` separately at each node?

**Question 8.** When deleting a node's `min`, which key is promoted to replace it?

**Question 9.** Explain why each recursion level shrinks the universe from u to roughly its square root.

**Question 10.** From the recurrence \(T(u)=T(\sqrt u)+O(1)\), what time bound follows?

**Question 11.** Why does a vEB tree take O(U) space even though each query traverses only O(log log U) levels?

**Question 12.** When might a y-fast trie be more suitable than a vEB tree?

### Answer Key

1. w=8 because \(2^8=256\).
2. `lowerBits=3`, `upperBits=3`; there are 8 clusters, each holding 8 keys.
3. `lowerSize=4`; `high=2`, `low=3`; `index=2·4+3=11`.
4. To quickly locate the next or previous populated cluster without scanning empty clusters.
5. Call `successor(summary, high(x))` to find the next non-empty cluster, then take that cluster's `min`.
6. Cluster 2 contains 11; cluster 1 contains 4 and 7. 11 is the smallest key greater than 9, while 7 is the largest key less than 9.
7. To return minimum in O(1), simplify base cases, and make boundary successor/predecessor lookup easier.
8. The `min` of the first non-empty cluster, combining the cluster index with its internal `min` via `index`.
9. The w bits are split roughly in half between `high` and `low`; each sub-universe has roughly \(2^{w/2}=\sqrt U\) values.
10. O(log log U), equivalent to O(log w).
11. Potential nodes/clusters are allocated across the entire universe; recursion depth describes the path of one operation, not total storage slots.
12. When the universe is huge yet only n sparse keys exist; a y-fast trie uses O(n) expected space instead of O(U).

## Key Takeaways

A vEB tree handles keys in a finite universe \(U=2^w\). Each key splits into `high` and `low`: `high` selects a cluster, `low` selects a position within that cluster. `summary` tracks non-empty clusters; `min` and `max` are cached at every node.

`Successor` searches for a larger element in the current cluster, or uses `summary` to jump to the next cluster and take its `min`. `Predecessor` works symmetrically in reverse. Insert and delete maintain `clusters`, `summary`, `min`, and `max`. Because each recursive step shrinks the universe to roughly its square root, membership, predecessor, successor, insert, and delete take \(O(\log\log U)=O(\log w)\) time; minimum/maximum take O(1).

In return, a standard vEB tree uses O(U) space. When the key universe is very wide yet data is sparse, x-fast tries using O(nw) space and y-fast tries using O(n) expected space are alternatives worth considering.
