# Binary Trie and Traversal Along Key Bits

When keys are integers, we can directly exploit their binary representation instead of comparing whole keys as in a binary search tree. A **binary trie** stores each bit of a key along a branch: bit 0 goes to the left child, and bit 1 goes to the right child. A fixed-width W-bit key corresponds to a path of length W edges from the root to a leaf.

For example, with the 8-bit key `10110010`, the path sequentially takes branches 1, 0, 1, 1, 0, 0, 1, 0. Keys sharing a bit prefix share that prefix's path. This organization supports search, insertion, and deletion in O(W), independent of the number of stored keys; it also provides the foundation for prefix queries and finding the key that maximizes XOR.

This lesson belongs to the **Integer Keys** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity for selecting appropriate structures. This lesson focuses on **binary tries and paths along key bits**, covering fixed-width key representation, tree invariants, core operations, signed integer handling, and cost analysis.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a binary trie represents an integer key as a path of bits.
2. Distinguish a binary trie from a BST and a hash table.
3. Identify the roles of bit width W and bit-traversal order.
4. Describe invariants of nodes, leaves, and subtree key counts.
5. Perform search, insertion, deletion, and pruning of empty branches.
6. Query the number of keys sharing a given bit prefix.
7. Find the minimum key, maximum key, or the key maximizing XOR with a query.
8. Convert signed integers into a bit ordering suitable for comparison.
9. Analyze O(W) time and O(UW) space, where U is the number of distinct keys.
10. Recognize when to use a Patricia trie or an alternative structure.

## 2. From Integers to Bit Strings

A non-negative integer can be represented in binary. For example:

| Decimal | 8-Bit Binary |
|---:|---|
| 3 | 00000011 |
| 16 | 00010000 |
| 42 | 00101010 |
| 178 | 10110010 |

With fixed width W, the unsigned key range is:

\[
0\le x<2^W.
\]

Every key is written using exactly W bits, even if leading zero bits are required. Hence key 3 in an 8-bit universe is `00000011`, not a 2-bit string.

Fixed width is essential. If leading zero bits were omitted, `0011` and `11` would become the same string, even though a system may need to distinguish key width or formatting.

## 3. How Does a Binary Trie Store Keys?

Each node has at most two children:

- Branch 0 represents a current bit of 0.
- Branch 1 represents a current bit of 1.

We read bits from most significant (MSB) to least significant (LSB). With W=4 and keys `0010`, `0011`, `1010`, the trie has the conceptual structure:

```text
                         root
                        /    \
                       0      1
                      /        \
                     0          0
                    / \          \
                   1   1          1
                  /     \          \
                 0       1          0
               [0010]  [0011]     [1010]
```

The diagram omits unbranched nodes for readability. In a full trie, each level corresponds to one bit position; intermediate nodes may have only one child.

Keys `0010` and `0011` share the first three bits `001`. Key `1010` splits from those two keys right at the first bit.

## 4. Fixed-Bit-Order Paths

For key x and width W, the bit at position i (0-indexed from LSB) is extracted by:

\[
bit_i(x)=(x\gg i)\mathbin{\&}1.
\]

When traversing from MSB to LSB, the bit sequence is:

\[
bit_{W-1}(x),bit_{W-2}(x),\ldots,bit_0(x).
\]

Example with W=8 and x=178:

```text
x = 10110010
    ||||||||
    76543210  (bit index)

Path:
root -> 1 -> 0 -> 1 -> 1 -> 0 -> 0 -> 1 -> 0
```

MSB-first order makes the lexicographical order of leaf paths match the unsigned integer order. Traversing branch 0 before branch 1 enumerates keys in ascending order.

## 5. Invariants of a Binary Trie

A fixed-width binary trie maintains these conditions:

1. Every edge is labeled 0 or 1.
2. Each depth level corresponds to exactly one bit position, starting from MSB.
3. A key is marked terminal only at depth W.
4. The path from `root` to a terminal node must concatenate to the exact W-bit representation of the key.
5. A node with no terminal key and no children is empty and can be pruned.
6. If `subtree_keys` is maintained, it equals the number of distinct keys terminating in that subtree, including any key terminating at the node itself.

In a fixed-width trie, every key terminates at the same depth W. A `terminal` flag remains useful for indicating key presence and supporting variants with early-terminating prefixes or variable-length keys.

## 6. How Does a Trie Differ from a BST and a Hash Table?

| Structure | Key Lookup Mechanism | Typical Search | Strengths |
|---|---|---:|---|
| Balanced BST | Compares full keys at each node | O(log U) | Supports ordering, predecessor, and successor |
| Hash table | Hashes full key into a bucket | O(1) expected | Fast membership and exact lookup |
| Binary trie | Follows key bit by bit | O(W) | Cost depends on key width; supports bit prefixes and XOR |
| Patricia trie | Trie compressing single-child paths | O(W) in checked bits | Reduces nodes and pointers along long paths |

U is the number of distinct keys. O(W) is not necessarily faster than O(log U): with 64-bit keys and a small dataset, a balanced BST may take fewer steps. A binary trie is especially useful when W is fixed, bit-level operations are needed, or XOR queries are required.

## 7. Choosing Width W

Width W determines the key range and maximum depth:

\[
0\le x\le 2^W-1.
\]

Examples:

| W | Unsigned Integer Range |
|---:|---|
| 8 | 0 to 255 |
| 16 | 0 to 65,535 |
| 32 | 0 to 4,294,967,295 |
| 64 | 0 to 18,446,744,073,709,551,615 |

If W is too small, some keys cannot be represented. If W is much larger than the data range, paths have extra levels whose leading bits are identical, creating chains of single-child nodes.

In real systems, W usually comes from data types or protocols: `uint32`, `uint64`, IP addresses, or encoded IDs. Never vary W per key without rebuilding the trie or using a consistent encoding rule.

## 8. Searching for a Key

To test key x:

1. Start at `root`.
2. Read bits from MSB to LSB.
3. At each level, follow child 0 or child 1 accordingly.
4. If the required child does not exist, the key is definitely absent.
5. After W steps, return the node's `terminal` status.

Pseudocode:

```text
CONTAINS(x):
    node = root
    for bit_index from W-1 down to 0:
        bit = (x >> bit_index) & 1
        node = node.child[bit]
        if node is NIL:
            return false
    return node.terminal
```

Searching takes O(W) time and O(1) auxiliary space when keeping only the current node.

## 9. Inserting a Key

To insert x:

1. Validate that x fits in W bits.
2. Start from `root`.
3. For each bit from MSB to LSB, create the child node if missing.
4. Follow the corresponding branch.
5. At depth W, mark `terminal`.
6. If the key is new, increment `subtree_keys` along the entire path.

If the trie represents a set, re-inserting an existing key does not increase the distinct key count. If an application needs a multiset, store multiplicity separately rather than relying solely on the `terminal` flag.

Pseudocode:

```text
INSERT(x):
    validate x
    node = root
    path = [root]

    for bit_index from W-1 down to 0:
        bit = (x >> bit_index) & 1
        if node.child[bit] is NIL:
            node.child[bit] = new Node()
        node = node.child[bit]
        append node to path

    if node.terminal:
        return ALREADY_PRESENT

    node.terminal = true
    for each item in path:
        item.subtree_keys += 1
    return INSERTED
```

Insertion takes O(W) time. In the worst case, a new key creates W nodes.

## 10. Deleting a Key and Pruning Branches

Deletion must preserve branches still used by other keys:

1. Follow the key's bit path and record the path.
2. If a branch is missing or the final node is not terminal, return not found.
3. Clear the `terminal` flag on the final node.
4. Decrement `subtree_keys` by one along the path.
5. Walk backward from the leaf toward `root`; unlink any child whose `subtree_keys` reaches 0.
6. Stop upon reaching a node that still holds a key or has another subtree.

For example, keys `1010` and `1011` share the first three bits. Deleting `1010` removes only its leaf; the shared nodes must remain because `1011` still depends on them.

Pseudocode:

```text
DELETE(x):
    locate final node and save path + traversed edges
    if missing or final node is not terminal:
        return NOT_FOUND

    final_node.terminal = false
    decrement subtree_keys on every node in path

    iterate edges in reverse:
        if child.subtree_keys == 0:
            unlink child from parent
        else:
            stop
    return DELETED
```

Deletion takes O(W) time and O(W) auxiliary space to store the path. Without `subtree_keys`, one could still check for terminal nodes in subtrees, but detecting empty branches would take extra time.

## 11. Bit Prefix Queries

A bit prefix describes a region of keys sharing some leading bits. For instance, prefix `101` of length 3 represents all 8-bit keys of the form:

```text
101xxxxx
```

where each `x` can be 0 or 1.

To count keys matching a prefix:

1. Walk from `root` along the prefix bits.
2. If a branch is missing, the count is 0.
3. Upon reaching the prefix node, its `subtree_keys` is the number of keys with that prefix.

For a prefix of length L bits, the query takes O(L). When L=0, `root` represents the entire key set.

A bit prefix is not the same as a decimal string prefix. For example, numbers 12 and 13 share the binary prefix `0000110` at certain widths, yet prefix matching depends on W and bit positions, not decimal digits.

## 12. Finding the Minimum and Maximum Keys

In an MSB-first trie, branch order determines unsigned integer order:

- To find the minimum key, prefer branch 0 at every level if it contains keys.
- If branch 0 has no keys, take branch 1.
- To find the maximum key, do the opposite: prefer branch 1.

If nodes store `subtree_keys`, checking whether a branch holds keys takes O(1). After W levels, we obtain the minimum or maximum key.

Each query takes O(W). If the trie is empty, return no result.

## 13. Finding the Key Maximizing XOR

A signature application of a binary trie is finding a key y in the set such that:

\[
y\oplus x
\]

is maximized, where x is a query key and XOR is applied across W bits.

At each bit position, we want the XOR result bit to be 1. Therefore:

- If the current bit of x is 0, prefer branch 1.
- If the current bit of x is 1, prefer branch 0.
- If the opposite branch has no keys, we are forced to take the matching-bit branch.

We descend greedily from MSB to LSB. A choice at a more significant bit can never be overturned by lower bits, because the value of a higher bit exceeds the sum of all lower bits.

Pseudocode:

```text
MAX_XOR(x):
    node = root
    chosen_key = 0

    for bit_index from W-1 down to 0:
        query_bit = (x >> bit_index) & 1
        preferred = 1 - query_bit

        if node.child[preferred] contains a key:
            chosen_bit = preferred
        else:
            chosen_bit = query_bit

        chosen_key = (chosen_key << 1) | chosen_bit
        node = node.child[chosen_bit]

    return chosen_key, chosen_key XOR x
```

The query takes O(W). If the set is empty, there is no matching key.

## 14. Why Is Greedy XOR Correct?

Consider two XOR results whose first differing bit from MSB is at position j. The result with bit 1 at j is strictly greater than the result with bit 0 at j, regardless of all trailing bits, because:

\[
2^j>\sum_{i=0}^{j-1}2^i=2^j-1.
\]

Hence, at each level, picking the branch that yields XOR bit 1 whenever that branch contains at least one valid key is optimal. After fixing that bit, we proceed to optimize the suffix. Repeating from MSB to LSB produces the maximum XOR value.

## 15. Signed Integers and Bit Ordering

The basic trie in this lesson uses unsigned keys. If raw two's complement representations of negative numbers are inserted directly into the trie, lexicographical bit order does not match signed integer order:

```text
8-bit two's complement:
-128 = 10000000
  -1 = 11111111
   0 = 00000000
 127 = 01111111
```

Under unsigned bit order, negative numbers would follow non-negative numbers. If ascending order by signed value is required, transform keys by flipping the sign bit (XOR with the sign bit):

\[
encoded=(raw\_bits)\oplus 2^{W-1}.
\]

Equivalently for the W-bit signed range:

\[
encoded=x+2^{W-1}.
\]

This mapping transforms the range:

\[
[-2^{W-1},2^{W-1}-1]
\]

into the unsigned range:

\[
[0,2^W-1]
\]

and preserves ascending order. For example, with W=8: -128 becomes `00000000`, -1 becomes `01111111`, 0 becomes `10000000`, and 127 becomes `11111111`.

If you only need to maximize XOR on two's complement bit patterns, flipping the sign bit may be unnecessary; make sure to clarify whether the application wants signed numeric comparisons or raw bit-pattern XOR maximization.

## 16. Python Implementation: Fixed-Width Node and Trie

The example below represents a set of unsigned keys. Each node stores two children, a `terminal` flag, and the count of distinct keys in its subtree. The implementation supports:

- `insert` and `contains`.
- `delete` with pruning of empty branches.
- `count_prefix` by MSB prefix.
- `min_key` and `max_key`.
- `max_xor` returning both the chosen key and the XOR value.
- `iter_keys` iterating over keys in ascending order.

```python
class _TrieNode:
    __slots__ = ("child", "terminal", "subtree_keys")

    def __init__(self):
        self.child = [None, None]
        self.terminal = False
        self.subtree_keys = 0


class BinaryTrie:
    def __init__(self, width):
        if (not isinstance(width, int)
                or isinstance(width, bool)
                or width <= 0):
            raise ValueError("width must be a positive integer")
        self.width = width
        self.root = _TrieNode()

    def __len__(self):
        return self.root.subtree_keys

    def _validate_key(self, key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key must be an integer")
        if not 0 <= key < (1 << self.width):
            raise ValueError("key does not fit the configured width")

    def contains(self, key):
        self._validate_key(key)
        node = self.root

        for bit_index in range(self.width - 1, -1, -1):
            bit = (key >> bit_index) & 1
            node = node.child[bit]
            if node is None:
                return False

        return node.terminal

    def insert(self, key):
        self._validate_key(key)
        node = self.root
        path = [node]

        for bit_index in range(self.width - 1, -1, -1):
            bit = (key >> bit_index) & 1
            if node.child[bit] is None:
                node.child[bit] = _TrieNode()
            node = node.child[bit]
            path.append(node)

        if node.terminal:
            return False

        node.terminal = True
        for item in path:
            item.subtree_keys += 1
        return True

    def delete(self, key):
        self._validate_key(key)
        node = self.root
        path = [node]
        edges = []

        for bit_index in range(self.width - 1, -1, -1):
            bit = (key >> bit_index) & 1
            child = node.child[bit]
            if child is None:
                return False
            edges.append((node, bit, child))
            node = child
            path.append(node)

        if not node.terminal:
            return False

        node.terminal = False
        for item in path:
            item.subtree_keys -= 1

        for parent, bit, child in reversed(edges):
            if child.subtree_keys == 0:
                parent.child[bit] = None
            else:
                break
        return True

    def count_prefix(self, prefix, prefix_length):
        if (not isinstance(prefix_length, int)
                or isinstance(prefix_length, bool)
                or not 0 <= prefix_length <= self.width):
            raise ValueError("invalid prefix length")
        if (not isinstance(prefix, int) or isinstance(prefix, bool)):
            raise TypeError("prefix must be an integer")
        if not 0 <= prefix < (1 << prefix_length):
            raise ValueError("prefix does not fit prefix_length")

        node = self.root
        for bit_index in range(prefix_length - 1, -1, -1):
            bit = (prefix >> bit_index) & 1
            node = node.child[bit]
            if node is None:
                return 0
        return node.subtree_keys

    def _extreme_key(self, prefer_bit):
        if len(self) == 0:
            return None

        node = self.root
        result = 0
        for _ in range(self.width):
            bit = prefer_bit
            if (node.child[bit] is None
                    or node.child[bit].subtree_keys == 0):
                bit = 1 - prefer_bit
            result = (result << 1) | bit
            node = node.child[bit]
        return result

    def min_key(self):
        return self._extreme_key(0)

    def max_key(self):
        return self._extreme_key(1)

    def max_xor(self, query):
        self._validate_key(query)
        if len(self) == 0:
            return None

        node = self.root
        chosen_key = 0
        for bit_index in range(self.width - 1, -1, -1):
            query_bit = (query >> bit_index) & 1
            preferred = 1 - query_bit
            child = node.child[preferred]

            if child is not None and child.subtree_keys > 0:
                chosen_bit = preferred
            else:
                chosen_bit = query_bit

            chosen_key = (chosen_key << 1) | chosen_bit
            node = node.child[chosen_bit]

        return chosen_key, chosen_key ^ query

    def iter_keys(self):
        stack = [(self.root, 0, 0)]
        while stack:
            node, depth, prefix = stack.pop()
            if depth == self.width:
                if node.terminal:
                    yield prefix
                continue

            one = node.child[1]
            zero = node.child[0]
            if one is not None:
                stack.append((one, depth + 1, (prefix << 1) | 1))
            if zero is not None:
                stack.append((zero, depth + 1, prefix << 1))
```

## 17. Usage Example

```python
trie = BinaryTrie(width=8)

trie.insert(0b10110000)
trie.insert(0b10110101)
trie.insert(0b00110000)
trie.insert(0b10110000)  # duplicate key, does not increase count

print(len(trie))
# 3

print(trie.contains(0b10110000))
# True
print(trie.contains(0b10110001))
# False

print(trie.count_prefix(0b101, 3))
# 2

print(trie.min_key(), trie.max_key())
# 48 181

print(trie.max_xor(0b10110010))
# (48, 130)

print(list(trie.iter_keys()))
# [48, 176, 181]

trie.delete(0b10110000)
print(trie.contains(0b10110000))
# False
print(trie.count_prefix(0b101, 3))
# 1
```

In this example, the keys with prefix `101` are 176 and 181. Querying XOR against 178 chooses key 48 because 48 XOR 178 equals 130, larger than XOR with the other two keys.

## 18. Converting Signed Integers

If an application stores W-bit signed integers yet needs the trie to order them by signed value, convert before inserting and reverse after querying:

```python
def encode_signed(value, width):
    if (not isinstance(width, int) or isinstance(width, bool)
            or width <= 0):
        raise ValueError("width must be a positive integer")
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("value must be an integer")
    minimum = -(1 << (width - 1))
    maximum = (1 << (width - 1)) - 1
    if not minimum <= value <= maximum:
        raise ValueError("signed value does not fit width")
    return value + (1 << (width - 1))


def decode_signed(encoded, width):
    if (not isinstance(width, int) or isinstance(width, bool)
            or width <= 0):
        raise ValueError("width must be a positive integer")
    if not isinstance(encoded, int) or isinstance(encoded, bool):
        raise TypeError("encoded value must be an integer")
    if not 0 <= encoded < (1 << width):
        raise ValueError("encoded value does not fit width")
    return encoded - (1 << (width - 1))


signed_values = [-128, -1, 0, 42, 127]
encoded_values = [encode_signed(x, 8) for x in signed_values]

signed_trie = BinaryTrie(width=8)
for encoded in encoded_values:
    signed_trie.insert(encoded)

ordered_signed = [
    decode_signed(value, 8)
    for value in signed_trie.iter_keys()
]
print(ordered_signed)
# [-128, -1, 0, 42, 127]
```

This transformation applies only to fixed W-bit signed ranges. For arbitrary-length integers, establish a clear range and encoding rule before building the trie.

## 19. Time Complexity

Let:

- W: fixed number of bits per key.
- U: number of distinct stored keys.
- L: prefix length for queries.

| Operation | Time |
|---|---:|
| contains | O(W) |
| insert | O(W) |
| delete and prune | O(W) |
| count_prefix | O(L) |
| min_key / max_key | O(W) |
| max_xor | O(W) |
| Iterate all keys | O(S), where S is the number of visited nodes |

Each path operation inspects at most W bits. Thus complexity does not depend directly on U when W is fixed. However, W can be 32, 64, or larger; that cost must still be weighed against hash tables or BSTs.

## 20. Space Complexity

Each node has at most two child references, a `terminal` flag, and optional metadata. In the worst case, each new key can create W nodes:

\[
S=O(UW).
\]

S is also bounded by the node count of a full binary tree of depth W:

\[
S\le 2^{W+1}-1.
\]

In practice, keys sharing prefixes share nodes, yet key sets spread across the bit space can create many branches and single-child nodes. The `subtree_keys` metadata speeds up queries at the cost of extra memory per node.

A binary trie typically consumes more memory than a hash table storing keys in buckets or a compact array. It trades memory for fixed-length bit paths and specialized queries.

## 21. Path Compression: Patricia Trie

When many nodes have only a single child, unbranched path segments can be compressed. A **Patricia trie** (compressed radix trie) stores branching bit positions instead of creating one node per bit.

Example:

```text
Binary trie:
root -> 1 -> 0 -> 1 -> 1 -> 0 -> 0 -> ...

Compressed trie:
root -- check bit 7, bit 4, bit 1 --> leaf
```

A Patricia trie significantly reduces node count on sparse data or keys with long shared prefixes. In return, nodes must store which bit index to inspect, and operations must verify skipped bits to avoid false matches.

A full trie is simpler to learn and implement; a Patricia trie is worth considering when pointer overhead dominates memory.

## 22. Practical Applications

**Network address prefix matching:** IPv4 addresses are 32-bit keys, IPv6 are 128-bit. A bitwise trie represents prefixes and supports longest-prefix match. Routing problems often look for the longest prefix matching a destination address, marking routes at prefix-terminating nodes rather than only at depth W.

**Maximum-XOR pairs:** in integer problems, a trie finds the key producing the largest XOR with a query in O(W), useful for XOR optimization problems on sets.

**Storing binary IDs:** fixed-width IDs can share prefixes and support prefix queries.

**Partitioning key spaces:** top-level branches partition the integer range into binary intervals, useful for sharded or range-based processing.

## 23. Common Pitfalls

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Failing to fix W | Same number has bit representations of different lengths | Choose width by key type or protocol |
| Traversing LSB-first while interpreting as MSB-first | Numeric and prefix order is reversed | State bit order explicitly and use it consistently |
| Skipping key-bounds validation | Bits exceed width or negative keys enter the trie | Validate before every operation |
| Treating `bool` as `int` | `True`/`False` silently accepted as `1`/`0` | Reject `bool` when the API expects integers |
| Incrementing count on duplicate insert | Counts insert calls instead of distinct keys | Increment subtree counts only when `terminal` flips from false to true |
| Deleting shared nodes used by other keys | Remaining keys lose their path | Prune a subtree only when its count is 0 |
| Failing to decrement `subtree_keys` on deletion | Prefix counts and branch checks go stale | Update the entire path |
| Confusing decimal prefixes with bit prefixes | Queries target wrong key ranges | Define prefixes strictly in bits and W |
| Using unsigned order for signed keys | Negative numbers sort after non-negative numbers | Flip the sign bit or add a bias |
| Confusing maximum XOR with maximum key | Picks the wrong branch | Prefer the bit yielding XOR = 1 from MSB down |
| Assuming O(W) is always faster than O(log U) | Chooses a suboptimal structure | Compare actual W, U, and workload |
| Ignoring node overhead | Memory grows rapidly | Consider a Patricia trie or compact layout |

## 24. Practice Exercises

**Exercise 1 — Path.** With W=8 and key `10100110`, write the branch sequence from root to leaf.

**Hint:** Follow bits from left to right, i.e., MSB to LSB.

**Exercise 2 — Key Universe.** What range of unsigned keys can a trie with W=12 store?

**Hint:** From 0 to 2^12-1.

**Exercise 3 — Prefix.** How many bit suffixes does a 3-bit prefix `101` represent in a W=8 trie?

**Hint:** There are 5 free bits, i.e., 2^5 bit patterns.

**Exercise 4 — Invariant.** Why does a fixed-width key terminate only at depth W?

**Hint:** Each level consumes one bit and every key has the same width.

**Exercise 5 — Duplicate.** What happens when inserting the same key twice into a set trie?

**Hint:** The second insert creates no new key and does not increment `subtree_keys`.

**Exercise 6 — Delete.** When deleting a key, when can a node along the path be pruned?

**Hint:** When the node's `subtree_keys` equals 0.

**Exercise 7 — Prefix count.** Why does `subtree_keys` at a prefix node give the number of keys matching that prefix?

**Hint:** Every key in the subtree shares all bits on the path to that node.

**Exercise 8 — XOR.** If the current query bit is 0, which branch is preferred to maximize XOR?

**Hint:** Branch 1, if that branch contains at least one key.

**Exercise 9 — Greedy.** Why can't lower bits compensate for losing a higher XOR bit?

**Hint:** The value of bit j exceeds the sum of all lower bits.

**Exercise 10 — Signed.** With W=8, what value does the signed-to-unsigned encoding map -1 to?

**Hint:** -1 + 128 = 127.

**Exercise 11 — Complexity.** At most how many bit steps does a 64-bit trie take to search for a key?

**Hint:** 64 bit steps, i.e., O(W).

**Exercise 12 — Compression.** Which type of overhead in a full binary trie does a Patricia trie reduce?

**Hint:** Single-child nodes along unbranched path segments.

## 25. Binary Trie Design Checklist

Before implementing, determine:

1. **Key domain:** are keys unsigned or signed?
2. **Width:** is bit width W fixed?
3. **Bit order:** traverse from MSB or LSB?
4. **Encoding:** do negative numbers need sign-bit flipping to preserve order?
5. **Terminal:** which nodes mark key presence?
6. **Duplicates:** does the structure represent a set or a multiset?
7. **Metadata:** is `subtree_keys` needed for prefix counts and pruning?
8. **Insert:** do duplicate keys keep counts unchanged?
9. **Delete:** are empty branches pruned properly?
10. **Prefix:** are `prefix_length` and bit alignment clearly specified?
11. **XOR:** does greedy traversal prefer the opposite branch from MSB down?
12. **Bounds:** do all operations validate key ranges?
13. **Complexity:** is W small enough for O(W) to be practical?
14. **Memory:** are node count and pointer overhead acceptable?
15. **Compression:** should a Patricia trie be used?
16. **Alternatives:** would a hash table, balanced BST, or array be a better fit?

## 26. Summary

**A binary trie represents each integer key as a path through W bit branches.** Keys sharing a prefix share nodes; search, insertion, and deletion each traverse at most W levels. With MSB-first ordering, visiting branch 0 before branch 1 yields ascending order for unsigned keys. `subtree_keys` metadata supports prefix counting and identifies non-empty branches during deletion.

A trie also supports specialized queries such as finding the minimum key, maximum key, and the key maximizing XOR with a query. To preserve signed integer order, flip the sign bit or add a bias before storing. Time cost is O(W), and worst-case space is O(UW); a Patricia trie can compress single-child paths to reduce node count.

When designing one, specify the key domain, width, bit order, and duplicate semantics upfront. **Bit paths are meaningful only when every worker and every operation uses the same key-representation convention.**
