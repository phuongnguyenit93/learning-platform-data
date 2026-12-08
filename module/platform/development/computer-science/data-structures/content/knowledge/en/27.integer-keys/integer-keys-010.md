# Distinguishing Integer-Key Structures from Comparison-Only Trees

Integer keys have a property that general keys such as strings or objects do not necessarily share: beyond less-than and greater-than relations, we can exploit binary representations, machine word width, and arithmetic operations. Consequently, alongside balanced search trees, there are structures specialized for integer keys such as direct-address tables, binary tries, radix tries, and van Emde Boas trees.

This difference does not mean every integer-key structure is faster than a search tree. The advantage depends on key universe, key width, data density, required operations, and the computational model. A red-black tree or AVL tree remains a solid choice when general ordering is needed, whereas a trie or bitmap can fit better when leveraging key bits directly.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to read invariants and evaluate time and space complexity to choose suitable structures. This lesson focuses on how key types shape data structure design, especially the contrast between comparison-only models and models that operate directly on binary words.

## 1. Two Ways of Exploiting Keys

### 1.1. Comparison-Only Structures

Binary search trees and balanced variants such as AVL and red-black trees organize keys based on comparisons:

- If the new key is less than the current node's key, go to the left subtree.
- If greater, go to the right subtree.
- If equal, handle according to the structure's duplicate-key rule.

To locate a key, the algorithm only needs the comparison outcome between two keys. It does not need to know how many bits represent the key, whether it is an integer, or where individual bits sit.

If balanced over n keys, tree height is O(log n), so search, insertion, and deletion typically take O(log n) time. The tree also maintains order, enabling minimum/maximum, predecessor, successor, and range traversal.

### 1.2. Structures Exploiting Integer Representation

For non-negative integer keys of fixed width w bits, we can directly use:

- Key bits to descend branch 0 or 1 in a trie.
- Groups of bits to select branches in a radix trie.
- The key value itself as an index when the universe is small enough.
- Division, bit shifts, and masks to separate high and low parts.

The standard analysis model is **word-RAM**: a machine word holds w bits, and basic operations on one word—such as comparison, addition, bit shifting, or bitwise AND/OR—cost O(1). Under this model, a w-bit integer can be processed word by word. If keys are arbitrary-precision integers thousands of bits wide that do not fit in one word, actual operation costs also depend on w.

Core distinction:

| Model | Information Allowed to Exploit | Examples |
|---|---|---|
| Comparison-only | Ordering between two keys | AVL, red-black tree, B-tree |
| Integer-key exploitation | Ordering, bits, arithmetic operations, and key width | Direct-address table, bitmap, binary trie, radix trie, van Emde Boas tree |

A structure may still use comparisons even when keys are integers. The classification here describes how the algorithm locates and organizes keys, not merely the variable's data type.

## 2. Comparison-Based Search Trees

A binary search tree maintains the invariants:

- Every key in the left subtree is smaller than the node's key.
- Every key in the right subtree is larger than the node's key.
- Subtrees satisfy the same invariants recursively.

An unbalanced tree can reach height O(n), degrading search, insertion, and deletion to O(n). AVL and red-black trees maintain balance to bound height at O(log n).

Advantages of comparison trees:

- Do not require a small key universe or fixed bit width.
- Naturally support predecessor, successor, and range queries.
- Can store integers, strings, dates, or objects as long as a consistent ordering relation exists.
- Balanced trees give an O(log n) bound in element count, independent of key value magnitude.

Limitations:

- Each level usually requires a comparison and pointer dereference.
- Node structures incur pointer and metadata overhead.
- In the comparison-only model, some problems have lower bounds that cannot be beaten simply by switching trees. For instance, general comparison-based sorting requires Ω(n log n) comparisons in the worst case.

For example, a red-black tree storing one billion integer IDs still has height proportional to the logarithm of the stored key count. Key values might be 7 or 9,000,000,000; search complexity depends on node count, not the numerical gap between values.

## 3. Direct-Address Tables and Bitmaps

When keys lie in a small range [L, H], a direct-address table uses the index:

~~~text
U = H - L + 1
index(x) = x - L
~~~

The slot at `index(x)` uniquely represents key x. Search, insert, and delete take O(1) worst-case time in the array-access model. If only presence/absence state is needed, one bit per key forms a bitmap.

For example, if status codes range from 0 to 255, a 256-slot array or 256-bit bitmap provides direct access. Neither tree comparisons nor collision handling between distinct keys is needed.

In return, memory is O(U), even for keys that have not appeared. If keys are 64-bit integers and valid values can span from 0 to 2^64 - 1, allocating an entire direct table is infeasible. Direct tables fit only when the universe is sufficiently small or can be restricted to a reasonable subrange.

Bitmaps also support union, intersection, and set difference via OR, AND, and AND NOT over machine words. To represent large sparse universes, compressed bitmaps like Roaring Bitmap split the universe into chunks and pick containers based on local density.

## 4. Binary Tries for Integer Keys

A **binary trie** organizes keys bit by bit from most significant bit to least significant bit. Each internal node has two branches:

- Branch 0 for keys whose current bit is 0.
- Branch 1 for keys whose current bit is 1.

For fixed-width w-bit keys, a key's path has at most w levels. Search, insertion, and deletion take O(w) time, independent of key count n. When w is fixed by machine integer types, this can be viewed as a step count bounded by word width.

Example with 4-bit keys:

| Decimal Key | Binary |
|---:|---|
| 3 | 0011 |
| 6 | 0110 |
| 9 | 1001 |
| 12 | 1100 |

When searching for key 9, the trie follows the path 1 → 0 → 0 → 1. Keys sharing a bit prefix share nodes along the initial portion of their paths.

### 4.1. Invariants and Operations

Each node at depth i represents an i-bit prefix. Every key in its subtree shares that exact prefix. Leaves or terminal nodes mark full existing keys.

To insert a key:

1. Read bits from left to right.
2. Follow the corresponding branch; create nodes if branches are missing.
3. Mark the terminal node after processing all w bits.

To delete, clear the terminal mark and reclaim nodes no longer needed by any descendant or other key. Never remove a prefix node still lying on another key's path.

### 4.2. Space and Compressed Variants

A simple binary trie can take O(nw) nodes in the worst case because many keys can create long paths. Consecutive single-child nodes can be compressed using a **Patricia trie** or compressed radix trie. Compressed structures store prefixes or branching bit positions, reducing node count typically to O(n), while operations still inspect relevant bits and can cost O(w) time.

Tries are especially useful when bit-prefix queries, bit-proximity lookups, or binary-order predecessor/successor are needed. However, care is required with signed keys and ordering conventions.

## 5. Radix Tries and Bit Grouping

A radix trie generalizes a binary trie by processing multiple bits per level. If each level inspects r bits, a node can have up to 2^r branches and depth is roughly:

~~~text
levels = ceil(w / r)
~~~

For example, with 32-bit keys and r = 8, each level handles one byte with up to 256 branches. Depth drops from 32 to 4, though each node may require a larger branch array. Practical implementations often use sub-tables, branch bitmaps, or compressed branches to avoid allocating 2^r pointers at every node.

Radix tries can reduce node traversals and exploit bit shifts and masks. In return, larger nodes can increase memory footprint and degrade cache locality when branches are sparse.

### 5.1. Byte-by-Byte Trie

Suppose keys are 32-bit unsigned integers, split into four bytes:

~~~text
b3 = (x >> 24) AND 255
b2 = (x >> 16) AND 255
b1 = (x >> 8)  AND 255
b0 = x AND 255
~~~

Each byte can serve as a branch index across four levels. Keys sharing high bytes share top levels. When data has common prefixes or favorable distributions, this can lower cost compared to a comparison tree.

## 6. Predecessor and Successor Structures for Integer Universes

An important problem on ordered keys is **predecessor/successor**:

- `Predecessor(x)`: the largest key in the set strictly smaller than x.
- `Successor(x)`: the smallest key in the set strictly larger than x.

Balanced search trees answer both queries in O(log n). For integer key universes of width w, bit-exploiting structures achieve time bounds dependent on w.

### 6.1. van Emde Boas Tree

A van Emde Boas tree (vEB) supports membership, insertion, deletion, minimum, maximum, predecessor, and successor on an integer universe of size U. When U is a power of 2 and keys have w = log2(U) bits, operations take O(log w), or O(log log U), in the standard model.

The idea is splitting keys into two parts:

~~~text
high(x) = floor(x / sqrt(U))
low(x)  = x mod sqrt(U)
~~~

A summary structure records which `high` clusters hold elements; each cluster is a sub-structure storing `low` values. Predecessor queries can look inside the current cluster or consult `summary` to locate the closest preceding populated cluster.

vEB achieves very fast query time in key width, yet the classical version uses O(U) space even when storing few keys. Therefore, it is not automatically suitable for wide 32-bit or 64-bit universes. Space-optimized variants reduce waste at the cost of added complexity.

### 6.2. X-Fast and Y-Fast Tries

An x-fast trie stores existing prefixes at multiple lengths and uses hash tables to locate the longest matching prefix. It supports predecessor in O(log w) expected time, but requires O(nw) space for prefixes.

A y-fast trie pairs an x-fast trie for locating groups with small search trees inside each group. This design achieves O(log w) expected predecessor time and O(n) space in the standard model. It is an advanced option when ordered queries on fixed-width integer keys are needed and space must be smaller than an x-fast trie.

These structures are more complex than AVL or red-black trees. Choose them only when predecessor/successor query volume is high, latency limits matter, and the key universe has a suitable width.

## 7. Integer Sorting and Comparison Lower Bounds

Sorting clearly illustrates the advantage of exploiting integer keys.

### 7.1. Comparison-Based Sorting

Merge sort and heap sort take O(n log n) time; quicksort takes O(n log n) average time but O(n²) worst-case without safeguards. In the comparison-only model, general sorting requires Ω(n log n) comparisons in the worst case.

### 7.2. Counting Sort

If integer keys lie in a small range [0, U - 1], counting sort counts occurrences of each key:

~~~text
count = array_of_zero(U)
for x in input:
    count[x] = count[x] + 1

for key from 0 to U - 1:
    repeat count[key] times:
        output key
~~~

Time is O(n + U), auxiliary space is O(U) if only counts are stored and output is accounted for separately. When U is not large compared to n, counting sort can beat comparison sorting. When U is huge and n is small, allocating and scanning U slots makes it unsuitable.

### 7.3. Radix Sort

Radix sort sorts digit by digit or bit group by bit group. Processing r bits per pass takes roughly `ceil(w / r)` passes. Using stable counting sort per pass gives time commonly expressed as:

~~~text
O((n + 2^r) × ceil(w / r))
~~~

With w and r fixed by key type, pass count and count-table size are bounded, so runtime can be nearly linear in n. Radix sort requires a stable per-pass sort to preserve the ordering established by earlier digits.

### 7.4. Signed Integers

When sorting signed integers using radix passes over two's complement representations, raw unsigned bit order does not match signed arithmetic order. For a w-bit word, transform keys by flipping the sign bit:

~~~text
ordered_key = unsigned_key XOR (1 << (w - 1))
~~~

This transformation places negative numbers before zero and positive numbers after, in ascending unsigned order. Perform it using an unsigned type of sufficient w-bit width to avoid overflow or undefined shift behavior in specific languages.

## 8. Comparing the Alternatives

Let n be the number of stored keys, U be the key universe size, and w be key bit width:

| Structure | Search / Membership | Predecessor / Successor | Typical Space | Strengths |
|---|---:|---:|---:|---|
| AVL / Red-black tree | O(log n) | O(log n) | O(n) | Ordered, supports general keys |
| Direct-address table | O(1) worst-case | O(U) by scanning; can add auxiliary structures | O(U) | Very fast on small universes |
| Hash map | O(1) expected | No native ordering | O(n) expected | Fast membership, large and sparse universes |
| Binary trie | O(w) | O(w) with appropriate traversal | O(nw) simple version | Exploits key bits |
| Patricia / compressed trie | O(w) | O(w) | Typically O(n) nodes | Compresses shared prefixes |
| Van Emde Boas | O(log w) | O(log w) | O(U) classical version | Very fast order queries on integer universes |
| Y-fast trie | O(log w) expected | O(log w) expected | O(n) | Fast predecessor with linear space |

Complexity bounds reflect standard models; real performance depends on implementation, key width, cache behavior, memory footprint, and hash assumptions. Do not compare O(log w) against O(log n) while forgetting that w may be 32 or 64 while n varies with data scale.

## 9. Signed Keys, Duplicate Keys, and Ordering Rules

### Signed Keys

Tries and radix tries require a uniform bit ordering. For signed integers, decide whether the desired order is unsigned bit order or signed arithmetic order. If ascending arithmetic order is needed, apply an appropriate sign-bit transformation or handle negative and non-negative branches separately.

### Duplicate Keys

A set only records presence or absence. If the problem is a multiset or maps multiple records to the same key, leaves or slots must store a counter, value list, or record references. When deleting a record, remove the key from the structure only when no records with that key remain.

### Consistent Comparisons

Comparison trees require a total order or a consistent comparator. If a comparator treats two distinct keys as equal, the tree can overwrite entries or fail to find elements as expected. Bit-based structures also need stable key width and normalization rules across insertion, lookup, and deletion.

## 10. Choosing a Structure by Requirements

Start from the primary operations and key universe shape:

1. **Membership or exact mapping only:** use a hash map when the universe is wide and sparse; use a direct-address table or bitmap when the universe is small.
2. **Ordering, min/max, predecessor/successor, and range queries:** use a balanced tree for simplicity and flexibility; consider Y-fast or vEB if the integer universe is fixed and order-query speed is critical.
3. **Fixed-width keys where bit structure can be exploited:** consider a binary trie, Patricia trie, or radix trie.
4. **Sorting many integer keys in a small universe:** counting sort can achieve O(n + U).
5. **Sorting fixed-width integer keys:** radix sort can leverage bit groups to bypass the comparison-model Ω(n log n) bound.
6. **Disk-resident data or page-oriented queries:** a B-tree or variant may still fit better because it optimizes block reads/writes.

Do not choose a structure merely because keys are integers. If U is huge, direct addressing and classical vEB can consume excessive memory. If the application requires ordered traversal and range queries, a hash map—despite fast membership—cannot replace an ordered tree.

## 11. Key Takeaways

Comparison-based search trees require only an ordering relation between keys and typically yield O(log n) operations when balanced. Structures specialized for integer keys additionally exploit bits, machine-word operations, and value ranges: direct tables offer O(1) operations with O(U) space; tries scale with width w; vEB and Y-fast tries support fast predecessor/successor in w; counting sort and radix sort leverage value ranges or integer representations to sort.

The right choice depends on n, U, w, key density, and query types. Clarify the computational model, invariants to preserve, and memory cost before deciding. Integer-key structures can beat comparison-model bounds on suitable problems, while balanced trees remain a strong choice when general ordering and predictable behavior are needed.
