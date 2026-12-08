# x-Fast Tries, y-Fast Tries, and Combining Prefixes with Hash Tables

**x-fast tries** and **y-fast tries** are data structures for integer keys in a finite universe, particularly useful when fast **predecessor** or **successor** queries are needed. An x-fast trie stores key prefixes in hash tables grouped by depth. Using the monotonicity of prefixes, it locates the longest matching prefix of a query key via binary search in O(log w) expected hash table lookups, where w is the bit width of keys. In return, each key can contribute up to w prefixes, so space is O(nw). A y-fast trie reduces memory by storing only a sparse set of representatives in the x-fast trie while keeping actual keys inside small buckets backed by balanced search trees; this achieves O(n) expected space while keeping O(log w) expected predecessor/successor time.

This lesson belongs to the **Integer Keys** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while analyzing invariants and time/space costs to choose suitable structures. In this lesson, we progress from binary tries to the prefix hash tables of x-fast tries, examine jump pointers and ordered leaf lists, and combine an x-fast trie with buckets to form a y-fast trie. The Python examples illustrate a static prefix index and bucket partitioning; dynamic updates are explained via algorithms and the invariants to maintain.

## 1. The Predecessor and Successor Problem

Given a set S of distinct integer keys, beyond asking whether a key belongs to the set, many algorithms need the nearest elements in order:

- **Predecessor(x):** the largest key in S strictly less than x.
- **Successor(x):** the smallest key in S strictly greater than x.
- **Minimum:** the smallest key in S.
- **Maximum:** the largest key in S.

Example with S = {3, 8, 14, 21, 27}:

| Query | Result |
| --- | --- |
| predecessor(14) | 8 |
| successor(14) | 21 |
| predecessor(4) | 3 |
| successor(25) | 27 |
| predecessor(3) | None |
| successor(27) | None |

A balanced BST answers predecessor/successor in O(log n), where n is the number of keys. When keys are integers in the universe U = 2^w, x-fast and y-fast tries directly exploit the w bits of keys to achieve O(log w), equivalent to O(log log U), in expectation.

These queries appear in scheduling, interval management, nearest-value lookup, integer data indexing, and algorithms needing the element immediately preceding or following a key.

## 2. Key Universe and w-Bit Representation

Suppose the key universe is:

\[
U=\{0,1,\ldots,2^w-1\}.
\]

Every key has an exact w-bit binary representation, including leading zeros. We call w the key width and U the number of representable values.

Example with w = 4:

| Key | 4-Bit Representation |
| ---: | --- |
| 3 | 0011 |
| 5 | 0101 |
| 10 | 1010 |
| 14 | 1110 |

If keys belong to [L,H], they can be converted to an unsigned universe via an offset:

\[
x'=x-L,\qquad U=H-L+1,\qquad w=\lceil\log_2 U\rceil.
\]

Check that x lies in [L,H] before taking the offset. Encoding must preserve numeric order: if keys can be negative or use a fixed signed representation, choose a consistent transformation so that bit order matches integer order.

In analysis, n is the number of stored keys, while w is the bit width of the universe. These two quantities are distinct: a set may hold only a few hundred keys while keys remain 64 bits wide.

## 3. Binary Trie: A Tree Bit by Bit

A binary trie represents each key as a path from root to leaf. Each level reads one bit:

- Bit 0 follows branch 0.
- Bit 1 follows branch 1.
- After w levels, we reach the leaf representing the key.

Example with w = 3 and set {1, 3, 4, 6}:

~~~text
                    root
                   /    \
                  0      1
                 / \    / \
                0   1  0   1
                |   |  |   |
               ... ... ... ...
                001 011 100 110
                 1   3   4   6
~~~

Keys sharing identical prefixes share a path prefix. The trie needs to create only one node per distinct prefix rather than duplicating shared nodes for each key.

Searching for a key traverses at most w levels, costing O(w). Insertion and deletion must likewise update paths of up to w levels. An x-fast trie retains the trie structure while adding hash tables to test prefix existence quickly at any depth.

## 4. Prefixes and Monotonicity by Depth

For a key x with a w-bit representation, the prefix of length d consists of the first d bits, where 0 <= d <= w. A prefix can be represented as an integer:

\[
prefix_d(x)=x\gg(w-d).
\]

By convention, d = 0 is the empty prefix at the root; d = w is the full key.

Example with x = 13, w = 4, representation `1101`:

| Depth d | Prefix | Value |
| ---: | --- | ---: |
| 0 | Empty | 0 |
| 1 | 1 | 1 |
| 2 | 11 | 3 |
| 3 | 110 | 6 |
| 4 | 1101 | 13 |

If a prefix of length d exists in the trie, then every shorter prefix of it also exists. Conversely, if a prefix of length d does not exist, no key can have any longer prefix starting with that exact bit string.

Therefore, for a query key x, the predicate "the d-bit prefix of x exists" consists of consecutive true values followed by consecutive false values as d increases. This monotonicity enables binary search over depth instead of scanning all w levels sequentially.

## 5. x-Fast Trie Stores Hash Tables by Depth

An x-fast trie maintains one hash table per depth:

\[
T[0],T[1],\ldots,T[w].
\]

`T[d]` stores all prefixes of length d appearing on the path to at least one key in the set. Each key contributes at most one prefix per level.

Example adding key `1101`:

| Table | Stored Prefix |
| --- | --- |
| T[0] | Empty (root) |
| T[1] | 1 |
| T[2] | 11 |
| T[3] | 110 |
| T[4] | 1101 |

If a prefix is already used by another key, it appears only once in the corresponding table. Each hash table entry points to the trie node representing that prefix.

This can be implemented with one hash table per depth or one shared hash table keyed by `(d, prefix)`. Crucially, depth must be part of the identifier: the same numeric value at different bit lengths represents two distinct prefixes.

Looking up a prefix in a hash table takes O(1) expected time. However, checking all w depths sequentially still takes O(w). An x-fast trie uses binary search to cut table lookups down to O(log w).

## 6. Finding the Longest Prefix via Binary Search

For a query key x, define:

\[
P(d)=\text{“prefix}_d(x)\text{ is in }T[d]\text{”}.
\]

If P(d) is true, then P(j) is true for all j < d. If P(d) is false, then P(j) is false for all j > d. Example:

~~~text
Depth:   0  1  2  3  4  5  6  7  8
P(d):    1  1  1  1  0  0  0  0  0
                  ^
          longest existing prefix at d = 3
~~~

Binary search finds the boundary between existing and non-existing levels in O(log w) hash table lookups. Each lookup is O(1) expected, so total expected time is O(log w).

If the deepest level is d = w, the full key x exists. If d < w, the next prefix of x does not exist; x is not a stored key. For predecessor/successor queries, the node at the longest matching prefix reveals which branch is missing and which sibling branch holds the keys closest to x.

## 7. Ordered Leaves and Jump Pointers

To locate predecessor/successor after identifying the longest matching prefix, an x-fast trie typically maintains:

- A doubly linked list of leaves in ascending key order.
- At each internal node, pointers to the minimum leaf and maximum leaf in its subtree.
- These pointers are often called min-leaf/max-leaf or jump pointers.

~~~text
Leaves in key order:

3 <-> 5 <-> 10 <-> 14 <-> 21

Each internal node:
- min_leaf: smallest leaf in the subtree
- max_leaf: largest leaf in the subtree
~~~

The linked list gives the leaf immediately before or after a known leaf in O(1). Min/max leaf pointers allow jumping directly to a subtree's boundary without stepping bit by bit.

When inserting or deleting, min/max pointers and leaf links must be updated alongside the prefix hash tables. Updating only the hash tables while forgetting jump pointers causes predecessor/successor queries to return wrong results or require traversing many nodes.

## 8. Predecessor and Successor Queries in an x-Fast Trie

Suppose x is absent from the trie. Locate the longest matching prefix p of x at depth d < w. The branch for the next bit of x is missing; the opposite branch must exist because node p has at least one key below it.

There are two cases:

1. The next bit of x is 0: branch 0 is missing, branch 1 exists. Every key in branch 1 is greater than x. The minimum leaf of branch 1 is the nearest successor; the predecessor is the leaf immediately before it in the linked list.
2. The next bit of x is 1: branch 1 is missing, branch 0 exists. Every key in branch 0 is less than x. The maximum leaf of branch 0 is the nearest predecessor; the successor is the leaf immediately after it in the linked list.

If x already exists, go directly to leaf x and read predecessor/successor from its two adjacent list links. If x is smaller than the minimum key or larger than the maximum key, one side of the result is None.

Example with S = {2, 5, 9, 14} and query x = 7:

~~~text
2 <-> 5 <-> 9 <-> 14

predecessor(7) = 5
successor(7)   = 9
~~~

Finding the prefix takes O(log w) expected time; taking the opposite branch, min/max leaf, and adjacent leaf takes O(1). Thus predecessor/successor take O(log w) expected time.

## 9. Insertion and Deletion in an x-Fast Trie

When inserting key x:

1. Check that x does not already exist.
2. Create any missing prefix nodes along the path from depth 1 to w.
3. Add each prefix to the hash table at its corresponding depth.
4. Create the leaf for x and splice it into the ordered leaf list.
5. Update min-leaf/max-leaf on path nodes and affected ancestors.

There are at most w prefixes, so hash table and node updates take O(w) expected time.

When deleting key x:

1. Locate leaf x and unlink it from the doubly linked list.
2. Walk backward from the leaf toward the root.
3. Remove the prefix at a depth only when the corresponding node has no remaining keys beneath it.
4. Prune empty nodes and update min-leaf/max-leaf on ancestors.

Deletion also touches at most w levels and takes O(w) expected time. Hash tables must remove only prefixes no longer used by any key; deleting a shared prefix makes remaining keys unreachable.

Core invariants:

- Each present key has exactly one leaf.
- `T[d]` contains the exact set of length-d prefixes of present keys.
- Existence of a prefix implies existence of all shorter prefixes.
- Every internal node has accurate min-leaf/max-leaf pointers.
- The leaf list contains every present key exactly once in ascending order.

## 10. Complexity and Space Limits of an x-Fast Trie

Let n be the number of keys and w be the number of bits per key.

| Operation | Cost |
| --- | --- |
| Membership via leaf table | O(1) expected |
| Longest prefix lookup | O(log w) expected |
| Predecessor/successor | O(log w) expected |
| Insert | O(w) expected |
| Delete | O(w) expected |
| Space | O(nw) |

Each key has at most w prefixes. Thus the number of prefix entries is at most O(nw); leaves and leaf links add only O(n) space.

O(nw) space is a major drawback. With n = 1,000,000 keys and w = 64, there can be tens of millions of prefix entries, before counting hash table, node, and pointer overhead. An x-fast trie fits when predecessor speed is critical and the auxiliary prefix memory is acceptable.

Time bounds are expected because hash table operations take O(1) expected time. If a hash table degrades due to adverse collisions, actual runtimes can be higher.

## 11. Why Was the y-Fast Trie Invented?

A y-fast trie keeps the query speed of an x-fast trie while reducing how many keys enter the prefix tables.

Idea:

- Select a sparse set of representative keys from the dataset.
- Store only the representatives in the x-fast trie.
- Partition all remaining keys into ordered buckets between the representatives.
- Each bucket stores its actual keys in a balanced BST or equivalent ordered structure.

If only about n/w representatives are stored, the number of prefix entries in the x-fast trie is:

\[
O((n/w)\cdot w)=O(n).
\]

The buckets collectively hold O(n) keys, so total expected space is O(n), instead of O(nw) as in an x-fast trie storing every key.

In return, once a query locates the right bucket, it must search inside that bucket. If buckets have expected size O(w), a balanced BST handles this step in O(log w).

## 12. Buckets and Representatives in a y-Fast Trie

One way to picture this is that each bucket holds a contiguous slice of keys in sorted order. In an illustrative model, the representative can be chosen as the largest key of each bucket:

~~~text
X-fast trie stores representatives:

       rep 18             rep 31
          |                  |
          v                  v
Bucket A: 3, 5, 10, 14, 18
Bucket B: 21, 27, 31
~~~

In a typical randomized design, each key is chosen as a representative with probability roughly 1/w. Gaps between representatives follow a geometric distribution, giving an expected bucket size of O(w).

Buckets typically use balanced BSTs to support lookup, insertion, and deletion. The x-fast trie holds only the representatives, locating the bucket that can contain the query key.

Distinguish the illustrative model from dynamic implementations: randomized sampling, handling representative keys, and rebalancing buckets must be designed consistently. You cannot simply omit keys from an x-fast trie without an accompanying bucket structure.

## 13. Predecessor and Successor Queries in a y-Fast Trie

For a query key x:

1. Use the x-fast trie of representatives to find the first representative not smaller than x, or the closest preceding representative.
2. Identify the bucket covering that key interval.
3. Locate x inside the bucket's balanced BST.
4. If the bucket holds a local predecessor/successor, return it.
5. If the query hits a bucket boundary, take the maximum of the preceding bucket or minimum of the following bucket.

The x-fast trie takes O(log w) expected time to find the representative. Since a bucket holds O(w) keys in expectation, its balanced BST searches in O(log w). Total predecessor/successor time remains:

\[
O(\log w)=O(\log\log U)
\]

in expectation, with U = 2^w.

If a static bucket uses a sorted array, binary search also takes O(log w), yet mid-array insert/delete can cost O(w) due to shifting elements. Dynamic y-fast tries typically use balanced search trees to keep update costs logarithmic.

## 14. Insertion, Deletion, and Bucket Rebalancing in a y-Fast Trie

When inserting key x:

1. Use the x-fast trie of representatives to find the relevant bucket.
2. Insert x into that bucket's balanced BST.
3. By the sampling rule, decide whether x becomes a representative.
4. If a bucket splits, create a new bucket and update the corresponding representatives in the x-fast trie.

When deleting:

1. Find the bucket containing x and remove x from its local tree.
2. If x was a representative, update or select a replacement representative.
3. If a bucket becomes too small under the rebalancing rule, merge it with an adjacent bucket or adjust boundaries.
4. Update the x-fast trie if the representative set changed.

Invariants to maintain:

- Buckets partition the key set in order; every key belongs to exactly one bucket.
- Keys inside each bucket are stored in order.
- Representatives in the x-fast trie match bucket boundaries according to the chosen convention.
- Bucket size has expectation O(w) under the sampling mechanism.
- Every representative change is reflected in the x-fast trie.

Exact split/merge details and representative handling depend on the y-fast trie variant. The O(log w) expected guarantee relies on the sampling rule and bucket-size distribution, not on every bucket always holding exactly w keys.

## 15. Complexity of a y-Fast Trie

| Operation | Expected Time |
| --- | --- |
| Membership | O(log w) via representative and bucket |
| Predecessor | O(log w) |
| Successor | O(log w) |
| Insert | O(log w) |
| Delete | O(log w) |
| Space | O(n) |

Because only about n/w keys are stored in the x-fast trie, the prefix count is O(n). The buckets hold n keys and require O(n) space. Thus total expected space is O(n).

Comparison:

| Criterion | x-Fast Trie | y-Fast Trie |
| --- | --- | --- |
| Keys stored in x-fast trie | All n keys | Roughly n/w representatives |
| Number of prefix entries | O(nw) | O(n) expected |
| Bucket structure | Not needed | Balanced BST of expected size O(w) |
| Predecessor/successor | O(log w) expected | O(log w) expected |
| Insert/delete | O(w) expected | O(log w) expected |
| Space | O(nw) | O(n) expected |

## 16. Python Example: Static x-Fast Prefix Index

The code below illustrates the core components of a static prefix index:

- One dict per depth level.
- Each prefix stores the smallest/largest key in its group and the adjacent keys outside the group.
- Binary search over depth to find the longest prefix.
- When the next branch is missing, use the prefix group's boundary info to return predecessor/successor.

This is a static model for learning how prefixes and queries are organized. It does not implement dynamic insert/delete, trie nodes with incrementally updated min/max pointers, or the mutable doubly linked list of a full x-fast trie library.

~~~python
class StaticXFastIndex:
    def __init__(self, keys, width):
        if type(width) is not int or width < 1:
            raise ValueError("width must be an integer >= 1")

        raw = list(keys)
        if any(type(key) is not int for key in raw):
            raise TypeError("Keys must be integers")

        self.width = width
        self.universe_size = 1 << width
        self.keys = sorted(set(raw))

        if any(not 0 <= key < self.universe_size for key in self.keys):
            raise ValueError("Key is outside the representable universe")

        # levels[d][prefix] = (min_key, max_key, before, after)
        self.levels = [{} for _ in range(width + 1)]
        count_keys = len(self.keys)

        for depth in range(width + 1):
            groups = {}

            for index, key in enumerate(self.keys):
                prefix = 0 if depth == 0 else key >> (width - depth)
                if prefix not in groups:
                    groups[prefix] = [index, index]
                else:
                    groups[prefix][1] = index

            for prefix, (first, last) in groups.items():
                self.levels[depth][prefix] = (
                    self.keys[first],
                    self.keys[last],
                    self.keys[first - 1] if first > 0 else None,
                    self.keys[last + 1]
                    if last + 1 < count_keys else None,
                )

    def contains(self, key):
        if type(key) is not int or not 0 <= key < self.universe_size:
            return False
        return key in self.levels[self.width]

    def _longest_prefix_depth(self, key):
        low = 0
        high = self.width

        while low < high:
            depth = (low + high + 1) // 2
            prefix = key >> (self.width - depth)
            if prefix in self.levels[depth]:
                low = depth
            else:
                high = depth - 1

        return low

    def predecessor_successor(self, key):
        if type(key) is not int:
            raise TypeError("Query key must be an integer")
        if not self.keys:
            return None, None
        if key < 0:
            return None, self.keys[0]
        if key >= self.universe_size:
            return self.keys[-1], None

        depth = self._longest_prefix_depth(key)
        prefix = 0 if depth == 0 else key >> (self.width - depth)
        minimum, maximum, before, after = self.levels[depth][prefix]

        # Full w-bit prefix means the key already exists.
        if depth == self.width:
            return before, after

        next_bit = (key >> (self.width - depth - 1)) & 1

        if next_bit == 0:
            # Branch 0 is missing: current group lies completely to the right of key.
            return before, minimum

        # Branch 1 is missing: current group lies completely to the left of key.
        return maximum, after


xfast = StaticXFastIndex([3, 5, 10, 14], width=4)
assert xfast.contains(5)
assert not xfast.contains(6)
assert xfast.predecessor_successor(6) == (5, 10)
assert xfast.predecessor_successor(10) == (5, 14)
assert xfast.predecessor_successor(0) == (None, 3)
assert xfast.predecessor_successor(15) == (14, None)
~~~

With n keys, building the prefix tables takes at most O(nw) entries and O(nw) time after sorting the keys. Each predecessor/successor query performs O(log w) expected dict lookups. The static version uses precomputed group-boundary info to illustrate jumping to adjacent leaves.

## 17. Python Example: Static y-Fast Model with Buckets

We can illustrate how y-fast reduces prefix count by splitting sorted keys into buckets of maximum size w, taking each bucket's last key as its representative, and building an x-fast index over those representatives.

When querying:
- Find the first representative not smaller than the query key.
- Select the corresponding bucket.
- Binary search inside the bucket.
- If the position hits a bucket boundary, read the element from the previous or next bucket.

~~~python
from bisect import bisect_left


class StaticYFastIndex:
    def __init__(self, keys, width):
        if type(width) is not int or width < 1:
            raise ValueError("width must be an integer >= 1")

        raw = list(keys)
        if any(type(key) is not int for key in raw):
            raise TypeError("Keys must be integers")

        universe_size = 1 << width
        self.keys = sorted(set(raw))
        if any(not 0 <= key < universe_size for key in self.keys):
            raise ValueError("Key is outside the representable universe")

        self.width = width
        self.universe_size = universe_size
        self.bucket_size = max(1, width)

        self.buckets = [
            self.keys[i:i + self.bucket_size]
            for i in range(0, len(self.keys), self.bucket_size)
        ]
        self.representatives = [bucket[-1] for bucket in self.buckets]
        self.rep_to_bucket = {
            representative: index
            for index, representative in enumerate(self.representatives)
        }
        self.directory = StaticXFastIndex(self.representatives, width)

    def _bucket_index(self, key):
        if not self.buckets:
            return None

        if key in self.rep_to_bucket:
            return self.rep_to_bucket[key]

        _, next_representative = self.directory.predecessor_successor(key)

        if next_representative is None:
            return len(self.buckets) - 1

        return self.rep_to_bucket[next_representative]

    def contains(self, key):
        if type(key) is not int or not 0 <= key < self.universe_size:
            return False
        if not self.buckets:
            return False
        bucket_index = self._bucket_index(key)
        bucket = self.buckets[bucket_index]
        position = bisect_left(bucket, key)
        return position < len(bucket) and bucket[position] == key

    def predecessor_successor(self, key):
        if type(key) is not int:
            raise TypeError("Query key must be an integer")
        if not self.keys:
            return None, None
        if key < 0:
            return None, self.keys[0]
        if key >= self.universe_size:
            return self.keys[-1], None

        bucket_index = self._bucket_index(key)
        bucket = self.buckets[bucket_index]
        position = bisect_left(bucket, key)

        if position > 0:
            predecessor = bucket[position - 1]
        elif bucket_index > 0:
            predecessor = self.buckets[bucket_index - 1][-1]
        else:
            predecessor = None

        if position < len(bucket):
            successor = bucket[position]
        elif bucket_index + 1 < len(self.buckets):
            successor = self.buckets[bucket_index + 1][0]
        else:
            successor = None

        # If key matches an element exactly, return strict neighbors.
        if position < len(bucket) and bucket[position] == key:
            position += 1
            if position < len(bucket):
                successor = bucket[position]
            elif bucket_index + 1 < len(self.buckets):
                successor = self.buckets[bucket_index + 1][0]
            else:
                successor = None

        return predecessor, successor


yfast = StaticYFastIndex(
    [3, 5, 10, 14, 18, 21, 27, 31],
    width=5,
)
assert yfast.contains(10)
assert not yfast.contains(11)
assert yfast.predecessor_successor(17) == (14, 18)
assert yfast.predecessor_successor(19) == (18, 21)
assert yfast.predecessor_successor(18) == (14, 21)
assert yfast.predecessor_successor(0) == (None, 3)
assert yfast.predecessor_successor(31) == (27, None)

empty_yfast = StaticYFastIndex([], width=4)
assert not empty_yfast.contains(0)
assert empty_yfast.predecessor_successor(0) == (None, None)
~~~

This is a static model using sorted arrays in buckets to clearly demonstrate reducing the representative count. It does not implement random sampling or dynamic insert/delete; a dynamic y-fast trie uses balanced BSTs for buckets and updates representatives when buckets split or merge. In this static model, buckets hold at most w keys, there are O(n/w) representatives, and the prefix index over representatives uses O(n) entries.

## 18. Comparison with Balanced BSTs, van Emde Boas, and Word-RAM Assumptions

| Structure | Predecessor/Successor | Insert/Delete | Space | Notes |
| --- | --- | --- | --- | --- |
| Sorted array | O(log n) | O(n) | O(n) | Good for static sets |
| Balanced BST | O(log n) | O(log n) | O(n) | General-purpose, easy to use |
| x-fast trie | O(log w) expected | O(w) expected | O(nw) | Fast queries, heavy prefix memory |
| y-fast trie | O(log w) expected | O(log w) expected | O(n) expected | Cuts memory via buckets |
| van Emde Boas | O(log w) | O(log w) | O(U) standard version | Can be too costly on wide universes |

A vEB tree also exploits integer key universes to achieve O(log w) for ordered operations, yet the standard version uses O(U) space. x-fast/y-fast shift that trade-off by using prefix hash tables and buckets to depend more on n.

The O(1) expected bounds of hash tables and O(log w) bounds of x-fast/y-fast typically rest on the word-RAM model: a w-bit key fits in one machine word or a constant number of words, bit shifts/masks are O(1), and hash table lookups take O(1) expected time. If w exceeds the machine word size W, constructing or hashing a prefix may take O(ceil(w/W)) time. In that case, include the multi-word key processing cost rather than applying word-RAM bounds verbatim.

## 19. Common Mistakes and How to Verify

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Confusing w with U | Miscalculating depth levels and space | U = 2^w; w is the bit count |
| Using one hash table without distinguishing depth | Two prefixes of different bit lengths collide | Use `T[d]` or composite key `(d, prefix)` |
| Forgetting prefix monotonicity | Unclear why binary search is valid | Prove longer prefix existence implies shorter prefix existence |
| Finding prefix without storing min/max leaf | Cannot jump quickly to predecessor/successor | Maintain jump pointers and the leaf list |
| Failing to update prefixes on insert/delete | Hash tables reflect stale key sets | Update up to w levels |
| Deleting a prefix still used by other keys | Remaining keys become unreachable | Prune a node only when its subtree is empty |
| Using x-fast for large n ignoring O(nw) space | Memory grows sharply | Estimate `n * w` entries before choosing |
| Inserting every key into x-fast inside y-fast | Loses memory savings | Store only representative samples |
| Allowing buckets to grow unbounded | Local queries cease to be O(log w) | Keep buckets at O(w) expected size |
| Mishandling bucket boundaries | Predecessor/successor misses cross-bucket neighbors | Check preceding/following buckets |
| Treating static bucket examples as full dynamic y-fast | Misunderstands update guarantees | Distinguish static demos from dynamic sampling/split/merge |
| Ignoring word size | Underestimates big-integer costs | Count words needed for keys and prefixes |

Tests should cover empty sets, single-key sets, queries outside min/max, queries matching an exact key, queries between two keys, keys sharing long prefixes, deletions causing a prefix to vanish, and bucket splits/merges. On small sets, use a sorted list as an oracle to compare predecessor/successor results after every operation.

## 20. Selection Workflow and Self-Check Questions

When choosing a predecessor structure for integer keys:

1. **Identify the universe:** do keys lie in [0,2^w) or need an offset from [L,H]?
2. **Measure n and w:** account for both actual key count and universe bit width.
3. **Identify queries:** membership only, or frequent predecessor/successor?
4. **Evaluate x-fast:** O(log w) query, O(w) update, and O(nw) expected space.
5. **Evaluate y-fast:** O(log w) query/update and O(n) expected space via O(w)-sized buckets.
6. **Maintain prefixes:** every key must have its required prefixes at every depth.
7. **Maintain leaves:** update min/max leaf pointers and the linked list on set changes.
8. **Maintain buckets:** each key belongs to one bucket; representatives in the x-fast trie must match bucket boundaries.
9. **Check word size:** if keys exceed one machine word, add prefix-building and hashing costs.
10. **Compare baselines:** benchmark against a balanced BST or sorted array on realistic workloads.

### Self-Check Questions

1. How are predecessor and successor defined?
2. Why does an x-fast trie require fixed w-bit key representations?
3. What information does `T[d]` store?
4. Why is prefix existence monotonic with respect to depth?
5. How does binary search over depth reduce table lookups from O(w) to O(log w)?
6. What problem do jump pointers and the leaf list solve?
7. Why does an x-fast trie use O(nw) space?
8. Which components must be updated during insert/delete in an x-fast trie?
9. How does a y-fast trie reduce the number of stored prefixes?
10. Why must y-fast trie buckets have O(w) expected size?
11. How does a predecessor query in a y-fast trie combine the x-fast trie and buckets?
12. Why does a y-fast trie achieve O(n) expected space?
13. When is a balanced BST more suitable than x-fast/y-fast tries?
14. What does the word-RAM model assume about key size and hashing?
15. If w exceeds the machine word size, how does prefix hashing cost change?

**Key Takeaways:** an x-fast trie hashes prefixes at each depth and uses binary search to find the longest matching prefix, supporting predecessor/successor in O(log w) expected time with O(nw) space. A y-fast trie inserts only roughly n/w representatives into the x-fast trie while storing actual keys in balanced-BST buckets of O(w) expected size; this cuts space to O(n) expected while keeping queries and updates at O(log w) expected. With U = 2^w, O(log w) equals O(log log U). These bounds rely on word-RAM assumptions and expected hash table performance, and y-fast tries require maintaining sampling and bucket-rebalancing rules.
