# Tries as Trees of Key Prefixes

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Build data structure fundamentals through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Tries and String Indexes

## Learning Objectives

After this lesson, you can:

1. Explain a trie as a tree representing keys through their **common prefixes**.
2. Distinguish an existing path from a complete key marked as terminal.
3. Implement **insert**, **search**, **starts_with**, and **delete** operations.
4. Choose how to store child edges using a dictionary, a fixed array, or an ordered edge structure.
5. Analyze time complexity in terms of key length L, rather than only the number of keys n.
6. Enumerate keys with a given prefix and build an autocomplete feature.
7. Determine Unicode normalization, case sensitivity, and duplicate key policies appropriate for the application.
8. Compare tries with hash maps, BSTs, and sorted arrays.

## 1. The Problem: Finding Keys by Prefix

A search application stores the following words:

~~~text
to
tea
ten
in
inn
~~~

The application needs to answer two types of questions:

- **Exact lookup:** does the key tea exist?
- **Prefix lookup:** which keys start with te?

A hash map supports exact lookup very well, but does not directly organize keys by prefix. To find every key starting with te, we usually have to scan all keys or build an additional index.

A **trie** (pronounced roughly like "try"), also called a **prefix tree**, organizes keys into a tree by individual characters or symbol units. Keys with a common prefix share a path from the root.

In a trie, the path t → e represents the prefix te. If the keys tea and ten exist, they share the first two edges and then branch at the next character.

## 2. A Trie Is a Tree of Prefixes

Each edge of a trie carries a character. A path from the root down to a node corresponds to the string formed by the characters along that path.

For example, with the keys:

~~~text
to, tea, ten, in, inn
~~~

A trie can be drawn as follows:

~~~text
(root)
├── t
│   ├── o*
│   └── e
│       ├── a*
│       └── n*
└── i
    └── n*
        └── n*
~~~

The * mark indicates that the node corresponds to **a complete key**. A node without * can still be a valid prefix even if it is not yet a stored key.

### 2.1. A Path Does Not Imply an Existing Key

In the trie above:

- The path t → e exists, so te is a prefix of at least one key.
- Node e does not have *, so the key te has not been stored.
- The path t → e → a has *, so tea is a complete key.
- The path i → n has *, so in exists; that node n still has a child n, forming the key inn.

This is why each node typically needs an **is_end** (or terminal) flag to mark the end of a key.

### 2.2. A Node Can Both End a Key and Have Children

With two keys:

~~~text
car
cart
~~~

Node r is both the end of car and a prefix continuing to cart:

~~~text
c → a → r* → t*
~~~

If we only treated leaf nodes as complete keys, we would lose the key car. The terminal flag must be independent of whether a node has children.

## 3. Trie Invariants

A trie storing a set of string keys must maintain the following conditions:

1. The root represents the empty prefix.
2. Each edge is associated with one character or symbol unit.
3. The path from the root to node x forms the prefix corresponding to x.
4. A terminal node represents a complete key that has been inserted.
5. Each stored key has exactly one corresponding path and its final node is marked terminal.
6. Two keys sharing a prefix share that portion of the path.

If the trie stores unique keys, the number of terminal nodes equals the number of distinct keys. A non-terminal node can still have multiple terminal descendants.

### 3.1. A Trie Does Not Automatically Store Word Order

A trie stores prefix relationships. If children is a dictionary whose order is not guaranteed by the application's contract, traversing keys may return results in an arbitrary order.

To obtain lexicographical output, we traverse child edges in the chosen character order. In Python, character keys can be sorted with `sorted`; keep this sorting cost in mind.

## 4. Structure of a Trie Node

A node typically contains:

- **children:** mapping from the next character to the child node.
- **is_end:** flag indicating whether the path to this node is a complete key.

Python example:

~~~python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False
~~~

The root is created without an attached character. Each edge inside children represents a character.

### 4.1. Why Use a Dictionary?

A dictionary allows looking up a child node by character:

~~~python
child = node.children.get(char)
~~~

In the standard hash map model, looking up and adding an edge take O(1) average time. This approach fits when the alphabet is large or the character set is not known in advance.

### 4.2. Fixed Child Array

If keys consist only of lowercase letters a–z, a 26-element array can be used:

~~~text
children[0] -> a
children[1] -> b
...
children[25] -> z
~~~

Advantages:

- Edge index is computed directly from the character.
- No hashing needed at each step.
- O(1) worst-case edge access time for a fixed alphabet.

Disadvantages:

- Every node allocates 26 slots, even when it has only one or two children.
- Difficult to apply directly to Unicode or very large alphabets.
- Requires mapping valid characters to indices and validating input.

### 4.3. Ordered Child Edges

Another option is storing a sorted list of (character, child node) pairs:

- Edge lookup via binary search: O(log d), where d is the number of children.
- Inserting an edge may take O(d) due to shifting array elements.
- Iterates in sorted order natively without re-sorting.

This approach is useful when the number of children per node is small and memory savings matter, though a dictionary is usually easier to implement.

## 5. Inserting a Key: insert

To insert a string word:

1. Start at the root.
2. Read each character from left to right.
3. If the edge for that character does not exist yet, create a child node.
4. Move to the child node.
5. After the last character, mark the current node as terminal.

~~~text
insert("tea"):

root --t--> node --e--> node --a--> terminal
~~~

If part of the prefix already exists, we reuse that path. Shared nodes are not recreated.

~~~python
class Trie:
    def __init__(self):
        self.root = TrieNode()
        self._size = 0

    def insert(self, word):
        node = self.root

        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]

        if node.is_end:
            return False

        node.is_end = True
        self._size += 1
        return True
~~~

The function returns True if a new key was added, and False if the key already existed. This policy treats the trie as a **set of strings**, without storing multiple copies of the same key.

### 5.1. Inserting the Empty Key

The empty string has no characters. In the general trie model, we can represent it by marking the root as terminal:

~~~python
trie.insert("")
assert trie.search("")
~~~

If the application does not accept empty keys, reject them explicitly at the API layer. Do not accidentally handle them differently between insert and search.

### 5.2. Insert Complexity

Let L be the length of the inserted string:

- We traverse exactly L characters.
- Each character looks up or adds an edge.
- Each step does not depend directly on the number of keys n if children supports O(1) average edge access.

Therefore, insert takes **O(L) average time** with dictionary children. With a fixed child array, the time is O(L) worst-case in a fixed-alphabet model.

## 6. Exact Key Search: search

Searching follows the characters of word:

1. Start at the root.
2. For each character, if the corresponding edge does not exist, return False.
3. If the end of the string is reached, return True only when the final node has `is_end = True`.

~~~python
def search(self, word):
    node = self.root

    for char in word:
        node = node.children.get(char)
        if node is None:
            return False

    return node.is_end
~~~

### 6.1. Why Must is_end Be Checked?

Suppose the trie only stores:

~~~text
tea
ten
~~~

The path te exists because te is a common prefix. But if te was not inserted as a separate key, `search("te")` must return False.

Therefore:

- **search(word)** asks whether the complete key exists.
- **starts_with(prefix)** asks whether at least one key starts with prefix.

The two questions have different contracts.

### 6.2. Search Complexity

Search reads at most L characters:

- If the first character has no edge, it can stop early.
- If all edges exist, it traverses the entire string and checks the terminal flag.

Worst-case time is O(L), with O(1) auxiliary space for an iterative implementation.

## 7. Prefix Check: starts_with

`starts_with(prefix)` only needs to determine whether the path for prefix exists. The final node does not need to be terminal.

~~~python
def starts_with(self, prefix):
    if prefix == "":
        return self._size > 0

    node = self.root

    for char in prefix:
        node = node.children.get(char)
        if node is None:
            return False

    return True
~~~

For example, if the trie stores tea and ten:

~~~python
assert trie.starts_with("te")
assert not trie.search("te")
~~~

Under this lesson's contract, `starts_with(prefix)` asks **whether at least one stored key starts with prefix**. Thus `starts_with("")` returns True when the trie has at least one key (including the empty key), and False when the trie stores no keys yet. On strings, the empty string is a prefix of every string; the `_size` condition handles the case where the key set is currently empty.

## 8. Finding a Node by Prefix and Enumerating Keys

To list all keys starting with prefix:

1. Follow prefix to find the corresponding node.
2. If the node is not found, return an empty list.
3. If found, traverse the entire subtree of that node.
4. Whenever a terminal node is encountered, join the current path into a result key.

Example:

~~~text
Trie contains: tea, ten, to, in, inn

prefix = "te"
Result = ["tea", "ten"]
~~~

### 8.1. Lexicographical Enumeration Implementation

~~~python
def words_with_prefix(self, prefix, limit=None):
    if limit is not None and limit <= 0:
        return []

    node = self.root

    for char in prefix:
        node = node.children.get(char)
        if node is None:
            return []

    results = []
    self._collect(node, list(prefix), results, limit)
    return results

def _collect(self, node, path, results, limit):
    if node.is_end:
        results.append("".join(path))
        if limit is not None and len(results) >= limit:
            return True

    for char in sorted(node.children):
        path.append(char)
        stop = self._collect(node.children[char], path, results, limit)
        path.pop()
        if stop:
            return True

    return False
~~~

The `_collect` function uses DFS. It records a terminal node before descending into children, so if one key is a prefix of another, the shorter key appears first.

### 8.2. Enumeration Cost

Let:

- P be the prefix length.
- V be the number of nodes in the traversed subtree.
- K be the number of keys returned.
- d(v) be the number of children of node v.

Finding the prefix node takes O(P). Traversing the subtree takes O(V), excluding edge sorting and building result strings. Because the code calls `sorted` at every node, the additional sorting cost is the sum of O(d(v) log d(v)) over visited nodes. The character path is kept in a list and joined at terminal nodes to avoid rebuilding the entire string at every edge.

If only an unordered set of results is needed, we can iterate directly over the children dictionary and skip the sorting cost.

The `limit` parameter allows early stopping once enough results are found, though branches must still be traversed in the chosen order to know which results come first.

## 9. Deleting a Key: delete

Deleting a key requires distinguishing two actions:

- Unmarking the terminal flag of the key to be deleted.
- Only removing nodes that no longer participate in representing any key.

For example, a trie containing car and cart:

~~~text
c → a → r* → t*
~~~

When deleting car, we remove the * on node r, but must keep node r and the t branch because cart still exists.

When deleting cart, we can delete node t because it is no longer terminal and has no children. Node r must still be kept because car remains.

### 9.1. Iterative Deletion and Pruning Unused Branches

We record the path from the root so that after clearing the terminal flag we can walk backward and prune redundant nodes:

~~~python
def delete(self, word):
    node = self.root
    path = []

    for char in word:
        child = node.children.get(char)
        if child is None:
            return False
        path.append((node, char, child))
        node = child

    if not node.is_end:
        return False

    node.is_end = False
    self._size -= 1

    for parent, char, child in reversed(path):
        if child.is_end or child.children:
            break
        del parent.children[char]

    return True
~~~

If word is the empty string, path is empty and only the root's terminal flag is cleared. No edges need pruning.

### 9.2. Condition to Prune a Node

A node can only be removed from its parent when:

~~~text
node.is_end == False
and
node.children is empty
~~~

If the node is still terminal, it represents a key. If it still has children, it is a prefix of at least one longer key. Deleting the node in either case would lose data.

### 9.3. Delete Complexity

Let L be the key length:

- Traversing the path takes O(L).
- Walking backward checks at most L nodes to prune branches.
- Each step only checks the terminal flag and child count.

With dictionary children, average time is O(L), with O(L) auxiliary space to store the path. If recursion is used instead of a path stack, time remains O(L) and the call stack is O(L).

## 10. Complete Python Trie Class

The snippets in previous sections illustrated individual methods. Below is the combined version usable as a complete class:

~~~python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False


class Trie:
    def __init__(self):
        self.root = TrieNode()
        self._size = 0

    def __len__(self):
        return self._size

    def insert(self, word):
        node = self.root

        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]

        if node.is_end:
            return False

        node.is_end = True
        self._size += 1
        return True

    def _walk(self, text):
        node = self.root
        for char in text:
            node = node.children.get(char)
            if node is None:
                return None
        return node

    def search(self, word):
        node = self._walk(word)
        return node is not None and node.is_end

    def starts_with(self, prefix):
        if prefix == "":
            return self._size > 0
        return self._walk(prefix) is not None

    def delete(self, word):
        node = self.root
        path = []

        for char in word:
            child = node.children.get(char)
            if child is None:
                return False
            path.append((node, char, child))
            node = child

        if not node.is_end:
            return False

        node.is_end = False
        self._size -= 1

        for parent, char, child in reversed(path):
            if child.is_end or child.children:
                break
            del parent.children[char]

        return True

    def words_with_prefix(self, prefix, limit=None):
        if limit is not None and limit <= 0:
            return []

        node = self._walk(prefix)
        if node is None:
            return []

        results = []
        self._collect(node, list(prefix), results, limit)
        return results

    def _collect(self, node, path, results, limit):
        if node.is_end:
            results.append("".join(path))
            if limit is not None and len(results) >= limit:
                return True

        for char in sorted(node.children):
            path.append(char)
            stop = self._collect(node.children[char], path, results, limit)
            path.pop()
            if stop:
                return True

        return False

    def longest_prefix_of(self, text):
        node = self.root
        best_length = 0 if node.is_end else None
        matched = 0

        for char in text:
            node = node.children.get(char)
            if node is None:
                break

            matched += 1
            if node.is_end:
                best_length = matched

        return None if best_length is None else text[:best_length]

    def __contains__(self, word):
        return self.search(word)
~~~

This class stores **a set of distinct keys**:

- Inserting an existing key returns False and does not increment size.
- Deleting a non-existent key returns False.
- Deleting a prefix key does not remove longer keys.
- `words_with_prefix` returns results in Python code point order, not natural-language collation rules.
- The root can be terminal to support the empty string.

### 10.1. Usage Example

~~~python
trie = Trie()

for word in ("to", "tea", "ten", "in", "inn"):
    trie.insert(word)

assert len(trie) == 5
assert trie.search("tea")
assert not trie.search("te")
assert trie.starts_with("te")
assert trie.words_with_prefix("te") == ["tea", "ten"]

assert trie.delete("in")
assert not trie.search("in")
assert trie.search("inn")
assert trie.starts_with("in")

assert trie.delete("inn")
assert not trie.starts_with("in")
~~~

### 10.2. Testing a Key That Is a Prefix of Another Key

~~~python
trie = Trie()
trie.insert("car")
trie.insert("cart")

assert trie.search("car")
assert trie.search("cart")

trie.delete("car")
assert not trie.search("car")
assert trie.search("cart")

trie.insert("car")
trie.delete("cart")
assert trie.search("car")
assert not trie.search("cart")
~~~

## 11. Time and Space Analysis

Let:

- n be the number of distinct keys.
- L be the length of the queried key.
- P be the prefix length.
- S be the total number of characters across all stored keys (including repeated prefix parts).
- V be the number of nodes in the subtree traversed when enumerating results.

With dictionary children:

| Operation | Average Time | Auxiliary Space |
| --- | --- | --- |
| Insert a key of length L | O(L) | O(L) new nodes when no prefix is shared |
| Exact search | O(L) | O(1) |
| Starts with | O(P) | O(1) |
| Delete | O(L) | O(L) for path |
| Find prefix node | O(P) | O(1) |
| List all keys under prefix | O(P + V + total result string length) plus edge sorting cost | O(total result string length) for results, O(Lmax) for path/call stack, and O(dmax) for sorted child list |
| Count keys | O(1) if maintaining a counter | O(1) |

### 11.1. Why Does Search Not Depend Directly on n?

A hash map or BST typically locates a key by inspecting the full key or comparing between keys. A trie follows the target key character by character. If each character can look up a child edge in O(1) average time, the number of steps is proportional to L.

Thus, for a 12-character string, the basic number of search steps is roughly 12 edges, regardless of whether the trie contains dozens or millions of keys (ignoring cache, allocation, and child table size effects).

### 11.2. Space

Each trie node represents a distinct prefix. Without path compression, the maximum number of nodes is:

~~~text
1 + sum of lengths of all keys
~~~

The root accounts for the extra 1. When many keys share long prefixes, the trie avoids storing repeated prefix portions; when keys share almost no leading characters, the node count can approach the total character count.

The dictionary at each node has its own overhead. For large datasets, actual total memory can be much higher than the raw character count.

### 11.3. Compressing a Trie

If there are chains of nodes that each have only one child and are not terminal, the chain of edges can be merged into a single multi-character label. This structure is usually called a **radix tree** or compressed trie.

Example:

~~~text
Regular trie:
root → c → o → m → p → u → t → e → r

Compressed:
root → "computer"
~~~

Compression reduces the number of nodes and pointer overhead, though operations must compare strings along edges and handle cases where a prefix ends in the middle of an edge.

## 12. Unicode and Key Normalization Policies

A trie does not decide on its own which two strings are considered identical. The application must clearly specify:

- Is it case-sensitive?
- Is it accent-sensitive?
- Should Unicode be normalized to NFC or NFKC?
- Is a character in the trie a code point, byte, or grapheme cluster?
- What rules govern lexicographical order?

### 12.1. Unicode Can Represent the Same Text with Multiple Code Point Sequences

For example, the letter é can be represented as:

- A single precomposed code point U+00E9.
- The letter e U+0065 combined with the acute accent U+0301.

Two strings may look identical visually while having different code point sequences. If they should be treated as the same key, normalize before insert and before search/delete.

~~~python
import unicodedata


def normalize_key(text):
    return unicodedata.normalize("NFC", text)
~~~

All operations must use the same normalization function:

~~~python
trie.insert(normalize_key("café"))
trie.search(normalize_key(user_query))
~~~

Do not normalize only on insert and forget search, because the two sides may take different paths.

### 12.2. Case-Insensitive Matching

If the product wants case-insensitive search:

~~~python
def normalize_key(text):
    return unicodedata.normalize("NFC", text).casefold()
~~~

`casefold` is suitable for broader case-insensitive comparison than `lower` across many languages. However, this is a business decision: usernames, identifiers, and passwords may need case sensitivity.

### 12.3. A Code Point Is Not a User-Perceived Character

In Python, iterating over a `str` visits Unicode code points, which are not necessarily the grapheme clusters a user perceives as a single character. An emoji can consist of multiple combining code points.

For typical autocomplete, code points are usually sufficient if the system normalizes consistently. If operating on visible characters, an appropriate grapheme segmentation layer is needed.

## 13. Trie vs. Other Index Structures

| Requirement | Trie | Hash Map | Balanced BST | Sorted Array |
| --- | --- | --- | --- | --- |
| Exact key lookup | O(L) by character | O(L) to hash/compare string, average | O(log n) comparisons, each depending on common prefix length | O(log n) comparisons |
| Prefix check | Natural, O(P) to reach node | Indirect; usually must scan keys | Needs boundary search and range scan | Can binary search bounds then scan range |
| Enumerate keys by prefix | Subtree traversal | Usually must scan all keys | Can traverse range in order | Can scan contiguous slice |
| Lexicographical order | Yes if traversing children in order | Not guaranteed | Yes | Yes |
| Memory | Can be large due to many nodes/maps | Often more compact for keys sharing little prefix | Needs nodes and links | Contiguous storage, good locality |
| Updates | O(L) average | O(L) average | O(log n) comparisons | Insert/delete O(n) due to shifting elements |

### 13.1. When Should You Choose a Trie?

- Autocomplete or prefix-based word suggestions.
- Dictionaries, spell checking, and finding words starting with a given string.
- Indexes of names, paths, or codes with prefix structure.
- Bit prefix lookup in routing or address classification tables.

### 13.2. When Is a Hash Map More Suitable?

If the application only asks "does this full key exist?" and does not need prefixes, a hash map is usually simpler, has fewer nodes, and uses less memory.

### 13.3. When Are Sorted Arrays or BSTs More Suitable?

If you need frequent range queries, predecessor/successor lookups, or full ordered traversal of all keys, ordered structures can be more natural. A trie can still perform lexicographical traversal, but memory cost and node overhead may be high.

## 14. Application: Longest Prefix Match

Some problems do not just ask whether a prefix exists, but need to find **the longest prefix of a query that is also a stored key**.

For example, a routing table has the prefixes:

~~~text
10
101
10110
~~~

For the query 1011011, the longest matching prefix is 10110.

In a trie, we follow characters from the start of the query and remember the most recent terminal position:

~~~python
def longest_prefix_of(self, text):
    node = self.root
    best_length = 0 if node.is_end else None
    matched = 0

    for char in text:
        node = node.children.get(char)
        if node is None:
            break

        matched += 1
        if node.is_end:
            best_length = matched

    return None if best_length is None else text[:best_length]
~~~

Time is O(L) in the length of text. A result of None means no key is a prefix of text; the empty string can be a result if the root is terminal.

In IP routing, tries typically store bits rather than text characters. Choosing the longest prefix is the basis of longest-prefix matching.

## 15. Common Applications

### 15.1. Autocomplete

As a user types more characters, the application calls `words_with_prefix` to find words starting with the current text. The `limit` parameter returns only the first few suggestions.

If suggestions need ranking by popularity or relevance, each terminal node can store an additional payload such as frequency, ranking score, or record ID. The trie only provides the prefix structure; the ranking policy is separate.

### 15.2. Dictionaries and Spell Checking

Search checks whether a word is in the dictionary. `starts_with` supports prefix suggestions. Other structures or algorithms can be added to find similar words on typos; a basic trie does not solve edit distance by itself.

### 15.3. Path Indexes

Paths sharing leading directories can share prefix segments. A trie can quickly find paths under a prefix like `/users/` or `/images/`.

For paths, normalize separators, dots, case sensitivity, and security rules before inserting or searching. Do not treat every string sharing a text prefix as being in the same directory without segment boundaries.

### 15.4. Routing and Bit Prefixes

A binary trie has two edges 0 and 1 at each node. It can represent bit prefixes and support finding the longest prefix, such as in routing tables.

## 16. Testing a Trie Using Invariants

A test suite should verify exact search, prefix checks, duplicate insertion, deletion, and enumeration.

### 16.1. Basic Tests

~~~python
trie = Trie()
assert len(trie) == 0
assert not trie.starts_with("")

assert trie.insert("tea")
assert trie.insert("ten")
assert trie.insert("to")
assert not trie.insert("tea")

assert len(trie) == 3
assert trie.search("tea")
assert not trie.search("te")
assert trie.starts_with("te")
assert not trie.starts_with("tx")

assert trie.words_with_prefix("te") == ["tea", "ten"]
assert trie.words_with_prefix("te", limit=1) == ["tea"]
~~~

### 16.2. Empty Key and Prefix Tests

~~~python
trie = Trie()
trie.insert("")
trie.insert("a")
trie.insert("ab")

assert trie.search("")
assert trie.starts_with("")
assert trie.search("a")
assert trie.search("ab")
assert trie.words_with_prefix("") == ["", "a", "ab"]

trie.delete("")
assert not trie.search("")
assert trie.search("a")
assert trie.search("ab")
~~~

### 16.3. Deletion Without Losing Other Keys

~~~python
trie = Trie()
for word in ("car", "cart", "cat", "dog"):
    trie.insert(word)

assert trie.delete("car")
assert not trie.search("car")
assert trie.search("cart")
assert trie.search("cat")
assert trie.search("dog")

assert trie.delete("cart")
assert trie.words_with_prefix("ca") == ["cat"]
assert not trie.delete("car")
~~~

### 16.4. Unicode Tests After Normalization

~~~python
trie = Trie()
trie.insert(normalize_key("café"))

assert trie.search(normalize_key("cafe\u0301"))
~~~

This test assumes `normalize_key` uses NFC as in Section 12. Without normalization, the two encodings can follow different paths.

### 16.5. Longest Prefix Match Tests

~~~python
trie = Trie()
for key in ("10", "101", "10110"):
    trie.insert(key)

assert trie.longest_prefix_of("1011011") == "10110"
assert trie.longest_prefix_of("111") is None
~~~

### 16.6. Comparing Against a Set

For a trie storing unique keys, a Python `set` can serve as a reference model in tests:

~~~python
expected = set()
trie = Trie()

for word in ("ant", "ante", "bee", "ant", "bat"):
    added = trie.insert(word)
    assert added == (word not in expected)
    expected.add(word)

for word in ("ant", "ante", "bee", "bat", "bad"):
    assert trie.search(word) == (word in expected)

assert len(trie) == len(expected)
~~~

## 17. Common Mistakes

1. **Treating every node with a path as a key:** you must check `is_end`.
2. **Treating only leaf nodes as keys:** a terminal node can still have children because one key can be a prefix of another.
3. **Confusing search with starts_with:** `search` requires terminal; `starts_with` only requires a path.
4. **Failing to reuse common prefixes:** creates duplicate branches and loses the benefit of a trie.
5. **Deleting an entire branch when deleting one key:** can lose longer keys sharing the prefix.
6. **Not pruning redundant nodes after delete:** data remains correct, but the trie holds unnecessary memory.
7. **Assuming dictionary iteration has lexicographical order:** children must be traversed in an explicit order.
8. **Ignoring result string construction cost:** autocomplete must return actual data; output cost depends on total result length.
9. **Inconsistent Unicode normalization:** insert and search may see the same text as two different keys.
10. **Confusing code points with grapheme clusters:** one visible character can consist of multiple code points.
11. **Assuming tries always save memory:** many nodes and small dictionaries have high overhead.
12. **Using a trie for exact lookup without prefix queries:** a hash map can be simpler and more compact.
13. **Forgetting duplicate key rules:** sample code stores a set of keys; if multiple records with the same key are needed, terminal nodes must store a count or payload list.
14. **Recursing too deeply during enumeration:** very long keys can exceed Python's recursion limit; use iterative DFS in that case.
15. **Confusing a trie with a radix tree:** a radix tree compresses multiple characters onto one edge, so algorithms must handle partial edge-label matches.

## 18. Practice Exercises

**Exercise 1.** What is a trie, and why is it also called a prefix tree?

**Exercise 2.** Why does a trie need a terminal flag at each node?

**Exercise 3.** If a trie stores tea and ten, what do `search("te")` and `starts_with("te")` return?

**Exercise 4.** Is a node that is both terminal and has children valid? Give an example.

**Exercise 5.** For a key of length L, what is the time complexity of insert and search if each edge lookup is O(1) average?

**Exercise 6.** Why must deleting car not remove the r branch if cart still exists?

**Exercise 7.** Under what condition can a node be pruned after deletion?

**Exercise 8.** Why are dictionary children well-suited for large alphabets?

**Exercise 9.** When might a 26-element child array be better than a dictionary?

**Exercise 10.** Does a trie automatically guarantee enumerating keys in lexicographical order?

**Exercise 11.** What quantity typically bounds the total number of trie nodes?

**Exercise 12.** Why must autocomplete also account for subtree traversal and result construction costs?

**Exercise 13.** Are two Unicode encodings that look identical guaranteed to be the same key?

**Exercise 14.** When is a hash map more appropriate than a trie?

**Exercise 15.** What does longest prefix match return if no key is a prefix of the query?

**Exercise 16.** If an application needs multiple records with the same key, how should terminal nodes be changed?

<details>
<summary>Answer Hints</summary>

1. It is a tree representing keys character by character; keys sharing a prefix share a path.
2. A path might only be a prefix, not necessarily an inserted key.
3. `search("te")` returns False if te has not been inserted; `starts_with("te")` returns True.
4. Yes. With car and cart, node r both ends car and has a t edge.
5. O(L) average with dictionary children; O(L) with a fixed alphabet and child array.
6. Because r is still a prefix and is a terminal node or ancestor of the key cart; pruning it would lose cart.
7. A node that is non-terminal and has no remaining children.
8. It avoids preallocating every character in a large alphabet; only edges that actually occur are stored.
9. When the alphabet is small and fixed, and direct index-based edge access is desired.
10. No. Children must be traversed in the chosen character order.
11. 1 plus the total length of all keys; sharing prefixes can make the node count much smaller.
12. Because nodes under the prefix must be visited and result strings materialized; the number of results and their total length are part of the output cost.
13. No. Their code point sequences may differ; normalize Unicode if business logic treats them as equivalent.
14. When mainly exact lookup is needed, prefix queries are unnecessary, and a simpler structure with less node overhead is preferred.
15. None (or a value representing "no match" per the API contract).
16. Store a count, payload list, or multiple records at the terminal node instead of only an `is_end` flag.

</details>

## Summary

**A trie is a tree of key prefixes.** Each edge represents a character; a path from the root forms a prefix; the **terminal/is_end** flag distinguishes a prefix from a complete key. By sharing common paths, tries support exact lookup and prefix queries based on string length.

With O(1) average child access, inserting, searching, and deleting a key of length L take O(L) time; `starts_with` for a prefix of length P takes O(P) time. Autocomplete enumeration also depends on the number of traversed nodes, edge ordering, and total result length. Tries are well-suited for autocomplete, dictionaries, and longest-prefix matching; consider memory overhead, Unicode normalization, and duplicate key policies before implementation.
