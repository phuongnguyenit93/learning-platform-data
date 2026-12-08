# Predecessor, Successor, and Minimum Queries Over an Integer Universe

## 1. Query Problems on Integer Keys

Many systems store non-negative integer keys and need to answer order-based queries:

- What is the smallest element currently present?
- What is the largest element?
- Among keys smaller than x, which is the largest?
- Among keys larger than x, which is the smallest?
- Insert or delete a key from the set.

The middle two queries are commonly called **predecessor** and **successor**:

\[
pred(x)=\max\{y\in S\mid y<x\}
\]

\[
succ(x)=\min\{y\in S\mid y>x\}.
\]

If no element satisfies the condition, the result does not exist. In this lesson, predecessor and successor are **strict** queries: even if x is currently in the set, pred(x) is still strictly less than x, and succ(x) is still strictly greater than x.

A balanced search tree can answer these queries in O(log n). However, when keys are integers lying in a known finite universe, we also have information about the **key universe size** to design a faster structure.

Notation:

- U: key universe size.
- Key universe: integers from 0 to U − 1.
- n: number of stored keys, with 0 ≤ n ≤ U.

A **van Emde Boas tree (vEB tree)** exploits the binary representation of keys to support minimum, maximum, predecessor, successor, insert, and delete in O(log log U) time. In return, the full version can use O(U) space.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build a foundation across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to select appropriate structures. This lesson in the **Integer Keys** chapter focuses on order queries over a finite integer universe and choosing structures based on U and n.

After this lesson, you will be able to:

1. Define minimum, maximum, predecessor, and successor.
2. Compare direct addressing, bitsets, balanced BSTs, and van Emde Boas trees.
3. Decompose the key universe into high and low parts.
4. Explain the roles of minimum, maximum, summary, and clusters.
5. Implement the core operations of a vEB tree.
6. Handle non-power-of-two universe sizes U by internal universe padding.
7. Analyze the trade-off between O(log log U) time and O(U) memory.

## 2. Finite Key Universes and Ordering

A data structure for integer keys typically needs to know the valid range. Examples:

| Key Universe | U | Example Application |
| --- | ---: | --- |
| 0 to 255 | 256 | Byte codes |
| 0 to 65,535 | 65,536 | 16-bit IDs |
| 0 to 1,000,000 | 1,000,001 | Finite status codes |
| 0 to 2³² − 1 | 2³² | 32-bit ID space |

Unlike general search trees, a vEB tree relies on keys being integers in a universe that can be decomposed by bits. It does not directly support string keys or arbitrary keys unless they are mapped to integers first.

### 2.1. Set or Multiset?

This lesson builds an **ordered set**:

- A key appears at most once.
- Inserting an existing key does not increase the element count.
- Deleting a nonexistent key does not change the structure.

If an application needs to store multiple records with the same key, store a list of IDs per key or use a separate multiset structure. The vEB tree in this lesson tracks only the presence of integer keys.

### 2.2. Query Conventions

For the set:

~~~text
S = {2, 5, 8, 13, 21}
~~~

| Query | Result | Explanation |
| --- | ---: | --- |
| minimum | 2 | Smallest key |
| maximum | 21 | Largest key |
| predecessor(8) | 5 | Largest key strictly less than 8 |
| successor(8) | 13 | Smallest key strictly greater than 8 |
| predecessor(10) | 8 | 10 does not need to be in the set |
| successor(10) | 13 | 10 does not need to be in the set |
| predecessor(2) | none | 2 is the smallest key |
| successor(21) | none | 21 is the largest key |

Predecessor and successor remain meaningful even when x is not in the set. The requirement is that the result must be strictly less than or strictly greater than x according to the definition.

## 3. Simpler Ways to Answer These Queries

Before using a vEB tree, consider simpler alternatives.

### 3.1. Sorted Array

Store keys in an ascending array:

- Minimum: read the first element, O(1).
- Maximum: read the last element, O(1).
- Predecessor/successor: binary search, O(log n).
- Insert/delete: find position in O(log n), but shift elements in O(n).

Suitable when data rarely changes or is mostly read.

### 3.2. Balanced BST

An AVL or Red-black tree stores keys in order:

- Search, insert, delete: O(log n).
- Minimum/maximum: O(log n), or O(1) if extremum pointers are maintained.
- Predecessor/successor: O(log n).
- Space: O(n).

A balanced BST requires no prior knowledge of U and is usually a strong general-purpose choice.

### 3.3. Direct Addressing and Bitset

For a small universe, use an array or bitset of U positions. Bit i is 1 when key i exists.

- Insert/delete: O(1) operation on a single bit.
- Membership: O(1).
- Minimum/maximum: find the first/last 1-bit.
- Predecessor/successor: scan bits or words containing bits.
- Space: U bits if using a bitset.

Using a w-bit machine word, you can scan word by word and find the lowest/highest nonzero bit. For small universes, this is often a very effective solution.

### 3.4. Why Do We Need a van Emde Boas Tree?

A bitset uses at least O(U) bits, but predecessor/successor may have to scan many words without an index layer. A balanced BST uses O(n) memory, but queries take O(log n). A vEB tree exploits the bit structure of the universe to achieve O(log log U) time, with memory cost depending on the allocation strategy.

## 4. Decomposing the Key Universe into Two Parts

A vEB tree works best when U is a power of two:

\[
U=2^b.
\]

Each key x has b bits. We split the b bits into two groups:

- High part (high): identifies the cluster.
- Low part (low): identifies the position inside the cluster.

Let:

\[
lower=\left\lfloor\frac{b}{2}\right\rfloor,\qquad
upper=b-lower.
\]

Sizes of the two sub-universes:

\[
u_{low}=2^{lower},\qquad
u_{high}=2^{upper}.
\]

The mapping functions:

\[
high(x)=\left\lfloor\frac{x}{u_{low}}\right\rfloor
\]

\[
low(x)=x\bmod u_{low}
\]

\[
index(h,l)=h\cdot u_{low}+l.
\]

A vEB node has:

- A `summary` storing which cluster indices are currently non-empty.
- One cluster for each `high` value.
- Each cluster is a vEB node with universe `u_low`.
- Two fields `min` and `max` storing the extrema of the entire node.

### 4.1. Example with U = 16

U = 16 = 2⁴ so b = 4. Split into 2 high bits and 2 low bits:

~~~text
Key x = 1101₂ = 13

high(x) = 11₂ = 3
low(x)  = 01₂ = 1

index(3, 1) = 3 * 4 + 1 = 13
~~~

The universe is divided into 4 clusters, each with 4 positions:

~~~text
Cluster 0:  0  1  2  3
Cluster 1:  4  5  6  7
Cluster 2:  8  9 10 11
Cluster 3: 12 13 14 15
~~~

Key 13 resides in cluster 3, low position 1. Summary tracks which clusters currently hold at least one key.

## 5. Structure and Invariants of a vEB Node

A node with universe size u stores:

~~~text
VEBNode
  universe_size
  min
  max
  summary
  clusters[]
~~~

In a node with u > 2:

- `min` is the smallest key of the node.
- `max` is the largest key of the node.
- Remaining keys (excluding `min`) are stored in `clusters`.
- `summary` contains the high index of every non-empty cluster.

Important point: **`min` is stored separately and not duplicated inside a cluster**. `max` is also stored separately for fast queries, but if `max` differs from `min`, `max` is still stored inside its cluster as a normal key.

### 5.1. Summary Invariant

For every cluster i:

\[
cluster[i]\text{ is non-empty}
\iff
i\text{ is in }summary.
\]

If a cluster transitions from empty to non-empty, insert i into `summary`. If a cluster becomes empty after deletion, remove i from `summary`.

### 5.2. min/max Invariants

- Empty node: `min = max = None`.
- Node with exactly one key: `min = max`.
- Node with at least two keys: `min < max`.
- Every key stored in the node lies in `[min, max]`.

For u = 2, the node has only two keys 0 and 1; it can be handled directly without `summary` or `clusters`.

### 5.3. Why Store min Separately?

If `min` were also stored in a cluster, recursive operations would be more complex and prone to infinite recursion at base cases. Storing `min` separately allows:

- Returning minimum in O(1).
- When inserting a key smaller than `min`, simply swapping it with `min` and pushing the old `min` down into a cluster.
- When deleting `min`, promoting the next smallest key from the first non-empty cluster.

## 6. Minimum and Maximum Queries

The `min` and `max` fields are stored directly at each node:

\[
minimum(T)=T.min,\qquad maximum(T)=T.max.
\]

Therefore:

- Minimum: O(1).
- Maximum: O(1).

This is an important advantage over general search trees if the application queries extrema frequently.

An empty node returns `None`. Never use 0 as an empty sentinel because 0 is a valid key in the integer universe.

## 7. Successor Query

To find the smallest key greater than x in a node T:

1. If the node is empty, there is no successor.
2. If x < T.min, the successor is T.min.
3. Split x into `high` and `low`.
4. If cluster `high` contains an element greater than `low`, the successor lies in the same cluster.
5. Otherwise, find the next non-empty cluster using `summary.successor(high)`.
6. The result is the minimum element of that next cluster.

### 7.1. Staying Within the Same Cluster

If:

\[
cluster[high(x)].max>low(x),
\]

then the current cluster has a key larger than `low`. We recursively call `successor` within that cluster and reconstruct the key:

\[
index(high(x), successor(cluster[high(x)],low(x))).
\]

### 7.2. Moving to the Next Cluster

If the current cluster has no key larger than `low(x)`, find:

\[
j=successor(summary,high(x)).
\]

If j exists, the successor key is:

\[
index(j,minimum(cluster[j])).
\]

If `summary` has no next cluster, the node has no successor.

### 7.3. Example

With U = 16 and set:

~~~text
S = {1, 3, 4, 8, 11, 13}
~~~

Query `successor(4)`:

- high(4) = 1, low(4) = 0.
- Cluster 1 has key 4, but no key in the same cluster is greater than 4.
- Summary finds the next cluster is 2.
- Minimum of cluster 2 is 8.
- Result: `successor(4) = 8`.

Query `successor(9)`:

- high(9) = 2, low(9) = 1.
- Cluster 2 has keys 8 and 11; there is a key greater than 9 in the same cluster.
- Result is 11.

## 8. Predecessor Query

Predecessor is symmetric to successor:

1. If the node is empty, there is no predecessor.
2. If x > T.max, the predecessor is T.max.
3. Split x into `high` and `low`.
4. If cluster `high` has an element smaller than `low`, find the predecessor in that cluster.
5. Otherwise, find the previous non-empty cluster using `summary.predecessor(high)`.
6. If there is no previous cluster, check the node's `min`.
7. If there is a previous cluster, take the maximum of that cluster.

If:

\[
cluster[high(x)].min<low(x),
\]

the predecessor lies in the same cluster.

Otherwise, find:

\[
j=predecessor(summary,high(x)).
\]

If j exists, the result is:

\[
index(j,maximum(cluster[j])).
\]

If there is no previous cluster, the node's `min` is the predecessor when x > min; if x = min, none exists.

## 9. Inserting a Key

When inserting x into a node:

1. If the node is empty, set `min = max = x`.
2. If x equals `min` or `max`, do nothing.
3. If x < min, swap x with `min`; the old `min` must be pushed down into the clusters.
4. If u > 2, compute `high` and `low`.
5. If cluster `high` is empty, insert `high` into `summary`.
6. Insert `low` into cluster `high`.
7. If x > current max, update `max = x`.

Because `min` is stored separately, when a new key is smaller than `min`, we keep the new key in `min` and move the old `min` into the child structure.

### 9.1. Example

Initially:

~~~text
S = {5, 9, 14}
min = 5
max = 14
~~~

Insert 2:

- 2 is smaller than `min`, so the new `min = 2`.
- The old `min` 5 is inserted into the corresponding cluster.
- `max` remains 14.

The new set is {2, 5, 9, 14}.

## 10. Deleting a Key

Deletion must handle several cases specifically:

- The node has only one key.
- Universe size is 2.
- The key to delete is `min`.
- A cluster becomes empty.
- The key to delete is `max`.

### 10.1. Deleting When the Node Has Only One Key

If `min = max`, deleting that key makes the node empty:

\[
min=max=None.
\]

### 10.2. Deleting min in a Larger Node

When deleting `min`:

1. Get the first non-empty cluster: `i = summary.min`.
2. Get the smallest key in cluster i.
3. Combine i and `low` to form the new key.
4. Set that key as the new `min`.
5. Delete the extracted `low` from cluster i.
6. If cluster i becomes empty, delete i from `summary`.

This promotes the next smallest element from a cluster into the `min` field.

### 10.3. Updating max

If the deleted key was `max`:

- If `summary` is empty after deletion, the new `max` equals `min`.
- If `summary` still has clusters, take the largest-indexed cluster and its maximum to reconstruct the new `max`.

If a key other than `max` is deleted, `max` stays unchanged.

## 11. Base Case U = 2

When the universe has only two keys 0 and 1, no further decomposition is needed:

- Empty node: `min = max = None`.
- One key: `min = max` equal to that key.
- Both keys: `min = 0, max = 1`.

Insert and delete only update two fields. `successor(0)` is 1 if 1 exists; `predecessor(1)` is 0 if 0 exists.

This is the recursion base case. At each decomposition step, child node universe sizes shrink by a square root, so the number of levels is O(log log U).

## 12. Implementing a van Emde Boas Tree in Python

We implement an ordered set over [0, U):

- U is a positive integer supplied by the user.
- The internal universe is padded up to the nearest power of two if necessary.
- Padded keys are not allowed to be inserted or queried through the public API.
- Every node eagerly allocates its `summary` and child `clusters`.
- Minimum and maximum are stored separately; minimum is never duplicated in a cluster.

This version prioritizes algorithmic clarity. Eager allocation keeps the structure and proofs simple, though it limits practical U in Python.

### 12.1. The Node Class

~~~python
class _VEBNode:
    def __init__(self, universe_size):
        if universe_size < 1 or (
            universe_size & (universe_size - 1)
        ) != 0:
            raise ValueError("internal universe_size must be a power of two")

        self.u = universe_size
        self.min = None
        self.max = None

        if self.u <= 2:
            self.lower_bits = 0
            self.lower_size = 1
            self.upper_size = 1
            self.summary = None
            self.clusters = None
            return

        bits = self.u.bit_length() - 1
        self.lower_bits = bits // 2
        upper_bits = bits - self.lower_bits
        self.lower_size = 1 << self.lower_bits
        self.upper_size = 1 << upper_bits

        self.summary = _VEBNode(self.upper_size)
        self.clusters = [
            _VEBNode(self.lower_size)
            for _ in range(self.upper_size)
        ]

    def _high(self, value):
        return value >> self.lower_bits

    def _low(self, value):
        return value & (self.lower_size - 1)

    def _index(self, high, low):
        return (high << self.lower_bits) | low

    def contains(self, value):
        if self.min is None:
            return False
        if value == self.min or value == self.max:
            return True
        if self.u <= 2:
            return False

        high = self._high(value)
        low = self._low(value)
        return self.clusters[high].contains(low)

    def insert(self, value):
        if self.min is None:
            self.min = self.max = value
            return

        if value == self.min or value == self.max:
            return

        if value < self.min:
            value, self.min = self.min, value

        if self.u > 2:
            high = self._high(value)
            low = self._low(value)
            cluster = self.clusters[high]

            if cluster.min is None:
                self.summary.insert(high)
            cluster.insert(low)

        if value > self.max:
            self.max = value

    def minimum(self):
        return self.min

    def maximum(self):
        return self.max

    def successor(self, value):
        if self.min is None:
            return None
        if value < self.min:
            return self.min
        if value >= self.max:
            return None

        if self.u <= 2:
            if value == 0 and self.max == 1:
                return 1
            return None

        high = self._high(value)
        low = self._low(value)
        cluster = self.clusters[high]

        if cluster.max is not None and low < cluster.max:
            offset = cluster.successor(low)
            return self._index(high, offset)

        next_cluster = self.summary.successor(high)
        if next_cluster is None:
            return None

        offset = self.clusters[next_cluster].min
        return self._index(next_cluster, offset)

    def predecessor(self, value):
        if self.min is None:
            return None
        if value <= self.min:
            return None
        if value > self.max:
            return self.max

        if self.u <= 2:
            if value == 1 and self.min == 0:
                return 0
            return None

        high = self._high(value)
        low = self._low(value)
        cluster = self.clusters[high]

        if cluster.min is not None and low > cluster.min:
            offset = cluster.predecessor(low)
            return self._index(high, offset)

        previous_cluster = self.summary.predecessor(high)
        if previous_cluster is None:
            if value > self.min:
                return self.min
            return None

        offset = self.clusters[previous_cluster].max
        return self._index(previous_cluster, offset)

    def delete(self, value):
        if self.min == self.max:
            self.min = self.max = None
            return

        if self.u == 2:
            if value == 0:
                self.min = self.max = 1
            else:
                self.min = self.max = 0
            return

        if value == self.min:
            first_cluster = self.summary.min
            value = self._index(
                first_cluster,
                self.clusters[first_cluster].min,
            )
            self.min = value

        high = self._high(value)
        low = self._low(value)
        cluster = self.clusters[high]
        cluster.delete(low)

        if cluster.min is None:
            self.summary.delete(high)
            if value == self.max:
                if self.summary.max is None:
                    self.max = self.min
                else:
                    last_cluster = self.summary.max
                    self.max = self._index(
                        last_cluster,
                        self.clusters[last_cluster].max,
                    )
        elif value == self.max:
            self.max = self._index(high, cluster.max)

    def validate(self):
        def inspect(node):
            if node.u <= 2:
                if node.min is None:
                    if node.max is not None:
                        raise AssertionError("empty node has max")
                    return []
                if node.min == node.max:
                    if not 0 <= node.min < node.u:
                        raise AssertionError("base key out of range")
                    return [node.min]
                if node.u != 2 or (node.min, node.max) != (0, 1):
                    raise AssertionError("U=2 node has invalid min/max")
                return [0, 1]

            summary_values = inspect(node.summary)
            nonempty_clusters = []
            values = []

            for high, cluster in enumerate(node.clusters):
                low_values = inspect(cluster)
                if low_values:
                    nonempty_clusters.append(high)
                    values.extend(
                        node._index(high, low)
                        for low in low_values
                    )

            if summary_values != nonempty_clusters:
                raise AssertionError("summary does not match clusters")

            if node.min is None:
                if node.max is not None or values:
                    raise AssertionError("empty node has child data")
                return []

            if node.max is None:
                raise AssertionError("node has min but lacks max")

            all_values = [node.min] + values
            if any(value < 0 or value >= node.u for value in all_values):
                raise AssertionError("key outside node universe")
            if min(all_values) != node.min:
                raise AssertionError("min is not the smallest key")
            if max(all_values) != node.max:
                raise AssertionError("max is not the largest key")
            if any(value <= node.min for value in values):
                raise AssertionError("min duplicated inside cluster")
            return sorted(all_values)

        return inspect(self)
~~~

### 12.2. The Public API Class

~~~python
class VanEmdeBoasTree:
    def __init__(self, universe_size):
        if type(universe_size) is not int or universe_size < 1:
            raise ValueError("universe_size must be a positive integer")

        self.universe_size = universe_size
        self.internal_universe = 1 << (universe_size - 1).bit_length()
        self._root = _VEBNode(self.internal_universe)
        self._size = 0

    def _check_key(self, key):
        if type(key) is not int:
            raise TypeError("key must be an integer")
        if not 0 <= key < self.universe_size:
            raise ValueError("key outside [0, U)")

    def __len__(self):
        return self._size

    @property
    def minimum(self):
        return self._root.minimum()

    @property
    def maximum(self):
        return self._root.maximum()

    def contains(self, key):
        self._check_key(key)
        return self._root.contains(key)

    def insert(self, key):
        self._check_key(key)
        if self._root.contains(key):
            return False
        self._root.insert(key)
        self._size += 1
        return True

    def delete(self, key):
        self._check_key(key)
        if not self._root.contains(key):
            return False
        self._root.delete(key)
        self._size -= 1
        return True

    def successor(self, key):
        self._check_key(key)
        return self._root.successor(key)

    def predecessor(self, key):
        self._check_key(key)
        return self._root.predecessor(key)

    def validate(self):
        values = self._root.validate()
        if len(values) != self._size:
            raise AssertionError("size does not match key count")
        if any(
            value < 0 or value >= self.universe_size
            for value in values
        ):
            raise AssertionError("padded key leaked into user universe")
        if len(self) == 0:
            if self.minimum is not None or self.maximum is not None:
                raise AssertionError("empty tree has extrema")
        elif (
            self.minimum != values[0]
            or self.maximum != values[-1]
        ):
            raise AssertionError("public min/max do not match key set")
        return True
~~~

The public class checks key bounds before calling the internal node. Thus, padded positions when U is not a power of two never appear in the user set.

## 13. Usage Example

~~~python
tree = VanEmdeBoasTree(universe_size=16)

for key in [1, 3, 4, 8, 11, 13]:
    assert tree.insert(key) is True

assert len(tree) == 6
assert tree.minimum == 1
assert tree.maximum == 13

assert tree.predecessor(4) == 3
assert tree.successor(4) == 8
assert tree.predecessor(9) == 8
assert tree.successor(9) == 11

# Querying a nonexistent key is still valid.
assert tree.contains(9) is False

# Duplicate insert does not increase size.
assert tree.insert(8) is False
assert len(tree) == 6

# Delete min, max, and an interior key.
assert tree.delete(1) is True
assert tree.delete(13) is True
assert tree.delete(4) is True
assert tree.minimum == 3
assert tree.maximum == 11
assert tree.validate()

# Deleting a nonexistent key leaves the set unchanged.
assert tree.delete(4) is False
assert len(tree) == 3
~~~

### 13.1. Non-Power-of-Two Universe

If U = 10, the public domain is [0, 10). The internal structure is padded to 16, yet keys 10 through 15 remain invalid:

~~~python
small = VanEmdeBoasTree(universe_size=10)
for key in [0, 3, 9]:
    small.insert(key)

assert small.minimum == 0
assert small.maximum == 9
assert small.successor(3) == 9
assert small.predecessor(9) == 3
assert small.validate()

try:
    small.insert(10)
except ValueError:
    pass
else:
    raise AssertionError("key equal to U must be rejected")
~~~

Padding the universe does not alter the user universe definition. It only keeps `high`/`low` bit splits balanced.

For U = 1, the universe contains only key 0 and the root node is the base case:

~~~python
single = VanEmdeBoasTree(universe_size=1)
assert single.minimum is None
assert single.insert(0) is True
assert single.minimum == 0
assert single.maximum == 0
assert single.successor(0) is None
assert single.predecessor(0) is None
assert single.delete(0) is True
assert single.validate()
~~~

## 14. Testing Against an Exact Set Oracle

In testing, a Python `set` serves as a simple oracle to verify every query. We can generate operation sequences and compare results:

~~~python
def check_against_set(universe_size, operations):
    tree = VanEmdeBoasTree(universe_size)
    reference = set()

    for operation, key in operations:
        if operation == "insert":
            expected = key not in reference
            assert tree.insert(key) == expected
            reference.add(key)

        elif operation == "delete":
            expected = key in reference
            assert tree.delete(key) == expected
            reference.discard(key)

        elif operation == "contains":
            assert tree.contains(key) == (key in reference)

        elif operation == "successor":
            candidates = [value for value in reference if value > key]
            expected = min(candidates) if candidates else None
            assert tree.successor(key) == expected

        elif operation == "predecessor":
            candidates = [value for value in reference if value < key]
            expected = max(candidates) if candidates else None
            assert tree.predecessor(key) == expected

        assert tree.minimum == (min(reference) if reference else None)
        assert tree.maximum == (max(reference) if reference else None)
        assert len(tree) == len(reference)
        assert tree.validate()
~~~

The test uses linear scans on a set and is therefore slower than the tested structure; that does not matter because it is only a test oracle. Generate operation sequences covering deleting `min`, deleting `max`, deleting the sole key, re-inserting deleted keys, and boundary predecessor/successor queries.

## 15. Why Is Time O(log log U)?

Each node has universe size u. After decomposition, `summary` and every `cluster` have universe size approximately \(\sqrt{u}\).

The universe sizes across decomposition steps until reaching at most 2:

\[
u,\sqrt{u},u^{1/4},u^{1/8},\ldots
\]

Let \(u=2^b\). The number of levels is the number of times bit count b is halved until one bit remains:

\[
O(\log b)=O(\log\log u).
\]

### 15.1. Why Does an Operation Follow Only One Recursive Branch?

This is a key point in the analysis:

- Insert: if the cluster is empty, inserting the cluster index into `summary` may recurse; the empty cluster itself accepts the low part in O(1). If the cluster is non-empty, `summary` does not need updating and only the cluster insert recurses.
- Delete: if the cluster becomes empty, the deleted cluster held only a single key so deleting it is O(1), while `summary` is updated recursively. If the cluster still holds keys, only the cluster delete recurses.
- Successor: if the answer lies in the same cluster, recurse into the cluster; otherwise, query `summary` for the next cluster.
- Predecessor: symmetric to successor.

Because each level makes at most one non-constant recursive call, we have:

\[
T(u)=T(\sqrt{u})+O(1)=O(\log\log u).
\]

Therefore, with universe size U:

| Operation | Worst-Case Time |
| --- | --- |
| Minimum | O(1) |
| Maximum | O(1) |
| Contains | O(log log U) |
| Insert | O(log log U) |
| Delete | O(log log U) |
| Successor | O(log log U) |
| Predecessor | O(log log U) |

This is the worst-case bound for a standard vEB tree with this universe decomposition; it is not O(log log n). When the set is very sparse yet U is huge, `log log U` still depends on the key universe.

## 16. Space and Initialization Cost

The implementation in this lesson allocates all child clusters at every node. The total number of nodes across the entire structure is O(U), because:

- Each node has a `summary` and child `clusters`.
- The total number of slots across decomposition levels is bounded by a constant multiple of U.
- Each node keeps only constant metadata beyond child links.

Thus:

- Space: O(U).
- Dense initialization time: O(U).
- Updates/queries: O(log log U).

This is the biggest trade-off. If U = 2³², allocating the entire structure in Python is impractical even if n is only a few thousand keys.

### 16.1. Why Can't We Look Only at n?

Suppose there are 1,000 keys:

- If keys lie in [0, 4,096), dense vEB can be a reasonable choice.
- If keys lie in [0, 2³²), n is the same yet the universe is vastly larger; O(U) allocation is unsuitable.

When the universe is wide and the set is sparse, a balanced BST or y-fast trie is usually more practical.

### 16.2. Sparse vEB and y-Fast Trie

Variants exist using lazy allocation so empty clusters are not created upfront. They reduce practical memory for sparse sets, at the cost of more complex node lifecycle and metadata management; do not blindly apply the dense O(U) bound to them without separate analysis.

A **y-fast trie** combines a trie over representatives with small bucket structures to achieve O(log log U) expected time and O(n) space in the standard model. This is worth considering when universe-speed queries are needed without paying O(U) memory.

## 17. Comparing Structures for Predecessor/Successor

| Structure | Minimum/Maximum | Predecessor/Successor | Memory |
| --- | --- | --- | --- |
| Unsorted array | O(n) | O(n) | O(n) |
| Sorted array | O(1) | O(log n) | O(n) |
| Balanced BST | O(log n), or O(1) with extremum pointers | O(log n) | O(n) |
| Bitset/direct addressing | Find bit/word | Scan bits or words; can be accelerated with index layers | O(U) bits |
| Dense vEB | O(1) | O(log log U) | O(U) nodes/metadata |
| Y-fast trie | O(log log U) in standard config | O(log log U) expected | O(n) |

No single structure wins in every scenario:

- Small and dense U: a bitset is very simple and fast.
- General keys or unknown U: balanced BST.
- Finite U small enough to allocate, needing fast predecessor/successor: vEB.
- Huge U with small n: y-fast trie or an appropriate sparse structure.

## 18. Implementation Considerations

### 18.1. Negative Integers

Standard vEB in this lesson accepts only non-negative keys. If the original universe is [L, R], map keys via:

\[
key'=key-L
\]

with universe size \(U=R-L+1\). Check for integer overflow when using fixed-width integer types.

### 18.2. Non-Power-of-Two U

Padding up to the next power of two keeps bit decomposition simple. The API must retain the original U to reject any keys outside [0, U), as the wrapper class does.

### 18.3. Out-of-Universe Queries

In this implementation, predecessor/successor require x to lie in [0, U). If an application wants to query `predecessor(U)` or `successor(-1)`, extend the API contract and handle those boundary cases explicitly instead of feeding out-of-range values into `high`/`low`.

### 18.4. Duplicate Keys

A vEB tree manages a set of keys. Duplicate inserts return `False`; deleting an absent key returns `False`. Omitting duplicate checks in the wrapper could let internal operations break assumptions about separate `min` and `clusters`.

### 18.5. Python and Allocation Limits

Although U = 2³² is mathematically valid, the dense version cannot instantiate billions of Python nodes. Estimate memory before initialization, or use a sparse structure, y-fast trie, or dedicated library.

## 19. Practical Applications

### 19.1. Available ID Management

An ID allocation service over a finite universe needs to find the next free ID or the most recently allocated ID before a threshold. Predecessor/successor helps locate free slots or adjacent elements in order.

### 19.2. Schedules and Discrete Time Slots

If time is mapped to integer slot numbers, a system can find the nearest booked slot before/after a slot, or the smallest available slot. For small U, a bitset may suffice; for fast queries on larger universes, vEB can be considered.

### 19.3. Resource Allocators

A resource pool with finite integer IDs may need the lowest free ID or predecessor/successor to traverse contiguous ID blocks. The chosen structure must weigh utilization density and U scalability.

### 19.4. Integer-Timestamped Events

If timestamps are quantized into integer ticks within a bounded interval, predecessor/successor can locate events before/after a tick. If timestamps are very sparse 64-bit numbers, a balanced BST or y-fast trie is usually more suitable than dense vEB.

## 20. Common Pitfalls

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Treating predecessor/successor as inclusive of x | Returns x itself when x exists | Specify strict vs. inclusive query semantics clearly |
| Failing to check key bounds | Out-of-range cluster indexing | Check 0 ≤ x < U at the API boundary |
| Using 0 as the empty-node sentinel | Cannot store key 0 | Use `None` or a dedicated empty flag |
| Storing `min` in both the node and a cluster | Duplicate keys, broken deletion | Keep `min` separate per the vEB invariant |
| Forgetting to add a cluster to `summary` when empty becomes non-empty | Successor/predecessor skips the cluster | Update `summary` on empty/non-empty transitions |
| Forgetting to remove an emptied cluster from `summary` | `summary` points to an empty cluster | Remove the summary entry after deleting its last key |
| Deleting `min` without promoting the first cluster's `min` | Lost extremum or wrong `min` | Promote the first cluster's `min` to the `min` field |
| Deleting `max` without recomputing it | Wrong `maximum` | Take the last cluster's `max`, or `min` if none remain |
| Mishandling universe size 2 | Infinite recursion or wrong extrema | Use a dedicated base case |
| Splitting bits unevenly with odd bit widths | `high`/`low` do not cover the universe cleanly | Compute `lower_bits` and `upper_bits` separately |
| Assuming O(log log U) is O(log log n) | Misestimates sparse sets | Distinguish universe U from element count n |
| Ignoring O(U) space of the dense version | Exhausts RAM when U is large | Choose bitset, BST, sparse vEB, or y-fast trie |
| Allowing padded keys past padding | Set includes keys outside original universe | Wrapper must enforce the original U |

## 21. Mini Project: Integer Slot Manager

**Context:** A scheduling system divides a day into integer slots from 0 to U − 1. The system needs to mark used slots, find the nearest booked slot before a point, find the next booked slot after a point, and free a slot on cancellation.

### 21.1. Requirements

- Initialize universe U.
- Insert a booked slot.
- Delete a slot on cancellation.
- Return the smallest and largest booked slots.
- Find predecessor/successor of a slot.
- Reject slots outside [0, U).
- Handle duplicate inserts and deleting absent slots.

### 21.2. Invariants

- Each slot appears at most once.
- `min`/`max` of each node match the slots inside that node.
- `min` is stored separately, not inside `clusters`.
- `summary` holds exact indices of non-empty clusters.
- When a cluster becomes empty, it is removed from `summary`.
- Internal keys lie in the padded universe; public keys must lie in the original U.

### 21.3. Test Data

~~~python
slots = VanEmdeBoasTree(universe_size=96)

for slot in [4, 9, 18, 31, 44, 72, 90]:
    slots.insert(slot)

assert slots.minimum == 4
assert slots.maximum == 90
assert slots.predecessor(31) == 18
assert slots.successor(31) == 44

slots.delete(44)
assert slots.successor(31) == 72
assert slots.validate()
~~~

### 21.4. Completion Criteria

The project meets requirements when every query matches a reference set, `min`/`max` stay accurate after inserts/deletes, `summary` stays synchronized with `clusters`, and the report explicitly documents the O(U) space of the dense version.

## 22. Practice Exercises and Hints

### Exercise 1 — Definition of Predecessor

With S = {2, 5, 8, 13}, what is predecessor(8)?

**Hint:** 5.

### Exercise 2 — Definition of Successor

With S = {2, 5, 8, 13}, what is successor(8)?

**Hint:** 13.

### Exercise 3 — Nonexistent Key

With S = {2, 5, 8, 13}, what is successor(6)?

**Hint:** 8.

### Exercise 4 — Extrema

How are the minimum and maximum of an empty set represented in this lesson?

**Hint:** None.

### Exercise 5 — Key Universe

If U = 100, what is the largest valid key?

**Hint:** 99.

### Exercise 6 — Bit Decomposition

With U = 16, how many bits are there and how are `high`/`low` split?

**Hint:** 4 bits: 2 high bits and 2 low bits.

### Exercise 7 — Reconstructing a Key

With `lower_size = 4`, `high = 3`, `low = 1`, what is the index?

**Hint:** 3 × 4 + 1 = 13.

### Exercise 8 — Summary

What information does `summary` store?

**Hint:** The indices of clusters that are currently non-empty.

### Exercise 9 — Separate min

Why is `min` not duplicated inside a cluster?

**Hint:** Keeps extremum queries and insert/delete logic simpler and avoids duplicate keys.

### Exercise 10 — Inserting a New min

If a key smaller than the current `min` is inserted, what happens?

**Hint:** The new key becomes `min`; the old `min` is pushed down into a cluster.

### Exercise 11 — Deleting min

How is the new `min` found after deleting `min`?

**Hint:** Take the `min` of the first non-empty cluster.

### Exercise 12 — Deleting max

If the cluster containing `max` becomes empty, where is the new `max` taken from?

**Hint:** The last cluster remaining in `summary`; if no cluster remains, `max = min`.

### Exercise 13 — Base Universe

With U = 2, what is `successor(0)` when both 0 and 1 are present?

**Hint:** 1.

### Exercise 14 — Depth

Why does a vEB tree have O(log log U) levels?

**Hint:** Each level cuts the universe's bit count roughly in half.

### Exercise 15 — Time

What is the worst-case time complexity of `successor` in a vEB tree?

**Hint:** O(log log U).

### Exercise 16 — Memory

How much memory does a dense vEB tree use?

**Hint:** O(U).

### Exercise 17 — Universe vs. Cardinality

How do U and n differ?

**Hint:** U is the number of possible keys; n is the number of keys currently stored.

### Exercise 18 — Sparse Set of Keys

If U = 2³² yet there are only 100 keys, is dense vEB suitable?

**Hint:** No, because space is O(U); consider a balanced BST or y-fast trie.

### Exercise 19 — Padding

If U = 10, what is the internal universe padded up to?

**Hint:** 16; however, keys 10–15 are still rejected by the API.

### Exercise 20 — Choosing a Structure

When is a bitset a simpler choice than vEB?

**Hint:** When U is small and O(U) bits with fast bit/word operations are acceptable.

## 23. Checklist and Summary

Before selecting or implementing an integer-universe query structure, verify:

1. **Universe:** Is U finite and clearly bounded?
2. **Domain:** Do keys belong to [0, U)?
3. **Semantics:** Are predecessor/successor strict or inclusive?
4. **Duplicates:** Is the structure a set or a multiset?
5. **Decomposition:** Do `high`/`low` reconstruct the exact original key?
6. **Base case:** Are U = 1 and U = 2 handled properly?
7. **Minimum:** Is `min` stored separately and omitted from `clusters`?
8. **Summary:** Does `summary` hold the exact set of non-empty clusters?
9. **Insert:** Does an empty-to-nonempty cluster transition update `summary`?
10. **Delete:** Does a nonempty-to-empty cluster transition remove the cluster from `summary`?
11. **Extrema:** Are `min`/`max` accurate after every update?
12. **Padding:** Are padded keys blocked at the API?
13. **Complexity:** Are you distinguishing O(log log U) from O(log log n)?
14. **Memory:** Is the dense version's O(U) space acceptable?
15. **Alternative:** Would a bitset, balanced BST, or y-fast trie fit better?
16. **Testing:** Have predecessor/successor been checked against an exact set oracle?

### Key Points to Remember

- `predecessor(x)` is the largest key strictly less than x; `successor(x)` is the smallest key strictly greater than x.
- A vEB tree suits integer keys over a finite universe.
- Each node stores `min`/`max`, `summary`, and `clusters`.
- Keys are split into `high` and `low`; `summary` tracks non-empty clusters.
- Minimum is stored separately, not duplicated inside `clusters`.
- Insert/delete must synchronize `summary` whenever a cluster switches between empty and non-empty.
- Minimum and maximum are O(1); predecessor, successor, insert, delete, and contains are O(log log U).
- The dense version uses O(U) memory and O(U) initialization time.
- When U is huge while n is small, consider a balanced BST, sparse variant, or y-fast trie.
- Padding serves only internal decomposition; the API must still reject keys outside the original universe.

**Conclusion:** Predecessor, successor, and extremum queries leverage finite integer key universes to run faster than general-purpose search trees. A van Emde Boas tree splits keys into `high`/`low` parts, uses `summary` to track non-empty clusters, and caches `min`/`max` directly at every node. Because each operation follows only one recursive branch per level, queries and updates achieve O(log log U), while minimum/maximum achieve O(1). The dense implementation trades O(U) space for speed, so the final choice must consider both universe size U and actual key count n.
