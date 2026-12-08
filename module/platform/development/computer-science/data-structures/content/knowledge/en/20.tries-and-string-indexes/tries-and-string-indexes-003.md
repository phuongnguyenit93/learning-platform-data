# Searching, Inserting, and Deleting a Key in a Trie

When storing multiple strings that share prefixes, we can avoid repeating identical leading characters using a **trie** (also called a *prefix tree*). Each path from the root represents a prefix; a marker at a node indicates whether that prefix is a complete key that has been inserted.

Tries are commonly used for dictionaries, typeahead suggestions, finding all words starting with a prefix, and character-string routing. The three fundamental operations are **inserting** a key, **exact searching** for a key, and **deleting** a key. The easiest point to get wrong during deletion is this: removing a word from a dictionary does not mean deleting every node along its path, because those nodes may still serve other words.

This lesson belongs to the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; it emphasizes invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on **searching, inserting, and deleting a key in a trie**, covering node structure, end-of-word markers, handling keys that are prefixes of other keys, deletion and path pruning, Python implementation, and cost analysis.

After this lesson, you can:

- Explain which prefix a trie node represents.
- Distinguish an existing path from a stored complete key.
- Insert keys by creating missing nodes and marking the terminal node.
- Perform exact key searches and prefix checks.
- Delete a key without losing other keys that share a prefix.
- Reclaim unnecessary nodes bottom-up.
- Handle empty keys, duplicate keys, and keys that are prefixes of other keys.
- Analyze time in terms of key length and space in terms of distinct prefixes.

## 1. How Does a Trie Store Strings?

A trie is a rooted tree. Each edge carries one character; the path from the root to a node forms a prefix string.

Suppose we store the words:

`to`, `tea`, `ten`, `in`, `inn`.

A trie can be visualized as follows:

```text
                 (root)
                 /   \
                t     i
               / \    |
              o*  e   n*
                 / \   |
                a*  n* n*

* = node marking the end of a key
```

Here:

- The path `root -> t -> o` represents the key `to`.
- The path `root -> t -> e -> a` represents the key `tea`.
- The path `root -> t -> e -> n` represents the key `ten`.
- The path `root -> i -> n` represents the key `in`.
- The path `root -> i -> n -> n` represents the key `inn`.

The words `tea` and `ten` share the path `t -> e`. The words `in` and `inn` share the path `i -> n`.

### 1.1. A Node Does Not Equal a Key

Node `t` represents the prefix `t`, yet if the dictionary only contains `to`, `tea`, `ten`, then `t` is not necessarily a complete key.

Similarly, node `te` is a prefix of `tea` and `ten`, but not the key `te` unless we explicitly inserted the string `te`.

Therefore each node needs a flag such as `is_word` or `is_terminal`:

- `True`: the path from the root to this node is a stored key.
- `False`: the path is only an intermediate prefix.

You cannot infer that a word was inserted solely from the existence of its path.

### 1.2. Trie Invariants

A valid trie must maintain these conditions:

1. The root represents the empty prefix.
2. Each edge is associated with exactly one character from the application's chosen alphabet.
3. The path from the root to a node uniquely determines the prefix the node represents.
4. Terminal nodes are marked separately, independent of whether the node has children.
5. Each stored key corresponds to exactly one node marked as terminal.

A terminal node can still have children. For example, if both `in` and `inn` are stored, node `in` both ends a key and has child `n` to form the longer key.

## 2. Node Representation and Alphabet

A common implementation uses:

- `children`: mapping from character to child node.
- `is_word`: flag indicating whether the node ends a key.

Example:

```python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_word = False
```

`children` is a dictionary, so each node only stores characters that actually appear next. This is a *sparse representation*.

### 2.1. Dictionary or Child Array?

Suppose the alphabet has size `Σ`:

| `children` representation | Advantages | Trade-offs |
| --- | --- | --- |
| Dictionary/map | Only stores existing branches; fits large or sparse alphabets | Overhead for hash table, entries, and objects |
| Array of `Σ` slots | Direct child access by character; no hashing needed | Every node must reserve space for every character, even absent branches |
| Ordered edge list | Can save memory when child count is very small | Edge lookup can cost `O(degree)` if scanned linearly |

With a dictionary, looking up an edge typically takes `O(1)` average time. With an array over a fixed alphabet, child access is also `O(1)`, yet per-node memory is `O(Σ)`.

### 2.2. Choosing the Character Unit

A trie can store units as:

- Bytes, suitable when keys are defined as byte strings.
- Unicode code points, suitable when stepping through each Unicode character in a string.
- Tokens, words, or linguistic components, if the problem does not operate at character granularity.

In Python, iterating `for char in word` steps over the code points of a `str`. A character seen by a user may consist of multiple code points (e.g., a letter with combining diacritics), so if the application needs matching by visible characters, normalize or segment grapheme clusters before inserting into the trie.

### 2.3. String Normalization

Two strings can look identical yet have different Unicode representations. For example, the letter `é` can be encoded as a precomposed code point or as `e` plus a combining mark.

A trie compares the exact units the application feeds into it. If you want searches to be independent of Unicode form or case-insensitive, normalize consistently before **insert, search, and delete**. For instance, Unicode NFC and `casefold()` can be used depending on product requirements.

Do not normalize only on search: if insert and delete use one form while search uses another, paths may fail to match.

## 3. Inserting a Key

To insert string `word`:

1. Start at the root.
2. Read each character from left to right.
3. If the edge carrying that character does not exist, create a child node.
4. Move down to the child node.
5. After the last character, mark the current node as terminal.

Example inserting `tea` into a trie already containing `to`:

```text
Before:

        (root)
           |
           t
           |
           o*

Insert t: edge t already exists, move down.
Insert e: create node e.
Insert a: create node a.
Mark a as terminal:

        (root)
           |
           t
          / \
         o*  e
             |
             a*
```

Node `t` is not recreated because that prefix already exists. A trie shares common prefixes across multiple keys.

### 3.1. Inserting a Duplicate Key

If an already existing key is inserted again:

- The path already exists.
- The final node already has `is_word=True`.
- No new nodes need to be created or structure changed.

If the API needs to know whether the key is new, `insert` can return:

- `True` if the key did not previously exist.
- `False` if the key already existed.

If the trie stores occurrence counts instead of a set of unique keys, replace the boolean flag with a counter or a list of values; that is a different data contract.

### 3.2. Empty Key

The empty string `""` has no characters. Its path is just the root. If the application permits storing the empty key, insert it by setting `root.is_word=True`.

If empty keys are disallowed, reject them explicitly at the API boundary. Do not accidentally handle `insert("")`, `search("")`, and `delete("")` inconsistently.

## 4. Exact Search for a Key

To search for `word`:

1. Start at the root.
2. For each character, follow the corresponding edge.
3. If an edge is missing at any step, return `False`.
4. After the last character, return the `is_word` value of the current node.

The last step is critical. An existing path only proves the string is a prefix of some key; it does not prove the string was inserted.

For example, if the trie contains `tea` and `ten`:

- `search("te")` returns `False` if `te` has not been inserted.
- `starts_with("te")` returns `True`.
- `search("tea")` returns `True`.

### 4.1. Prefix Search

`starts_with(prefix)` only needs to confirm that the path for `prefix` exists. The final node does not need `is_word=True`.

If the prefix is empty, the path is always at the root; by common convention, `starts_with("")` returns `True`.

| Query | Success Condition |
| --- | --- |
| `search(word)` | Entire string traversed and final node is marked terminal |
| `starts_with(prefix)` | Entire prefix traversed; final node does not need to be terminal |

## 5. Deleting a Key: Unmark First, Prune Later

Deletion is an operation that easily corrupts a trie if all nodes along the path are blindly removed.

Principle:

1. Find the path of the key.
2. If the path does not exist or the final node is not marked terminal, return `False`.
3. Clear the terminal flag at the final node.
4. Walk backward bottom-up, deleting a child node when it ends no key and has no remaining children.
5. Stop immediately upon encountering a node still used by another key.

### 5.1. Deleting a Word That Is Not a Prefix of Another Word

The trie has `to`, `tea`, `ten`. Delete `to`:

```text
Before:

              root
                |
                t
              /   \
             o*    e
                  / \
                 a*  n*

Clear terminal flag at o.
o has no children and ends no key -> delete o.

After:

              root
                |
                t
                |
                e
               / \
              a*  n*
```

Node `t` is not deleted because it still leads to `tea` and `ten`.

### 5.2. Deleting a Key That Is a Prefix of Another Key

Suppose the trie contains both `in` and `inn`:

```text
root
 |
 i
 |
 n*       <- key "in"
 |
 n*       <- key "inn"
```

When deleting `in`, only clear the terminal flag at the first `n` node. Do not delete that node because it still has child `n` forming the key `inn`:

```text
root
 |
 i
 |
 n        <- no longer a key
 |
 n*       <- key "inn" still exists
```

Conversely, if `inn` is deleted, the last node can be reclaimed; however, node `in` must be kept because it is still a key.

### 5.3. Deleting a Non-Existent Key

There are two cases:

- A character along the path lacks a corresponding edge.
- The path exists, but the final node has `is_word=False` (the string is only a prefix).

Both return `False` and leave the trie unchanged.

## 6. Complete Python Implementation

The following example stores a set of unique strings. `insert` and `delete` return a boolean indicating whether the key set actually changed.

```python
class TrieNode:
    __slots__ = ("children", "is_word")

    def __init__(self):
        self.children: dict[str, TrieNode] = {}
        self.is_word = False


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word: str) -> bool:
        node = self.root

        for char in word:
            child = node.children.get(char)
            if child is None:
                child = TrieNode()
                node.children[char] = child
            node = child

        # Mark the key, even when word is the empty string.
        if node.is_word:
            return False

        node.is_word = True
        return True

    def search(self, word: str) -> bool:
        node = self.root

        for char in word:
            node = node.children.get(char)
            if node is None:
                return False

        return node.is_word

    def starts_with(self, prefix: str) -> bool:
        node = self.root

        for char in prefix:
            node = node.children.get(char)
            if node is None:
                return False

        return True

    def delete(self, word: str) -> bool:
        node = self.root
        path: list[tuple[TrieNode, str, TrieNode]] = []

        # Record parent, edge character, and child node to walk backward.
        for char in word:
            child = node.children.get(char)
            if child is None:
                return False

            path.append((node, char, child))
            node = child

        # The path may only be a prefix, not a stored key.
        if not node.is_word:
            return False

        # Delete the key by clearing the terminal flag.
        node.is_word = False

        # Reclaim redundant nodes bottom-up.
        for parent, char, child in reversed(path):
            if child.is_word or child.children:
                break
            del parent.children[char]

        # Never delete the root; path is empty when word == "".
        return True


trie = Trie()
assert trie.insert("tea")
assert trie.insert("ten")
assert trie.insert("to")
assert trie.insert("in")
assert trie.insert("inn")

assert trie.search("tea")
assert not trie.search("te")
assert trie.starts_with("te")
assert trie.starts_with("")

# Duplicate insert does not create a new key.
assert not trie.insert("tea")

# Deleting a prefix key leaves the longer key intact.
assert trie.delete("in")
assert not trie.search("in")
assert trie.search("inn")

# Deleting one branch does not lose branches sharing a prefix.
assert trie.delete("tea")
assert not trie.search("tea")
assert trie.search("ten")
assert trie.search("to")

# Path exists but is not a key, so it cannot be deleted.
assert not trie.delete("t")

# Empty key is stored at the root.
assert trie.insert("")
assert trie.search("")
assert trie.delete("")
assert not trie.search("")
```

### 6.1. Why Use `path` During Deletion?

A trie node only keeps downward edges. Once we reach the end of the word, we need to backtrack to see which nodes have become redundant. The `path` list stores triples:

`(parent, char, child)`.

Walking the list in reverse:

- If `child.is_word=True`, the node must be kept.
- If `child.children` is non-empty, the node must be kept.
- Only when both conditions are false do we delete `parent.children[char]`.

Upon hitting a node that must be kept, we can stop because every node above it still leads to that node and is therefore still in use.

### 6.2. Why Never Delete the Root?

The root represents the empty prefix and is the starting point for every key. Even when the trie holds no keys, keeping an empty root ensures subsequent operations always have the same starting point.

If the empty key is supported, only `root.is_word` changes when inserting or deleting it. The `path` list is empty, so the pruning loop never touches the root.

## 7. Complexity Analysis

Let `L` be the length of the key being operated on, measured in the character unit the trie uses. With child dictionaries having `O(1)` average lookup time:

| Operation | Average Time |
| --- | --- |
| `insert(word)` | `O(L)` |
| `search(word)` | `O(L)` |
| `starts_with(prefix)` | `O(L)` |
| `delete(word)` | `O(L)` |

Each operation traverses at most one edge per character. During deletion, building `path` and pruning `path` each visit at most `L` nodes, so the total remains `O(L)`.

### 7.1. Worst Case and Assumptions

The bounds above assume dictionary operations cost `O(1)` on average. With other child structures:

- Fixed-alphabet array: child lookup `O(1)`, but each node can take `O(Σ)` memory slots.
- Linearly scanned edge list: each step costs `O(degree)`; total cost depends on child counts along the path.
- Balanced search tree for edges: each step can cost `O(log degree)`.

Actual complexity also depends on character/string hashing cost, node allocation, and Unicode representation.

### 7.2. Space

Let `P` be the number of distinct prefixes of inserted keys, including the empty prefix. The trie needs:

- `O(P)` nodes.
- One edge per non-root node.
- One `children` table and terminal flag per node.

If the total length of all keys is `S`, we have `P <= S+1`, giving a space upper bound of `O(S)` nodes in an uncompressed trie. Keys sharing prefixes share nodes and save on repeated leading characters.

In Python, dictionaries and individual node objects have significant overhead. A trie may use more memory than a hash set for small word sets, despite its advantage for prefix queries.

### 7.3. Comparison with Hash Set

| Requirement | Trie | Hash Set |
| --- | --- | --- |
| Exact key lookup | `O(L)` average | `O(L)` to hash/compare string, average |
| Prefix check | `O(L)` | Usually must scan keys or use an auxiliary structure |
| List words with common prefix | Natural: walk to prefix node then DFS | Not natural |
| Prefix sharing | Yes | Does not explicitly share prefix structure |
| Memory | Many nodes/child maps; depends on prefix count | Often less per-node structure, runtime-dependent |

If you only need string membership testing and no prefix queries, a hash set is usually simpler. If you need autocomplete, prefix search, or character-by-character string matching, a trie is a better fit.

## 8. Enumerating Keys Starting with a Prefix

After walking to the node representing `prefix`, a DFS can traverse the branches below to list all keys with that prefix.

For example, if the prefix is `te`, the trie only traverses two edges `t`, `e`, then traverses suffixes `a`, `n` to find `tea`, `ten`.

Procedure:

1. Follow the prefix; if an edge is missing, the result is empty.
2. Track the prefix end node and the current prefix string.
3. If the node is terminal, add the prefix to results.
4. Visit each child, appending the edge character to the current string.

If there are `K` matching keys with total output length `R`, constructing all result strings requires at least `Ω(R)` time to produce the output. Traversal time also depends on the number of nodes visited under the prefix.

Result order is not guaranteed if `children` is a dictionary not ordered by key. If lexicographical order is required, iterate child characters in ascending order or use an ordered child structure.

## 9. Variants That Reduce Memory

A basic trie creates one node per prefix. For long keys with few shared prefixes, the number of nodes can approach the total character count of all keys.

### 9.1. Radix Tree / Compressed Trie

A radix tree merges a path with only one child and no terminal key into an edge carrying multiple characters. For instance, the path `c -> o -> m -> p` can be compressed into edge `comp`.

Advantages:

- Reduces node and pointer count.
- Reduces object overhead.
- Can improve locality in certain workloads.

In return, search/insert/delete must match multi-character edge labels and may need to split an edge when inserting a new key.

### 9.2. Ternary Search Trie

A ternary search trie uses three links for the character at a given position: less than, equal to, and greater than. It combines character-by-character trie traversal with BST-style comparisons.

This representation can reduce allocated branch slots when the alphabet is large while each node has few choices. In return, lookup may pass through more comparison nodes.

### 9.3. Static Tries and String Indexes

If the dictionary does not change after construction, static structures can be used such as:

- Compressed tries.
- Double-array tries.
- Minimal acyclic deterministic finite automata (DAWG/FST) to share equivalent suffixes/states as well.

These structures can save memory or speed up queries, though dynamic updates are typically much more complex than in a basic trie.

## 10. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Treating every node with a path as a word | Prefix query mistaken for a found key | Use a separate `is_word` flag |
| Marking only leaf nodes as terminal | Fails to store words that are prefixes of other words | Terminal nodes can simultaneously have children |
| Deleting the entire path when deleting a word | Loses words sharing the prefix | Clear terminal flag first, then prune bottom-up |
| Failing to prune redundant nodes | Trie retains dead branches with no keys | Delete non-terminal nodes that have no children |
| Pruning a node that ends another key | Loses the shorter key | Stop when `is_word=True` |
| Checking only the path during search | `te` may be reported present despite being only a prefix | Check `is_word` at the end |
| Not checking `is_word` during delete | May falsely report deleting an unstored prefix | Delete only when the final node is terminal |
| Undefined handling of empty strings | Root ends up in inconsistent state | Decide explicitly whether empty keys are allowed |
| Different normalization across insert/search/delete | Visually identical strings take different branches | Normalize consistently at the API boundary |
| Using full child arrays for huge alphabets | Wastes memory on unused branches | Consider dictionaries or sparse structures |
| Assuming tries always use less memory than hash sets | Node and map overhead can be substantial | Measure based on prefix count and dataset size |

## 11. Practice Exercises

**Exercise 1 — Node and Key.** A trie contains `car` and `cart`. Must the node representing prefix `car` be terminal? Can it have children?

**Exercise 2 — Exact Search.** A trie contains `tea` and `ten`, but not `te`. What are the results of `search("te")` and `starts_with("te")`?

**Exercise 3 — Insert.** A trie currently contains `to`. Describe the nodes that need to be created when inserting `tea`. Which node is reused?

**Exercise 4 — Deleting a Prefix.** A trie contains `in` and `inn`. When deleting `in`, which node loses its terminal marker? Which nodes must be kept?

**Exercise 5 — Pruning.** A trie contains `tea`, `ten`, `to`. Delete `tea`. Which nodes can be removed and why must nodes `t` and `e` be kept?

**Exercise 6 — Empty Key.** If a trie allows the empty key, what state of the root represents that this key has been inserted?

**Exercise 7 — Complexity.** A key of length `L` is inserted into a trie using child dictionaries. Why is insert `O(L)` average? Does delete need to traverse a path longer than `L`?

**Exercise 8 — Memory.** Why can a prefix-sharing trie use fewer nodes than building a separate tree for each string? What quantity does node count depend on?

**Exercise 9 — Unicode.** Why can two visually identical strings still follow two different paths in a trie? What should an application do if it wants to treat them as equivalent?

**Exercise 10 — Choosing a Structure.** An application only needs to check whether a word exists in a set of words, with no prefix search. When might a hash set be more suitable than a trie?

**Exercise 11 — Deletion Bug.** A delete function removes the final node and every ancestor up to the root without checking other children or terminal flags. Give an example where this deletes the wrong key.

**Exercise 12 — Variants.** When a trie has many single-child nodes, which structure can reduce the node count? What must update operations handle in return?

<details>
<summary>Answer Hints</summary>

1. Yes, if `car` was inserted then node `car` has `is_word=True`; it still has child `t` forming `cart`.
2. `search("te")` is `False`; `starts_with("te")` is `True`.
3. Reuse node `t`; create nodes `e` and `a`; mark node `a` as terminal.
4. Clear `is_word` on node `in`; keep that node because it still has child `n` forming `inn`.
5. Node `a` and its incoming edge can be removed. Nodes `t` and `e` must be kept because they still lead to `ten`; branch `o` is also kept because `to` remains.
6. Set `root.is_word=True`; the root represents the empty string.
7. Each character requires one dictionary edge lookup of `O(1)` average, totaling `L` steps. Delete walks down at most `L` steps and backtracks at most `L` steps, still `O(L)`.
8. Common prefixes share nodes. The node count is the number of distinct prefixes `P`, not exceeding total character length plus the root.
9. Unicode can represent the same visible character using different code point sequences. Normalize consistently (e.g., NFC) before insert, search, and delete.
10. A hash set is usually simpler and has less structural overhead when only exact membership is needed; a trie shines when prefix queries are required.
11. Deleting `tea` in a trie containing `tea` and `ten`: if nodes `t` or `e` are also deleted, the key `ten` is lost.
12. A radix tree / compressed trie merges single-child paths into multi-character edge labels. On insert, an edge label may need to be split at the divergence point; on delete, edges may be merged back.

</details>

## 12. Key Takeaways

**A trie distinguishes a prefix path from a complete key using a dedicated terminal marker.** Insertion walks character by character, creates missing edges, and marks the final node. Exact search must check both the path and the terminal flag; prefix search only requires the path to exist.

When deleting, clear the terminal marker first, then walk backward bottom-up, reclaiming only nodes that are no longer keys and have no remaining children. This preserves keys sharing common prefixes, including when one key is a prefix of another. With child dictionaries, insert, search, starts-with, and delete all take `O(L)` average time in key length; memory depends on the number of distinct prefixes. If only exact membership is needed, a hash set may be simpler; if prefix search is required, a trie captures prefix structure directly.
