# Terminal Nodes and the Difference Between Prefixes and Complete Keys

## 1. A Path in a Trie Is Not Necessarily a Key

Suppose a dictionary stores the words **car**, **cart**, **care**, and **cat**. When inserting these words into a **Trie** (prefix tree), multiple words share their leading characters:

~~~text
(root)
  |
  c
  |
  a
 / \
r*  t*
/ \
t* e*

* = node ending a key
~~~

The path **c → a** exists because it is a prefix of several words, yet **ca** is not necessarily a stored word. The path **c → a → r** is both a prefix of **cart/care** and possibly a complete key **car**. The node at the end of the path needs to store additional information to distinguish the two cases.

That information is usually a boolean flag such as **is_end**, **is_terminal**, or an **end-of-word marker**:

- **is_end = True:** the string ending at this node is an inserted key.
- **is_end = False:** the path to the node is only a prefix or intermediate node; it is not yet confirmed as a complete key.

This is the main idea of the lesson: **having a path corresponding to a string does not mean that string has been stored as a key**.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, learners build foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on invariants, operations, and time/space complexity to choose the right structure. This lesson in the **Tries and String Indexes** chapter focuses on terminal nodes, how to distinguish full-key queries from prefix queries, and the operations that must preserve that information accurately.

After this lesson, you can:

1. Describe how a Trie represents strings via paths through characters.
2. Explain the role of the terminal marker.
3. Distinguish `search(key)` from `starts_with(prefix)`.
4. Recognize a node that is both a complete key and a prefix of a longer key.
5. Implement insert, search, prefix query, suggestion enumeration, and delete.
6. Analyze cost in terms of string length and number of traversed nodes.
7. Handle empty strings, Unicode characters, and normalization rules.

## 2. How Does a Trie Store Strings?

A Trie is a tree in which each edge typically represents one character or one symbol unit. A string is represented by a path from the root sequentially through the characters of the string.

For example, with the keys:

~~~text
to
tea
ten
in
inn
~~~

A Trie can take the form:

~~~text
(root)
├── t
│   ├── o*       ("to")
│   └── e
│       ├── a*   ("tea")
│       └── n*   ("ten")
└── i
    └── n*       ("in")
        └── n*   ("inn")
~~~

The diagram illustrates the idea of prefix sharing; a node can have multiple child edges and each edge carries a character label. The * indicates that a string ends at that node.

### 2.1. Each Character Follows One Edge

For the string **ten**:

1. Start at the root.
2. Follow the edge **t**.
3. From node t, follow the edge **e**.
4. From node te, follow the edge **n**.
5. Check the terminal marker at the final node.

If the final node has `is_end=True`, **ten** is a stored key. Otherwise, the string only has a path.

### 2.2. Words Share Prefixes

For **tea** and **ten**, the path **t → e** is shared. The Trie does not need to create two separate copies of nodes t and te.

For **car**, **cart**, and **care**, the path **c → a → r** is also shared. Node r marks **car** as a key, while also having children t and e to represent the longer keys.

## 3. Prefix and Complete Key Are Two Different Concepts

A string p is a **prefix** of string s if s starts with p. A prefix can equal the entire string or be shorter than the string.

For example, with the key **cart**:

| String | Is a prefix of cart? | Is a complete key if only cart is stored? |
| --- | --- | --- |
| Empty string "" | Yes | No, unless the empty key is inserted separately |
| c | Yes | No |
| ca | Yes | No |
| car | Yes | No |
| cart | Yes | **Yes** |
| cars | No | No |

Key point: **car** is a prefix of **cart**, yet in the example storing only **cart**, **car** is not a complete key.

### 3.1. A String Can Be Both a Key and a Prefix

If the dictionary stores both **car** and **cart**:

- **car** is a complete key because node r has the terminal marker.
- **car** is also a prefix of **cart** because node r has child t.
- **cart** is a complete key at node t.

Therefore, a terminal marker does not mean the node must be a leaf. A node can **mark the end of a key and still have child nodes**.

~~~text
root
 |
 c
 |
 a
 |
 r*       <- "car" is a key
 |
 t*       <- "cart" is a key
~~~

### 3.2. A Prefix Is Not Necessarily a Key

If only **application** is stored, the strings **a**, **ap**, **app**, and **appli** all have paths in the Trie. Yet none of them is a complete key unless inserted separately.

Therefore, `search("app")` cannot be implemented by merely checking that all characters of app were traversed. The terminal marker at the final node must be checked.

## 4. Terminal Marker: The Invariant Determining Search Results

Each Trie node typically has:

- **children:** mapping from character to child node.
- **is_end:** flag indicating whether a key ends at this node.

A node can have four states:

| Has child nodes? | is_end | Meaning |
| --- | --- | --- |
| No | False | Node represents no key; generally should not exist after pruning the Trie |
| No | True | Leaf and a complete key |
| Yes | False | Prefix of a longer key, not yet a key itself |
| Yes | True | Both a complete key and a prefix of a longer key |

The last two states are why a separate terminal marker is needed. The child count cannot replace this flag.

### 4.1. What Goes Wrong Without a Terminal Marker?

Suppose the Trie stores only **cart**. When searching for **car**, the paths c, a, r all exist. If `search` returns True as soon as the string is exhausted, it will falsely report that **car** is in the dictionary even though it was never inserted.

~~~text
Storing only "cart":

root - c - a - r - t*

Path "car" exists
But node r is not marked as terminal
=> search("car") must return False
~~~

The terminal marker stores information that the edge structure alone cannot deduce.

## 5. Two Different APIs: search and starts_with

A Trie typically provides at least two types of queries:

### 5.1. search(key) — Find a Complete Key

Returns True when:

1. A path exists through all characters of key.
2. The final node has `is_end=True`.

If only the path exists while `is_end=False`, the result is False.

### 5.2. starts_with(prefix) — Check a Prefix

Returns True when a path exists through all characters of prefix. The final node does not need to be terminal.

If the Trie stores **cart**:

- `search("car")` → False.
- `starts_with("car")` → True.
- `search("cart")` → True.
- `starts_with("cars")` → False.

### 5.3. Comparison Table

Suppose the Trie stores **car**, **cart**, **care**, **cat**:

| Query | search | starts_with | Explanation |
| --- | --- | --- | --- |
| ca | False | True | Path exists, not marked terminal |
| car | True | True | Both a key and a prefix |
| cart | True | True | Complete key |
| care | True | True | Complete key |
| cat | True | True | Complete key |
| cars | False | False | No complete path |
| c | False | True | Prefix only |

Do not reuse a single function and skip the terminal check. API names should clearly reflect the query's contract.

## 6. Inserting a Key: Mark Terminal Only After the Last Character

To insert string word:

1. Start at the root.
2. For each character, create a child node if the corresponding edge does not exist.
3. Move to the child node.
4. After processing **all characters**, set `is_end=True` at the current node.

Example inserting **car**, then **cart**:

~~~text
After insert("car"):

root - c - a - r*

After insert("cart"):

root - c - a - r* - t*
~~~

When inserting **cart**, do not clear the terminal marker on r. Doing so would cause the Trie to forget that **car** is also a key.

### 6.1. Inserting an Existing Key

If **car** is inserted a second time, the nodes already exist; `is_end=True` is simply set again. For a Trie storing only a set of keys, this operation does not change the result.

If occurrence counts or multiple records per key need to be stored, a field like `count` or a payload list must be added; boolean `is_end` only represents existence.

## 7. Python Node and Trie Implementation

We use a dictionary for child edges. Each dictionary key is a character; the value is the child node.

~~~python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word):
        node = self.root
        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]

        # Only mark after traversing the entire string.
        node.is_end = True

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
        return self._walk(prefix) is not None
~~~

### 7.1. Testing the Difference

~~~python
trie = Trie()
trie.insert("cart")

assert trie.search("cart") is True
assert trie.search("car") is False
assert trie.starts_with("car") is True
assert trie.starts_with("ca") is True
assert trie.starts_with("cars") is False
~~~

The `_walk` function only returns the final node of the path. `search` adds the `is_end` condition, while `starts_with` only requires the node to exist. Separating these two steps clarifies the semantic difference.

## 8. A Node Both Ending a Key and Having Children

This is a case worth testing carefully when implementing a Trie. Suppose we store **car**, **cart**, and **care**:

~~~text
root
 |
 c
 |
 a
 |
 r*          <- is_end=True: "car"
 / \
t*  e*       <- is_end=True: "cart", "care"
~~~

Node r:

- Has the terminal marker because **car** is a complete key.
- Has two child nodes because **cart** and **care** are longer.

An implementation that only treats leaves as keys will miss **car**. An implementation that treats every node with a path as a key will falsely accept prefixes like **ca**. Only the terminal marker distinguishes them properly.

### 8.1. Adding a Longer Key Does Not Alter a Shorter Key

Insertion order does not change the semantics:

- Insert **car** then **cart**: node r is marked first, then child t is added.
- Insert **cart** then **car**: path r already exists, then `is_end` is enabled at r.

The final result must be identical. This is a useful property for designing tests: **the same set of keys, inserted in different orders, must produce the same search and prefix query results**.

## 9. Enumerating Keys Starting with a Prefix

After finding the final node of prefix, we can traverse the entire subtree rooted at that node. Only nodes with the terminal marker are included in the results.

For example, a Trie stores:

~~~text
car
cart
care
cat
dog
~~~

Suggestion query with prefix **car**:

~~~text
Starting node: r*
              / \
             t*  e*

Results:
car
care
cart
~~~

Node r is included in the results because it is a complete key itself; descendants t and e are also included if their terminal markers are set.

### 9.1. Implementing words_with_prefix

~~~python
class Trie:
    # Keep __init__, insert, _walk, search, starts_with from Section 7.

    def words_with_prefix(self, prefix):
        start = self._walk(prefix)
        if start is None:
            return []

        result = []
        stack = [(start, prefix)]

        while stack:
            node, word = stack.pop()
            if node.is_end:
                result.append(word)

            # Push in reverse order so popping yields ascending lexicographical order.
            for char in sorted(node.children, reverse=True):
                stack.append((node.children[char], word + char))

        return result
~~~

With the Trie storing **car**, **cart**, **care**, **cat**, **dog**:

~~~python
trie = Trie()
for word in ["car", "cart", "care", "cat", "dog"]:
    trie.insert(word)

assert trie.words_with_prefix("car") == ["car", "care", "cart"]
assert trie.words_with_prefix("ca") == ["car", "care", "cart", "cat"]
assert trie.words_with_prefix("do") == ["dog"]
assert trie.words_with_prefix("z") == []
~~~

The example uses lexicographical order by Python's Unicode character order. For languages with custom sorting rules, display ordering may require a comparator or locale-based sort step.

### 9.2. A Prefix Query Does Not Always Return Just a Boolean

Applications often need to:

- Check whether any word starts with prefix.
- Suggest a few complete words.
- Count how many keys start with prefix.
- Find the longest key in the Trie that is also a prefix of the input string.

All of these requirements begin by following prefix, though subsequent processing differs. The terminal marker remains the condition for including a string in the key list.

## 10. Deleting a Key: Clear the Terminal Marker First, Prune Nodes Later

Deleting a key from a Trie requires distinguishing three cases:

1. The key's terminal node has no children: the node and any unneeded intermediate nodes can be deleted.
2. The key's terminal node has children: only turn off the terminal marker; keep the child nodes because they represent longer keys.
3. The string to delete has no path or the final node is not terminal: there is no key to delete.

For example, a Trie stores **car** and **cart**. When deleting **car**:

~~~text
Before:
root - c - a - r* - t*

After:
root - c - a - r - t*

r is no longer a key, but must be kept to reach cart.
~~~

Conversely, if **cart** is deleted while **car** remains stored:

~~~text
Before:
root - c - a - r* - t*

After:
root - c - a - r*
~~~

Node t can be pruned because it no longer represents a needed key or prefix.

### 10.1. Implementing delete

~~~python
class Trie:
    # Keep the methods from Section 7.

    def delete(self, word):
        def remove(node, index):
            if index == len(word):
                if not node.is_end:
                    return False, False
                node.is_end = False
                should_prune = not node.children
                return True, should_prune

            char = word[index]
            child = node.children.get(char)
            if child is None:
                return False, False

            deleted, prune_child = remove(child, index + 1)
            if prune_child:
                del node.children[char]

            should_prune = not node.is_end and not node.children
            return deleted, should_prune

        deleted, _ = remove(self.root, 0)
        return deleted
~~~

The function returns True if a complete key was deleted. The second return value of the recursive helper indicates whether the current node can be pruned by its parent. The root is always kept, even when the Trie is empty.

This version uses recursion, so the call stack can reach depth O(L). For very long keys or low recursion limits, it can be replaced by storing the path on a stack and pruning backward from the end.

### 10.2. Testing Deletion Cases

~~~python
trie = Trie()
trie.insert("car")
trie.insert("cart")
trie.insert("care")

assert trie.delete("car") is True
assert trie.search("car") is False
assert trie.starts_with("car") is True
assert trie.search("cart") is True
assert trie.search("care") is True

assert trie.delete("cart") is True
assert trie.search("cart") is False
assert trie.search("care") is True

assert trie.delete("missing") is False
assert trie.delete("car") is False
~~~

Do not delete an entire subtree just because a shorter key was deleted. Intermediate nodes are still needed if they retain a terminal marker or still have children.

## 11. Empty String and Terminal Root

The empty string is a prefix of every string. A Trie can support storing the empty string by using the root itself as a terminal node:

- `insert("")` sets `root.is_end = True`.
- `search("")` returns `root.is_end`.
- `starts_with("")` checks the empty path; in the implementation in Section 7, it returns True because the root always exists.

If the application does not allow empty keys, reject them in the `insert` API rather than handling them inconsistently by accident.

### 11.1. Convention for starts_with("") in Applications

In terms of paths, the empty prefix always exists because no edges need to be traversed. Thus this example defines `starts_with("")` as True, even when the Trie has no keys yet.

Another API might define the question as "are there any stored keys starting with this prefix?". In that case, for an empty prefix, the result is only True if the Trie contains at least one key:

~~~python
def has_any_key_with_prefix(self, prefix):
    node = self._walk(prefix)
    if node is None:
        return False
    return node.is_end or bool(node.children)
~~~

These two contracts differ on an empty Trie. Choose one and document it clearly so API callers are not confused.

## 12. Unicode and String Normalization

In Python, strings are iterated by Unicode code point. A character perceived by a user can be represented by one precomposed code point or multiple combining code points.

For example, an accented Vietnamese letter can appear as:

- A single precomposed code point.
- A base letter plus a combining diacritic.

Two strings can look identical yet have different code point sequences. If one form is inserted and queried with the other, a raw character Trie may fail to match.

### 12.1. Normalizing Before insert/search

A common policy is Unicode NFC:

~~~python
import unicodedata


def normalize_key(text):
    return unicodedata.normalize("NFC", text)
~~~

For case-insensitive matching, `casefold` can be combined:

~~~python
def normalize_key_case_insensitive(text):
    normalized = unicodedata.normalize("NFC", text)
    return unicodedata.normalize("NFC", normalized.casefold())
~~~

**The same rule** must be applied across insert, search, starts_with, delete, and prefix enumeration. If normalization is applied only during search and not during insert, paths may still diverge.

### 12.2. Storing Display Forms

If the user's original spelling needs to be returned, a payload or display string can be stored at the terminal node. The key used for routing can be the normalized form, while the original data is kept separately.

Do not arbitrarily casefold if proper names or identifiers are case-sensitive. Normalization is part of the data contract, not just an implementation detail.

## 13. Complexity by String Length

Let:

- L: length of the searched/inserted/deleted string.
- P: prefix length.
- Vp: number of nodes traversed in the subtree rooted at prefix.
- d(v): number of child edges of node v.
- S: total number of characters across all stored keys.
- K': total number of characters of the returned keys.

With dictionary children having O(1) average lookup:

| Operation | Typical Cost | Explanation |
| --- | --- | --- |
| Insert(key) | O(L) | Traverses/creates at most L edges |
| Search(key) | O(L) | Traverses L characters and checks terminal |
| Starts_with(prefix) | O(P) | Only needs to traverse prefix |
| Delete(key) | O(L) | Follows key path, clears terminal, and prunes backward |
| Find prefix start node | O(P) | Locates final node of prefix |
| Enumerate keys by prefix | O(P·Vp + Σ depth(v) + Σ d(v)log(d(v)+1) + K') with the string concatenation in the example | depth(v) is relative depth; the d(v)log(d(v)+1) term is the cost of sorting children to return ordered results |
| Trie Space | O(S+1) nodes upper bound | Common prefixes allow node sharing |
| Recursive delete stack | O(L) | An explicit stack can be used if keys are very long |

In the table, P·Vp + Σ depth(v) reflects the cost of copying path strings when constructing `word + char` at each visited edge. If the alphabet has a small fixed size, child sorting cost can be treated as constant per node. Using a character buffer with push/pop during DFS and joining only at terminal nodes makes the traversal O(Vp), plus child sorting cost and O(K') to build the results.

### 13.1. Why Does Search Not Depend Directly on the Number of Keys n?

With a hash table, finding a key is usually analyzed in terms of the number of elements n and hashing assumptions. With a Trie, the path depends on the key length L. When keys have a small bounded length, lookup time can remain very steady even as the number of keys grows large.

However, Trie memory can be large because each new character may create a node and a dictionary. Memory efficiency depends heavily on how much prefixes are shared.

### 13.2. Alphabet and Children Structure

If the alphabet is fixed and small, `children` can be a fixed-size array of pointers. Edge access by character is then O(1), though each node may waste many empty slots.

A dictionary/map saves space when each node has only a few branches, though it has hash table overhead. The appropriate structure depends on the alphabet, branching density, and memory budget.

## 14. Comparing Tries with Hash Tables and BSTs

| Requirement | Trie | Hash Table | Balanced BST |
| --- | --- | --- | --- |
| Exact key lookup | O(L) | O(1) expected, depends on hash | O(log n) in number of keys |
| Prefix check | O(P) to reach prefix node | Not naturally supported; usually must inspect many keys | Can find ordered range, but not specialized for prefixes |
| Suggest all keys by prefix | Subtree traversal | Usually scans all keys or needs secondary index | Can use ordered key ranges |
| Ordered key traversal | Can traverse children in order | No default order | Inorder O(n) |
| Memory | Potentially many nodes, shares prefixes | Often more compact for disjoint keys | One node per key plus pointers |

Tries are especially useful for autocomplete, prefix routing, dictionaries, and string indexes. Hash tables are usually suitable for exact lookup; balanced BSTs fit when general ordering and comparator-based ranges are needed.

## 15. Terminal Markers in Trie Variants

Terminal markers can be represented in several ways:

- Boolean `is_end`.
- Occurrence count `terminal_count`.
- Payload or list of record IDs at the node.
- A dedicated sentinel in the edge structure (less intuitive and must avoid colliding with the alphabet).

For unique-word set problems, a boolean is sufficient. For dictionaries with frequencies, ranked autocomplete, or multi-record indexes, appropriate metadata must be added.

### 15.1. Do Not Use Child Count as an End Marker

In a valid Trie after completing insert/delete, a non-root leaf node should normally be terminal; a non-terminal leaf is usually a sign of a redundant path needing pruning. However, do not use child count to replace the terminal marker: a node with children can still be a complete key, and the root can be non-terminal when the Trie is empty.

Thus, all of the following rules are wrong:

- "A node with children cannot be a complete word."
- "Every leaf node is a complete word, including the root of an empty Trie."
- "Finishing the string traversal is enough for search to return True."

Correct rule: **finish the string traversal and the terminal marker is set**.

## 16. Compressed Variant: Radix Trie and Patricia Trie

A basic Trie can create one node per character. With many long keys and sparse branching, several nodes have only one child and carry no terminal marker. These intermediate nodes can be merged into an edge carrying a string segment.

~~~text
Character Trie:
root - c - o - m - p - u - t - e

Radix Trie:
root -------- "compute" -------- node
~~~

In a Radix Trie, the terminal marker is still required at **the end of the key**, even when edges carry multiple characters. Edge compression changes how paths are represented, not the distinction between prefixes and complete keys.

For example, if only **compute** is stored, the path through **comp** may land in the middle of a compressed edge. Prefix queries must handle cases where the prefix ends mid-edge label; you cannot rely solely on node boundaries as in a simple single-character Trie.

## 17. Practical Applications

### 17.1. Autocomplete

When a user types **app**, the Trie locates the node corresponding to prefix app and traverses its subtree to collect complete keys such as **app**, **apple**, **apply**. If **app** is not terminal, it is still a valid prefix, yet is not returned as a key suggestion.

### 17.2. Prefix Router

A routing table can select the longest rule matching an address prefix. The node storing the rule must have its own marker/payload; having an existing path is insufficient to conclude that a rule is configured at that exact length.

### 17.3. Dictionaries and Spell Checking

A Trie can check prefixes to suggest words. Exact word checks must require the terminal marker; otherwise leading word fragments would be treated as valid words.

### 17.4. Name and Code Indexes

A Trie can find all codes starting with a prefix, such as **VN-**, or suggest names from the initial characters typed by the user. Normalization, case sensitivity, and diacritic policies must be defined upfront.

## 18. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Search only checks the path | Uninserted prefix is mistaken for a key | Check `is_end` at the final node |
| Treat only leaf nodes as keys | Misses keys that are prefixes of longer words | Terminal marker is independent of child count |
| Inserting a longer word clears shorter word's marker | Shorter word can no longer be found | Insert only sets marker at final node without clearing existing markers |
| Deleting a short key deletes the whole subtree | Longer words are lost | Clear marker; only prune non-terminal nodes with no children |
| Deleting a long key deletes a terminal parent node | Shorter key is lost | When pruning, check `is_end` of each node |
| Using starts_with instead of search | Accepts strings that are only prefixes | Choose the API with the right semantics |
| Unclear handling of empty strings | Unexpected search/prefix results | Define root terminal and empty-prefix contracts |
| Inconsistent normalization | Insert and search follow different paths | Use the same normalize across all APIs |
| Counting inserts with a boolean | Cannot distinguish occurrence counts | Use `terminal_count` or payload if needed |

## 19. Essential Test Suite

For a Trie storing a key set, test:

1. Searching a newly inserted key must be True.
2. Searching an uninserted prefix must be False.
3. `starts_with` on that prefix must be True.
4. A node that is both terminal and has children must still search True.
5. Inserting a long key does not lose an already stored short key.
6. Deleting a short key does not lose a long key.
7. Deleting a long key does not lose a short key.
8. Deleting a non-existent key returns False.
9. Inserting the same key twice does not create duplicate results if the structure is a set.
10. A prefix with no path returns an empty list.
11. Empty strings follow the chosen contract.
12. Unicode normalization is consistent between insert and search.

~~~python
def test_terminal_and_prefix():
    trie = Trie()
    trie.insert("car")
    trie.insert("cart")
    trie.insert("care")

    assert trie.search("car")
    assert trie.search("cart")
    assert trie.starts_with("ca")

    assert trie.delete("car")
    assert not trie.search("car")
    assert trie.search("cart")
    assert trie.search("care")

    assert trie.delete("cart")
    assert not trie.search("cart")
    assert trie.search("care")


test_terminal_and_prefix()
~~~

## 20. Mini Project: Word Suggestion Index

**Context:** Build a suggester for a search bar. The dictionary contains product keywords; when a user types a few characters, the system returns complete words starting with that prefix.

### 20.1. Requirements

- Add keywords.
- Check whether a word exists exactly.
- Check whether any word starts with a prefix.
- Return a list of suggestions for a prefix.
- Delete a word without breaking words sharing the path.
- Have clear Unicode normalization and case policies.

### 20.2. Invariants

- Each path from the root represents a prefix string.
- `is_end` is True only at strings that have been inserted.
- A terminal node may have children.
- A node that is non-terminal and has no children can be pruned after delete.
- `search` is True only when the path exists and `is_end=True`.
- `starts_with` only requires the path to exist per the published contract.

### 20.3. Test Data

~~~text
car
cart
care
cat
catalog
dog
door
~~~

Expected:

- `search("ca")` = False.
- `starts_with("ca")` = True.
- `search("car")` = True.
- `words_with_prefix("car")` = `["car", "care", "cart"]`.
- `delete("car")` does not delete cart or care.
- `words_with_prefix("do")` = `["dog", "door"]`.

### 20.4. Completion Criteria

The project meets requirements when all operations preserve terminal markers accurately, short/long key tests pass, prefix enumeration returns no non-terminal intermediate nodes, and normalization rules are applied uniformly.

## 21. Practice Exercises and Hints

### Exercise 1 — Path Not Yet a Key

A Trie stores only **planet**. What do `search("plan")` and `starts_with("plan")` return?

**Hint:** False and True; plan is a prefix, not yet terminal.

### Exercise 2 — Key That Is Also a Prefix

A Trie stores **to** and **top**. Can the node ending the string to have a child? What is its `is_end`?

**Hint:** Has child p and `is_end=True`.

### Exercise 3 — Terminal Marker Cannot Be Inferred from Child Count

Why must the `search` API still check `is_end` instead of inferring key status from whether the final node has children?

**Hint:** A node with children can still be a complete key, such as car when the Trie also stores cart. The root can also be non-terminal in an empty Trie. The terminal marker represents key semantics explicitly.

### Exercise 4 — Inserting a Long Word

A Trie stores **car**. After `insert("cart")`, what must `search("car")` return? Why?

**Hint:** True; the marker at r must not be turned off when adding child t.

### Exercise 5 — Inserting a Short Word

A Trie stores **cart**. After `insert("car")`, what needs to change at node r?

**Hint:** Set `is_end=True`; keep child t intact.

### Exercise 6 — Deleting a Short Word

A Trie stores **car** and **cart**. After `delete("car")`, does the path to t remain?

**Hint:** Yes; only clear the marker at r.

### Exercise 7 — Deleting a Long Word

A Trie stores **car** and **cart**. After `delete("cart")`, can node t be deleted?

**Hint:** Yes; it is non-terminal and has no children. Node r must be kept because car is terminal.

### Exercise 8 — Search and starts_with

Given a Trie storing **app**, **apple**, and **apply**. What are the results of `search("ap")` and `starts_with("ap")`?

**Hint:** False and True.

### Exercise 9 — Terminal Marker

A node has children and `is_end=True`. Is that state valid? Give an example.

**Hint:** Valid; node car is both a key and a prefix of cart.

### Exercise 10 — Duplicate Keys

Inserting the same word three times in a Trie using boolean `is_end`. What does `search` return and does the Trie store the insertion count?

**Hint:** `search` returns True; it does not store the count. `terminal_count` is needed if counting is desired.

### Exercise 11 — Complexity

A key of length L. At most how many characters do insert and search traverse?

**Hint:** L characters; cost O(L) with O(1) average child lookup.

### Exercise 12 — Prefix Enumeration

Why must `words_with_prefix` check `is_end` when traversing the subtree?

**Hint:** To avoid putting nodes that are merely intermediate prefixes into the result list.

### Exercise 13 — Empty String

If `insert("")` is called, which node is marked terminal?

**Hint:** The root; it represents the empty string.

### Exercise 14 — Unicode Normalization

Why might two visually identical Vietnamese strings fail to match when searching in a Trie?

**Hint:** They may use different Unicode encodings; normalize to the same form, such as NFC, before every operation.

### Exercise 15 — Case Sensitivity

If case-insensitive search is desired, where should strings be processed?

**Hint:** Normalize/casefold consistently across all APIs: insert, search, starts_with, delete.

### Exercise 16 — Non-Terminal Node with No Children

After delete, how should a node that is non-terminal and has no children be handled?

**Hint:** It can be pruned from its parent because it no longer represents a useful key or prefix.

### Exercise 17 — Hash Table

Why can a hash table not answer `starts_with` efficiently without a secondary index?

**Hint:** Hashing scatters by the entire key; it does not organize data by prefix.

### Exercise 18 — Radix Trie

Does compressing multiple characters onto one edge eliminate the need for a terminal marker?

**Hint:** No; the exact end position of a key must still be marked, either at the end of an edge or at a node.

### Exercise 19 — Empty Prefix

In the implementation in Section 7, what does `starts_with("")` return? Why should this contract be documented?

**Hint:** True because the root always exists and the empty path is valid; another API might require at least one stored key.

### Exercise 20 — Test Design

Design a test proving that deleting car does not lose cart and deleting cart does not lose car.

**Hint:** Insert both, delete each key in two separate orders, and check `search` and `starts_with` after each step.

## 22. Checklist and Summary

Before finalizing a Trie, verify:

1. **Path:** is each character mapped to the right child edge?
2. **Terminal marker:** is it enabled only after inserting the entire string?
3. **Search:** does it check `is_end` at the final node?
4. **Prefix:** does `starts_with` accept non-terminal nodes?
5. **Key that is also a prefix:** is a terminal node allowed to have children?
6. **Insert:** does inserting a long word preserve a short word's marker?
7. **Delete:** does deleting a short word preserve a long word's branch?
8. **Prune:** are only non-terminal nodes with no children removed?
9. **Duplicate:** boolean, counter, or payload?
10. **Empty string:** are root terminal and `starts_with("")` contracts clear?
11. **Unicode:** are normalization/casefold consistent across all APIs?
12. **Prefix enumeration:** are only terminal nodes returned?
13. **Complexity:** is it analyzed in terms of L/P rather than only key count n?
14. **Memory:** should children use a dictionary or an alphabet array?

### Key Takeaways

- An existing path only proves a string is a **possible prefix**, not that it is a stored key.
- A terminal marker like `is_end` confirms a key ends at a node.
- A node can be both terminal and have children.
- `search(key)` requires both the full path and the terminal marker.
- `starts_with(prefix)` only requires the prefix's path.
- Delete must turn off the marker first; only prune non-terminal nodes with no children.
- Tries search by string length, typically O(L), and share common prefixes.
- Unicode/casefold normalization must be unified between insert and all queries.

**Conclusion:** A Trie represents strings via paths along character edges, while the terminal marker determines which paths are actually complete keys. This distinction lets a node represent a word while continuing to act as a prefix for longer words. When implementing search, starts_with, insert, and delete, keep the terminal marker independent of the children structure; that ensures the Trie neither confuses prefixes with keys nor loses words sharing a path.
