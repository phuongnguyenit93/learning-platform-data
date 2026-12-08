# Compressed Tries and Merging Single-Child Edge Chains

A regular trie represents each character as an edge or a step down to the next node. This is easy to understand yet can create many nodes that have only one child, especially when storing long words sharing a prefix. A **compressed trie** (commonly called a radix tree) merges chains of edges along a path into a single long edge label, thereby reducing node count and node transitions.

Compression must preserve word boundaries. If a node marks the end of a word, that node cannot be removed just because it has one child: the shorter word is still a valid key as well as a prefix of the longer word. When inserting a word that branches in the middle of an edge label, we must split the label at the longest common prefix. When deleting a word, we clear the end marker, remove branches with no remaining words, and **merge edges back together if a non-terminal intermediate node ends up with only one child**.

This lesson belongs to the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. This lesson covers edge-labeled trie representation, rules for compressing single-child nodes, edge splitting on insert, edge merging on delete, prefix queries, Python implementation, and invariant validation.

## 1. Regular Tries and the Single-Child Chain Problem

A trie stores a set of strings by sharing common prefixes. For the words **car**, **cart**, and **cat**, a character-by-character trie can be sketched as follows:

~~~text
(root)
  |
  c
  |
  a
 / \
r   t
|
(terminal)
|
t
|
(terminal)
~~~

The diagram above abridges some end-marking nodes; the key point is that the characters **c** and **a** are shared. Every path from the root to a terminal node forms a word.

If only one long word is stored, such as **computer**, a regular trie has a long chain of nodes each having only one child:

~~~text
(root)
  |
  c
  |
  o
  |
  m
  |
  p
  |
  u
  |
  t
  |
  e
  |
  r (terminal)
~~~

These intermediate nodes create no branching choices. We can merge the entire character sequence into a single edge labeled **computer**:

~~~text
(root) -------- "computer" --------> (terminal)
~~~

A compressed trie preserves search semantics while reducing intermediate nodes. Each edge holds a non-empty string rather than strictly one character.

## 2. Representing a Compressed Trie with Edge Labels

A compressed trie node typically stores:

- **terminal:** whether a word ends precisely at this node.
- **children:** outgoing edges; each edge has a non-empty string label and a child node.

For example, with the word set **car**, **cart**, **cat**:

~~~text
                  (root)
                     |
                    "ca"
                     |
                  (node)
                  /    \
                "r"    "t"
                 |      |
              (car*)  (cat*)
                 |
                "t"
                 |
              (cart*)
~~~

The * indicates a terminal node. The node after label **ca** is non-terminal because **ca** is not a stored word; it has two outgoing branches. Node **car** is terminal and has one child **t**, since both **car** and **cart** are words.

A convenient implementation keeps a dictionary at each node mapping **the first character of the label** to a `(label, child)` pair. Since outgoing edge labels from the same node must start with distinct characters, the first character suffices to select an edge in a single dictionary lookup.

### 2.1. Compressed Trie Invariants

A valid compressed trie must satisfy:

1. Every edge's label is a non-empty string.
2. An edge's dictionary key equals the first character of its label.
3. From any node, no two outgoing edges start with the same character.
4. Every terminal node represents exactly one word ending along the path to that node.
5. **Every non-root, non-terminal node must have at least two children.**
6. A terminal node may have 0, 1, or more children.
7. The root is an exception: the root may be non-terminal and have only one child.
8. There are no cycles or nodes attached under multiple parents.

Invariant 5 is the core compression rule. If an intermediate node does not end a word and has only one child, the incoming edge label and outgoing edge label can merge into a single longer label.

### 2.2. Why Must a Single-Child Terminal Node Be Kept?

With **car** and **cart**, node **car** both marks a valid word and has a child representing the continuation **t**:

~~~text
(root) -- "car" --> (terminal: car)
                         |
                        "t"
                         |
                    (terminal: cart)
~~~

If we merged across node **car**, we would lose the ability to recognize that **car** is a complete word. Thus, merge only **non-terminal** nodes with exactly one child; never merge a terminal node, even when it has only one child.

## 3. Longest Common Prefix

When inserting a new word, the path may partially overlap an existing edge label. We need to find the length of the longest common prefix between the remaining string and the edge label.

Example:

- Remaining string: **cart**
- Existing edge label: **carpet**
- Longest common prefix: **car**
- Remainder of new string: **t**
- Remainder of old label: **pet**

We split edge **carpet** into:

~~~text
Before:
(parent) -- "carpet" --> (child)

After:
(parent) -- "car" --> (middle)
                       /    \
                    "pet"   "t"
                      |      |
                   (old)   (new terminal)
~~~

The middle node has two children and thus satisfies the compression invariant. If one string ends right at the split point, the middle node is marked terminal instead of adding a new edge.

### 3.1. Common Prefix Length Function

Given two strings a and b, find the number of consecutive matching leading characters:

~~~python
def common_prefix_length(a, b):
    i = 0
    limit = min(len(a), len(b))

    while i < limit and a[i] == b[i]:
        i += 1

    return i
~~~

This function takes O(min(len(a), len(b))) time and O(1) auxiliary space.

## 4. Exact Word Search

To search for word w:

1. Start at the root, setting remaining text to w.
2. Select the edge whose first character matches the first character of the remaining text.
3. The edge label must match the **entire** start of the remaining string.
4. If the label matches only partially and stops, the word does not exist exactly.
5. If the whole label matches, strip the label from the remaining string and move to the child node.
6. When the remaining string is empty, return true only if the current node is terminal.

For example, in a trie containing **computer**:

- Search **computer**: traverses full label and reaches terminal node, returns true.
- Search **comp**: string ends mid-label **computer**, returns false.
- Search **computation**: label **computer** does not match full leading part, returns false.
- Search **compute**: if only **computer** is present, this is a prefix but not a complete word, returns false.

**Ending in the middle of an edge does not mean the word exists.** It only indicates that the string is a prefix of a stored word.

## 5. Prefix Queries Can End Mid-Edge Label

Prefix queries have different semantics from exact search. If we want to know whether any word starts with **comp**, a trie with edge **computer** answers yes, even though **comp** ends mid-edge label.

Example:

~~~text
(root) -- "computer" --> (terminal)
~~~

- `contains("comp")` = false.
- `starts_with("comp")` = true.
- `contains("computer")` = true.
- `starts_with("computer")` = true.

During prefix checking, if the entire query string matches the leading portion of an edge label, we can return true immediately. No dedicated node at the exact end of the prefix is required.

This rule is very useful for autocomplete, prefix search, and prefix routing.

## 6. Inserting a New Word: Three Cases

When inserting word w at the current node, inspect the edge sharing the first character of w.

### 6.1. No Matching Edge

If no edge starts with the first character of the remaining text, add an edge carrying the entire remainder and pointing to a new terminal node.

~~~text
Before:
(parent)

Insert "dog"

After:
(parent) -- "dog" --> (terminal)
~~~

No need to create separate nodes for d, o, g.

### 6.2. Edge Label Matches Completely

If the remaining string starts with the entire edge label, move to the child node and continue processing the unconsumed string.

If the new string ends at the child node:
- If the node is already terminal, the word already exists; do not increment word count.
- If non-terminal, mark it terminal to add the new word.

For instance, with **computer** already stored, inserting **computer** again creates no new word. Inserting **compute** does not take the full-match case because the new string is shorter than the edge label; the edge must be split.

### 6.3. Partial Match Only: Split the Edge

Let p be the longest common prefix, `old_suffix` be the remainder of the old label, and `new_suffix` be the remainder of the new string.

Replace the old edge with edge p pointing to a middle node:

- Attach `old_suffix` from the middle node to the old subtree.
- If `new_suffix` is non-empty, add edge `new_suffix` pointing to a new terminal node.
- If `new_suffix` is empty, mark the middle node as terminal.

Example inserting **car** into a trie containing only **cart**:

~~~text
Before:
(root) -- "cart" --> (terminal)

After:
(root) -- "car" --> (terminal)
                       |
                      "t"
                       |
                   (terminal)
~~~

The new node at the end of **car** is terminal and has one child. This is a valid case; that node must not be compressed.

## 7. Deleting a Word: Unmark Terminal, Prune, and Merge Edges

Deleting a word w has three phases:

1. Find the exact path of w; if the string ends mid-edge label or the final node is non-terminal, the word does not exist.
2. Clear the terminal flag at the final node.
3. Walk backward along traversed edges:
   - If the child node is non-terminal and has no children, delete the incoming edge to it.
   - If the child node is non-terminal and has only one child left, merge the incoming edge label with the outgoing edge label.
   - If the child node is terminal or has two or more children, keep it unchanged.

Example before deleting **cart**:

~~~text
(root) -- "car" --> (terminal: car)
                         |
                        "t"
                         |
                    (terminal: cart)
~~~

After deleting **cart**, the final terminal node is removed. Node **car** remains terminal so it is kept, now with no children:

~~~text
(root) -- "car" --> (terminal: car)
~~~

Conversely, if only **cart** exists and we delete **car** (when **car** is non-terminal), nothing changes. If **car** is terminal and we delete **car** while **cart** still exists, node **car** loses its terminal flag and has only one child **t**; the two labels merge into **cart**.

### 7.1. Why Must Merging Proceed Bottom-Up?

After clearing the deepest terminal, a parent node may become a non-terminal node with one child. We only discover this after modifying the subtree below. Therefore pruning and recompression occur as recursion unwinds or while walking backward along the search path.

Top-down merging could miss a node that only becomes unary after its child branch is deleted.

### 7.2. The Root Is an Exception

The root has no incoming edge to merge with a child edge. Thus the root is allowed to have only one child while non-terminal. Do not create a new root merely to compress a single edge; keep the root stable and let its first edge label carry the entire string.

If the root is terminal, that represents the empty string being stored. Deleting the empty string only clears `terminal` on the root; other branches remain untouched.

## 8. Python Implementation: Radix Trie

The example uses a dictionary mapping first characters to `(edge_label, child_node)`. Labels are Python strings; the trie also supports the empty string as a valid word.

~~~python
class TrieNode:
    def __init__(self, terminal=False):
        self.terminal = terminal
        # first_char -> (edge_label, child_node)
        self.children = {}


class RadixTrie:
    def __init__(self):
        self.root = TrieNode()
        self.size = 0

    @staticmethod
    def _lcp_length(a, b):
        i = 0
        limit = min(len(a), len(b))
        while i < limit and a[i] == b[i]:
            i += 1
        return i

    def insert(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")

        node = self.root
        remaining = word

        while remaining:
            entry = node.children.get(remaining[0])

            # No edge sharing first character: append remainder.
            if entry is None:
                node.children[remaining[0]] = (
                    remaining,
                    TrieNode(terminal=True),
                )
                self.size += 1
                return True

            label, child = entry
            common = self._lcp_length(remaining, label)

            # Entire edge label matches; go deeper.
            if common == len(label):
                remaining = remaining[common:]
                node = child
                continue

            # Partial match only: split old edge.
            prefix = label[:common]
            old_suffix = label[common:]
            middle = TrieNode()

            node.children[prefix[0]] = (prefix, middle)
            middle.children[old_suffix[0]] = (old_suffix, child)

            if common == len(remaining):
                # New word ends right at the middle node.
                middle.terminal = True
            else:
                new_suffix = remaining[common:]
                middle.children[new_suffix[0]] = (
                    new_suffix,
                    TrieNode(terminal=True),
                )

            self.size += 1
            return True

        # String fully consumed at current node.
        if node.terminal:
            return False

        node.terminal = True
        self.size += 1
        return True

    def contains(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")

        node = self.root
        remaining = word

        while remaining:
            entry = node.children.get(remaining[0])
            if entry is None:
                return False

            label, child = entry
            if not remaining.startswith(label):
                return False

            remaining = remaining[len(label):]
            node = child

        return node.terminal

    def starts_with(self, prefix):
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")

        if prefix == "":
            return self.size > 0

        node = self.root
        remaining = prefix

        while remaining:
            entry = node.children.get(remaining[0])
            if entry is None:
                return False

            label, child = entry
            common = self._lcp_length(remaining, label)

            # Entire prefix matched, even if ending mid-edge.
            if common == len(remaining):
                return True

            # Mismatch before exhausting either string.
            if common < len(label):
                return False

            remaining = remaining[len(label):]
            node = child

        return True

    def _delete_from(self, node, remaining):
        if remaining == "":
            if not node.terminal:
                return False
            node.terminal = False
            return True

        entry = node.children.get(remaining[0])
        if entry is None:
            return False

        label, child = entry

        # Word to delete must consume the full edge label.
        if not remaining.startswith(label):
            return False

        removed = self._delete_from(child, remaining[len(label):])
        if not removed:
            return False

        # Recompress edge after modifying subtree.
        if not child.terminal:
            if len(child.children) == 0:
                del node.children[label[0]]

            elif len(child.children) == 1:
                merged_label = label
                merged_node = child

                # Merge unary chain across multiple consecutive levels if needed.
                while (
                    not merged_node.terminal
                    and len(merged_node.children) == 1
                ):
                    next_label, next_node = next(
                        iter(merged_node.children.values())
                    )
                    merged_label += next_label
                    merged_node = next_node

                if (
                    not merged_node.terminal
                    and len(merged_node.children) == 0
                ):
                    del node.children[label[0]]
                else:
                    node.children[label[0]] = (
                        merged_label,
                        merged_node,
                    )

        return True

    def delete(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")

        removed = self._delete_from(self.root, word)
        if removed:
            self.size -= 1
        return removed

    def iter_words(self):
        # Iterate dictionary words in lexicographical order.
        stack = [(self.root, "")]

        while stack:
            node, prefix = stack.pop()

            if node.terminal:
                yield prefix

            for first_char in sorted(node.children, reverse=True):
                label, child = node.children[first_char]
                stack.append((child, prefix + label))

    def validate(self):
        seen = set()
        terminal_count = 0
        stack = [(self.root, True)]

        while stack:
            node, is_root = stack.pop()

            if not isinstance(node, TrieNode):
                return False

            identity = id(node)
            if identity in seen:
                return False
            seen.add(identity)

            if not isinstance(node.children, dict):
                return False

            if node.terminal:
                terminal_count += 1

            # Non-root, non-terminal nodes must not be unary
            # or dead leaves.
            if not is_root and not node.terminal:
                if len(node.children) < 2:
                    return False

            for first_char, entry in node.children.items():
                if not isinstance(first_char, str) or len(first_char) != 1:
                    return False

                if not isinstance(entry, tuple) or len(entry) != 2:
                    return False

                label, child = entry
                if not isinstance(label, str) or label == "":
                    return False
                if label[0] != first_char:
                    return False
                if not isinstance(child, TrieNode):
                    return False

                stack.append((child, False))

        return terminal_count == self.size
~~~

### 8.1. Why Must insert Split an Edge Before Adding a Branch?

A node's dictionary holds only one edge per leading character. If the old label is **cart** and we need to insert **cat**, both start with **c** yet differ after **ca**. We cannot place both edges **cart** and **cat** under the root because they share the same first character; a middle node must be created after the common label **ca**, from which edges **r** and **t** then branch.

### 8.2. Why Does delete Not Merge Terminal Nodes?

In the code, the compression condition always checks **not child.terminal**. A terminal node represents a stored word. Even with only one child, it marks the boundary of a key and must be preserved.

## 9. Examples of Insertion, Prefix Search, and Deletion

~~~python
trie = RadixTrie()

for word in ["car", "cart", "cat", "dog", "do", ""]:
    assert trie.insert(word) is True

assert trie.size == 6
assert trie.validate()

# Exact search.
assert trie.contains("car")
assert trie.contains("cart")
assert trie.contains("cat")
assert trie.contains("do")
assert trie.contains("dog")
assert trie.contains("")
assert not trie.contains("ca")
assert not trie.contains("comp")

# Prefix search; prefix may end mid-edge.
trie2 = RadixTrie()
trie2.insert("computer")

assert trie2.starts_with("comp")
assert trie2.starts_with("computer")
assert not trie2.contains("comp")
assert not trie2.starts_with("computation")

# Delete long word while keeping shorter prefix word.
assert trie.delete("cart")
assert trie.contains("car")
assert not trie.contains("cart")
assert trie.validate()

# Delete short word, compressing remaining unary path.
assert trie.delete("car")
assert trie.validate()
assert trie.contains("cat")

assert sorted(trie.iter_words()) == ["", "cat", "do", "dog"]
~~~

In the example, deleting **cart** does not lose **car**. Deleting **car** afterward allows recompressing the path if the intermediate node becomes a single-child non-terminal. The words **cat**, **do**, **dog**, and the empty string remain intact.

### 9.1. Testing Split When One Word Is a Prefix of Another

~~~python
prefix_trie = RadixTrie()

assert prefix_trie.insert("foobar")
assert prefix_trie.starts_with("foo")
assert not prefix_trie.contains("foo")

assert prefix_trie.insert("foo")
assert prefix_trie.contains("foo")
assert prefix_trie.contains("foobar")
assert prefix_trie.validate()

# Delete short word: unary terminal node must now be compressed away.
assert prefix_trie.delete("foo")
assert not prefix_trie.contains("foo")
assert prefix_trie.contains("foobar")
assert prefix_trie.validate()
~~~

When inserting **foo** onto edge **foobar**, the edge splits at **foo**; the middle node becomes terminal and has one child **bar**. When deleting **foo**, the middle node loses its terminal status and has one child left, so labels **foo** and **bar** merge into **foobar**.

## 10. Traversal and Autocomplete

To enumerate all words, traverse from the root and concatenate edge labels along the path. Whenever a terminal node is reached, the accumulated string is a word.

If autocomplete is needed only for prefix p:

1. Locate p in the trie.
2. If p ends in the middle of an edge, complete the rest of that edge label to reach the full prefix at the child node.
3. Traverse terminal nodes in that subtree.
4. Return words starting with prefix p.

If results need to be capped, stop after k words. Costs beyond finding the prefix depend on the total length of strings actually emitted.

Compressed tries are especially useful when many words share long prefixes, because edge labels hold the whole shared segment. However, if incremental character-by-character suggestions are needed, remember the query position may lie mid-edge label; the API can represent a position as `(edge, offset)` instead of just a node.

## 11. Time Complexity

Let m be the length of the query string. With dictionary lookup taking O(1) average by first character and character comparison along edge labels:

| Operation | Typical Cost | Notes |
| --- | --- | --- |
| Exact search | O(m) | Each query character is matched along the path |
| Prefix search | O(m) | May end mid-edge label |
| Insert | O(m) in character model | May split an edge at the common prefix |
| Delete | O(m) in character model | May prune/merge along the path |
| Longest common prefix | O(min(m, edge length)) | Compares from the start of two strings |
| Enumerate k results | O(m + output length) | Skips unrelated branches |

In a Python implementation using string slicing and concatenation, creating new labels can copy additional characters. A single split or merge can cost O(L_edge) for the copied label, where L_edge is that label's length. Using zero-copy string views/substrings or representing labels via index ranges in a buffer can reduce copying cost; practical analysis must include label storage cost.

### 11.1. Regular Trie vs. Compressed Trie

If the alphabet has size σ and stores S total characters across words:

- A regular trie can have O(S) character nodes.
- A compressed trie dramatically reduces unary nodes; branching and terminal nodes typically total O(k), where k is the number of distinct words.
- Total edge label length can still be O(S); compression reduces node and pointer overhead rather than erasing character data.

If each node uses a fixed array of σ pointers, space can be O(σ · node count). Sparse dictionaries/maps are better suited when the alphabet is large or nodes have few branches.

### 11.2. Comparison Cost and Alphabet

If `children` is a dictionary keyed by first character, selecting an edge takes O(1) expected time. Using an edge list requires scanning O(d) branches at a node with d children; using an alphabet array gives O(1) access yet can consume O(σ) slots per node.

For Unicode, Python compares by string code point; Unicode normalization (e.g., NFC/NFD), case sensitivity, and locale rules are application-layer decisions. The trie does not automatically treat two equivalent encodings as the same word.

## 12. Why Do Compressed Tries Save Memory?

A regular trie has one node per intermediate prefix/character. For a long word of length L, it may need O(L) nodes. A compressed trie merges segments without branching points, so a long string may require only a single edge.

For example, many strings sharing a long prefix can share the leading edge label instead of repeating nodes for every character of that prefix.

However, a compressed trie is not guaranteed to use less memory in every situation:
- Each edge must store a string label.
- Each node still has object and dictionary overhead.
- If words branch at almost every character, node count remains large.
- Copying labels during split/merge can allocate temporary memory.

The biggest benefit is reducing intermediate nodes and pointer traversal across linear segments.

## 13. Related Variants

- **Radix tree:** common name for a trie whose edge labels are strings or bit chunks; a compressed trie for character strings is a kind of radix tree.
- **Patricia trie:** family of compressed trie structures, commonly used for bit strings or keys with binary representation; details of how single-branch nodes are omitted vary by variant.
- **Adaptive Radix Tree (ART):** varies how branches are stored based on a node's child count to balance memory and lookup speed.
- **Ternary search trie:** each node typically compares one character with less-than/equal/greater-than branches; this is not the same edge-label compression mechanism.
- **Suffix trie/tree:** indexes suffixes of a single string; goals and size differ from a trie storing a set of words.

Do not treat Patricia, radix tree, and ART as if they are always identical implementations. They share the idea of compressing unary paths yet have distinct representations and guarantees.

## 14. Invariant Validation and Failure Cases

A validator for a compressed trie should check:

1. Edge labels are non-empty.
2. Map keys match the label's first character.
3. No two edges from a node share the same first character.
4. Non-root, non-terminal nodes do not have exactly one child or zero children.
5. Terminal nodes may have one child.
6. The root is exempt from the unary rule.
7. No cycles or shared nodes exist.
8. Terminal node count equals the `size` counter.
9. Iterating words produces the exact expected word set.

`validate` in Section 8 checks structure and terminal count. To verify contents, compare `iter_words` output against a reference set after every operation.

### 14.1. Counterexamples to Test

- Inserting a word that is a prefix of an existing edge label.
- Inserting two words diverging at the first character, mid-label, and end of label.
- Deleting a short word while a longer word sharing the prefix remains.
- Deleting a long word while a shorter prefix word remains.
- Deleting a branch that causes a parent node to become unary.
- Deleting all words while preserving a valid empty trie.
- Storing the empty string.
- Prefix queries ending mid-edge label.
- Multiple words with Unicode or non-ASCII characters.
- Inserting duplicate words multiple times while `size` increments only once.

## 15. Common Mistakes

1. **Merging every single-child node.** Single-child terminal nodes must be kept to preserve prefix words.
2. **Failing to split an edge on a branching insert.** Two labels with the same first character cannot be separate edges in a first-character-keyed map.
3. **Splitting at the wrong LCP.** The old label remainder and new word remainder must start from the same middle node with different first characters.
4. **Forgetting to mark terminal when the new word ends at the split point.** The shorter word will be lost.
5. **Marking terminal on every node where a prefix search ends.** A prefix is not necessarily a stored word.
6. **Allowing exact search to succeed mid-edge.** Exact search must reach an actual terminal node.
7. **Requiring prefix search to reach a node.** A prefix can end mid-edge label.
8. **Deleting without pruning empty branches.** The tree retains branches representing no words.
9. **Deleting without recompressing unary nodes.** The trie gradually degrades back toward uncompressed form with higher overhead.
10. **Merging across a terminal node.** Destroys the boundary of the shorter word.
11. **Merging the root with its single child without a convention.** The root is a stable starting point with no incoming edge label.
12. **Failing to skip counter updates on duplicate insert or failed delete.** `size` drifts from the real terminal count.
13. **Using empty edge labels.** Can create zero-character-consuming loops and break search.
14. **Assuming Unicode is already normalized.** Visually identical strings can have different code point sequences.
15. **Ignoring string copying cost during split/merge.** Practical complexity of slicing/concatenation depends on label length.

## 16. Practice Exercises and Hints

**Exercise 1.** A compressed trie stores only **network**. How many edges exist from root to terminal in the minimal structure?

*Hint:* One edge carrying the entire label **network**.

**Exercise 2.** A trie stores **car** and **cart**. Why must the node representing **car** be kept even though it has only one child?

*Hint:* It marks a complete word; merging across this node would lose the word **car**.

**Exercise 3.** A trie has edge **compression**. Insert **compact**. What is the longest common prefix and how is the edge split?

*Hint:* **comp** is the common prefix; create a middle node after **comp**, with the next two edges being **ression** and **act**.

**Exercise 4.** What does exact search for **comp** return in a trie storing only **computer**? What does prefix search for **comp** return?

*Hint:* `contains` returns false because it ends mid-edge; `starts_with` returns true.

**Exercise 5.** When deleting **cart** from a trie containing **car** and **cart**, what remains?

*Hint:* The terminal flag of **cart** is removed; node **car** stays terminal and is kept.

**Exercise 6.** When deleting **car** from a trie containing **car** and **cart**, which labels can be merged?

*Hint:* Node **car** loses its terminal flag and has one child **t** left; merge the incoming label with **t** into **cart**.

**Exercise 7.** A non-terminal node has two children, yet one child is a non-terminal node with no children. Is the structure valid?

*Hint:* No. Dead branches must be pruned; every word path must end at a terminal.

**Exercise 8.** Why is creating a separate node unnecessary when a prefix query ends mid-edge label?

*Hint:* The entire prefix matched the leading part of the label; every word beneath that edge shares this prefix.

**Exercise 9.** A trie stores 1000 words; how many terminal nodes exist if each word is unique?

*Hint:* There are 1000 terminal nodes, even when one word is a prefix of another; the root can be terminal if the empty string is stored.

**Exercise 10.** After a sequence of inserts/deletes, the structural validator passes yet the word list differs from a reference model. What should be concluded?

*Hint:* Structural invariants alone are not enough; words may have been lost or erroneously added. Compare contents and isolate the operation that diverged.

## 17. Key Takeaways

- Compressed tries merge single-branch path segments into **long edge labels**, reducing intermediate nodes.
- Every edge has a non-empty label; outgoing edges from the same node have distinct first characters.
- **Every non-root, non-terminal node must have at least two children** in a fully compressed trie.
- A terminal node may have one child because it marks a word that is a prefix of a longer word.
- On insert, find the longest common prefix and split the edge label if the new string branches or ends mid-edge.
- On delete, clear terminal, prune empty branches, and merge edges across non-terminal unary nodes bottom-up.
- Exact search must end at a terminal node; prefix queries can end mid-edge label.
- The root is an exception because it has no incoming edge to merge.
- With a first-character map, search and prefix queries typically take O(m) in string length; Python slicing/concatenation can add label copying costs.
- A validator should check labels, first characters, unary nodes, terminal count, cycles, and contents against a reference model.

Compressed tries save nodes by merging linear paths, yet remain correct only when preserving every word boundary. Remember the core rule: **merge non-terminal intermediate nodes that have one child; keep terminal nodes even if they have only one child**. On insert, split at the longest common prefix; on delete, prune and merge back bottom-up.
