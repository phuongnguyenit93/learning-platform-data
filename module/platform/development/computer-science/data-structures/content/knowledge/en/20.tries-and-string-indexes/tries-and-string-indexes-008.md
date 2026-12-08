# Radix Trees, Patricia Tries, and Key Bit Discrimination

In the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, radix trees and Patricia tries are search structures based on prefixes and distinguishing positions between keys. They are useful when data consists of strings, network addresses, binary keys, or identifiers sharing many leading characters.

A standard trie steps character by character or bit by bit. When many keys share long prefixes, the tree can contain many nodes with only a single child branch. A **radix tree** compresses those path segments into edge labels containing multiple characters or digits. A **Patricia trie** retains only positions that actually distinguish keys; in the binary variant, each branch node stores the first bit position where two groups of keys differ.

This lesson distinguishes three representations:

- Standard trie: each edge typically represents one character or one bit.
- Radix trie: an edge can represent an entire string segment; single-child paths are compressed.
- Binary Patricia trie: internal nodes store a **critical bit**, while leaves store the full key to verify results.

We will see how to compress paths, handle keys that are prefixes of other keys, find the differing bit using XOR, insert and delete in a Patricia trie, and implement a binary Patricia tree for fixed-width integer keys in Python.

In the broader landscape of data structures, arrays and linked lists store elements by position or links; stacks and queues manage access order; hash tables look up by key; trees and heaps organize data hierarchically or by priority; graphs represent relationships between vertices. Tries are a specialized tree family that exploits prefixes and distinguishing symbols to index strings or bit keys.

## 1. From Standard Tries to Radix Trees

A trie is a search tree where the path from the root to a position represents a key prefix. For the word set `to`, `tea`, `ten`, `in`, `inn`, a character trie can share leading branches:

~~~text
(root)
 ├─ t
 │  ├─ o*
 │  └─ e
 │     ├─ a*
 │     └─ n*
 └─ i
    └─ n*
       └─ n*
~~~

The `*` marks a word-ending node. A node that both ends a word and has children is still valid, because a longer word starting with that word may exist.

### 1.1. Compressing Single-Child Paths

Suppose an index stores the strings:

~~~text
international
internet
internal
interval
~~~

Many leading characters are shared. A single-character-per-edge trie can create many consecutive nodes with only one child. These nodes create no branching choices during lookup.

A radix tree compresses such consecutive segments:

~~~text
Character-by-character trie:

(root) - i - n - t - e - r - ...

Radix tree:

(root) - "int" - ...
~~~

Instead of storing one node per character of the common segment, a radix tree stores a substring as an edge label. An edge might carry `inter`, `nation`, or another segment depending on where branching occurs.

### 1.2. Radix Tree Invariants

- Every edge's label is a non-empty character, digit, or string.
- Outgoing edges from the same node have distinct starting characters when using a character alphabet.
- Multi-branch nodes represent distinguishing points between prefixes.
- Key-ending nodes are marked separately, typically via `terminal = True`.
- A terminal node can simultaneously have child edges.

Edge labels can be stored as standalone strings or slices referencing a string buffer. Storage representation affects memory and copying costs, not structural semantics.

For text data, choose the symbol unit consistently: Unicode code points or encoded bytes (such as UTF-8). If the system normalizes Unicode or is case-insensitive, apply the same rule before inserting and searching. The empty-string key can be represented by marking the root as terminal; the empty prefix matches all stored keys.

### 1.3. Edge Compression and Prefix Key Example

With keys `car`, `cart`, `cat`, and `dog`:

~~~text
(root)
 ├─ "ca"
 │   ├─ "r" [terminal]
 │   │   └─ "t" [terminal]
 │   └─ "t" [terminal]
 └─ "dog" [terminal]
~~~

At the node after `ca`, the two branches `r` and `t` diverge. The word `car` ends at the node after `r`, yet `cart` continues along edge `t`. Thus `terminal` is an attribute independent of whether a node has children.

## 2. Prefix Compression and Operations on Radix Trees

A string index structure must distinguish a key ending at the current position, a key continuing deeper, and a query stopping mid-edge label.

### 2.1. Exact Search and Prefix Search

**Exact search** asks whether a full key exists. The query must match edge labels completely and end at a node with `terminal = True`.

**Prefix search** asks whether any key starts with a given prefix. If the prefix ends mid-edge label yet the entire prefix matched, the answer is still yes.

For example, an edge labeled `ation`:

- Exact search `ata`: no match.
- Prefix check `at`: since `at` matches the start of edge `ation`, keys still exist beneath this branch.
- Exact search `ation`: must traverse the entire edge label and reach a terminal node.

### 2.2. Splitting an Edge During Insertion

Suppose a node currently has an edge labeled `compression` and we want to insert a new key with remainder `compare`. Find the **longest common prefix (LCP)** of the two strings:

~~~text
Old edge:    compression
New key:     compare
             ^^^
LCP:         comp

Split into:

             "comp"
                |
              (middle)
              /      \
       "ression"     "are"
       old branch   new branch
~~~

General insertion steps:

1. At the current node, select the edge whose first character matches the first character of the remaining key.
2. Compute the LCP between the edge label and the remaining key.
3. If the entire edge label matches, descend to the child node and continue.
4. If only part matches, split the edge at the LCP position.
5. Create an edge for the new suffix, or mark the middle node terminal if the new key ends there.
6. If no matching edge exists, add a new edge containing the entire remaining suffix.

The middle node can be terminal if the new key ends right at the split point. Otherwise, it gets two child edges carrying the respective suffixes.

### 2.3. Recompressing After Deletion

When deleting a key, clear the terminal flag or payload at the ending node. Then simplify:

- Non-terminal node with no children: remove the node and its incoming edge.
- Non-terminal node with only one child: concatenate the incoming edge label with the outgoing edge label, then remove the intermediate node.
- Terminal node: keep it even if it has only one child, because it represents a stored key.

This rule preserves the compression property without losing keys that are prefixes of other keys.

## 3. Patricia Tries and Binary Patricia Tries

The name **Patricia trie** is commonly used for the family of path-compressed tries. In this lesson, we focus on the **binary Patricia trie** variant: keys are treated as fixed-width bit strings; each internal node inspects one distinguishing bit position, and each leaf stores the complete key.

Unlike a standard binary trie, Patricia does not create a node for every bit. It only creates nodes at positions where at least two keys in the partitioned subset differ in bit value.

### 3.1. Branch Nodes and Leaf Nodes

A binary Patricia trie has two node types:

- **Leaf:** stores the complete key and associated value.
- **Branch:** stores the bit index to inspect, along with two branches `zero` and `one`.

At a branch with bit index `b`:

- If bit `b` of the key is 0, take the `zero` branch.
- If bit `b` of the key is 1, take the `one` branch.

Internal nodes do not need to store a copy of the full key. They only need the distinguishing bit position; leaves hold full keys for exact verification after traversing the search path.

### 3.2. Why Must Leaves Still Store Full Keys?

A search path only inspects selected bits. Not every bit of the key is checked along that path.

Therefore, upon reaching a leaf, the query key must be compared against the key stored in the leaf. If they differ, the query key does not exist even though it followed all inspected bit branches accurately.

This verification step is essential in a Patricia trie.

### 3.3. Bit Numbering Convention

We use unsigned keys of width `W` bits and number them from the most significant bit:

~~~text
W = 8

Bit index:  0 1 2 3 4 5 6 7
Value:      0 0 1 0 1 1 0 0
            ^             ^
          MSB             LSB
~~~

- Bit index `0` is the leftmost bit (most significant bit, MSB).
- Bit index `W-1` is the rightmost bit (least significant bit, LSB).
- The `zero` branch corresponds to bit 0.
- The `one` branch corresponds to bit 1.

Some texts number from LSB or use different indexing conventions. The algorithm is unchanged as long as it is consistent, yet never mix two conventions in the same implementation.

## 4. First Distinguishing Bit and XOR

Given two binary keys of the same width, the **first distinguishing bit** is the leftmost position where the two keys differ.

Example with 8 bits:

~~~text
A = 0010 1100
B = 0011 1100
    ^
    bit index 3
~~~

The two keys share bits at positions 0, 1, 2; the first differing bit is position 3.

### 4.1. Finding the Differing Bit with XOR

XOR has the property:

- `0 XOR 0 = 0`
- `1 XOR 1 = 0`
- `0 XOR 1 = 1`
- `1 XOR 0 = 1`

Hence `A XOR B` has a 1 bit precisely at positions where the two keys differ. The position of the leftmost 1 bit in the XOR result is the first distinguishing bit.

~~~text
A       = 0010 1100
B       = 0011 1100
A XOR B = 0001 0000
          ^
          bit index 3
~~~

### 4.2. Computing the Index with bit_length

For width `W`, if `xor = A ^ B` is non-zero then:

\[
first\_diff = W - xor.bit\_length()
\]

`bit_length()` gives the binary length of XOR excluding leading zeros. Subtracting this length from `W` gives the zero-based index from the left.

Example `W=8`, `xor=0b00010000`:

- `xor.bit_length() = 5`.
- `first_diff = 8 - 5 = 3`.

If `xor == 0`, the two keys are equal and have no distinguishing bit.

### 4.3. Reading a Bit at an MSB-First Index

With index `i` from left to right, the right-shift amount is `W - 1 - i`:

\[
bit(x,i)=(x \gg (W-1-i))\ \&\ 1
\]

Bit-reading function:

~~~python
def bit_at(key: int, index: int, width: int) -> int:
    shift = width - 1 - index
    return (key >> shift) & 1
~~~

## 5. Binary Patricia Trie Invariants

A binary Patricia trie relies on these invariants:

1. Each leaf stores one complete key and one value.
2. Each branch has exactly two children: `zero` and `one`.
3. A branch's bit index lies in the range 0 to `W-1`.
4. Along every root-to-leaf path, bit indices strictly increase.
5. Every leaf in the `zero` subtree of a branch at bit `b` has bit `b` equal to 0.
6. Every leaf in the `one` subtree of a branch at bit `b` has bit `b` equal to 1.
7. No two leaves store the same key.
8. With `n` distinct keys, the tree has `n` leaves and `n-1` branches when `n > 0`.

### 5.1. Why Do Bit Indices Strictly Increase?

A branch at bit `b` already splits keys according to their value at bit `b`. Inside each branch, all keys share the same bit `b` value. Inspecting bit `b` again would always yield the same result, providing no further distinction.

Therefore, branches further down must inspect bit indices strictly greater than `b`. This guarantees a path never re-checks the same position or moves backward to a more significant bit.

### 5.2. Why Are There n-1 Branches?

Each branch has exactly two children. In a full binary tree with `L` leaves and `I` internal nodes:

\[
2I=I+L-1
\]

The left side counts edges via two children per internal node; the right side counts edges in a tree with `I+L` nodes. Therefore:

\[
I=L-1
\]

Hence for `n` distinct keys, there are `n-1` branches. A Patricia trie does not need a node for every bit of every key.

## 6. Searching in a Binary Patricia Trie

Search traverses branches in ascending order of bit index:

~~~text
SEARCH(key):
    node = root

    while node is Branch:
        b = node.bit
        if bit(key, b) == 0:
            node = node.zero
        else:
            node = node.one

    if node is Leaf and node.key == key:
        return node.value
    else:
        not found
~~~

Crucially, search **does not stop merely upon reaching a leaf**. It must verify the full key because the path only checked stored distinguishing bits.

### 6.1. Search Example

Suppose there are three 8-bit keys:

~~~text
0x10 = 0001 0000
0x30 = 0011 0000
0x50 = 0101 0000
~~~

`0x10` and `0x30` first differ at bit index 2. Key `0x50` differs from that group at bit index 1.

The tree can look like:

~~~text
                  Branch(bit=1)
                  /           \
              zero             one
               |                |
          Branch(bit=2)       Leaf 0x50
             /      \
          zero      one
           |          |
        Leaf 0x10   Leaf 0x30
~~~

Searching for `0x30`:

1. Bit 1 of `0x30` is 0, go `zero`.
2. Bit 2 of `0x30` is 1, go `one`.
3. Reach leaf `0x30`, compare full keys, and confirm success.

Searching for an absent key may reach an existing leaf, yet the full-key comparison will reject it.

## 7. Inserting a Key and Creating a Branch at the Distinguishing Bit

Insertion into a Patricia trie differs from a standard trie: we do not step bit by bit. We first locate a candidate leaf, then find the first bit where the new key differs from that leaf's key.

Steps:

1. Use existing branches to find a candidate leaf.
2. If the leaf's key equals the new key, update the value or report that the key already exists.
3. Compute the first distinguishing bit between the two keys.
4. Walk again from the root, descending only through branches whose bit index is less than the distinguishing bit.
5. Insert the new branch at the stopping point.
6. One child of the new branch is the existing subtree; the other child is the new leaf.
7. Choose `zero`/`one` based on the new key's distinguishing bit.

### 7.1. Why Must the Branch Be Inserted in Bit Order?

Suppose branches along the path check bit 1 and then bit 4. The new key differs from the candidate leaf at bit 3.

The new branch must be placed **after bit 1 and before bit 4**. Placing it beneath the bit 4 branch would cause paths to inspect bit 4 before bit 3, violating strict ascending order and potentially routing the new key to the wrong branch.

### 7.2. Example Adding a Third Key

With:

~~~text
A = 0001 0000
B = 0101 0000
C = 0011 0000
~~~

A and B first differ at bit 1:

~~~text
Branch(bit=1)
├─ zero: A
└─ one:  B
~~~

When adding C:

- Search via branch bit 1: C's bit is 0, reaching leaf A.
- Compare C with A: first differing bit is bit 2.
- Walk again from root: branch bit 1 is less than 2, so descend `zero`.
- Hit leaf A and insert branch bit 2 here.

Result:

~~~text
Branch(bit=1)
├─ zero: Branch(bit=2)
│         ├─ zero: A
│         └─ one:  C
└─ one:  B
~~~

Branches remain in ascending bit order: 1 then 2.

## 8. Deleting a Key in a Binary Patricia Trie

Because each branch has exactly two children, deleting a leaf means its parent branch no longer needs to exist:

1. Find the leaf following bit branches.
2. If the leaf does not store the target key, return failure.
3. Identify the leaf's sibling: the other branch of `parent`.
4. Remove `parent` and the leaf from the tree.
5. Link the sibling directly into `parent`'s previous slot.
6. Decrement the key count by one.

If `parent` was the root, the sibling becomes the new root. If `parent` sat under another branch, replace the link from `grandparent` to `parent` with the sibling.

### 8.1. Why Is Branch Reconstruction Unnecessary?

The parent branch only existed to separate two child groups. After removing one of the two leaves or subtrees, that branch has only one useful child left. Compressing it away by promoting the remaining branch preserves every needed distinguishing decision.

Branches higher up remain valid because the sibling already satisfied `parent`'s ancestor bit decisions. Branches inside the sibling have bit indices greater than `parent`, so ascending order is preserved when promoting the sibling.

## 9. Binary Patricia Trie Implementation for Fixed-Width Integer Keys

We use unsigned keys in the range:

\[
0 \le key < 2^W
\]

`W` is fixed when constructing the trie. This ensures all keys have the same bit count, including numbers with leading zero bits.

Each leaf stores `key` and `value`. Each branch stores `bit`, `zero`, `one`.

The Python example uses union type syntax `A | B` and `dataclass(slots=True)`, requiring Python 3.10 or later.

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class PatriciaLeaf:
    key: int
    value: object


@dataclass(eq=False, slots=True)
class PatriciaBranch:
    bit: int
    zero: PatriciaNode
    one: PatriciaNode


PatriciaNode = PatriciaLeaf | PatriciaBranch


class BinaryPatriciaTrie:
    def __init__(self, width: int):
        if not isinstance(width, int) or isinstance(width, bool):
            raise TypeError("width must be an integer")
        if width <= 0:
            raise ValueError("width must be greater than 0")

        self.width = width
        self.root: PatriciaNode | None = None
        self.size = 0

    def _check_key(self, key: int) -> None:
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("Key must be an integer")
        if key < 0 or key >= (1 << self.width):
            raise ValueError("Key is outside the configured width")

    def _bit(self, key: int, index: int) -> int:
        shift = self.width - 1 - index
        return (key >> shift) & 1

    def _first_diff_bit(self, a: int, b: int) -> int:
        xor = a ^ b
        if xor == 0:
            raise ValueError("Keys are equal; no distinguishing bit")
        return self.width - xor.bit_length()

    def _find_leaf(self, key: int) -> PatriciaLeaf | None:
        node = self.root

        while isinstance(node, PatriciaBranch):
            if self._bit(key, node.bit) == 0:
                node = node.zero
            else:
                node = node.one

        return node

    def contains(self, key: int) -> bool:
        self._check_key(key)
        leaf = self._find_leaf(key)
        return leaf is not None and leaf.key == key

    def get(self, key: int):
        self._check_key(key)
        leaf = self._find_leaf(key)

        if leaf is None or leaf.key != key:
            raise KeyError(key)

        return leaf.value

    def insert(self, key: int, value: object) -> bool:
        """Insert key; update value if key already exists.

        Returns True if a new key was added, False if only value was updated.
        """
        self._check_key(key)

        if self.root is None:
            self.root = PatriciaLeaf(key, value)
            self.size = 1
            return True

        candidate = self._find_leaf(key)

        if candidate.key == key:
            candidate.value = value
            return False

        diff_bit = self._first_diff_bit(key, candidate.key)
        new_leaf = PatriciaLeaf(key, value)

        parent = None
        parent_side = None
        current = self.root

        # Descend through branches whose bit precedes the distinguishing bit.
        while (
            isinstance(current, PatriciaBranch)
            and current.bit < diff_bit
        ):
            parent = current
            parent_side = self._bit(key, current.bit)

            if parent_side == 0:
                current = current.zero
            else:
                current = current.one

        # Insert the new branch right before current.
        if self._bit(key, diff_bit) == 0:
            new_branch = PatriciaBranch(
                bit=diff_bit,
                zero=new_leaf,
                one=current,
            )
        else:
            new_branch = PatriciaBranch(
                bit=diff_bit,
                zero=current,
                one=new_leaf,
            )

        if parent is None:
            self.root = new_branch
        elif parent_side == 0:
            parent.zero = new_branch
        else:
            parent.one = new_branch

        self.size += 1
        return True

    def delete(self, key: int) -> bool:
        """Delete key; return False if key does not exist."""
        self._check_key(key)

        if self.root is None:
            return False

        if isinstance(self.root, PatriciaLeaf):
            if self.root.key != key:
                return False
            self.root = None
            self.size = 0
            return True

        grandparent = None
        parent = None
        parent_side = None
        side = None
        current = self.root

        while isinstance(current, PatriciaBranch):
            grandparent = parent
            parent = current
            parent_side = side

            side = self._bit(key, current.bit)
            current = current.zero if side == 0 else current.one

        if current.key != key:
            return False

        # Remove parent and current leaf; promote sibling to replace parent.
        sibling = parent.one if side == 0 else parent.zero

        if grandparent is None:
            self.root = sibling
        elif parent_side == 0:
            grandparent.zero = sibling
        else:
            grandparent.one = sibling

        self.size -= 1
        return True

    def items(self) -> list[tuple[int, object]]:
        """Return pairs in ascending key order."""
        result = []

        def visit(node: PatriciaNode | None) -> None:
            if node is None:
                return

            if isinstance(node, PatriciaLeaf):
                result.append((node.key, node.value))
                return

            # zero branch precedes one branch in numerical order.
            visit(node.zero)
            visit(node.one)

        visit(self.root)
        return result

    def __len__(self) -> int:
        return self.size

    def validate(self) -> bool:
        """Check bit ordering, branching, and node counts."""
        if self.root is None:
            return self.size == 0

        seen_nodes = set()
        seen_keys = set()
        leaf_count = 0
        branch_count = 0

        def walk(node, previous_bit, constraints):
            nonlocal leaf_count, branch_count

            if node is None or node in seen_nodes:
                return False
            seen_nodes.add(node)

            if isinstance(node, PatriciaLeaf):
                key = node.key
                if (
                    not isinstance(key, int)
                    or isinstance(key, bool)
                    or key < 0
                    or key >= (1 << self.width)
                    or key in seen_keys
                ):
                    return False

                for bit_index, expected in constraints:
                    if self._bit(key, bit_index) != expected:
                        return False

                seen_keys.add(key)
                leaf_count += 1
                return True

            if not isinstance(node, PatriciaBranch):
                return False

            if not previous_bit < node.bit < self.width:
                return False

            branch_count += 1

            zero_constraints = constraints + ((node.bit, 0),)
            one_constraints = constraints + ((node.bit, 1),)

            return (
                walk(node.zero, node.bit, zero_constraints)
                and walk(node.one, node.bit, one_constraints)
            )

        valid = walk(self.root, -1, ())
        return (
            valid
            and leaf_count == self.size
            and branch_count == leaf_count - 1
        )
~~~

### 9.1. Reading the Insert Code

The search path checks only the bits stored in branches. Thus `_find_leaf` returns a candidate leaf without confirming that the key exists.

If the candidate key differs from the new key, `_first_diff_bit` finds the first position where they differ. That is where new branching information must be added.

The insertion loop then returns to the root and passes through all branches with `bit < diff_bit`. It stops right before a branch with a larger index, or at a leaf. The new branch is inserted there, preserving strict ascending order of inspected bits.

### 9.2. Reading the Delete Code

The tree does not store parent pointers to reduce node fields. While locating the leaf, the algorithm tracks four variables:

- `parent`: the branch directly holding the leaf.
- `side`: whether the leaf is on the zero or one branch of `parent`.
- `grandparent`: the branch holding `parent`.
- `parent_side`: which branch of `grandparent` holds `parent`.

When removing `parent`, the leaf's sibling is promoted into `parent`'s position. If `parent` was the root, the sibling becomes the new root.

### 9.3. What Does the Validator Check?

`validate()` checks:

- No node object appears twice.
- No duplicate keys exist.
- Every bit index strictly increases along paths.
- Keys in zero/one subtrees actually have 0/1 at the corresponding bit.
- Leaf count matches `size`.
- Branch count equals leaf count minus one.

The validator is an invariant-checking tool for educational examples; it traverses the entire tree and can take O(nW), not a search operation used in production. Recursion in `items()` and `validate()` has depth bounded by the number of branches on a path (at most W); for very large W, replace it with an explicit stack traversal to avoid hitting language recursion limits.

## 10. Testing the Patricia Trie by Example

Using 8-bit width:

~~~python
trie = BinaryPatriciaTrie(width=8)

assert trie.insert(0x10, "A")
assert trie.insert(0x50, "B")
assert trie.insert(0x30, "C")
assert trie.insert(0x90, "D")

assert len(trie) == 4
assert trie.get(0x10) == "A"
assert trie.get(0x30) == "C"
assert trie.get(0x50) == "B"
assert trie.get(0x90) == "D"
assert trie.validate()

# Duplicate key insert only updates value, without increasing size.
assert not trie.insert(0x30, "C-updated")
assert trie.get(0x30) == "C-updated"
assert len(trie) == 4

# items yields pairs in ascending key order.
assert [key for key, _ in trie.items()] == [
    0x10, 0x30, 0x50, 0x90
]

# Absent key may land on another leaf, yet exact search rejects it.
assert not trie.contains(0x31)

# Delete a leaf, then re-verify structure.
assert trie.delete(0x30)
assert not trie.contains(0x30)
assert trie.validate()
assert len(trie) == 3

# Delete remaining keys to test single-leaf and empty-tree cases.
assert trie.delete(0x10)
assert trie.delete(0x50)
assert trie.validate()
assert len(trie) == 1

assert trie.delete(0x90)
assert len(trie) == 0
assert trie.validate()
~~~

### 10.1. Testing the Distinguishing Bit

~~~python
width = 8
a = 0b00101100
b = 0b00111100

xor = a ^ b
first_diff = width - xor.bit_length()

assert xor == 0b00010000
assert first_diff == 3
assert ((a >> (width - 1 - first_diff)) & 1) == 0
assert ((b >> (width - 1 - first_diff)) & 1) == 1
~~~

This example confirms that bit index is numbered from MSB: index 3 is the first position where the two keys differ.

## 11. String Radix Trees vs. Bitwise Patricia Tries

| Criterion | String Radix Trie | Binary Patricia Trie |
|---|---|---|
| Key unit | Characters, bytes, or digits | Bits of a key |
| Information at edge/node | Edge label is a substring | Branch stores distinguishing bit index |
| Compression | Merges single-child path segments into long edge labels | Skips bits that create no branching |
| Branching point | First differing character of suffixes | First differing bit |
| End node | Terminal flag/payload | Leaf stores full key |
| Variable-length keys | Natural with terminal flag | Needs length/terminator convention or prefix-free encoding |
| Applications | Dictionaries, autocomplete, prefix routing | IP addresses, bit keys, binary lookup tables |

Terminology in the literature can overlap: Patricia is often described as a form of compressed radix trie. In this lesson, we use "radix trie" for trees with string edge labels and "binary Patricia trie" for the critical-bit-checking variant, to clarify the two representations.

### 11.1. Radix in Base r

Radix means base. A trie can branch in:

- 2 digits: bit 0 and bit 1.
- 10 digits: decimal digits.
- 16 digits: hexadecimal digits.
- An alphabet: valid characters.

With radix `r`, a node has at most `r` branches. A radix tree can compress identical digit sequences between branching points.

Binary Patricia is a special case focusing on radix 2, yet instead of storing every bit along the path, it stores the bit index to inspect.

## 12. Variable-Length Keys and Terminators

Binary Patricia in the code uses unsigned integers of the same width `W`, so every key has exactly `W` bits. If keys are variable-length bit strings, the ending point must be explicitly represented.

Example:

~~~text
Key A: 101
Key B: 1010
~~~

Considering only present bits, A is a prefix of B. The structure must know that A ends after the third bit while B continues.

One of several methods can be used:

1. **Dedicated terminator symbol:** extend the alphabet with an `END` symbol distinct from bits 0/1. Branching nodes must be able to distinguish this symbol.
2. **Prefix-free encoding:** transform each key into a bit string such that no key is a prefix of another.
3. **Store key length:** compare both content and length, while ensuring the search structure represents the endpoint.

For character radix tries, `terminal` is usually the most natural choice: a prefix node can simultaneously be a complete key. For fixed-width integer binary Patricia tries, length is already fixed by `W`.

Do not arbitrarily append a 0 or 1 bit to every key without proving the encoding is unambiguous; a sentinel must have a representation indistinguishable from data.

## 13. Time and Space Complexity

Let `n` be the number of distinct keys, `W` be the bit width of Patricia keys, `L` be the query string length, and `C` be the total character count in stored string data.

### 13.1. Binary Patricia Trie

Each branch inspects one bit, and bit indices strictly increase from 0 to `W-1`. Thus a search path visits at most `W` branches.

| Operation | Complexity |
|---|---:|
| `contains` / `get` | O(W) |
| `insert` | O(W) |
| `delete` | O(W) |
| Iterate all keys | O(n) counting nodes; O(nW) if copying/verifying all key bits |
| Node space | O(n) |
| Full keys at leaves | O(nW) bits if each key is stored separately |

For fixed-width machine integers (e.g., 32 or 64 bits), `W` is a machine-model constant, so bit checks are bounded. When analyzing by key length, keep O(W).

The tree has `n` leaves and `n-1` branches, so total nodes is O(n). Patricia avoids creating `W` nodes per key, yet still stores keys at leaves for exact verification.

### 13.2. String Radix Trie

For a string of length `L`:

| Operation | Typical Complexity |
|---|---:|
| Exact search | O(L) |
| Prefix search | O(P), where P is prefix length |
| Insert | O(L) characters compared, plus edge-splitting cost |
| Delete and recompress | O(L) along the search path |
| Space | Depends on total edge label length and node count |

If child tables are hash maps, choosing an edge by first character takes O(1) expected cost. Using an alphabet-sized array gives O(1) access, though each node may waste many empty slots.

### 13.3. Choosing a Structure by Data

- Need autocomplete or string prefix search: a radix trie is a natural choice.
- Keys are IP addresses or fixed-width bit strings: binary Patricia fits well.
- Need arbitrary substring search, not just prefixes: tries do not solve the entire problem alone; a suffix array/tree or another index may be required.
- Memory is the primary constraint: compare node counts, edge label storage, child tables, and string-copying costs before choosing.

## 14. Common Mistakes

1. **Confusing a radix tree with a single-character-per-edge trie.** A radix tree compresses path segments into multi-character edge labels.
2. **Assuming every terminal node is a leaf.** One key can be a prefix of a longer key.
3. **Using exact search instead of prefix search.** A prefix ending mid-edge label can still be a valid prefix.
4. **Failing to split an edge at the LCP during radix tree insertion.** Diverging suffixes must split at the longest common point.
5. **Deleting a terminal node without recompressing.** The tree remains functionally correct yet may lose its compression property.
6. **Confusing MSB-first bit indices with LSB-first.** Keep one consistent convention across bit reading, XOR, and branches.
7. **Using XOR without taking the highest 1 bit.** The first differing bit from the left is the highest 1 bit in the XOR result.
8. **Forgetting to verify the full key at a Patricia leaf.** The path only checks stored distinguishing bits.
9. **Inserting a new branch below a branch with a larger bit index.** This breaks strictly increasing bit order.
10. **Placing a key in the wrong zero/one branch.** Distinguishing bit 0 must go to `zero`; 1 must go to `one`.
11. **Deleting a leaf while leaving a single-child branch.** Patricia must compress that branch away by promoting its sibling.
12. **Not handling duplicate keys.** Two equal keys have no distinguishing bit; update the value or reject per the API contract.
13. **Using integers of unspecified width.** Bitwise Patricia requires a width convention or length encoding.
14. **Adding a sentinel that can collide with data.** End markers must be distinguishable from all key symbols.
15. **Assuming Patricia always has height O(log n).** Height is bounded by bit width W, not necessarily log n.
16. **Assuming radix tries always use less memory in every case.** Edge labels, child tables, and allocation patterns can change actual costs.

## 15. Self-Check

**Question 1.** How does a standard trie represent keys?

**Answer:** A path from the root through character or bit edges represents a key's prefix.

**Question 2.** Which part of a trie does a radix tree compress?

**Answer:** Unbranched path segments, where no branching choices occur, are merged into edge labels containing multiple characters/digits.

**Question 3.** Why is a terminal flag needed?

**Answer:** Because one key can be a prefix of another; a key-ending node may still have children.

**Question 4.** What is LCP used for when inserting into a radix tree?

**Answer:** Determining the shared edge label prefix to split the edge at the point where two suffixes begin to differ.

**Question 5.** What does a binary Patricia branch store?

**Answer:** The distinguishing bit index along with the `zero` and `one` branches.

**Question 6.** Why must a Patricia leaf store the full key?

**Answer:** The path inspects only selected bits; full-key comparison at the leaf verifies whether the query truly exists.

**Question 7.** How does XOR help find the first distinguishing bit?

**Answer:** XOR sets bit 1 at positions where two keys differ; the highest 1 bit is the first differing position from MSB.

**Question 8.** With `W=8` and `xor=00010000`, what is the distinguishing bit's index if numbered from MSB?

**Answer:** `8 - bit_length(16) = 8 - 5 = 3`.

**Question 9.** Why must Patricia branch bit indices increase along root-to-leaf paths?

**Answer:** Each branch already fixes that bit's value inside its subtrees; re-checking an earlier bit adds no distinction and breaks search ordering.

**Question 10.** When inserting a new key, why must a candidate leaf be found first?

**Answer:** To obtain a stored key as a reference, from which the first differing bit and insertion position for the new branch are found.

**Question 11.** When deleting a leaf, why can the parent branch be removed too?

**Answer:** Parent merely separated two subtrees; after removing one child, the remaining sibling can directly replace parent while keeping lower bit branches intact.

**Question 12.** Does the Patricia trie in this lesson support arbitrary-length integer keys?

**Answer:** The implementation requires a fixed width W. Variable-length keys require a sentinel, explicit length, or prefix-free encoding.

**Question 13.** What is the search complexity of a binary Patricia trie?

**Answer:** O(W), because every path checks at most W bit positions.

**Question 14.** How do a string radix trie and a binary Patricia trie differ in representation?

**Answer:** A string radix trie stores multi-character edge labels; binary Patricia stores distinguishing bit indices at branches and full keys at leaves.

## Summary

- Radix trees compress single-child trie paths into multi-character or multi-digit edge labels.
- Terminal flags allow a key to simultaneously be a prefix of a longer key.
- Patricia tries compress along distinguishing positions; binary Patricia branches store a bit index and `zero`/`one` links.
- XOR identifies positions where two keys differ; the highest 1 bit of XOR is the first distinguishing bit when numbered from MSB.
- Patricia search must verify the full key at the leaf.
- On insert, locate a candidate leaf, determine the critical bit, and insert the branch before any branch with a larger bit index.
- On delete, remove the leaf's parent branch and promote its sibling; ascending bit order is preserved.
- For keys of width W, search/insert/delete in binary Patricia is O(W), and the tree has n leaves and n-1 branches.
- Radix tries fit string prefix search; binary Patricia fits fixed-bit keys such as network addresses.
