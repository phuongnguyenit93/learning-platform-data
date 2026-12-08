# Wavelet Trees for Symbol Sequences and Frequency Queries

A **wavelet tree** is a static data structure over a sequence of symbols that answers many value-based queries within a subarray without re-sorting that subarray. Given a sequence A of n elements over an alphabet of σ values, a wavelet tree supports counting elements smaller than a threshold, counting the frequency of a symbol in a range, finding the k-th smallest element, and accessing the element at a position in \(O(\log\sigma)\) time.

The idea is to partition the alphabet into two halves at each node. The sequence is stably partitioned into two subsequences: elements belonging to the left half and elements belonging to the right half, preserving their original order of appearance. A bit vector or prefix-rank array records which branch each element went to. Using rank, a position range [l,r) in the parent node maps to two corresponding contiguous ranges in the child nodes.

Wavelet trees are particularly useful when data consists of symbols from a small domain or can be coordinate-compressed: characters, color codes, event types, discrete scores, or numeric values mapped to ranks. The structure is typically built once and then serves many queries. It does not inherently support arbitrary element updates like an ordinary mutable segment tree.

This lesson belongs to the **Compact Representations** chapter of the data structures course. We will build a wavelet tree from stable partitioning and prefix-rank, implement frequency, rank, access, and kth queries, handle sparse alphabets via coordinate compression, and analyze the trade-off between a clear count-array representation and a compact bit-vector representation.

## Learning Objectives

After this lesson, you will be able to:

- Identify sequence length n and alphabet size σ.
- Explain how a wavelet tree partitions the value domain at each level.
- Describe stable partitioning and why element order must be preserved.
- Interpret prefix-rank/bit vectors and map a range [l,r) down to child nodes.
- Answer count-less-than and range frequency queries.
- Compute the rank of a symbol in a prefix or subarray.
- Find the k-th smallest element in a range using quantile queries.
- Access the symbol at a position via a path in the tree.
- Apply coordinate compression when the alphabet is sparse or original values are large.
- Distinguish the memory of a simple prefix-count implementation from a succinct wavelet tree.
- Choose wavelet trees for static workloads and recognize limitations when updates are needed.

## 1. Range Frequency Query Problem

Given the sequence:

\[
A=[5,1,4,1,3,5,2,1].
\]

We may need to answer several questions over a subarray [l,r):

- How many elements are smaller than 3?
- How many times does value 1 appear?
- How many elements lie in the value range [2,5)?
- What is the 3rd smallest element in the range?
- What is the value at position i?

If each query scans the entire range, one query takes O(r−l), up to O(n). With millions of queries on the same sequence, repeated scanning is very expensive.

A wavelet tree preprocesses the sequence into partition levels. Afterward, each query follows a single path through the tree of height O(log σ), instead of scanning element by element.

### Distinguishing Two Types of Intervals

This lesson uses half-open intervals:

- Position interval [l,r) consists of indices l,l+1,...,r−1.
- Value interval [a,b) consists of values a,a+1,...,b−1.

Thus the length of a position range is r−l. The validity condition is:

\[
0\le l\le r\le n.
\]

Using the same half-open convention for both positions and value domains keeps the subtraction of two count-less-than queries clean.

## 2. Alphabet and Value Domain

A wavelet tree typically assumes each element belongs to a small integer domain:

\[
A[i]\in\{0,1,\ldots,\sigma-1\}.
\]

Where:

- n is the number of elements in the sequence.
- σ is the number of possible values, i.e., the alphabet size.
- Tree height is O(log σ).

If values lie in a contiguous range [L,H], they can be shifted to 0..H−L by an offset. If values are sparse or very large, coordinate compression should be used.

For example, consider a sequence of scores:

\[
[100,500,100,900,500].
\]

The distinct values are [100,500,900]. We map:

| Original Value | Compressed Rank |
|---:|---:|
| 100 | 0 |
| 500 | 1 |
| 900 | 2 |

The compressed sequence is [0,1,0,2,1]. The wavelet tree operates on ranks 0..2; when returning a kth result, we map the rank back to the original value.

### Why Does σ Matter, Not Just n?

If a sequence has n=1,000,000 elements but contains only 4 symbols, the tree needs only about log₂4=2 levels. Conversely, if every element is a distinct value, σ can be close to n and the height is O(log n).

Wavelet trees leverage small value domains or compressible alphabets to reduce query cost.

## 3. Recursive Partitioning Idea

At a node managing value range [low,high]:

1. Compute mid=(low+high)//2.
2. Left branch manages [low,mid].
3. Right branch manages [mid+1,high].
4. Elements with x≤mid go left; elements with x>mid go right.
5. Each branch receives its elements in the exact order they appeared in the parent node's sequence.

The last step is called **stable partition**. If the parent node's sequence is [5,1,4,1,3,5,2,1] and the range is 1..5, mid=3:

- Left sequence is [1,1,3,2,1].
- Right sequence is [5,4,5].

The relative order of elements within each branch is preserved. This is what allows a contiguous range in the parent to map to a contiguous range in each child.

~~~text
Parent node sequence:
[5, 1, 4, 1, 3, 5, 2, 1]
       range 1..5, mid=3

Left branch (1..3):  [1, 1, 3, 2, 1]
Right branch (4..5): [5, 4, 5]
~~~

A wavelet tree does not sort the entire sequence by value. It only distributes elements into branches by value range while keeping original order within each branch.

## 4. Bit Vector and Prefix-Rank at a Node

At a node with midpoint mid, create one bit per element in the node's sequence:

- Bit 0 if the element goes to the left branch.
- Bit 1 if the element goes to the right branch.

For [5,1,4,1,3,5,2,1] and mid=3:

~~~text
Value:         5  1  4  1  3  5  2  1
Branch:        1  0  1  0  0  1  0  0
Bitvector B:   1  0  1  0  0  1  0  0
~~~

Define:

\[
rank_0(B,i)=\text{number of 0 bits in }B[0:i),
\]

\[
rank_1(B,i)=\text{number of 1 bits in }B[0:i).
\]

For a position range [l,r) at the parent node, the corresponding range in the left branch is:

\[
[rank_0(B,l),rank_0(B,r)).
\]

The corresponding range in the right branch is:

\[
[rank_1(B,l),rank_1(B,r)).
\]

In a clear, readable implementation, instead of storing a bit vector and rank structure, we store a `prefix_left` array:

\[
prefixLeft[i]=rank_0(B,i).
\]

Then:

- left_l=prefixLeft[l].
- left_r=prefixLeft[r].
- right_l=l−left_l.
- right_r=r−left_r.

The `prefix_left` array has length m+1 if the node holds m elements; the first element is 0.

### Range Mapping Example

With bit vector [1,0,1,0,0,1,0,0], consider the range [1,6):

- rank₀(1)=0, rank₀(6)=3, so the left range is [0,3).
- rank₁(1)=1, rank₁(6)=3, so the right range is [1,3).

The original elements at positions 1..5 are [1,4,1,3,5]. After stable partitioning:

- The left branch receives [1,1,3], which is exactly range [0,3).
- The right branch receives [4,5], which is exactly range [1,3).

No rescanning of [l,r) is needed during queries. Two rank values at the endpoints suffice to determine the child ranges.

## 5. Node Structure and Tree Construction

A wavelet tree node can store:

- low, high: value range managed by the node.
- prefix_left: number of elements going left in each prefix of the node's sequence.
- left: child node managing the lower half.
- right: child node managing the upper half.

If low==high, the node is a leaf: all elements in the node share the same value. If a branch has no elements, creating that child node can be skipped.

At an internal node:

1. Initialize prefix_left=[0], left_values=[], right_values=[].
2. Traverse the node's sequence in order.
3. If value≤mid, append to left_values and increment the left counter.
4. If value>mid, append to right_values.
5. After each element, append the current left count to prefix_left.
6. Recursively build non-empty child nodes.

Stable partitioning ensures the order in each subsequence matches the order of appearance in the parent node.

### Number of Levels

Each step divides the value domain roughly in half. When σ is not a power of two, the two child domains may differ by one value, yet the height remains O(log σ). When σ=1, the root itself is a leaf and no partitioning is needed.

## 6. Count-Less-Than Query

Definition:

\[
countLess(l,r,x)=|\{i\mid l\le i<r,\ A[i]<x\}|.
\]

That is, count the elements strictly smaller than x in the position range [l,r).

At a node managing [low,high]:

- If the range is empty or the node does not exist, the result is 0.
- If x≤low, no value in the node is smaller than x; return 0.
- If high<x, every element in the node is smaller than x; return r−l.
- Otherwise, map [l,r) down to the two child nodes using prefix_left.

Let leftCount be the number of elements in the range going left:

\[
leftCount=prefixLeft[r]-prefixLeft[l].
\]

There are two cases:

- If x≤mid+1, every element in the right branch is ≥mid+1≥x; recurse only on the left branch.
- If x>mid+1, every element in the left branch is <x; add leftCount and recurse on the right branch.

Pseudocode:

~~~text
countLess(node, l, r, x):
    if node is empty or l == r:
        return 0
    if x <= node.low:
        return 0
    if node.high < x:
        return r - l

    mid = (node.low + node.high) // 2
    left_l = node.prefixLeft[l]
    left_r = node.prefixLeft[r]
    right_l = l - left_l
    right_r = r - left_r

    if x <= mid + 1:
        return countLess(node.left, left_l, left_r, x)

    left_count = left_r - left_l
    return left_count + countLess(node.right, right_l, right_r, x)
~~~

Each step descends into at most one branch, taking O(log σ) time.

## 7. Value-Range Frequency Query

To count the number of elements in A[l:r] with values in [a,b), subtract two count-less-than queries:

\[
rangeFreq(l,r,a,b)=countLess(l,r,b)-countLess(l,r,a).
\]

Reason: the values smaller than b consist of two parts: those smaller than a and those in [a,b). Subtracting the values smaller than a leaves exactly the range [a,b).

To count occurrences of a single symbol c:

\[
count(c,l,r)=countLess(l,r,c+1)-countLess(l,r,c).
\]

This is the exact frequency query within a range.

### Example

With A=[5,1,4,1,3,5,2,1], consider range [1,7):

\[
A[1:7]=[1,4,1,3,5,2].
\]

Count values in [2,5):

- countLess(1,7,5)=5 because of 1,4,1,3,2.
- countLess(1,7,2)=2 because there are two 1s.
- The difference is 3: the values 4,3,2.

Thus rangeFreq(1,7,2,5)=3.

## 8. Rank and K-th Smallest Queries

**Rank** of symbol c in the prefix ending at position r is the number of times c appears in A[0:r):

\[
rank(c,r)=count(c,0,r).
\]

Rank within range [l,r) is:

\[
rank(c,l,r)=count(c,l,r).
\]

**Kth smallest** (quantile) returns the k-th smallest element in A[l:r), with 0-based k:

- k=0: smallest.
- k=1: second smallest.
- k=r−l−1: largest.

At a node:

1. Compute how many elements in [l,r) go left.
2. If k is less than that count, the answer lies in the left branch.
3. Otherwise, skip all left elements by subtracting leftCount from k and go to the right branch.
4. Continue to a leaf; the leaf's value is the answer.

Pseudocode:

~~~text
kth(node, l, r, k):
    if node.low == node.high:
        return node.low

    left_l = node.prefixLeft[l]
    left_r = node.prefixLeft[r]
    left_count = left_r - left_l

    if k < left_count:
        return kth(node.left, left_l, left_r, k)

    right_l = l - left_l
    right_r = r - left_r
    return kth(node.right, right_l, right_r, k - left_count)
~~~

The `kth` query traverses one root-to-leaf path, taking O(log σ) time. To get the median of a range of length m, call kth with k=(m−1)//2 for the lower median in ascending order.

## 9. Access: Retrieving the Value at a Position

A wavelet tree can also access A[i] without storing the original sequence. At a node:

1. Check whether the bit at position i went to the left or right branch.
2. If left, map i to prefixLeft[i].
3. If right, map i to i−prefixLeft[i].
4. Descend to the corresponding child node.
5. Upon reaching a leaf, the leaf's value is A[i].

With the prefix_left version:

\[
A[i]=access(root,i)
\]

runs in O(log σ) time.

Another API way is calling kth(i,i+1,0), but direct access illustrates more clearly how to trace the bit vector at each level.

## 10. Implementing a Wavelet Tree in Python

The example below uses immutable nodes with `dataclass(frozen=True)` and stores `prefix_left` as a tuple. This clearly demonstrates stable partitioning and rank; it is not yet a bit-packed succinct implementation.

Provided operations:

- `count_less(l,r,x)`: counts values smaller than x in the position range.
- `range_freq(l,r,a,b)`: counts values in [a,b).
- `count_symbol(c,l,r)`: counts occurrences of symbol c.
- `rank(c,end)`: occurrences of c in A[0:end).
- `kth(l,r,k)`: k-th smallest element, with 0-based k.
- `access(i)`: retrieves the value at position i.

The input sequence must contain integers in [0,alphabet_size). For symbols or large values, apply coordinate compression first.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class WaveletNode:
    low: int
    high: int
    prefix_left: tuple
    left: "WaveletNode | None" = None
    right: "WaveletNode | None" = None


class WaveletTree:
    def __init__(self, values, alphabet_size):
        if (
            not isinstance(alphabet_size, int)
            or isinstance(alphabet_size, bool)
            or alphabet_size <= 0
        ):
            raise ValueError("alphabet_size must be a positive integer")

        values = list(values)
        self.n = len(values)
        self.sigma = alphabet_size

        for value in values:
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError("all values must be integers")
            if not 0 <= value < self.sigma:
                raise ValueError("value outside the alphabet")

        self.root = self._build(values, 0, self.sigma - 1)

    def _build(self, values, low, high):
        prefix_left = [0]

        if not values or low == high:
            return WaveletNode(low, high, tuple(prefix_left))

        mid = (low + high) // 2
        left_values = []
        right_values = []

        for value in values:
            if value <= mid:
                left_values.append(value)
            else:
                right_values.append(value)
            prefix_left.append(len(left_values))

        left_node = (
            self._build(left_values, low, mid)
            if left_values else None
        )
        right_node = (
            self._build(right_values, mid + 1, high)
            if right_values else None
        )

        return WaveletNode(
            low, high, tuple(prefix_left), left_node, right_node
        )

    def _check_range(self, left, right):
        if (
            not isinstance(left, int) or isinstance(left, bool)
            or not isinstance(right, int) or isinstance(right, bool)
            or not 0 <= left <= right <= self.n
        ):
            raise ValueError("invalid position range")

    def count_less(self, left, right, x):
        self._check_range(left, right)
        if not isinstance(x, int) or isinstance(x, bool):
            raise TypeError("x must be an integer")
        if not 0 <= x <= self.sigma:
            raise ValueError("x outside [0, alphabet_size]")
        return self._count_less(self.root, left, right, x)

    def _count_less(self, node, left, right, x):
        if node is None or left == right:
            return 0
        if x <= node.low:
            return 0
        if node.high < x:
            return right - left

        mid = (node.low + node.high) // 2
        left_l = node.prefix_left[left]
        left_r = node.prefix_left[right]
        right_l = left - left_l
        right_r = right - left_r

        if x <= mid + 1:
            return self._count_less(
                node.left, left_l, left_r, x
            )

        left_count = left_r - left_l
        return left_count + self._count_less(
            node.right, right_l, right_r, x
        )

    def range_freq(self, left, right, low_value, high_value):
        self._check_range(left, right)
        if (
            not isinstance(low_value, int) or isinstance(low_value, bool)
            or not isinstance(high_value, int) or isinstance(high_value, bool)
            or not 0 <= low_value <= high_value <= self.sigma
        ):
            raise ValueError("invalid value range")

        return (
            self.count_less(left, right, high_value)
            - self.count_less(left, right, low_value)
        )

    def count_symbol(self, symbol, left, right):
        if (
            not isinstance(symbol, int) or isinstance(symbol, bool)
            or not 0 <= symbol < self.sigma
        ):
            raise ValueError("symbol outside the alphabet")
        return self.range_freq(left, right, symbol, symbol + 1)

    def rank(self, symbol, end):
        self._check_range(0, end)
        return self.count_symbol(symbol, 0, end)

    def kth(self, left, right, k):
        self._check_range(left, right)
        if (
            not isinstance(k, int) or isinstance(k, bool)
            or not 0 <= k < right - left
        ):
            raise IndexError("k outside the selected range")
        return self._kth(self.root, left, right, k)

    def _kth(self, node, left, right, k):
        if node.low == node.high:
            return node.low

        left_l = node.prefix_left[left]
        left_r = node.prefix_left[right]
        left_count = left_r - left_l

        if k < left_count:
            return self._kth(node.left, left_l, left_r, k)

        right_l = left - left_l
        right_r = right - left_r
        return self._kth(
            node.right, right_l, right_r, k - left_count
        )

    def access(self, index):
        if (
            not isinstance(index, int) or isinstance(index, bool)
            or not 0 <= index < self.n
        ):
            raise IndexError("index out of range")
        return self._access(self.root, index)

    def _access(self, node, index):
        if node.low == node.high:
            return node.low

        left_l = node.prefix_left[index]
        left_count = node.prefix_left[index + 1] - left_l
        if left_count == 1:
            return self._access(node.left, left_l)

        right_index = index - left_l
        return self._access(node.right, right_index)


sequence = [5, 1, 4, 1, 3, 5, 2, 1]
wt = WaveletTree(sequence, alphabet_size=6)

assert wt.count_less(1, 7, 5) == 5
assert wt.count_less(1, 7, 2) == 2
assert wt.range_freq(1, 7, 2, 5) == 3
assert wt.count_symbol(1, 0, 8) == 3
assert wt.rank(1, 4) == 2

assert wt.kth(1, 7, 0) == 1
assert wt.kth(1, 7, 2) == 2
assert wt.kth(1, 7, 5) == 5

assert wt.access(0) == 5
assert wt.access(3) == 1
assert wt.access(7) == 1
~~~

### Reading the Code by Invariants

- `prefix_left[i]` is the number of elements in the prefix of the first i elements routed to the left branch.
- Stable partitioning preserves order within each branch.
- `_count_less` recurses into only one branch at each level; the entire left branch is added when the threshold lies to the right.
- `_kth` compares k against the count of elements going left to decide the branch.
- `_access` uses the difference of two consecutive prefix entries to determine whether the element at the current position went left or right.
- `root` does not change after building; this structure serves static queries.

Because nodes are frozen and `prefix_left` is a tuple, navigation data cannot be mutated after the tree is built.

## 11. Coordinate Compression for Symbols or Large Values

If inputs do not lie in 0..σ−1, compress distinct values into contiguous ranks.

Example:

~~~python
original = ["pear", "apple", "pear", "orange", "apple"]

alphabet = sorted(set(original))
to_rank = {value: index for index, value in enumerate(alphabet)}
encoded = [to_rank[value] for value in original]

wt = WaveletTree(encoded, alphabet_size=len(alphabet))

# 3rd smallest element (k=2) in the whole sequence, in lexicographical order:
rank_value = wt.kth(0, len(encoded), 2)
original_value = alphabet[rank_value]
assert original_value == "orange"
~~~

Coordinate compression preserves the relative order of values, so kth and value-range queries remain meaningful if query bounds are translated to corresponding ranks. However, ranks do not preserve arithmetic distances: two original values 1000 units apart may have consecutive ranks.

To count values in an arithmetic interval [a,b), use binary search on the `alphabet` list to find:

- `left_rank = bisect_left(alphabet, a)`
- `right_rank = bisect_left(alphabet, b)`

Then query `range_freq(l,r,left_rank,right_rank)`.

## 12. Time Complexity

Let n be the number of elements and σ be the alphabet size.

| Operation | Time |
|---|---:|
| Build wavelet tree | O(n log σ) |
| count_less(l,r,x) | O(log σ) |
| range_freq(l,r,a,b) | O(log σ) |
| count_symbol(c,l,r) | O(log σ) |
| rank(c,end) | O(log σ) |
| kth(l,r,k) | O(log σ) |
| access(i) | O(log σ) |

Building processes each element at up to O(log σ) levels. Each query descends into a single branch per level, hence O(log σ).

If σ=1, the tree has only a single leaf and valid queries can be answered in O(1). A unified bound can be written as O(1+log σ).

## 13. Memory: Prefix-Count vs. Succinct Representation

Two representations must be distinguished.

### Readable Prefix-Count Version

Each node stores a prefix integer for every position in the node's sequence. Total entries across one level are O(n); there are O(log σ) levels. Thus there are O(n log σ) prefix integers.

If each integer takes O(log n) bits, the raw bit footprint of the counters can be O(n log σ log n), excluding Python object/list overhead. The code above prioritizes clarity and testability, not a succinct implementation.

### Succinct Bit-Vector Version

Replace the integer prefix array with a bit vector B at each node or level, paired with a rank support structure:

- B occupies m bits for m elements at a node.
- Rank support returns the count of 0/1 bits in a prefix quickly.
- Total bit-vector length across one level is n.
- There are O(log σ) levels.

Therefore, the primary bit vectors take O(n log σ) bits, plus overhead for rank support and node metadata. This is why wavelet trees are regarded as a compact representation structure.

### Memory Comparison

| Representation | Primary Memory |
|---|---:|
| Original sequence | O(n log σ) bits if each value uses log σ bits |
| Integer prefix-count | O(n log σ) integers |
| Succinct wavelet tree | O(n log σ) bits + rank metadata |

The succinct version can reduce memory substantially compared to Python integer lists, though it requires packed bit vectors and efficient rank support.

## 14. Which Problems Suit Wavelet Trees?

Wavelet trees are useful when the sequence changes infrequently and needs many range value-distribution queries:

- Counting the frequency of a symbol in a text range.
- Counting scores falling within an interval over a time window.
- Finding the median or k-th smallest element of a range.
- Answering quantile queries over an event sequence.
- Analyzing sequences of color codes, transaction types, or states compressed to ranks.

Do not choose a wavelet tree if frequent arbitrary element updates are needed without an appropriate dynamic variant. The basic structure is static: after modifying the sequence, it must be rebuilt.

### Comparison with Other Structures

| Structure | Range Frequency Query | K-th in Range | Point Update |
|---|---:|---:|---:|
| Direct scan | O(r−l) | O(m log m) if sorting range | Easy |
| Merge sort tree | O(log² n) | Typically O(log² n log σ) or binary search on value | O(log² n) if updates are designed suitably |
| Persistent frequency segment tree | O(log σ) via difference of two prefix roots | O(log σ) | Build version per prefix |
| Wavelet tree | O(log σ) | O(log σ) | Static; basic version needs rebuild |
| Wavelet matrix | O(log σ) | O(log σ) | Usually static |

Persistent frequency segment trees and wavelet trees can both answer range k-th queries. Persistent frequency trees typically create a root per prefix; wavelet trees store stable partitions of the sequence. The choice depends on query types, storage layout, and versioning requirements.

## 15. Common Pitfalls

1. **Not preserving stable partition:** element order changes, making the [l,r) child mapping wrong.
2. **Confusing rank with value:** rank₀(B,i) counts 0 bits in a prefix, not occurrences of symbol 0 in the original sequence.
3. **Using a prefix array of length m instead of m+1:** prefix[0]=0 is required and prefix[i] corresponds to the first i elements.
4. **Wrong right-branch mapping:** right_l=l−prefixLeft[l], right_r=r−prefixLeft[r].
5. **Wrong bounds on value-range counts:** [a,b) must use countLess(b)−countLess(a).
6. **Confusing 0-based and 1-based kth:** the code uses k=0 for the smallest element.
7. **Not checking k within range:** k must belong to 0..r−l−1.
8. **Not handling σ=1:** the root may be a leaf with no child branch prefixes.
9. **Creating empty child nodes and accessing them as populated:** check for empty mapped ranges or missing children.
10. **Assuming original values are always small:** use coordinate compression when the alphabet is sparse or values are large.
11. **Treating compressed ranks as arithmetic distances:** compression preserves order, not spacing.
12. **Calling the prefix-count version succinct:** integer lists consume much more memory than packed bit vectors.
13. **Expecting in-place updates:** the basic wavelet tree is a static structure.
14. **Confusing range frequency with single-symbol count:** range frequency [a,b) counts multiple values; count_symbol counts only one value.
15. **Inconsistent half-open intervals:** both position [l,r) and value domain [a,b) exclude the right endpoint.

## 16. Self-Check Exercises

**Question 1.** For A=[5,1,4,1,3,5,2,1], what are n and σ if the value domain is 0..5?

**Question 2.** At the node with mid=3, what bit vector does [5,1,4,1,3,5,2,1] produce?

**Question 3.** Why must stable partitioning preserve the original order of appearance within each branch?

**Question 4.** If prefixLeft=[0,0,1,1,2], what range does [1,4) map to in the left branch?

**Question 5.** Write the formula for rangeFreq(l,r,a,b) in terms of countLess.

**Question 6.** For A[1:7]=[1,4,1,3,5,2], how many values belong to [2,5)?

**Question 7.** For a range with m elements, which index k selects the smallest element? Which selects the largest?

**Question 8.** Why does kth only need to descend into one branch at each level?

**Question 9.** With σ=1, how many partition levels does the structure have?

**Question 10.** Why does coordinate compression preserve order but not arithmetic distance?

**Question 11.** How does the memory of a Python-list prefix-count version differ from a succinct wavelet tree?

**Question 12.** Why is a basic wavelet tree unsuitable for frequent arbitrary point updates?

### Suggested Answers

1. n=8; σ=6 if the declared universe is 0..5, even though only 5 distinct values actually appear.
2. [1,0,1,0,0,1,0,0].
3. So that every contiguous range in the parent node maps to a contiguous range in each child node via two rank values at the endpoints.
4. prefixLeft[1]=0 and prefixLeft[4]=2, so the left range is [0,2).
5. countLess(l,r,b)−countLess(l,r,a).
6. 3 values: 4,3,2.
7. k=0 selects the smallest; k=m−1 selects the largest.
8. left_count tells how many elements belong to the left domain; comparing k against that count unambiguously determines the branch containing the target rank.
9. Zero partition levels; the root is a leaf.
10. Values are replaced by their ranks in a sorted list; relative order remains intact while original gaps are discarded.
11. Prefix-count stores O(n log σ) integers; succinct uses roughly O(n log σ) bits for primary bit vectors plus rank metadata.
12. Changing one element can alter partitioning and prefix-ranks across many nodes; the static version has no efficient update mechanism.

## Key Takeaways

A wavelet tree is a static structure for symbol sequences over an alphabet σ. Each node splits the value domain in half and stably partitions the sequence into left/right branches. A bit vector or prefixLeft records how many elements went left in each prefix; via rank, a range [l,r) in the parent maps to two contiguous ranges in the children.

countLess(l,r,x) counts elements smaller than x; rangeFreq(l,r,a,b)=countLess(l,r,b)−countLess(l,r,a). A symbol's rank is its frequency in a prefix, while kth follows a branch based on the left element count. Access traces position bits down to a leaf. These queries run in O(log σ) time after an O(n log σ) build.

The readable prefix-count version stores O(n log σ) integers; a succinct wavelet tree uses packed bit vectors requiring O(n log σ) bits plus rank metadata. When original values are large or sparse, use coordinate compression and map results back to the original alphabet. Basic wavelet trees suit static workloads with many range queries; if frequent updates are needed, consider dynamic variants or batch rebuilds.
