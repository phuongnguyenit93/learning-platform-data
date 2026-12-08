# Cost by Key Length and Alphabet Size

A **trie** (*prefix tree*) stores string keys along character-by-character paths. Each edge represents one character; a path from the root to a node represents a prefix. Consequently, searching for a key walks character by character rather than comparing the whole key against many other keys as in search trees or hash tables.

To analyze trie cost accurately, three quantities must be distinguished:

- **L**: length of the key or query, measured in the character unit used by the trie.
- **σ**: alphabet size, i.e., the number of symbols that can occur.
- **N**: actual number of nodes in the trie, corresponding to the number of distinct prefixes stored.

Lookup time is typically O(L) when each step selects a child edge in O(1). Memory, however, can be O(Nσ) if each node allocates a child array for the whole alphabet, or close to O(N) edges if only actually occurring branches are stored. Therefore, **alphabet size strongly impacts representation and memory, even though the number of steps along a key still depends mainly on key length**.

This lesson belongs to the **Tries and String Indexes** chapter of the data structures module. We will compare dense child arrays, sparse child hash tables, and ordered child structures; analyze search, insert, delete, prefix queries, and enumerating keys with a common prefix; and contrast tries with hash tables and search trees.

## Learning Objectives

After this lesson, you can:

- Distinguish key length L, alphabet size σ, and trie node count N.
- Explain why searching for a key in a trie typically takes O(L), independent of the direct key count K.
- Compute memory usage for dense child arrays and sparse hash tables.
- Analyze costs when each node uses an array, hash map, or ordered map.
- Describe the costs of insert, search, delete, prefix search, and enumerating keys sharing a prefix.
- Explain the impact of large alphabets, Unicode, normalization, and character units.
- Compare tries with hash tables, sorted arrays, and balanced BSTs.
- Select a trie representation suited to the alphabet, branching density, workload, and memory limits.

## 1. Three Quantities Not to Confuse

Suppose we store the words:

~~~text
to, tea, ted, ten, in, inn
~~~

A trie shares common prefixes. Words starting with `te` share the first two edges; `in` and `inn` share the edge `i -> n`.

~~~text
(root)
  ├── t
  │   ├── o*
  │   └── e
  │       ├── a*
  │       ├── d*
  │       └── n*
  └── i
      └── n*
          └── n*
~~~

The * marks a node ending a key. A node representing a prefix is not necessarily a complete key: for example, `te` is a prefix of `tea`, `ted`, and `ten`, yet is not necessarily marked terminal.

### Key Length L

L is the number of symbols traversed for a key. For the key `ten`, L=3 if the trie steps by Unicode code point or plain ASCII character.

In algorithm analysis, L is typically the length of the query under consideration. If all keys have maximum length L_max, we can use L_max as a bound for an operation.

### Alphabet Size σ

σ is the number of symbols that can appear at each position:

- Lowercase English letters: σ=26.
- ASCII characters: up to 128 codes, or 256 byte values if storing bytes.
- UTF-8 bytes: σ=256 possible values.
- Unicode code points: symbol space of over one million possible values, depending on conventions excluding surrogates and unassigned characters.

Not every node has all σ branches. Let d_v be the actual number of children at node v; always d_v ≤ σ.

### Node Count N and Key Count K

N is the number of nodes created by distinct prefixes, including the root. If storing K keys with total symbol length M, then:

\[
N\le 1+M.
\]

Equality holds when keys share virtually no common prefixes. When many keys share long prefixes, N is considerably smaller.

N does not necessarily equal K: one node can be a prefix of multiple keys, and a terminal node can simultaneously have children.

## 2. Why Is Search Typically O(L)?

To search for the key `word`, start at the root and follow each symbol sequentially:

1. Read the first character.
2. Find the corresponding edge in the current node's children.
3. Move to the child node.
4. Repeat until all L characters are processed.
5. Check whether the final node is marked terminal.

If each edge lookup takes O(1), total time is:

\[
T_{\text{search}}(L)=O(L).
\]

This cost does not grow with K merely because more keys are added to the trie. If keys have length at most L, the search path still traverses at most L edges.

### Why Must Terminal Still Be Checked?

Suppose the trie stores `carpet`. The path `c -> a -> r` exists, yet if the key `car` was never inserted, node `r` is not necessarily terminal. A query for `car` can finish traversing the path and still not be a key in the set.

Thus, exact search requires two conditions:

- A path exists for all symbols of the key.
- The final node is marked as end-of-key.

Checking a prefix differs from checking an exact key: a prefix only requires the path to exist, without requiring the final node to be terminal.

## 3. Representation A: Dense Child Array

If the alphabet is fixed and small, each node can store an array of σ child slots. For the lowercase English alphabet, map `a -> 0`, `b -> 1`, ..., `z -> 25`.

Example:

~~~text
Alphabet a-z:
children[0]  = child_for_a
children[1]  = child_for_b
...
children[17] = child_for_r
...
children[25] = child_for_z

If an edge does not exist, the corresponding slot is `None`.
~~~

Each character is converted to an index and accessed directly:

\[
child=children[index(character)].
\]

If mapping a character to an index is O(1), looking up an edge is O(1) worst-case. Therefore:

- Search: O(L).
- Insert: O(Lσ) worst-case if each new node must initialize a σ-slot array; for a fixed alphabet like 26 letters, σ is a constant so this is usually written O(L).
- Delete: O(L) to walk to the key and clear links along the path; if the implementation actively clears/reinitializes all slots of each child array, reclamation cost can add O(Lσ).
- Iterating all branches of a node: O(σ), including empty positions if scanning the entire array.

### Space of a Dense Array

Each node allocates σ child slots, even if only one or two branches actually exist. With N nodes:

\[
S_{\text{dense}}=O(N\sigma).
\]

For instance, if σ=26 and each node averages only 2 actual edges, most child slots remain `None`. A dense array can be fast and simple, yet wastes memory when the trie is sparse.

Note: initializing a new σ-slot array takes O(σ) in the standard model. Hence stating insert is O(L) implicitly assumes σ is fixed or child-array allocation is treated as constant time.

### When Is It Suitable?

- Small, fixed alphabet, such as 26 letters.
- Many nodes with high child density.
- Desire for fast, predictable edge access.
- Enough memory to allocate σ slots per node.

For Unicode code points, allocating over a million slots per node is impractical; dense arrays are only suitable when symbols have already been mapped to a small alphabet.

## 4. Representation B: Sparse Hash Map

Instead of allocating σ slots, each node stores only the edges that exist:

~~~text
Node "c":
children = {
    "a": node_a,
    "o": node_o,
    "u": node_u
}
~~~

Each node has d_v entries, where d_v is the actual child count. Looking up an edge in a hash map typically takes O(1) expected/amortized time in the node's edge count.

Thus, assuming normal hash map behavior:

- Search: O(L) expected.
- Insert: O(L) expected.
- Delete: O(L) expected to find and prune the path.
- Iterating children: O(d_v) at a node, not O(σ).

A hash table can suffer a poor worst case under heavy hash collisions; when deterministic worst-case bounds are required, check the contract of the specific map structure. Do not state O(1) expected as a worst-case guarantee across all implementations.

### Space of a Sparse Hash Map

A tree-shaped trie with N nodes has exactly N−1 edges if not counting the root as an edge. Each edge stores a symbol and a reference to a child node:

\[
S_{\text{sparse}}=O(N+E)=O(N),
\]

where E=N−1.

The O(N) bound describes node and edge counts; in practice, there is also overhead for the dictionary/hash table at each node, spare bucket capacity, object headers, and references. An empty dictionary can also carry its own cost if the implementation creates one for every leaf.

### When Is It Suitable?

- Large or changing alphabet.
- Sparse trie where each node has only a few actual branches.
- Need to add symbols without reallocating large arrays.
- Hash table cost and memory complexity of many small maps are acceptable.

## 5. Representation C: Ordered Child Map

Some applications need to traverse branches in character order for lexicographical listing. Each node can then use a balanced map or sorted child structure.

If d_v is the child count at node v:

- Edge lookup with a balanced map: O(log d_v).
- Edge insert/delete: O(log d_v).
- Ordered child traversal: O(d_v).

Along a path of length L, lookup cost is bounded by:

\[
O\left(\sum_{v\text{ on path}}\log(d_v+1)\right)
\le O(L\log(\sigma+1)).
\]

If a sorted array is used instead of a balanced map, binary-searching an edge takes O(log d_v), yet inserting a new child may require shifting O(d_v) elements. Thus edge lookup cost must be distinguished from child-structure update cost.

### Comparing Three Child Storage Approaches

| Representation | Single Edge Lookup | Operation Cost for Key of Length L | Child Structure Space |
|---|---:|---:|---:|
| Dense σ-slot array | O(1) worst-case | O(L) search; O(Lσ) insert if initializing new slots | O(Nσ) |
| Sparse hash map | O(1) expected | O(L) expected | O(N+E), with hash overhead |
| Balanced map | O(log d_v) | O(L log(σ+1)) | O(N+E) plus metadata |
| Sorted child array | O(log d_v) | O(L log(σ+1)) | O(N+E); insert can be O(d_v) |

If only exact lookup is needed and the alphabet is small, a dense array is simple. If the alphabet is large and the trie is sparse, a hash map usually saves memory. If ordered enumeration or structured edge lookup bounds are needed, an ordered map is worth considering.

## 6. Insert and Delete Costs

### Insert

Inserting a key of length L:

1. Start at the root.
2. For each symbol, find the corresponding edge.
3. If the edge does not exist, create a child node.
4. Continue to the end of the key.
5. Mark the final node terminal and store any payload.

Time:

- Dense array: O(L) worst-case.
- Sparse hash map: O(L) expected.
- Ordered child map: O(L log(σ+1)) worst-case under the simple bound.

The number of new nodes created depends on the number of non-existent prefixes, not necessarily L. If a new key shares a long prefix with an existing key, only the missing suffix needs to be created.

### Delete

Deleting a key:

1. Follow the entire character path.
2. If the path does not exist or the final node is not terminal, delete nothing.
3. Clear the terminal marker and payload.
4. Walk backward along the traversed path; delete a child node if it is non-terminal and has no children.
5. Stop upon encountering a node still used by another key.

Traversing and cleaning up the path costs at most O(L) if edge operations are O(1), or O(L log σ) with an ordered map. You must not delete an entire shared prefix: for example, deleting `car` must not remove `cart`.

In the Python implementation later, the delete operation maintains a path list of up to L edges, using O(L) auxiliary space. Recursion can replace this list, in which case the call stack can also reach depth O(L).

### Why Is a Separate Terminal Needed?

A node can both end a key and have children. For example, inserting both `car` and `cart`: node `r` must be terminal while still keeping edge `t`. When deleting `car`, node `r` must remain to represent the prefix of `cart`.

## 7. Prefix Query and Result Enumeration Costs

Tries are specifically designed to excel at prefix queries.

### Checking Whether a Prefix Has a Path

`starts_with(prefix)` only needs to traverse L symbols. If all edges exist, return True:

\[
T_{\text{prefix-exists}}=O(L).
\]

The final node does not need to be terminal.

### Listing All Keys Starting with a Prefix

First, walk from the root to the node representing the prefix in O(L). Then traverse the subtree under that node to find terminal nodes.

Let:

- V_p: number of nodes visited in the prefix subtree.
- R: total number of symbols to emit across all result keys.

The cost can be described as:

\[
O(L+V_p+R).
\]

V_p depends on subtree size; R is the cost of constructing/writing results. If very many keys share a prefix, you cannot return them all in O(L) because the output itself is large.

If you only want to **count** keys with a prefix, you can store `subtree_terminal_count` metadata at each node. During insert/delete, update the counter along the path; after locating the prefix node, a prefix query can return the count in O(L). In return, every update must maintain the metadata and verify consistency.

### Lexicographical Enumeration

If `children` is a sorted alphabet array or an ordered map, iterating children in symbol order produces lexicographical order under the chosen comparison convention. With a standard hash map, traversal order is not lexicographical by default; you must sort edges or use an ordered structure.

## 8. Node Count and Memory by Total Key Length

Suppose there are K keys with total length:

\[
M=\sum_{j=1}^{K}|key_j|.
\]

Each character can create at most one new node, so:

\[
N\le 1+M.
\]

If keys share many prefixes, N decreases. Thus memory does not depend solely on key count K; it depends on the shared prefix structure.

### Prefix Sharing Example

Set A:

~~~text
car
cart
care
careful
~~~

The keys share the prefix `car`, so the beginning of the path is stored only once.

Set B:

~~~text
ax
by
cz
du
~~~

The keys share far fewer prefixes; the node count can approach the total character count plus one.

### Approximate Memory Formulas

For a sparse trie:

\[
S=O(N+E+K_{\text{payload}}),
\]

where E=N−1 and K_payload is the terminal/payload storage (if payloads have separate size). Ignoring payloads, the structural bound is O(N).

For a dense trie:

\[
S=O(N\sigma).
\]

These two formulas show that the same key set can consume vastly different memory depending on how `children` is represented. A large alphabet makes a dense trie vastly more expensive, even when each node has only one or two branches.

## 9. Impact of Alphabet Size σ

σ affects a trie in at least four ways:

1. **Number of slots if using a dense array:** every node needs σ positions.
2. **Possible branch count:** d_v cannot exceed σ.
3. **Child iteration cost:** a dense array may scan σ slots; a sparse map iterates d_v entries.
4. **Symbol normalization/mapping cost:** a large alphabet may require encoding symbols into IDs or using a hash map.

### Comparison Example

Suppose N=1,000,000 nodes:

| Alphabet | σ | Dense Slots by Scale |
|---|---:|---:|
| Lowercase a-z | 26 | 26,000,000 |
| Byte | 256 | 256,000,000 |
| Unicode code point (approx. scalar range) | over 1,000,000 | Over 1,000,000,000,000 |

The table counts theoretical child positions only, without multiplying by reference size or adding overhead. It illustrates why dense arrays are unsuitable for very large alphabets.

In practice, Unicode tries usually use sparse maps, radix trees, byte-oriented tries, or another symbol encoding. Do not allocate child arrays across the entire Unicode range for every node.

## 10. Unicode: How Is "Character Length" Measured?

For text, L is not always the number of characters the user sees.

A Unicode string can be measured by:

- **Byte:** number of bytes in an encoding such as UTF-8.
- **Code point:** number of Unicode code points in the string.
- **Grapheme cluster:** unit close to the visible character perceived by the user.

An accented letter can be represented by one precomposed code point or a base letter plus a combining mark. Two visually identical strings can have different code point representations.

Therefore, before inserting or searching, an application typically needs to decide:

- Whether to normalize Unicode (e.g., NFC).
- Whether to apply case folding.
- Whether to compare by byte, code point, or grapheme.
- Whether to strip diacritics, whitespace, or punctuation.
- Which collation/language rules apply.

### Complexity by Byte vs. by Code Point

If a trie walks UTF-8 bytes, L is the byte count; one visible character can span multiple edges. If a trie walks code points, L is the code point count. Both remain O(L) in the chosen unit, yet L takes different values.

Do not compare the performance of two implementations without specifying that they use the same symbol unit and the same normalization policy.

## 11. Compressed Paths (Radix Trie) and Cost Impact

A basic trie can create many single-child nodes. A **radix tree** or **compressed trie** compresses a chain of single edges into a longer edge label.

Example:

~~~text
Regular trie:

(root) - c - a - r - t

Radix trie:

(root) - "cart"
~~~

Compressing single paths reduces node objects and pointers, especially when keys are long and share few branches. However, traversing a long-labeled edge requires comparing a slice of characters:

- Search time remains O(L) because the total number of symbols checked along the path does not exceed key length plus the failing comparison.
- Node memory shrinks; edge labels must store strings or slices/offsets.
- Splitting an edge when inserting a new key may require creating a branching node and splitting the label.
- Deletion may merge single-child nodes to stay compressed.

A radix trie changes the layout and node count, yet does not eliminate the role of L. Alphabet size still influences how branches are stored at branching nodes.

## 12. Comparing Tries with Hash Tables and Balanced BSTs

| Structure | Exact Lookup | Prefix Query | Lexicographical Order | Memory |
|---|---|---|---|---|
| Trie | O(L) with O(1) edges | Natural, O(L + subtree/output) | Yes if traversing children in order | Depends on N, σ, and child storage |
| Hash table | O(L) expected to hash/compare string | Not natural; usually must scan keys | Not natural | O(K) entries plus key/payload |
| String Balanced BST | O(L log K) under string comparison bound | Can use range/prefix bounds | Yes via inorder | O(K) nodes plus key/payload |
| Sorted array | O(L log K) for string binary search | Can binary search prefix bounds | Built-in | O(K) entries plus key/payload |

A trie does not necessarily use less memory than a hash table. A long key can create many nodes and edges. A trie is usually worthwhile when the workload has many prefix queries, autocomplete, prefix routing, or heavy prefix sharing.

Hash tables are typically suitable when mainly exact lookup is needed without prefix queries. Balanced BSTs or sorted arrays are useful when global ordering and key range queries are needed.

## 13. Python Sparse Trie Implementation

The following example uses a dictionary for `children`. This is the sparse option: a node only stores characters that actually have edges.

~~~python
from __future__ import annotations


_MISSING = object()


class TrieNode:
    def __init__(self):
        self.children: dict[str, TrieNode] = {}
        self.value: object = _MISSING


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def _walk(self, text: str) -> TrieNode | None:
        node = self.root

        for char in text:
            node = node.children.get(char)
            if node is None:
                return None

        return node

    def insert(self, word: str, value: object = True) -> None:
        node = self.root

        for char in word:
            child = node.children.get(char)
            if child is None:
                child = TrieNode()
                node.children[char] = child
            node = child

        node.value = value

    def contains(self, word: str) -> bool:
        node = self._walk(word)
        return node is not None and node.value is not _MISSING

    def starts_with(self, prefix: str) -> bool:
        return self._walk(prefix) is not None

    def get(self, word: str, default=None):
        node = self._walk(word)
        if node is None or node.value is _MISSING:
            return default
        return node.value

    def delete(self, word: str) -> bool:
        node = self.root
        path: list[tuple[TrieNode, str, TrieNode]] = []

        for char in word:
            child = node.children.get(char)
            if child is None:
                return False

            path.append((node, char, child))
            node = child

        if node.value is _MISSING:
            return False

        node.value = _MISSING

        # Only delete nodes that are non-terminal and have no children.
        for parent, char, child in reversed(path):
            if child.value is not _MISSING or child.children:
                break
            del parent.children[char]

        return True


trie = Trie()
trie.insert("car", 1)
trie.insert("cart", 2)
trie.insert("care", 3)

assert trie.contains("car")
assert trie.contains("cart")
assert not trie.contains("ca")
assert trie.starts_with("ca")
assert trie.get("care") == 3

assert trie.delete("car")
assert not trie.contains("car")
assert trie.contains("cart")
assert trie.contains("care")
~~~

### Reading the Code via Invariants

- `children` holds only actually existing edges; σ slots are not allocated per node.
- `value` uses sentinel `_MISSING` to distinguish "not a key" from a valid payload of `None`.
- `_walk` only checks the path; it does not assert that the final node is terminal.
- `contains` checks both the path and the terminal marker.
- `starts_with` only requires the path to exist.
- `delete` clears the terminal marker first, then prunes only nodes with no payload and no children.

The example deletes `car` while keeping `cart` and `care`. Shared prefix nodes are not removed while still used by other keys.

The empty key (string of length 0) is represented by the root itself: inserting the empty key marks the root terminal; `starts_with("")` is always true, while exact lookup of the empty string depends on whether the root is terminal.

## 14. Estimating Cost by Workload

No single trie representation is best for every workload. Consider the following questions:

| Workload | Usually Suitable Choice | Reason |
|---|---|---|
| Small alphabet, heavy lookup/insert | Dense array | O(1) edge lookup, simple layout |
| Large alphabet, sparse trie | Sparse hash map | Stores only existing edges |
| Need ordered prefix listing | Ordered child map or sorted children | Traverses branches in order |
| Long keys, many single-child chains | Radix/compressed trie | Reduces nodes and pointers |
| Mainly exact lookup, no prefix needed | Hash table | Less dedicated prefix structure |
| Need global ordering and range queries | Balanced BST or sorted index | Supports key ordering |

### Branching Density Matters More Than σ Alone

Two tries with the same σ can have very different memory usage if d_v differs:

- Trie A has many nodes with d_v close to σ; a dense array may make sense.
- Trie B has millions of nodes, each with only 1–2 children; a sparse map is usually more economical.

An intuitive metric is the fill ratio:

\[
\rho=\frac{E}{N\sigma}.
\]

For a tree-shaped trie, E=N−1, so this ratio is typically very low when σ is large. Dense arrays must reserve space for absent edges; sparse representations retain only E edges.

ρ alone does not dictate the choice because pointer sizes, hash map overhead, cache locality, and allocation costs also matter. However, it helps spot cases where dense arrays waste memory dramatically.

## 15. Common Mistakes

1. **Confusing L with K:** key length L determines the characters traversed; K is the number of stored keys.
2. **Confusing σ with N:** σ is alphabet size; N is the actual prefix/node count.
3. **Saying tries are always O(L) without stating how children are stored:** dense arrays give O(1) worst-case; hash maps typically give O(1) expected; ordered maps give O(log d).
4. **Ignoring the terminal marker:** having a path does not mean the full key exists.
5. **Using dense arrays for Unicode:** every node would need far too many slots.
6. **Assuming sparse maps have zero overhead:** dictionaries/hash tables have spare buckets and metadata.
7. **Forgetting that shared prefixes reduce node count:** N depends on distinct prefixes, not only key count.
8. **Deleting an entire branch when deleting one key:** can lose other keys sharing the prefix.
9. **Confusing exact search with prefix search:** exact search needs terminal; prefix search only needs a path.
10. **Assuming tries return prefix results in O(L):** requires subtree traversal or maintained count metadata.
11. **Forgetting output cost:** enumerating k keys totaling R symbols takes at least Ω(R).
12. **Assuming hash maps are always O(1) worst-case:** specify expected/amortized and hashing assumptions.
13. **Assuming hash maps iterate in lexicographical order:** iteration order is not a lexicographical contract.
14. **Not specifying the Unicode unit:** byte, code point, and grapheme can give different L.
15. **Ignoring Unicode normalization:** visually identical strings can have different encodings.
16. **Forgetting radix compression cost:** fewer nodes, yet edge labels must be compared and split/merged on updates.
17. **Using a trie for exact lookup without comparing workloads:** a hash table can be more compact if prefixes are unnecessary.
18. **Ignoring payloads:** storing large records/values can dominate memory, far exceeding node costs.

## 16. Self-Check Exercises

**Question 1.** Distinguish L, σ, N, and K in trie analysis. Which quantity primarily determines the step count of exact search?

**Question 2.** A trie stores 10,000 keys, each up to 20 symbols long. Why does exact search not need to scan 10,000 keys?

**Question 3.** With N=100,000 nodes and σ=26, how many child slots does a dense array allocate under the simple bound? Exclude bytes and overhead.

**Question 4.** A trie has N nodes and is a connected tree. How many edges does it have? Why does a sparse child map store O(N) edges?

**Question 5.** When does a child hash map give O(L) expected time? Why should it not be called a worst-case guarantee?

**Question 6.** If each node uses a balanced map, what is the simple bound for searching a key of length L?

**Question 7.** A trie has a path for `car`, yet node `r` is not terminal. What do `contains("car")` and `starts_with("car")` return?

**Question 8.** When deleting `car` from a trie containing `car`, `cart`, and `care`, why must node `r` not be deleted?

**Question 9.** To list all keys starting with prefix p, besides O(|p|) to find the prefix node, what other costs must be accounted for?

**Question 10.** Why can dense arrays be fast yet memory-hungry when σ is large and d_v is small?

**Question 11.** Two Unicode strings look identical yet use different accent encodings. What must be done before putting them in a trie if they should be treated as the same key?

**Question 12.** Compare tries and hash tables when a workload has only exact lookups vs. when it has many prefix queries.

**Question 13.** What kind of overhead does a radix trie reduce? Why does time still depend on total symbol length L?

**Question 14.** If you want to count keys with a prefix in O(L), what metadata can be stored at each node and when must it be updated?

### Answer Hints

1. L is key/query length; σ is possible symbol count; N is distinct prefix/node count; K is terminal key count. Exact search mainly traverses L symbols.
2. Search follows a single character path from the root rather than comparing against each key in turn. If each edge is looked up in O(1), time is O(L).
3. **2,600,000 slots** (100,000 × 26).
4. **N−1 edges**, since a connected tree with N nodes has exactly N−1 edges. A sparse map stores only existing edges, hence O(N).
5. Each character is looked up in a hash map at O(1) expected/amortized cost under normal hashing assumptions; bad collisions can make cost higher.
6. \(O(L\log(\sigma+1))\) under the simple bound, or the sum \(O(\sum \log(d_v+1))\) over nodes on the path.
7. `contains("car")` returns False because it is not terminal; `starts_with("car")` returns True because the path exists.
8. Node `r` is still a prefix and has children `t`, `e` for keys `cart` and `care`; only clear the terminal marker of `car`.
9. The number of nodes visited in the subtree, the number of matching keys, and total output length; describable as O(L+V_p+R).
10. Every node reserves σ slots including empty positions; when σ is large and few actual edges exist, most memory is wasted.
11. Normalize Unicode per a policy like NFC and define case folding/collation rules before insert/search.
12. Hash tables usually fit exact lookup; tries naturally support prefixes, autocomplete, and prefix traversal, though they may cost more nodes/pointers.
13. Radix tries merge single-child paths, reducing node and pointer count; symbols along edge labels still need comparison, so total work depends on L.
14. Store the number of terminals in the subtree (`subtree_terminal_count`); update along the insert/delete path and read after walking to the prefix node.

## Summary

Key length **L**, alphabet size **σ**, prefix node count **N**, and key count **K** are distinct quantities. With O(1) edge lookup, exact search/insert/delete on a key of length L is typically O(L), yet how `children` is stored governs actual memory and operational cost.

Dense arrays yield O(1) worst-case per edge at the cost of O(Nσ) slots. Sparse hash maps store only actual edges, achieving O(L) expected time and O(N+E)=O(N) edge structure at the cost of hash-table overhead. Ordered child maps yield an O(L log(σ+1)) bound and support ordered branch traversal. Tries support prefix queries naturally; enumerating results still requires subtree traversal and emitting output.

For large alphabets or Unicode, avoid allocating child arrays across the entire symbol space; choose sparse maps, radix tries, or a suitable alphabet encoding. Always specify the length unit (byte, code point, or grapheme), normalization policy, and terminal marker. Choose a representation based on **branching density, alphabet size, prefix workload, and memory budget**, not just the O(L) complexity alone.
