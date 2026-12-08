# Ternary Search Tries for Characters

## 1. Searching Strings Without Storing Wide Pointer Arrays

A standard trie represents strings character by character. Each node can have a branch for every possible next character in the alphabet. This supports prefix search very naturally, yet if the alphabet is large and each node uses only a few branches, a fixed pointer array for every character can waste memory.

A **Ternary Search Trie** (**TST**) is an alternative representation. Each node stores a character and has three meaningful links:

- **left:** goes to characters smaller than the node's character, at the same position in the string.
- **mid:** current character matched; advance to the next character in the string.
- **right:** goes to characters greater than the node's character, at the same position in the string.

Thus, a TST combines ideas from tries and binary search trees: `left`/`right` choose alternative characters at the same depth, while `mid` advances deeper along the string.

A node can mark that a string ends there. End-of-word markers are essential because one string can simultaneously be a prefix of a longer string, such as `car` and `cart`.

In the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, this lesson explains the three-branch structure, character ordering invariants, search/insert/delete operations, and prefix queries. We also examine how TST saves pointers compared to wide-branch-array tries, balancing limitations, and comparison costs.

**After this lesson, you can:**

1. Distinguish the roles of the three links `left`, `mid`, and `right`.
2. Describe how a string is represented along paths in a TST.
3. State the ordering invariant at a single character position and the meaning of end-of-word markers.
4. Perform search, insertion, prefix checks, enumerating words by prefix, and deletion.
5. Analyze how unbalanced left/right subtrees affect lookup time.
6. Choose among TSTs, multi-way tries, BSTs storing full strings, and hash tables based on query patterns.

## 2. Three Branches Have Three Different Meanings

Each TST node contains one character `c`. The node's three links are not three arbitrary next characters:

| Link | Condition | Meaning |
| --- | --- | --- |
| left | Target character is less than c | Try another character at the same position in the string |
| mid | Target character equals c | Character matched; move to the next position |
| right | Target character is greater than c | Try another character at the same position in the string |

For example, at the first character position, a node stores `m`:

```text
                    [m]
                  /  |  \
                 /   |   \
             < 'm'   =    > 'm'
              left  mid   right

left/right: still inspecting the character at the current position
mid:        inspect the next character after matching 'm'
```

When searching for the string `map`:

- If the target character is `a`, compare with `m` and go `left`.
- If the target character is `m`, the character matched; go `mid` to inspect `a`.
- If the target character is `z`, go `right` to try a character greater than `m` at the same position.

Key takeaway: **only the mid branch advances the position being inspected in the string**. Going `left` or `right` does not consume a query character.

## 3. Structure of a TST Node

A basic node can store:

- `char`: the character represented by the node.
- `left`: root of the subtree with smaller characters at the same position.
- `mid`: root of the subtree for the continuation once the current character matches.
- `right`: root of the subtree with greater characters at the same position.
- `is_end`: indicates whether a complete word ends at this node.

Class diagram:

```text
TSTNode
  char
  is_end
  left ───► TSTNode
  mid  ───► TSTNode
  right───► TSTNode
```

A TST does not need to store the full string at every node. Each node holds just one character; paths through `mid` links spell out strings.

### 3.1. End-of-Word Marker

Consider the two strings `car` and `cart`. After matching `c`, `a`, `r`, node `r` must set `is_end = True` to record `car` as a word. Simultaneously, node `r` can have `mid` pointing to `t`, forming `cart`.

If only leaf nodes were treated as word endings, we could not properly represent one word being a prefix of another. The end marker must be independent of whether a node has children.

### 3.2. Handling the Empty String

A character node cannot represent the empty string because the empty string has no first character. Several conventions exist:

- Disallow inserting the empty string.
- Store a separate flag on the TST object to represent the empty string.
- Use a dedicated sentinel if the data type and comparison rules permit.

The implementation in this lesson stores a dedicated `empty_is_word` flag. This avoids pretending a real character represents the empty string.

## 4. Ordering Invariant of a TST

A TST maintains a BST-style ordering relationship among characters considered at the same position.

Suppose the current node holds character `c`, inspecting position `i` in the string:

- Every character at position `i` represented in the `left` subtree is less than `c`.
- Every character at position `i` represented in the `right` subtree is greater than `c`.
- The `mid` subtree represents continuations of strings that matched `c` at position `i`.

Visualized:

```text
                 character at position i
                         c
                       / | \
          char < c    /  |  \   char > c
                    left mid right
                          |
                   character at position i+1
```

The `left` and `right` branches are the two sides of a character comparison. The `mid` branch corresponds to confirming the current character and advancing to the next character.

### 4.1. Invariant Applies Recursively

Each `left` or `right` subtree also has its own `left`, `mid`, `right` links and must maintain order at the character position it represents. Thus, ordering is not checked solely among three immediate nodes; every node in the left subtree must belong to the smaller-character region, and every node in the right subtree must belong to the larger-character region at the same position.

When following `mid`, the character position increments by one. Subsequent comparisons apply to the new position.

### 4.2. Character Ordering Must Be Consistent

A TST needs a consistent ordered character comparison. In Python, single-character string comparison uses Unicode code point order. Applications may need normalization or custom ordering:

- Whether matching is case-sensitive or case-insensitive.
- Whether Unicode NFC/NFKC normalization is applied before insert and search.
- Whether diacritics or whitespace are stripped.
- Whether one character unit is a code point, byte, or grapheme cluster.

If data is inserted under one normalization rule while queries use another, the TST may fail to find words even when users consider them equivalent.

## 5. A Small TST Example

Suppose we insert `cat`, `car`, and `dog`. One illustration might be:

```text
                 [c]
                /   \
              ...   [d]
                    |
                   mid
                    |
                   [o]
                    |
                   mid
                    |
                   [g]*

Words starting with c are represented via c's mid branch.
The word dog starts with d in c's right branch.

Subtree for the c group:

                 [c]
                  |
                 mid
                  |
                 [a]
                  |
                 mid
                  |
                 [t]*
                  |
                left
                  |
                 [r]*

* means is_end = True
```

The diagram above illustrates the `mid` path and end marker; the exact placement of `r` relative to `t` depends on character order and insertion order. In a proper TST, `r` and `t` are two character choices at the same third position, so they sit in a left/right BST relationship rather than connecting `r` via `t`'s `mid`.

A more accurate representation for the `ca` group:

```text
                   [t]*
                  /
                [r]*

At the third position:
  'r' < 't', so r sits in t's left subtree.

Preceding mid path:
  c → a → (third-character choice tree)
```

## 6. Searching for a String

To search for word `word`, start at the root with character index `i = 0`:

1. Compare `word[i]` with the node's character.
2. If smaller, go `left`, keeping `i` unchanged.
3. If greater, go `right`, keeping `i` unchanged.
4. If equal and not the last character, go `mid` and increment `i`.
5. If equal to the last character, return the node's `is_end`.

Pseudocode:

```text
SEARCH(word):
    if word is empty:
        return empty string status

    node = root
    i = 0

    while node is not null:
        if word[i] < node.char:
            node = node.left
        else if word[i] > node.char:
            node = node.right
        else if i is last character:
            return node.is_end
        else:
            i = i + 1
            node = node.mid

    return false
```

Upon finding the node containing the final character, `is_end` must still be checked. An existing path only proves the string is a represented prefix, not necessarily that it was inserted as a complete word.

### 6.1. Distinguishing Word Search from Prefix Search

With words `car` and `cart`:

- `search("car")` must return `True` if `car` was inserted, thanks to `is_end` at node `r`.
- `search("ca")` can return `False` if `ca` was not inserted as a word.
- `starts_with("ca")` still returns `True` because a path representing prefix `ca` exists.

The two queries serve different purposes and require separate APIs.

## 7. Inserting a String

Inserting a string follows the same comparison rules as search:

- If the query character is smaller than the node's character, insert into `left`.
- If greater, insert into `right`.
- If equal and more characters remain, go `mid`.
- If equal at the last character, set `is_end = True`.

If no node exists at the destination, create a new node holding the current character.

### 7.1. Recursive Pseudocode

```text
INSERT(node, word, i):
    if node is null:
        node = new node containing word[i]

    if word[i] < node.char:
        node.left = INSERT(node.left, word, i)
    else if word[i] > node.char:
        node.right = INSERT(node.right, word, i)
    else if i is last character:
        node.is_end = true
    else:
        node.mid = INSERT(node.mid, word, i+1)

    return node
```

Note that `i` only increments when following `mid`. Incrementing the index when going `left` or `right` would skip the character being compared and misplace the string.

### 7.2. Duplicate Insertion

If a word already exists, re-inserting it normally creates no new nodes and does not increment word count. It simply keeps `is_end = True`. If the application needs frequency counts, store an extra `count` or payload at the terminal node.

## 8. Insertion and Search Example

Suppose we insert `car`, `cap`, `cat`, `dog` in that order:

1. `car` creates the character path `c → a → r`, marking `r` as word-ending.
2. `cap` reuses `c → a`; the third character `p` is less than `r`, so it goes into `r`'s `left` subtree.
3. `cat` reuses `c → a`; the third character `t` is greater than `r`, so it goes into `r`'s `right` subtree.
4. `dog` starts with `d`, is compared against `c` at the same position, and goes to the `right` branch.

Since `p < r < t`, characters `p`, `r`, `t` at the third position are arranged by the BST invariant:

```text
               [r]
              /   \
            [p]*  [t]*

All are reached after matching the prefix "ca".
```

After insertion, searching for `car` follows:

```text
c == c → mid
a == a → mid
r == r → is_end = True
```

Searching for `can` reaches the third character position without finding node `n`, so it returns `False`.

## 9. Prefix Checks and Word Enumeration

TSTs support prefix queries because characters of a prefix lie along a `mid` path interspersed with `left`/`right` choices at each position.

### 9.1. Checking Prefix Existence

`starts_with(prefix)` locates the node matching the last character of the prefix. Then it must verify that the node represents at least one complete word: either the node itself has `is_end`, or its `mid` subtree contains a word-ending node.

This detail matters after deletion. A character node may be retained as a routing node for `left`/`right` alternatives at the same position even after the word passing through that character was deleted. Checking only `node is not None` could falsely return `True`. The implementation below uses `_has_word` to confirm an actual word exists under the `mid` branch.

### 9.2. Enumerating All Words with a Prefix

After locating the node of the prefix's last character:

1. If the node has `is_end`, add the prefix itself to the results.
2. Traverse the `mid` subtree to find continuations.
3. At each node in the continuation, visit `left`, current node, `mid`, then `right` to preserve lexicographical order under the chosen character order.

Traversal order:

```text
COLLECT(node, prefix):
    if node is null:
        return

    COLLECT(node.left, prefix)

    current = prefix + node.char
    if node.is_end:
        emit current

    COLLECT(node.mid, current)
    COLLECT(node.right, prefix)
```

For `left` and `right`, the prefix does not grow because they are alternative characters at the same position. For `mid`, the prefix grows by the current character.

### 9.3. Why Not Traverse left/right of the Final Prefix Node?

Once the exact final character of the prefix is found, the `left` and `right` subtrees at that node hold alternative characters at that same position. They do not match the requested prefix.

For example, prefix `ca` has matched up to node `a`. Other character options in `a`'s `left`/`right` subtrees do not start with `ca`; only `a`'s `mid` holds continuations after `ca`.

## 10. Deleting a Word

Deleting a word in a TST cannot immediately remove its final node, because that node may:

- Be a prefix of a longer word.
- Have a `mid` subtree containing continuations.
- Have `left` or `right` subtrees containing other words at the same character position.

Safe procedure:

1. Find the path representing the word to delete.
2. If the final node lacks `is_end`, the word does not exist.
3. Set `is_end = False`.
4. While backtracking, remove a node only if it no longer ends a word and all three links are empty.

### 10.1. Pseudocode

```text
DELETE(node, word, i):
    if node is null:
        return null, false

    if word[i] < node.char:
        node.left, removed = DELETE(node.left, word, i)
    else if word[i] > node.char:
        node.right, removed = DELETE(node.right, word, i)
    else if i is last character:
        if node.is_end is false:
            return node, false
        node.is_end = false
        removed = true
    else:
        node.mid, removed = DELETE(node.mid, word, i+1)

    if not node.is_end and left, mid, right are all null:
        return null, removed

    return node, removed
```

Only nodes with no remaining purpose are reclaimed. The algorithm preserves paths needed by other words.

### 10.2. Example Deleting a Prefix Word

The TST stores `car` and `cart`. Delete `car`:

- Clear the end marker at node `r`.
- Keep node `r` because `mid` still leads to `t`.
- `cart` can still be found.

In the reverse case, deleting `cart` while `car` remains:

- Clear the end marker at `t`.
- If `t` has no children, node `t` can be deleted.
- Keep node `r` because `r`'s `is_end` is still `True` for `car`.

If both words are deleted, nodes no longer serving any word can be reclaimed while backtracking.

## 11. Python TST Implementation

The following implementation supports:

- Inserting words and rejecting size increases on duplicates.
- Searching for a complete word.
- Prefix checking.
- Enumerating words by prefix.
- Deleting a word and reclaiming unneeded nodes.
- Counting words, including optional support for the empty string.

Each node stores one character, three links, and an end flag. Python compares characters using default Unicode order.

```python
class TSTNode:
    def __init__(self, char):
        self.char = char
        self.left = None
        self.mid = None
        self.right = None
        self.is_end = False


class TernarySearchTrie:
    def __init__(self):
        self.root = None
        self.empty_is_word = False
        self.size = 0

    def __len__(self):
        return self.size

    def insert(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")

        if word == "":
            if self.empty_is_word:
                return False
            self.empty_is_word = True
            self.size += 1
            return True

        def add(node, index):
            char = word[index]

            if node is None:
                node = TSTNode(char)

            if char < node.char:
                node.left, added = add(node.left, index)
                return node, added

            if char > node.char:
                node.right, added = add(node.right, index)
                return node, added

            if index == len(word) - 1:
                if node.is_end:
                    return node, False
                node.is_end = True
                return node, True

            node.mid, added = add(node.mid, index + 1)
            return node, added

        self.root, added = add(self.root, 0)
        if added:
            self.size += 1
        return added

    def _find_node(self, text):
        if text == "":
            return None

        node = self.root
        index = 0

        while node is not None:
            char = text[index]

            if char < node.char:
                node = node.left
            elif char > node.char:
                node = node.right
            elif index == len(text) - 1:
                return node
            else:
                index += 1
                node = node.mid

        return None

    def contains(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")
        if word == "":
            return self.empty_is_word

        node = self._find_node(word)
        return node is not None and node.is_end

    def _has_word(self, node):
        if node is None:
            return False
        return (
            node.is_end
            or self._has_word(node.left)
            or self._has_word(node.mid)
            or self._has_word(node.right)
        )

    def starts_with(self, prefix):
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        if prefix == "":
            return self.size > 0
        node = self._find_node(prefix)
        return node is not None and (
            node.is_end or self._has_word(node.mid)
        )

    def _collect(self, node, prefix, output):
        if node is None:
            return

        # left/right replace the character at the same position, so prefix stays unchanged.
        self._collect(node.left, prefix, output)

        extended = prefix + node.char
        if node.is_end:
            output.append(extended)

        # Only mid advances to the next character.
        self._collect(node.mid, extended, output)
        self._collect(node.right, prefix, output)

    def keys_with_prefix(self, prefix):
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")

        output = []
        if prefix == "":
            if self.empty_is_word:
                output.append("")
            self._collect(self.root, "", output)
            return output

        node = self._find_node(prefix)
        if node is None:
            return output

        if node.is_end:
            output.append(prefix)

        # Follow mid only: left/right are other characters at the prefix's final position.
        self._collect(node.mid, prefix, output)
        return output

    def delete(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")

        if word == "":
            if not self.empty_is_word:
                return False
            self.empty_is_word = False
            self.size -= 1
            return True

        def remove(node, index):
            if node is None:
                return None, False

            char = word[index]

            if char < node.char:
                node.left, removed = remove(node.left, index)
            elif char > node.char:
                node.right, removed = remove(node.right, index)
            elif index == len(word) - 1:
                if not node.is_end:
                    return node, False
                node.is_end = False
                removed = True
            else:
                node.mid, removed = remove(node.mid, index + 1)

            if (
                not node.is_end
                and node.left is None
                and node.mid is None
                and node.right is None
            ):
                return None, removed

            return node, removed

        self.root, removed = remove(self.root, 0)
        if removed:
            self.size -= 1
        return removed


words = TernarySearchTrie()
for word in ["car", "cart", "cat", "cap", "dog"]:
    words.insert(word)

assert words.contains("car")
assert not words.contains("ca")
assert words.starts_with("ca")
assert words.keys_with_prefix("ca") == ["cap", "car", "cart", "cat"]

assert words.delete("car")
assert not words.contains("car")
assert words.contains("cart")
assert words.starts_with("car")
assert words.delete("cart")
assert not words.starts_with("car")
```

Note: `keys_with_prefix` returns a list in Python's character order. If the application requires locale-specific lexicographical order, provide appropriate normalization/sorting rules rather than assuming default Unicode order matches every language.

This illustrative implementation uses recursion for insertion, deletion, and traversal. With very long strings or deeply skewed lateral character trees, call depth can hit Python's recursion limit. Production systems can use iterative versions, key-length bounds, or suitable balancing mechanisms.

## 12. Checking Invariants by Example

After inserting `car`, `cart`, `cat`, `cap`, and `dog`, we can verify:

| Query | Expected Result | Reason |
| --- | --- | --- |
| `contains("car")` | True | Node `r` marks word end |
| `contains("cart")` | True | `mid` path after `r` reaches `t` and `t` ends a word |
| `contains("ca")` | False | Prefix exists without word-end marker |
| `starts_with("ca")` | True | Prefix path exists |
| `starts_with("cz")` | False | No path matching the full prefix |
| `keys_with_prefix("ca")` | `["cap", "car", "cart", "cat"]` | Lists words sharing the prefix |
| `delete("car")` | True | Clears end marker at `r`, keeps branch to `t` |

A valid TST must maintain:

- BST ordering of characters in `left` and `right`.
- Advancing string position only via `mid`.
- `is_end` marking only actually inserted words.
- Deleting one word without losing words sharing a prefix.
- Duplicate insertion not incrementing word count.

## 13. Complexity: Consider Both Word Length and Character Tree Balance

Let:

- `L`: length of the string being searched/inserted/deleted.
- `σ`: alphabet size or number of possible characters.
- `N`: total number of character nodes in the TST.
- `K`: number of stored words.

A TST has two kinds of movement:

- Moving `mid` to advance to the next character position.
- Moving `left`/`right` to find the right character at the current position.

Therefore, cost depends not only on character count `L`, but also on the shape of the lateral character search trees at each depth.

### 13.1. When Lateral Character Trees Are Balanced

If the BST formed by `left`/`right` at each position is kept balanced, each position needs roughly `O(log σ)` comparisons to select a character. Across `L` characters:

\[
T_{search}=O(L\log\sigma).
\]

If the alphabet has fixed size, `log σ` is constant, so this is often shortened to `O(L)`.

In many practical descriptions, TST lookup is regarded as proportional to key length when character branches are not heavily skewed. This balancing assumption should be stated explicitly.

### 13.2. When Lateral Character Trees Are Unbalanced

A basic TST does not self-balance its `left`/`right` trees. Insertion order can produce a skewed chain-like character BST at a single position. Finding a character can then traverse many lateral nodes before moving `mid`.

In the worst case, a query can visit `O(N)` character nodes. Hence one should not claim that a basic TST always has `O(L)` worst-case time.

### 13.3. Insertion and Deletion

Insertion and deletion follow the search path to locate character positions, then flip a flag or add/reclaim nodes. Thus location cost has the same form as search:

- `O(L log σ)` if lateral character trees are balanced.
- Deletion can reach `O(N)` worst-case if lateral trees are unbalanced.
- Insertion can reach `O(N+L)` worst-case: it may traverse `O(N)` existing nodes before creating up to `L` new nodes.

Deletion also backtracks along the visited path to reclaim nodes with no remaining children and no word-end marker. The number of nodes checked while backtracking never exceeds the searched path.

### 13.4. Prefix Check Cost After Deletion

In the simple implementation here, `starts_with` first locates the final node of the prefix, then checks whether that node or its `mid` subtree still contains a complete word. Because deletion retains some `left`/`right` nodes as routing nodes for other characters, `_has_word` may have to traverse part of a subtree. Additional cost is `O(V_p)` in the worst case.

If fast `starts_with` under heavy query load is required, store the count of ending words in each subtree or word-count metadata under each node. Update this metadata accurately on insert/delete; in return, checking whether words remain under a branch can run in `O(1)` after locating the node.

### 13.5. Prefix Enumeration

Let `P` be prefix length, `V_p` be the number of nodes visited in the region of words sharing that prefix, and `C_out` be total characters constructed in the output. Enumeration cost takes the form:

\[
O(\text{cost\_find}(P)+V_p+C_{out}).
\]

The `V_p` term is subtree traversal work; `C_out` accounts for constructing result strings. If merely counting matches without copying strings, output cost can be modeled differently.

### 13.6. Space

Each node has one character and three links, so memory is `O(N)` nodes. `N` cannot exceed the total number of characters across all inserted words, yet words sharing prefixes share nodes along their common paths.

## 14. TST vs. Multi-Way Trie

| Criterion | R-way Trie | TST |
| --- | --- | --- |
| Node stores | Branches for possible characters | One character and three links |
| Max links per node | Up to alphabet size σ | 3 |
| Finding next character | Direct branch access by character | Compare then go left/mid/right |
| Space for large, sparse alphabets | Wide pointer arrays can be wasteful | Typically more economical per node |
| Depth along string | One level per character | `mid` adds string depth; `left`/`right` add comparison levels |
| Prefixes | Naturally supported | Naturally supported |
| Effect of insertion order | Does not create lateral BSTs | Can skew `left`/`right` trees |

If a multi-way trie uses child dictionaries instead of fixed pointer arrays, the memory gap between the two structures may be smaller. Choice depends on alphabet, branch sparsity, implementation language, and workload.

## 15. TST vs. Full-String BST and Hash Table

### 15.1. BST Storing Full Strings

A BST can store full strings as keys. Search uses lexicographical comparisons between the query string and node keys. If balanced, the number of key comparisons is `O(log K)`, yet each comparison may inspect many shared prefix characters.

A TST splits comparisons character by character and shares prefixes. It is advantageous when many strings share prefixes and the application frequently runs prefix queries.

### 15.2. Hash Table

Hash tables usually suit exact key lookup with `O(1)` expected time, yet do not preserve lexicographical order and do not directly support listing all words starting with a prefix.

If the workload only checks whether a string exists, a hash table can be simpler and more efficient. If autocomplete, prefix lookup, or ordered string traversal is needed, a TST/trie is usually better suited.

## 16. Performance Improvements and Design Choices

### 16.1. Balancing Lateral Character Trees

A basic TST uses BST relationships for `left`/`right` without self-balancing. If better time guarantees are needed, use a balanced variant for lateral character trees or rebuild the structure from sorted data.

Balancing must preserve semantics:

- `left`/`right` only organize character choices at the same position.
- `mid` always holds the continuation after the matched character.
- Every word ending remains attached to its exact final character.

Links cannot be rotated arbitrarily like a simple key-storing BST without preserving `mid`'s role.

### 16.2. Choosing the Character Unit

For Vietnamese or accented languages, one visible character can consist of multiple code points. Python iterates `str` by code point, not by grapheme cluster. If searching by visible characters is required, normalize and possibly segment grapheme clusters before feeding into the TST.

For example, two strings can look identical yet be encoded differently:

- An accented letter encoded as a single precomposed code point.
- A base letter plus combining diacritic encoded as multiple code points.

Unicode normalization (such as NFC) before inserting and searching avoids certain cases that are equivalent yet encoded differently. Apply the exact same rule to both data and queries.

### 16.3. Do Not Change Case Arbitrarily

If searching is case-insensitive, normalize both words on insert and queries, e.g., using `casefold()` per application policy. If case-sensitive is required, leave strings untouched. Do not lowercase only on one side.

### 16.4. Payloads and Frequencies

Word-ending nodes can also store:

- Occurrence frequencies.
- Lists of record IDs.
- Suggestion ranking scores.
- Word payloads.

These fields belong to complete words, so they are meaningful only when `is_end = True`. Do not place word payloads on non-terminal prefix nodes unless the application explicitly needs them.

## 17. Common Mistakes

### Mistake 1 — Confusing left/right with the next character

`left` and `right` are alternative characters at the same position; only `mid` moves to the next position.

### Mistake 2 — Incrementing the index when going left/right

When going `left` or `right`, the query character has not been matched yet. Keep the string index unchanged.

### Mistake 3 — Lacking an end-of-word marker

Cannot distinguish a complete word from a prefix of a longer word. Use an explicit `is_end` or sentinel.

### Mistake 4 — Treating childless nodes as word endings

A node can end a word while still having `mid`; conversely, a node can exist to lead to a longer word without being a complete word itself.

### Mistake 5 — Blindly deleting the final node

Deleting a shorter word can destroy the path of a longer word. Only reclaim a node when it no longer marks a word end and all three links are empty.

### Mistake 6 — Traversing left/right when listing a matched prefix

After finding the exact node of the prefix's last character, that node's `left`/`right` hold different characters at the prefix's last position and do not belong to the prefix. Collect only the node itself and its `mid` subtree.

### Mistake 7 — Assuming a TST is self-balancing

A basic TST can skew in lateral character trees. Worst-case lookup time is not always `O(L)`.

### Mistake 8 — Using inconsistent character ordering

Unicode normalization, case sensitivity, and comparison rules must match across insert, search, delete, and enumeration.

### Mistake 9 — Failing to handle the empty string

The empty string has no first character node. Reject it or store a separate state.

### Mistake 10 — Failing to distinguish prefix queries from exact lookups

A prefix can exist without being a complete word. `starts_with` and `contains` must answer two distinct questions.

## 18. Checking Invariants and Exercises

When verifying a TST, check:

1. Each node holds exactly one character unit per application convention.
2. Nodes in the `left` tree have characters smaller than the current node at the same position.
3. Nodes in the `right` tree have characters larger than the current node at the same position.
4. Only `mid` increments the character position.
5. `is_end` accurately marks inserted words.
6. Deleting a word does not break paths of other words.
7. Counted words match the `size` metadata.

### Self-Check Exercises

**Exercise 1 — Branch meaning.** Inspecting the third character of a word. The query character is less than the node's character. Which branch is taken, and does the string index increment?

**Exercise 2 — Search path.** For the word `map`, describe when the algorithm goes `left`, `mid`, or `right`.

**Exercise 3 — End marker.** A TST stores `car` and `cart`. Which node marks the end for each word?

**Exercise 4 — Prefix and exact.** If `car` was inserted while `ca` was not, what are the results of `contains("ca")` and `starts_with("ca")`?

**Exercise 5 — Insertion.** When inserting a character smaller than the node's character, why must the character index stay unchanged?

**Exercise 6 — Deletion.** When deleting `car` while `cart` still exists, why can node `r` not be reclaimed?

**Exercise 7 — Enumeration.** After locating the last node of prefix `ca`, which link should be traversed to list continuations? Why?

**Exercise 8 — Balance.** At one string position, characters are inserted in ascending order. What shape can the lateral character tree take, and what is the impact?

**Exercise 9 — Complexity.** If lateral character trees are balanced and the alphabet has size `σ`, estimate the cost to search a word of length `L`.

**Exercise 10 — Structure comparison.** When is a hash table better suited than a TST? When does a TST have an advantage?

**Exercise 11 — Unicode.** Why can two visually identical strings fail to match in a TST? State how to mitigate this issue.

**Exercise 12 — Invariants.** Name three invariants that must be maintained when inserting or deleting in a TST.

### Selected Answer Hints

- **Exercise 1:** Go `left`; index does not increment because the current character has not matched yet.
- **Exercise 2:** Compare each character at the node; smaller goes left, larger goes right, equal goes middle and increments the index only if more characters remain.
- **Exercise 3:** Node `r` has `is_end=True` for `car`; node `t` has `is_end=True` for `cart`.
- **Exercise 4:** `contains("ca")` is `False`; `starts_with("ca")` is `True`.
- **Exercise 5:** `left`/`right` try other characters at the same position without confirming the current character yet.
- **Exercise 6:** `r` is still part of the word `cart` and may also have marked the end of `car` prior to deletion.
- **Exercise 7:** Visit the matched node and `mid`; `left`/`right` of the final node hold other characters at the prefix's last position.
- **Exercise 8:** It can degenerate into a skewed BST chain, increasing the number of lateral comparisons.
- **Exercise 9:** Roughly `O(L log σ)`; if `σ` is fixed, it can be viewed as `O(L)`.
- **Exercise 10:** Hash tables excel at exact lookup; TSTs excel when prefixes, autocomplete, and ordered traversal are needed.
- **Exercise 11:** Different code point representations or Unicode normal forms; normalize identically before inserting and searching.
- **Exercise 12:** `left`/`right` ordering invariant, only `mid` advances position, and `is_end` marks complete words; delete reclaims only unused nodes.

## 19. Key Takeaways

A TST stores one character per node with three links: `left` selects smaller characters at the same position, `right` selects larger characters at the same position, and `mid` confirms the current character and moves to the next position. The `is_end` flag distinguishes a complete word from a prefix of a longer word. The structure supports exact lookup, prefix lookup, enumerating words by prefix, and deletion with safe node reclamation. Because a TST uses three links per node, it can save memory over wide-branch-array tries on large, sparse alphabets; in return, `left`/`right` character trees can become unbalanced. When they are balanced, searching a word of length `L` costs roughly `O(L log σ)`, and `O(L)` for a fixed alphabet; worst case of a basic TST can reach `O(N)`. Choose a TST when prefix queries and prefix sharing matter, while keeping character and Unicode rules consistent.
