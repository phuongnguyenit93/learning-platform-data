# Bitwise Tries for Integer Keys and Bitwise Queries

Tries are usually introduced as trees storing words and character prefixes. However, replacing the alphabet with the two bits `0` and `1` produces a **binary trie (bitwise trie)**: each level of the tree represents a bit position in an integer key. This structure allows stepping along a number's binary representation, counting keys sharing a bit prefix, and notably answering queries such as finding the key that yields the **maximum or minimum XOR** with a given value.

For example, with 4-bit keys, the number `10` is represented as `1010`. When querying XOR against `0101`, we want to pick a key whose XOR result is as large as possible. Because higher bits carry greater weight than any combination of lower bits, we can greedily choose the opposite bit at each level whenever that branch exists. This property makes bitwise tries useful in XOR problems.

This lesson belongs to the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; it also teaches invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on **bitwise tries for integer keys and bitwise queries**, covering fixed key width, occurrence count management, and XOR queries.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how a binary trie represents an integer key as a path of `0` and `1` bits.
2. Explain why a fixed bit width `W` must be chosen and traversed from most significant to least significant bit.
3. Distinguish an existing bit path from a complete inserted key.
4. Design nodes with `count` to support duplicate keys, deletion, and counting keys within a branch.
5. Implement `insert`, `contains`, `count`, `delete`, and bit-prefix queries.
6. Find the key yielding maximum or minimum XOR with a query value in `O(W)`.
7. Count keys satisfying `(x XOR y) < K` and find the `k`-th smallest XOR element.
8. Analyze `O(W)` time complexity and `O(WN)` worst-case space complexity.
9. Handle negative integers, two's complement representation, and consistent key normalization rules.
10. Recognize applications in maximum XOR pairs, maximum subarray XOR, and queries over number sets.

## 2. What Is a Binary Trie?

A binary trie is a tree with two possible branches at each node:

- Branch `0`: bit at the current position equals `0`.
- Branch `1`: bit at the current position equals `1`.

For `W`-bit keys, every key passes through exactly `W` levels when leading `0` bits are always retained. The root represents the empty prefix; each node at depth `d` represents the `d` highest bits read so far.

Example using width `W=4` storing the numbers `3`, `6`, `9`:

| Decimal | 4-bit Representation |
|---:|---|
| 3 | `0011` |
| 6 | `0110` |
| 9 | `1001` |

Trie:

```text
                         root
                       /      \
                      0        1
                    /   \       \
                   0     1       0
                    \     \       \
                     1     1       0
                      \     \       \
                       1     0       1
                      [3]   [6]     [9]

Paths:
3 = 0 → 0 → 1 → 1
6 = 0 → 1 → 1 → 0
9 = 1 → 0 → 0 → 1
```

The diagram illustrates each key's path; nodes sharing prefixes are shared in an actual trie. Each key is determined by all `W` bits, not merely by an intermediate node.

## 3. Why Must a Fixed Bit Width Be Chosen?

A binary trie typically uses a fixed width `W` for all keys in a single structure. For example:

- `W=8`: represents unsigned integers from `0` to `255`.
- `W=16`: represents `0` to `65,535`.
- `W=32`: represents `0` to `2^32−1`.
- `W=64`: represents `0` to `2^64−1`.

If one number is written `11` and another `0011`, they have the same value yet different bit-string lengths. With fixed-width keys, both are always represented as `0011` when `W=4`.

Benefits:

1. Every key has exactly `W` levels.
2. Bit positions have uniform significance.
3. Comparisons and XOR queries can be processed from bit `W−1` down to bit `0`.
4. Each query's cost is bounded by `O(W)`.

Changing `W` after keys have already been inserted breaks the shared convention. Choose `W` according to the data domain before building the trie; to increase width, convert or rebuild all keys.

## 4. Traversing Bits from High to Low

For an unsigned integer `x`, the bit at position `i` is:

\[
\operatorname{bit}(x,i)=\left\lfloor\frac{x}{2^i}\right\rfloor\bmod 2.
\]

With `W` bits, we examine:

\[
W-1,\ W-2,\ \ldots,\ 1,\ 0.
\]

Higher bits carry larger weights. For instance, in 4-bit numbers:

```text
1000₂ = 8
0111₂ = 7
```

The single highest bit alone has weight `8`, exceeding the sum of all three lower bits `1+2+4=7`. In general:

\[
2^i > 2^i-1=\sum_{j=0}^{i-1}2^j.
\]

Consequently, when optimizing an XOR value, decisions at higher bits outweigh any decisions at all remaining lower bits. This underlies the greedy strategy in max-XOR/min-XOR queries.

## 5. Node Structure and Invariants

A node can store:

```text
BitTrieNode:
    child[0]       // branch with bit 0
    child[1]       // branch with bit 1
    count          // number of keys passing through node, including duplicates
    terminal_count // number of complete keys ending at node
```

With fixed width `W`, all keys end at depth `W`. `terminal_count` indicates how many times that key has been inserted. A boolean `terminal` can be used if duplicate keys are disallowed, though `terminal_count` is more general.

Invariants:

1. Each path from root to depth `W` represents exactly one `W`-bit value.
2. `count(node)` equals the sum of occurrences of all keys in `node`'s subtree.
3. `count(node) = count(child[0]) + count(child[1])` at non-leaf levels, when the node holds only `W`-bit keys.
4. At depth `W`, `count(node) = terminal_count(node)`.
5. A node with `count=0` can be pruned if no remaining keys use it.
6. The existence of an intermediate node does not imply the corresponding key was completely inserted.

`count` is especially useful for duplicate keys: if `5` is inserted three times, count queries must return `3`, and those three copies occupy three positions in XOR order statistics.

## 6. Inserting a W-bit Key

To insert `x`:

1. Verify `x` is an unsigned integer in `[0, 2^W)`.
2. Increment `root.count`.
3. For each bit from high to low, enter branch `0` or `1`; create a new child node if missing.
4. Increment `count` on each visited node.
5. Increment `terminal_count` on the node at depth `W`.

Pseudocode:

```text
INSERT(x):
    node = root
    node.count += 1

    for bit from W-1 down to 0:
        b = (x >> bit) & 1
        if node.child[b] does not exist:
            node.child[b] = new node
        node = node.child[b]
        node.count += 1

    node.terminal_count += 1
```

Each key traverses exactly `W` levels, so:

\[
T_{\mathrm{insert}}=O(W).
\]

If an already present key is inserted, the trie increments counts instead of creating a new path. Memory does not add extra nodes for that copy.

## 7. Exact Key Lookup and Occurrence Counting

To check whether `x` is in the trie:

1. Follow each bit from `W−1` down to `0`.
2. If a branch is missing at any level, the key does not exist.
3. After `W` levels, check `terminal_count > 0`.

Do not return `true` solely because the path exists; a node at depth smaller than `W` represents only a bit prefix.

Pseudocode:

```text
COUNT-EXACT(x):
    node = follow all W bits of x
    if node does not exist:
        return 0
    return node.terminal_count

CONTAINS(x):
    return COUNT-EXACT(x) > 0
```

Complexity is `O(W)`. This query clearly distinguishes:

- `prefix exists`: at least one key starts with those bits.
- `key exists`: all `W` bits have been inserted and `terminal_count` is positive.

## 8. Counting Keys by Bit Prefix

A bit prefix of length `p` identifies a subtree in the trie. For example, with `W=8`, prefix `101` corresponds to all keys whose top three bits are `101`, i.e., the range:

\[
10100000_2 \ \text{to}\ 10111111_2.
\]

After following `p` bits, `node.count` gives the number of keys (including duplicates) in that subtree.

Pseudocode:

```text
COUNT-PREFIX(prefix, p):
    node = root
    for j from 0 to p-1:
        b = bit of prefix at position p-1-j
        node = node.child[b]
        if node does not exist:
            return 0
    return node.count
```

The query takes `O(p)`. Ensure `prefix` is encoded with exactly `p` bits; do not misread low bits or drop leading zeros.

## 9. Deleting a Key and Pruning Empty Nodes

When deleting one occurrence of `x`:

1. Record the path through `W` nodes.
2. If a branch is missing or `terminal_count=0`, return `false`.
3. Decrement `terminal_count` at the leaf.
4. Decrement `count` on the root and every node along the path.
5. Walk backward along the path, removing child nodes whose `count=0`.

Pseudocode:

```text
DELETE(x):
    follow x while recording (parent, bit, child)
    if path is missing or leaf.terminal_count == 0:
        return false

    leaf.terminal_count -= 1
    decrement count on root and every node in path

    for each recorded edge in reverse:
        if child.count == 0:
            remove parent.child[bit]
        else:
            break

    return true
```

Each operation traverses at most `W` levels, so deletion takes `O(W)`. If multiple copies exist, one delete decrements only one copy; paths are pruned only when `count` drops to `0`.

## 10. Maximum XOR Query

Given a query number `x`, find a key `y` in the trie such that:

\[
(x\oplus y)
\]

is maximized. The symbol `⊕` denotes bitwise XOR:

| `x_i` | `y_i` | `(x XOR y)_i` |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

To make the current XOR bit equal `1`, `y`'s bit must be the **opposite** of `x`'s bit.

Greedy algorithm from high bit to low bit:

1. At bit `i`, read `b = bit(x,i)`.
2. Prefer branch `1−b`, because the XOR bit will be `1`.
3. Choose that branch only if it exists and has `count > 0`.
4. Otherwise, fall back to branch `b`, yielding XOR bit `0`.
5. Continue down to the lowest bit.

### Why Is Greedy Correct?

At bit `i`, achieving an XOR bit of `1` contributes `2^i`. All lower bits combined can contribute at most `2^i−1`. Hence no choices at lower bits can compensate for missing a higher `1` bit. Taking the opposite branch whenever available is locally and globally optimal.

Example:

```text
W = 4
Trie contains: 0011 (3), 0110 (6), 1001 (9)
Query:         0101 (5)

Want max XOR:
bit 3: x=0, prefer y=1 → choose 1001
bit 2: x=1, prefer y=0
bit 1: x=0, prefer y=0
bit 0: x=1, prefer y=1

Result: 0101 XOR 1001 = 1100 (12)
```

In the example, if an opposite branch has no keys, the algorithm picks the other branch. Do not check only whether the pointer is non-`None`; when deletion is supported, check `child.count > 0`.

## 11. Minimum XOR Query

To minimize `x XOR y`, we want XOR bits to equal `0` at the highest possible positions. Therefore:

1. Prefer the branch matching `x`'s bit.
2. If that branch does not exist or `count=0`, pick the opposite branch.
3. Continue from high bit to low bit.

For instance, if `x` has high bit `1`, branch `1` gives XOR bit `0`; only when no key exists in that branch must we take branch `0`.

Complexity remains `O(W)`. `min_xor` and `max_xor` use the exact same trie, differing only in which branch is preferred.

## 12. Counting Keys with XOR Less Than K

A stronger query counts keys `y` satisfying:

\[
(x\oplus y)<K.
\]

We traverse bits from high to low, comparing the XOR bit against the corresponding bit of `K`.

At bit `i`:

- If bit `K` is `0`, the XOR bit must be `0` so the prefix does not exceed `K`; follow only the branch with bit `y_i=x_i`.
- If bit `K` is `1`, every key giving XOR bit `0` here is guaranteed smaller than `K`, regardless of trailing bits. Add the entire `count` of branch `y_i=x_i` to the answer; then continue down branch `y_i≠x_i`, where XOR bit is `1` and the prefix still matches `K`.

If the continuation branch does not exist, stop and return the accumulated sum.

```text
COUNT-XOR-LESS(x, K):
    if K <= 0: return 0
    if K >= 2^W: return root.count

    node = root
    answer = 0

    for bit from W-1 down to 0:
        xb = bit(x, bit)
        kb = bit(K, bit)

        if kb == 1:
            same = node.child[xb]
            if same exists:
                answer += same.count
            node = node.child[1-xb]
        else:
            node = node.child[xb]

        if node does not exist:
            break

    return answer
```

Complexity is `O(W)`, independent of key count `N` apart from the counts maintained in nodes.

### Example

With `W=4`, `x=0101`, and `K=1000₂=8`, we count keys whose XOR is less than `8`. Since the highest bit of `K` is `1`, all keys producing high XOR bit `0` are added immediately; only the branch producing high XOR bit `1` needs further inspection at lower bits.

## 13. k-th Smallest XOR Query

If we need the `k`-th smallest XOR value (0-indexed, counting duplicates), we can use `count` to pick branches:

1. At each bit, the branch producing XOR bit `0` always precedes the branch producing XOR bit `1`.
2. Let `same_count` be the number of keys in the branch producing XOR bit `0`.
3. If `k < same_count`, take that branch.
4. Otherwise, subtract `same_count` from `k`, set the current XOR bit to `1`, and take the other branch.

After `W` levels, we have the `k`-th XOR value and the key `y` that produced it. With duplicate keys, copies occupy consecutive positions in order statistics.

Complexity is `O(W)`. Verify `0 ≤ k < root.count`; otherwise, the query is out of range.

## 14. Complete Python Implementation

The following code supports:

- Unsigned keys of fixed `width`.
- Duplicate keys via `count` and `terminal_count`.
- `insert`, `count_exact`, `contains`, `delete`.
- `count_prefix` given a bit string of specified length.
- `max_xor`, `min_xor`.
- `count_xor_less_than` and `kth_xor`.

```python
class _BitTrieNode:
    __slots__ = ("child", "count", "terminal_count")

    def __init__(self):
        self.child = [None, None]
        self.count = 0
        self.terminal_count = 0


class BinaryTrie:
    def __init__(self, width):
        if type(width) is not int or width <= 0:
            raise ValueError("width must be a positive integer")
        self.width = width
        self.limit = 1 << width
        self.root = _BitTrieNode()

    def _check_key(self, value):
        if type(value) is not int:
            raise TypeError("key must be an integer")
        if not 0 <= value < self.limit:
            raise ValueError("key does not fit the configured width")

    def __len__(self):
        return self.root.count

    def insert(self, value):
        self._check_key(value)
        node = self.root
        node.count += 1

        for bit in range(self.width - 1, -1, -1):
            b = (value >> bit) & 1
            if node.child[b] is None:
                node.child[b] = _BitTrieNode()
            node = node.child[b]
            node.count += 1

        node.terminal_count += 1

    def count_exact(self, value):
        self._check_key(value)
        node = self.root
        for bit in range(self.width - 1, -1, -1):
            b = (value >> bit) & 1
            node = node.child[b]
            if node is None:
                return 0
        return node.terminal_count

    def contains(self, value):
        return self.count_exact(value) > 0

    def count_prefix(self, prefix_bits):
        if not isinstance(prefix_bits, str):
            raise TypeError("prefix_bits must be a string")
        if len(prefix_bits) > self.width:
            raise ValueError("prefix is longer than the configured width")
        if any(ch not in "01" for ch in prefix_bits):
            raise ValueError("prefix_bits may contain only 0 and 1")

        node = self.root
        for ch in prefix_bits:
            node = node.child[int(ch)]
            if node is None:
                return 0
        return node.count

    def delete(self, value):
        self._check_key(value)
        node = self.root
        path = []

        for bit in range(self.width - 1, -1, -1):
            b = (value >> bit) & 1
            child = node.child[b]
            if child is None:
                return False
            path.append((node, b, child))
            node = child

        if node.terminal_count == 0:
            return False

        node.terminal_count -= 1
        self.root.count -= 1
        for _, _, child in path:
            child.count -= 1

        for parent, b, child in reversed(path):
            if child.count == 0:
                parent.child[b] = None
            else:
                break
        return True

    def _best_xor(self, value, maximize):
        self._check_key(value)
        if self.root.count == 0:
            raise IndexError("BinaryTrie is empty")

        node = self.root
        xor_value = 0
        partner = 0

        for bit in range(self.width - 1, -1, -1):
            xb = (value >> bit) & 1
            preferred = 1 - xb if maximize else xb
            other = 1 - preferred

            if (node.child[preferred] is not None
                    and node.child[preferred].count > 0):
                chosen = preferred
            else:
                chosen = other

            node = node.child[chosen]
            partner |= chosen << bit
            if chosen != xb:
                xor_value |= 1 << bit

        return xor_value, partner

    def max_xor(self, value):
        return self._best_xor(value, maximize=True)

    def min_xor(self, value):
        return self._best_xor(value, maximize=False)

    def count_xor_less_than(self, value, limit):
        self._check_key(value)
        if type(limit) is not int:
            raise TypeError("limit must be an integer")
        if limit <= 0 or self.root.count == 0:
            return 0
        if limit >= self.limit:
            return self.root.count

        node = self.root
        answer = 0
        for bit in range(self.width - 1, -1, -1):
            xb = (value >> bit) & 1
            kb = (limit >> bit) & 1

            if kb == 1:
                same = node.child[xb]
                if same is not None:
                    answer += same.count
                node = node.child[1 - xb]
            else:
                node = node.child[xb]

            if node is None:
                break
        return answer

    def kth_xor(self, value, k):
        self._check_key(value)
        if type(k) is not int:
            raise TypeError("k must be an integer")
        if not 0 <= k < self.root.count:
            raise IndexError("k is outside the stored XOR results")

        node = self.root
        xor_value = 0
        partner = 0

        for bit in range(self.width - 1, -1, -1):
            xb = (value >> bit) & 1
            same = node.child[xb]
            same_count = 0 if same is None else same.count

            if k < same_count:
                chosen = xb
                node = same
            else:
                k -= same_count
                chosen = 1 - xb
                node = node.child[chosen]
                xor_value |= 1 << bit

            partner |= chosen << bit

        return xor_value, partner
```

The methods `max_xor`, `min_xor`, and `kth_xor` return the pair `(xor_value, partner_key)`. Thus the application learns both the XOR value and which key in the trie produced it.

## 15. Usage Example

```python
trie = BinaryTrie(width=4)
for value in [3, 6, 9, 9]:
    trie.insert(value)

print(trie.count_exact(9))       # 2
print(trie.contains(6))          # True
print(trie.count_prefix("00"))   # 1: only key 0011

print(trie.max_xor(5))            # (12, 9), since 0101 XOR 1001 = 1100
print(trie.min_xor(5))            # (3, 6), since 0101 XOR 0110 = 0011

print(trie.count_xor_less_than(5, 8))
print(trie.kth_xor(5, 0))         # Smallest XOR and the key producing it

trie.delete(9)                    # Remove one copy of 9
print(trie.count_exact(9))       # 1
```

The result of `count_prefix("00")` is the occurrence count of all keys whose top two bits are `00`, including duplicates. In the set above, only key `3 = 0011` belongs to that prefix.

## 16. Max-XOR Pair Query in a Set

A common problem: find two elements `a`, `b` in an array maximizing:

\[
\max_{a\ne b}(a\oplus b).
\]

We scan the array:

1. Insert the first element into the trie.
2. For each subsequent element `x`, query `max_xor(x)` over elements seen so far.
3. Update the answer.
4. Insert `x` so later elements can pair with it.

Pseudocode:

```text
MAX-XOR-PAIR(values, W):
    if length(values) < 2:
        report "no pair"

    trie = empty binary trie of width W
    trie.insert(values[0])
    best = 0

    for x in values[1:]:
        xor_value, partner = trie.max_xor(x)
        best = max(best, xor_value)
        trie.insert(x)

    return best
```

Each element is inserted once and every element after the first runs one `O(W)` query, so:

\[
T=O(NW),\qquad S=O(NW)
\]

in the worst case. If two indices may hold equal values, duplicate values can still form a valid pair since they are two distinct elements in the array.

## 17. Maximum Subarray XOR via Prefix XOR

XOR has the property:

\[
a_l\oplus a_{l+1}\oplus\cdots\oplus a_r
=P_r\oplus P_{l-1},
\]

where `P_i` is the XOR of elements from the start of the array up to position `i`, and `P_{-1}=0`.

Therefore, to find the maximum subarray XOR:

1. Insert initial prefix XOR `0`.
2. Scan each element and update current prefix XOR `p`.
3. Find a previously seen key `q` maximizing `p XOR q`.
4. Update the answer, then insert `p`.

Each query and insert takes `O(W)`, totaling `O(NW)`.

```text
values = [a0, a1, a2, ...]
prefix = 0
trie.insert(0)
best = 0

for value in values:
    prefix = prefix XOR value
    xor_value, partner = trie.max_xor(prefix)
    best = max(best, xor_value)
    trie.insert(prefix)
```

Inserting `0` before the loop is required to cover subarrays starting at the first index.

## 18. Negative Integers and Two's Complement Representation

The basic binary trie in this lesson accepts unsigned keys `0 ≤ x < 2^W`. If the application uses signed integers, a representation convention must be chosen.

### Querying on Two's Complement Bit Patterns

For signed integers in the range:

\[
-2^{W-1}\le x\le 2^{W-1}-1,
\]

we can extract the `W`-bit two's complement pattern:

```python
mask = (1 << W) - 1
unsigned_bits = x & mask
```

Example `W=8`:

| Signed Number | 8-bit Bit Pattern |
|---:|---|
| `5` | `00000101` |
| `-1` | `11111111` |
| `-2` | `11111110` |
| `-128` | `10000000` |

If the goal is XOR over `W`-bit patterns, apply the exact same mask to both stored keys and query values. The XOR result is interpreted as a `W`-bit unsigned integer.

### When Signed Numeric Order Is Needed

Unsigned order of two's complement bit patterns does not match signed integer order: negative numbers have high bit `1` and therefore sit after non-negative numbers under unsigned comparison.

To map ascending signed order to unsigned order, flip the sign bit:

\[
u=(x\ \&\ (2^W-1))\oplus 2^{W-1}.
\]

Apply the exact same transformation to all keys and all query values. Because the same bit is flipped in both operands:

\[
(x\oplus 2^{W-1})\oplus(y\oplus 2^{W-1})=x\oplus y,
\]

the XOR value between two operands is preserved. Still, document explicitly whether the trie stores raw bit patterns or signed-order transformed keys; never mix the two conventions in one structure.

## 19. Time and Space Complexity

Let:

- `W`: fixed bit count per key.
- `N`: total current insertions, including duplicates.
- `U`: number of distinct stored keys.
- `V`: actual number of nodes in the trie.

Each operation follows a path of at most `W` bits:

| Operation | Complexity |
|---|---:|
| Insert | `O(W)` |
| Contains / count exact | `O(W)` |
| Delete | `O(W)` |
| Count prefix of length `p` | `O(p)` |
| Max-XOR / min-XOR | `O(W)` |
| Count XOR less than K | `O(W)` |
| K-th XOR | `O(W)` |

Each distinct key creates at most `W` new nodes:

\[
V\le 1+UW\le 1+NW.
\]

Therefore:

\[
\boxed{S=O(UW)\subseteq O(NW).}
\]

Duplicate keys merely increment `count` and `terminal_count`, creating no extra branches. In practice, node count can be much smaller thanks to shared prefixes.

With fixed `W=32` or `W=64`, each query could be viewed as `O(1)` in `N`, yet keep the `O(W)` notation to reflect dependence on key width.

## 20. Comparison with Hash Tables and Sorting

| Structure | Exact Lookup | Max-XOR with Query | Prefix Bit Count | Memory |
|---|---:|---:|---:|---:|
| Hash table | Average `O(1)` | No general `O(1)` way; may need `O(N)` scan | Not natural | `O(U)` |
| Sorted array | `O(log U)` | Needs auxiliary structure/queries | Range binary search | `O(U)` |
| Binary trie | `O(W)` | `O(W)` | `O(p)` | `O(UW)` worst-case |
| Patricia/binary radix trie | Proportional to inspected bits/compressed nodes | By bit count and edge labels | By prefix | Usually fewer nodes than full trie |

Hash tables excel at membership tests, yet store no bit-prefix structure and thus do not directly support greedy max-XOR queries. Binary tries trade extra memory for bit-by-bit decision making.

## 21. Compressing the Trie: Patricia Tries and Binary Radix Trees

A basic binary trie can create long chains of single-child nodes. If the key set is sparse or keys differ at only a few bit positions, many intermediate nodes carry no new branching information.

A **Patricia trie** (a compressed binary trie) compresses single-branch paths into edges carrying information about distinguishing bit positions or bit slices to compare.

Benefits:

- Reduces node and pointer count.
- Can save considerable memory on sparse data.
- Retains bit-level search capability.

Trade-offs:

- Each edge must store a bit position or bit label.
- Queries must handle compressed bit segments.
- Insert/delete are more complex because edges may need splitting or merging.
- `O(W)` analysis must account for actually inspected bits/labels.

When `W` is small and fixed, a binary trie is usually easier to implement and test. When memory is a bottleneck, a radix/Patricia trie is worth considering.

## 22. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Failing to fix `W` | Keys have differing lengths, bit positions misalign | Pick width before inserting |
| Dropping leading `0` bits | Paths no longer share uniform depth | Always traverse all `W` bits |
| Traversing low-to-high bits for max-XOR | Lower bit choices ruin optimality at higher bits | Traverse MSB to LSB |
| Picking opposite branch without checking count | Enters a branch whose keys were all deleted | Check `child.count > 0` |
| Confusing existing node with existing key | Prefix returned as a complete key | Check terminal count at depth `W` |
| Not storing `count` | Fails on duplicate keys and order-statistics queries | Store `count` on every node |
| Deleting one copy by removing the whole path | Loses remaining copies | Decrement `count` by one and prune only at 0 |
| Not updating ancestor counts on delete | Max-XOR/k-th may pick empty branches | Decrement `count` along the entire path |
| Using signed XOR without clear convention | Results can differ due to sign extension/width | Mask to `W` bits and document interpretation |
| Applying signed transform to keys without transforming queries | Queries follow the wrong branch | Apply the exact same transform to both |
| Thinking max-XOR means finding the largest number | Picks wrong key since objective is XOR, not key value | Be greedy on XOR bits |
| Counting `x XOR y < K` by scanning all keys | Costs `O(NW)` | Use branch counts to add whole subtrees |
| Ignoring multiplicity in k-th XOR | Wrong rank when duplicate keys exist | Use `count` as element count per branch |
| Estimating space solely by key count | Ignores intermediate nodes and pointers | Use the `O(UW)` bound |

## 23. Practice Exercises

**Exercise 1 — Representation.** With `W=5`, what bit path does the number `13` follow?

**Hint:** `13 = 01101₂`, so the path is `0 → 1 → 1 → 0 → 1`.

**Exercise 2 — Prefix.** In a `W=8` trie, what range of numbers does bit prefix `101` describe?

**Hint:** From `10100000₂` to `10111111₂`, i.e., `160..191`.

**Exercise 3 — Terminal.** If the 4-bit path for `0011` exists and `terminal_count=0`, what does `contains(3)` return?

**Hint:** `false`; an existing path alone is not enough to conclude the key was inserted.

**Exercise 4 — Duplicate Keys.** Insert `7` three times then delete `7` once. What is `count_exact(7)`?

**Hint:** Two copies.

**Exercise 5 — Max-XOR.** The trie contains `0011`, `0110`, `1001`; query `0101`. Which key produces the maximum XOR?

**Hint:** `1001`, because `0101 XOR 1001 = 1100₂ = 12`.

**Exercise 6 — Min-XOR.** Same set above and query `0101`, which key produces the minimum XOR?

**Hint:** `0110`, because XOR equals `0011₂ = 3`.

**Exercise 7 — Greedy Proof.** Why can we not pick lower XOR bits first and fix them later?

**Hint:** A high bit `i` has weight `2^i`, exceeding the sum of all lower bits `2^i−1`; higher-bit decisions dominate optimality.

**Exercise 8 — Count XOR.** When `K`'s bit at the current position is `1`, why can the entire branch yielding XOR bit `0` be added?

**Hint:** The XOR prefix is already smaller than `K`'s prefix at the highest differing bit; all lower suffixes keep the result below `K`.

**Exercise 9 — K-th XOR.** When choosing ascending XOR order, why must the branch yielding XOR bit `0` be checked first?

**Hint:** For the same high prefix, a current bit of 0 yields a smaller value than bit 1.

**Exercise 10 — Signed.** In 8-bit two's complement, what is the bit pattern of `-1`?

**Hint:** `11111111`.

**Exercise 11 — Complexity.** There are `U` distinct keys, each `W` bits wide. What is the worst-case space bound?

**Hint:** `O(UW)` nodes, plus one root.

**Exercise 12 — Maximum Subarray XOR.** Why must prefix XOR `0` be inserted before iterating the array?

**Hint:** To allow querying subarrays starting at the first element, since `P_r XOR 0 = P_r`.

## 24. Bitwise Trie Design Checklist

Before implementing, decide:

1. **Width:** how many bits wide are keys and what is the valid value range?
2. **Bit order:** do you traverse from MSB to LSB?
3. **Leading zeros:** do all keys share the same representation length?
4. **Signedness:** store unsigned, raw two's complement, or sign-bit transform?
5. **Duplicates:** are duplicates permitted and is `count` stored?
6. **Terminal:** do depth-`W` nodes distinguish inserted keys?
7. **Delete:** are counts along the whole path decremented properly and pruned at the right time?
8. **XOR objective:** max-XOR or min-XOR; is the preferred branch right?
9. **Empty trie:** do extremum queries raise an error or return an optional result?
10. **Statistical queries:** do count XOR less than K and k-th account for multiplicity?
11. **Memory:** is `O(UW)` acceptable; is Patricia/radix compression needed?
12. **Normalization:** do all keys and queries go through the same mask/transform?
13. **Complexity:** is `O(W)` kept distinct from `O(NW)` total construction?
14. **Applications:** can prefix XOR be used for maximum subarray XOR?

## 25. Summary

**A binary trie stores integer keys via `W`-bit paths, from high bit to low bit.** Each node has two branches `0/1`; `count` tracks how many keys pass through the node, while `terminal_count` distinguishes complete keys and supports duplicates. With fixed width, insert, search, delete, and bitwise queries all traverse at most `W` levels.

In max-XOR queries, at each bit we prefer the branch opposite the query's bit if that branch contains keys. For min-XOR, we prefer the matching bit branch. The property that a high bit outweighs the sum of all lower bits proves this greedy strategy. Storing `count` also enables counting keys with XOR less than `K` or finding the `k`-th smallest XOR in `O(W)`.

Worst-case space is `O(UW)` for `U` distinct keys; duplicate keys only increment `count`. For signed integers, fix the width and standardize two's complement interpretation or sign-bit flipping. **Choosing the right width, bit order, duplicate semantics, and signedness** ensures bitwise queries yield accurate results.
