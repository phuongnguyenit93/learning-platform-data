# Storing Branches with Arrays, Hash Tables, or Ordered Edge Sets

In a **trie**, each node represents a prefix and its outgoing edges represent the next character. How child edges are stored directly affects memory, lookup speed, insertion/deletion, and the ability to traverse the dictionary in order. Three common options are **fixed arrays**, **hash tables**, and **ordered maps/edge sets**.

No single storage method is best for every dataset. Fixed arrays fit small, predetermined alphabets; hash tables fit sparse branches needing fast lookup; ordered structures fit enumerating branches in order or finding the next edge. You need to consider the actual branching factor of each node, the alphabet size, and the types of queries the application performs.

This lesson uses the notation:

- \(\sigma\): number of possible characters in the alphabet.
- \(m(v)\): actual number of child edges of node v.
- \(L\): length of the string to search/insert.
- \(N\): number of trie nodes.

After this lesson, you can:

1. Explain how child edges are represented using arrays, hash maps, and ordered maps.
2. Compare lookup, insertion, deletion, and branch traversal times across approaches.
3. Estimate memory usage in terms of \(\sigma\), \(m(v)\), and node count.
4. Choose the right representation for autocomplete, dictionaries, and prefix queries.
5. Implement three trie versions and verify identical results.
6. Recognize the effects of Unicode, string normalization, and lexicographical order.

## 1. How Does a Trie Store Prefixes?

A trie is a search tree for strings. Each edge carries a character; a path from the root to a node forms a prefix. A node has a terminal flag to mark a complete word. A node can simultaneously end a word and have further children.

Example storing the words an, anh, bao:

~~~text
                 (root)
                 /    \
               a        b
               |        |
               n        a
             terminal   |
               |        o*
               h*

* = terminal (end-of-word marker)
~~~

In the diagram, the path a → n is the word an, while a → n → h is the word anh. The two words share the prefix an, so the trie does not have to store that entire prefix twice.

A node typically needs:

- `children`: mapping from edge character to child node.
- `terminal`: indicates whether the path to the current node forms a word in the set.

Key invariants:

1. Each character on the path corresponds to exactly one edge.
2. Every node (except the root) has exactly one parent node in the trie.
3. `terminal` only marks the end of a word; do not infer it from whether the node has children.
4. A word is found when all characters are traversed and the final node has `terminal = true`.
5. A prefix exists when the entire prefix is traversed without hitting a missing edge, even if the final node is not terminal.

## 2. The Child Edge Storage Problem

Suppose at node v, there are up to \(\sigma\) possible next characters, yet only \(m(v)\) characters actually appear. We need a structure that answers:

> Given character c, where is the child node along edge c?

Three choices:

1. **Fixed array:** the position of c is computed directly from the character code or a lookup table.
2. **Hash table:** uses character c as the key, returning the corresponding child node.
3. **Ordered map:** stores `(character, child node)` pairs sorted by character order.

The difference lies in the trade-off between reserving space for every possible character and storing only the characters that actually occur.

## 3. Fixed Array: Direct Access by Alphabet

If the alphabet is small and fixed, each node can store an array of \(\sigma\) slots. Characters are mapped to indices:

\[
index(c)=code(c)-code('a')
\]

For the alphabet a through z, the array has 26 slots:

- `children[0]` is edge a.
- `children[1]` is edge b.
- ...
- `children[25]` is edge z.

If an edge does not exist, the corresponding slot holds `None` or a null pointer.

### Lookup and Updates

To find edge c, compute `index(c)` and read `children[index]`. No scanning across other edges is required:

- Edge lookup: O(1).
- Adding a new edge: O(1).
- Deleting an edge: O(1) to set the slot to null.
- Iterating edges in alphabetical order: O(\(\sigma\)) if scanning the entire array.

For a string of length L, searching or inserting takes O(L) time, since each character is processed in O(1).

### Example

~~~text
children of a node (alphabet a-z):

index:     0  1  2  3  4  5 ... 25
char:      a  b  c  d  e  f ...  z
child:     -  B  -  -  E  - ...  -

Only edges b and e exist.
~~~

### Advantages and Limitations

**Advantages**

- Very fast edge lookup with predictable timing.
- Simple structure; no hash collisions.
- Naturally iterates in alphabetical order by scanning indices in ascending order.
- Each edge has a fixed slot, easy to inspect and update.

**Limitations**

- Every node must allocate \(\sigma\) slots, even if only one or two edges exist.
- Reference memory is O(\(N\sigma\)), which can be huge for wide alphabets.
- Requires mapping characters to indices and validating out-of-alphabet characters.
- A full Unicode array is impractical: you cannot allocate hundreds of thousands or over a million slots for every node.

Fixed arrays fit small alphabets such as English lowercase letters, digits, instruction codes, or constrained symbol sets.

## 4. Hash Table: Store Only Existing Edges

Instead of allocating \(\sigma\) slots for every node, use a hash map:

~~~text
children = {
    'b': node_B,
    'e': node_E
}
~~~

Each key is an edge character; the value is the child node. A node stores only characters that actually have edges.

### Complexity

With a well-implemented hash map:

- Edge lookup: O(1) expected.
- Adding an edge: O(1) expected/amortized.
- Deleting an edge: O(1) expected/amortized.
- Iterating all edges: O(\(m(v)\)).

Because each step follows one character, searching a string of length L takes O(L) expected time; inserting also takes O(L) expected time, excluding input string processing cost.

### Collisions and Worst Case

A hash map can experience **collisions** when two keys map to the same storage bucket. Modern hash structures use collision resolution and table resizing to maintain good performance under normal conditions. Still, O(1) is an expected/amortized bound assuming suitable hashing; worst-case behavior can be worse depending on implementation and key distribution.

### Advantages and Limitations

**Advantages**

- Stores only actual edges, fitting nodes with few branches.
- Does not require knowing a fixed alphabet upfront.
- Supports Unicode characters if the language and hash map support string/character keys.
- Lookup, insert, and delete APIs are typically simple.

**Limitations**

- Does not automatically preserve lexicographical key order.
- Enumerating edges alphabetically requires sorting keys, typically costing O(\(m\log m\)) at that node.
- Has overhead for the hash table, buckets, and metadata.
- O(1) time is expected/amortized, not a worst-case guarantee across all implementations.

A hash map is usually a good default when the trie is sparse and the application primarily searches or inserts by prefix.

## 5. Ordered Map or Edge Set

A node can store edges in an **ordered map**: the key is the character, the value is the child node, and keys are maintained in order. The underlying structure is typically a balanced search tree or an equivalent ordered structure.

With \(m(v)\) child edges:

- Finding an edge: O(\(\log m(v)\)).
- Adding an edge: O(\(\log m(v)\)).
- Deleting an edge: O(\(\log m(v)\)).
- Iterating edges in order: O(\(m(v)\)).

For a string of length L, searching or inserting takes:

\[
O\left(\sum_{i=0}^{L-1}\log(m(v_i)+1)\right)
\]

and is bounded above by O(L log(\(\sigma+1\))).

### Why Is Ordering Needed?

An ordered map is useful when you need to:

- List words starting with a prefix in lexicographical order.
- Find the next edge or closest edge in order.
- Produce deterministic iteration independent of insertion order.
- Generate ordered output without re-sorting keys at every node.

### Ordered Map and Sorted Vector Are Not the Same

A simple array-based implementation keeps a sorted list of `(character, child node)` pairs. Positions can be found with O(log m) binary search, yet inserting or deleting shifts elements, costing O(m).

If O(log m) insertion/deletion is needed, use a balanced search tree or true ordered map. The table below distinguishes them clearly:

| Ordered Structure | Edge Lookup | Edge Insert/Delete | Ordered Traversal |
| --- | --- | --- | --- |
| Balanced ordered map | O(log m) | O(log m) | O(m) |
| Sorted array/list | O(log m) | O(m) due to shifting elements | O(m) |

Standard Python has no built-in tree-based key-ordered map. `dict` preserves insertion order in modern Python versions, yet **insertion order is not lexicographical order**. The implementation section below uses a sorted list to illustrate ordered edge storage and explicitly notes the insertion cost.

## 6. Comparing the Three Storage Approaches

Let \(m\) be the number of child edges of a node and \(\sigma\) be the alphabet size.

| Criterion | Fixed Array | Hash Map | Ordered Map |
| --- | --- | --- | --- |
| Storage per node | \(\sigma\) slots | Roughly O(m) entries + overhead | O(m) entries + overhead |
| Edge lookup | O(1) worst-case | O(1) expected | O(log m) |
| Edge insertion | O(1) | O(1) expected/amortized | O(log m) |
| Edge deletion | O(1) | O(1) expected/amortized | O(log m) |
| Ordered edge iteration | O(\(\sigma\)) | Needs sorting: O(m log m) | O(m) |
| Alphabet | Small, fixed, or mappable | Flexible | Flexible |
| Ordering behavior | By alphabet index | Not guaranteed by key | Ordered |
| Best suited for | Dense branching, small alphabet | Sparse trie, frequent lookups | Ordered traversal needed |

### Total Trie Memory

If a trie has N nodes and each node has an array of \(\sigma\) slots, child slot storage is O(\(N\sigma\)). With a hash map or ordered map, the total number of edges in a single-rooted trie tree is N−1, so edge entries total O(N); per-map and per-node overhead remains significant.

Do not look solely at the maximum edge count. Consider **branching density**:

\[
density(v)=\frac{m(v)}{\sigma}.
\]

If most nodes have very low density, a fixed array can waste many null slots. If many nodes hold nearly all possible edges, an array can be faster and simpler than a hash map.

## 7. Impact on Trie Operations

### Searching for a Word

Start from the root and look up the edge for each character in turn. If an edge is missing, the word does not exist. If the entire string is traversed, check `terminal`.

| Edge Storage Method | Cost to Search String of Length L |
| --- | --- |
| Fixed array | O(L) |
| Hash map | O(L) expected |
| Ordered map | O(L log(\(\sigma+1\))) |
| Sorted list | O(L log \(\sigma\)) for edge lookup |

These bounds assume single-character operations take constant time; for long Unicode strings by byte or complex comparators, character processing costs must also be factored in.

### Inserting a Word

Follow existing characters; if an edge is missing, create a child node and link it into `children`. Finally set `terminal = true`.

Complexity is similar to search, though adding an edge has different costs depending on representation. With a sorted list, inserting a new edge in the middle of the list may shift O(m) entries at that node.

### Deleting a Word

Deleting a word typically consists of two steps:

1. Find the word's final node and clear the terminal flag.
2. Walk backward along the traversed path, removing nodes that are neither terminal nor have children; stop when hitting a node still shared by another word.

Deleting an edge from `children` costs according to the chosen structure: O(1) for an array, O(1) expected for a hash map, O(log m) for a balanced ordered map, and O(m) for a sorted list.

### Prefix Search and Suggestion Enumeration

`starts_with(prefix)` only needs to determine whether the path for prefix exists; the final node does not have to be terminal. Path traversal complexity matches word search.

To list words starting with prefix, first walk to the prefix node, then traverse the subtree. An ordered map can emit results in natural edge order. With a hash map, child keys must be sorted at each node if stable lexicographical results are required.

Let P be prefix length, V be the number of nodes visited in the subtree, and R be the total number of characters of returned words. Basic traversal costs O(P + V + R) if each node can iterate directly over existing edges. A fixed array must scan up to \(\sigma\) slots per node, costing O(P + \(\sigma V\) + R); when \(\sigma\) is a small constant, this remains linear in V. With a hash map, add the sorting cost \(\sum_v O(m(v)\log(m(v)+1))\) across visited nodes to guarantee lexicographical order.

## 8. Lexicographical Traversal

A trie can return all words in order by traversing child edges in ascending character order:

~~~text
collect(node, path):
    if node.terminal:
        emit path

    for each edge (character, child) in ascending order:
        collect(child, path + character)
~~~

Each edge storage style supports this loop differently:

- **Fixed array:** iterate indices from 0 to \(\sigma-1\); order is right if indices reflect the desired alphabet order.
- **Hash map:** retrieve key list, sort, then iterate; sorting at a node with m edges costs O(m log m).
- **Ordered map:** iterator yields edges in order; no extra sorting needed.
- **Sorted list:** edge pairs are already kept in order; iterate directly.

Lexicographical order depends on character comparison rules. Unicode/code point order does not necessarily match natural-language order, case-insensitive order, or a locale's collation rules.

## 9. Python Implementations with Three Edge Storage Approaches

The three classes below share the same basic API: `insert`, `contains`, `starts_with`, and `words_with_prefix`.

- `ArrayTrie`: 26-slot array, accepting only a through z.
- `HashTrie`: dictionary, supporting Unicode characters by code point.
- `OrderedListTrie`: edge list kept sorted by character; looks up edges via binary search, while insertion may shift O(m) elements.

~~~python
class ArrayNode:
    def __init__(self):
        self.children = [None] * 26
        self.terminal = False


class ArrayTrie:
    def __init__(self):
        self.root = ArrayNode()

    @staticmethod
    def _index(char):
        if len(char) != 1 or not ("a" <= char <= "z"):
            raise ValueError("ArrayTrie accepts only characters a-z")
        return ord(char) - ord("a")

    def insert(self, word):
        node = self.root
        for char in word:
            index = self._index(char)
            if node.children[index] is None:
                node.children[index] = ArrayNode()
            node = node.children[index]
        node.terminal = True

    def _walk(self, text):
        node = self.root
        for char in text:
            node = node.children[self._index(char)]
            if node is None:
                return None
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.terminal

    def starts_with(self, prefix):
        return self._walk(prefix) is not None

    def words_with_prefix(self, prefix):
        node = self._walk(prefix)
        if node is None:
            return []

        result = []
        path = list(prefix)

        def visit(current):
            if current.terminal:
                result.append("".join(path))
            for index, child in enumerate(current.children):
                if child is not None:
                    path.append(chr(ord("a") + index))
                    visit(child)
                    path.pop()

        visit(node)
        return result


class HashNode:
    def __init__(self):
        self.children = {}
        self.terminal = False


class HashTrie:
    def __init__(self):
        self.root = HashNode()

    def insert(self, word):
        node = self.root
        for char in word:
            if char not in node.children:
                node.children[char] = HashNode()
            node = node.children[char]
        node.terminal = True

    def _walk(self, text):
        node = self.root
        for char in text:
            node = node.children.get(char)
            if node is None:
                return None
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.terminal

    def starts_with(self, prefix):
        return self._walk(prefix) is not None

    def words_with_prefix(self, prefix):
        node = self._walk(prefix)
        if node is None:
            return []

        result = []
        path = list(prefix)

        def visit(current):
            if current.terminal:
                result.append("".join(path))
            for char in sorted(current.children):
                path.append(char)
                visit(current.children[char])
                path.pop()

        visit(node)
        return result


class OrderedListNode:
    def __init__(self):
        # List of (character, child node), always sorted ascending by character.
        self.children = []
        self.terminal = False


class OrderedListTrie:
    def __init__(self):
        self.root = OrderedListNode()

    @staticmethod
    def _locate(children, char):
        low, high = 0, len(children)
        while low < high:
            mid = (low + high) // 2
            if children[mid][0] < char:
                low = mid + 1
            else:
                high = mid
        found = low < len(children) and children[low][0] == char
        return low, found

    def insert(self, word):
        node = self.root
        for char in word:
            index, found = self._locate(node.children, char)
            if not found:
                node.children.insert(index, (char, OrderedListNode()))
            node = node.children[index][1]
        node.terminal = True

    def _walk(self, text):
        node = self.root
        for char in text:
            index, found = self._locate(node.children, char)
            if not found:
                return None
            node = node.children[index][1]
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.terminal

    def starts_with(self, prefix):
        return self._walk(prefix) is not None

    def words_with_prefix(self, prefix):
        node = self._walk(prefix)
        if node is None:
            return []

        result = []
        path = list(prefix)

        def visit(current):
            if current.terminal:
                result.append("".join(path))
            for char, child in current.children:
                path.append(char)
                visit(child)
                path.pop()

        visit(node)
        return result


words = ["an", "anh", "bao", "ban", "bap"]
tries = [ArrayTrie(), HashTrie(), OrderedListTrie()]

for trie in tries:
    for word in words:
        trie.insert(word)

    assert trie.contains("an")
    assert trie.contains("anh")
    assert not trie.contains("a")
    assert trie.starts_with("an")
    assert not trie.starts_with("ca")
    assert trie.words_with_prefix("ba") == ["ban", "bao", "bap"]
~~~

### What to Observe in the Code

- The fixed array computes indices directly; the code rejects characters outside a-z to prevent out-of-bounds slot access.
- The hash trie only creates a dictionary entry when an edge occurs. When enumerating words, `sorted()` is called at each node to obtain lexicographical order.
- The ordered list trie locates positions via binary search, yet `list.insert()` still shifts elements. This illustrates an **ordered** structure, not a balanced ordered map.
- All three versions use the terminal flag, so words an and anh coexist without confusing prefixes with complete words.
- The traversal functions in the examples use recursion for readability. If a trie has very long paths, switch to iterative DFS with an explicit stack to avoid hitting the runtime's recursion depth limit.

## 10. Choosing a Structure by Scenario

### Choose a Fixed Array When

- The alphabet is small and strictly bounded (e.g., a-z, digits, or a symbol code set).
- Many nodes have high branching, or edge lookup speed is top priority.
- Memory for \(\sigma\) slots per node is acceptable.
- You need to iterate in the alphabet order mapped to indices.

### Choose a Hash Map When

- The trie is sparse, with most nodes having only a few edges.
- The alphabet is large, dynamic, or contains Unicode.
- Lookup and insertion are the primary operations.
- Results do not need lexicographical order on every traversal.

### Choose an Ordered Map When

- The application frequently lists words in order.
- You need to find the next edge, or edges greater/less than a character.
- You want O(log m) edge lookup/insert/delete guarantees from a balanced tree structure.
- Ordered map overhead is acceptable.

### Using a Hybrid Representation

Not every node has to use the same edge storage mechanism. You can use:

- A fixed array at nodes with high branching factor.
- A hash map or sorted list at nodes with only a few edges.
- Switching representations when edge count crosses a threshold.

Hybrid representations can reduce memory while maintaining fast access, though they increase implementation complexity: managing conversions, preserving order, and testing consistency.

## 11. Unicode, Normalization, and String Ordering

In real text, "one character" can be interpreted in multiple ways:

- **Byte:** storage unit; one Unicode character can occupy multiple UTF-8 bytes.
- **Code point:** Unicode scalar value that many programming languages iterate over in strings.
- **Grapheme cluster:** the character perceived by the user; can consist of multiple combining code points.

For example, an accented letter can be represented by a precomposed code point or a base letter plus combining diacritics. Two visually identical strings can have different code point sequences.

If a trie operates directly on code points, different representations can follow two different branches. Search applications typically need normalization before insertion and lookup, such as Unicode NFC; if case-insensitive, appropriate case folding rules can also be applied.

### Fixed Arrays with Unicode

Do not create an array with a slot for every Unicode code point at every node. Practical alternatives:

- Map the application's actual character set to a small alphabet.
- Use a hash map or ordered map for sparse branches.
- Use a radix trie / Patricia trie to compress common edge chains and reduce node count.
- Store strings as bytes if the problem clearly defines byte order and boundaries; avoid treating UTF-8 bytes as visible characters.

### Locale-Specific Lexicographical Order

Sorting by code point does not necessarily produce Vietnamese dictionary order. Ordering can depend on normalization, diacritics, case, and collation rules. If the product requires natural-language ordering, define a specific comparator/collation and apply the same rule across insertion, lookup, and traversal.

## 12. Memory: Slot Allocations and Overhead

Suppose a trie has N nodes, giving N−1 total edges:

| Representation | Approximate Edge Storage | Points to Consider |
| --- | --- | --- |
| Fixed array | N × \(\sigma\) reference slots | Many null slots if branching is sparse |
| Hash map | N−1 edge entries + hash table overhead at nodes | Buckets, load factor, objects, and allocation cost |
| Balanced ordered map | N−1 edge entries + balancing metadata/structure | Each edge may require separate node/parent/child pointers |
| Sorted list | N−1 edge pairs in dynamic arrays | Low tree metadata, yet insert/delete must shift entries |

These numbers model entry counts, not exact bytes. In Python, every node, list, dict, and tuple carries significant object overhead. For large datasets, measure with a profiler or memory tracker on the target runtime.

A trie can save storage on shared prefixes yet still use more memory than expected if each node holds a small hash map. If data is large and the alphabet is fixed, arrays or compact structures can improve locality; if the trie is very sparse, a hash map or edge list is usually more economical.

## 13. Deleting Words and Reclaiming Unused Branches

When deleting a word, you must not immediately delete its entire path. Nodes along the path may still serve other words.

Example trie storing an, anh, and ao:

~~~text
          root
           |
           a
          / \
        n*   o*
        |
        h*
~~~

When deleting an:

1. Follow a then n.
2. If n is terminal, clear the terminal flag.
3. Because n still has edge h, keep node n and the anh branch.
4. Only prune a node when it is non-terminal and has no remaining children.

Pseudocode:

~~~text
delete(word):
    find path and store (parent, edge, child) on a stack
    if end node not reached or terminal == false:
        return false

    clear terminal on end node

    iterate stack from end to start:
        if child is non-terminal and has no children:
            remove edge from parent.children
        else:
            stop

    return true
~~~

Deletion cost consists of the O(L) path traversal according to the edge representation plus the edge removal cost at each pruned node. With a fixed array, clearing a slot is O(1); with a hash map, O(1) expected; with a balanced ordered map, O(log m); and with a sorted list, potentially O(m) due to shifting elements.

## 14. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using a large array for a wide alphabet | Wastes empty slots at almost every node | Choose hash/ordered map or alphabet mapping |
| Using dict while assuming keys iterate alphabetically | Suggestions/autocomplete lack lexicographical order | Sort keys or use an ordered map |
| Confusing insertion order with key order | Results change depending on input history | Use a structure maintaining character order |
| Assuming sorted list inserts in O(log m) | Underestimates element shifting cost | Lookup is O(log m), yet insert/delete is O(m) |
| Marking terminal only when node has no children | Loses short word when it is a prefix of a long word | Store terminal flag independent of children |
| Deleting nodes immediately upon removing a word | Breaks branches shared by other words | Only prune non-terminal nodes with no children |
| Indexing characters without checking alphabet | Out-of-bounds access or index error | Validate character domain before mapping |
| Treating UTF-8 bytes as characters | Prefixes and lengths mismatch text concepts | Choose byte/code point/grapheme explicitly |
| Ignoring Unicode normalization | Visually identical strings take different branches | Normalize consistently before insert/search |
| Assuming ordered map understands locale | Order differs from natural-language dictionary | Use a defined comparator/collation |
| Deleting edges without checking parent's terminal flag | Loses shorter word ending at parent node | Only prune when node is non-terminal and childless |

## 15. Self-Check Exercises

### Exercise 1 — Choosing Array or Hash Map

A trie stores lowercase English words a-z; most nodes have 1–2 edges. Which representation do you choose if memory efficiency is the priority?

**Answer:** A hash map or sparse edge list is usually better because it stores only 1–2 actual edges instead of 26 slots per node. If raw access speed is paramount and memory is negligible, an array may still be considered.

### Exercise 2 — Array Edge Lookup

For alphabet a-z, what is the index of character f if a has index 0?

**Answer:** `ord('f') - ord('a') = 5`.

### Exercise 3 — Fixed Array Memory

A trie has N=10,000 nodes, with alphabet \(\sigma=26\). How many child reference slots does a fixed array allocate?

**Answer:** \(10,000 \times 26 = 260,000\) slots, excluding objects and terminal flags.

### Exercise 4 — Ordered Map

A node has m=16 edges. What is the complexity of looking up an edge using a balanced ordered map?

**Answer:** O(log m), i.e., O(log 16) comparison levels asymptotically; specifically just a few steps, depending on the structure.

### Exercise 5 — Sorted List

Why can edge lookup in a sorted list be O(log m) while inserting a new edge is still O(m)?

**Answer:** Binary search locates the position in O(log m), yet a dynamic array must shift trailing elements to make room, potentially requiring O(m) operations.

### Exercise 6 — Hash Map and Ordering

A hash map stores edges b, a, c. Can you rely on iteration order to always receive a, b, c?

**Answer:** No. A hash map does not guarantee key order; you must sort keys when iterating or use an ordered structure.

### Exercise 7 — Word Search vs. Prefix Search

A trie contains the word cart. The node corresponding to prefix car exists with `terminal=false`. What do `starts_with("car")` and `contains("car")` return?

**Answer:** `starts_with("car")` is true; `contains("car")` is false because end-of-word is not marked.

### Exercise 8 — Deleting a Short Word

A trie stores an and anh. When deleting an, can node n be deleted?

**Answer:** No. Clear the terminal flag at node n, but keep the node because it still has edge h serving the word anh.

### Exercise 9 — String Lookup Complexity

A word of length L is searched in a trie using hash maps. What is the expected complexity?

**Answer:** O(L) expected, because each character requires one O(1) expected edge lookup.

### Exercise 10 — Lexicographical Traversal

You need to return all words with prefix pre in character order. Why is an ordered map more convenient than a hash map?

**Answer:** An ordered map iterates edges in order without re-sorting at every node. A hash map must extract and sort keys before traversing.

### Exercise 11 — Unicode

Two strings look identical, yet one uses a precomposed character and the other uses a base character plus a combining mark. Why might a trie treat them as two different paths?

**Answer:** They can have different code point sequences. Consistent Unicode normalization (such as NFC) before insert and search ensures equivalent representations follow the same path.

### Exercise 12 — Choosing Structure by Query

A trie needs fast prefix lookups and frequently outputs suggestions in lexicographical order. Can a hash map be chosen? What additional cost is incurred?

**Answer:** A hash map can be chosen, yet when enumerating suggestions, edges at visited nodes must be sorted, adding O(m log m) cost per node with m edges. An ordered map lets you iterate in order directly; a fixed array is also ordered if the alphabet is small.

---

**Key Takeaways:** A fixed array gives O(1) edge lookup but consumes O(\(N\sigma\)) slots; a hash map stores sparse branches with O(1) expected lookup/insert/delete without preserving order; an ordered map gives O(log m) edge operations and ordered traversal. A sorted list is also ordered, though insert/delete can be O(m). Choose based on alphabet size, branching density, autocomplete needs, and result ordering; for Unicode text, normalize strings and define the character unit clearly before building the trie.
