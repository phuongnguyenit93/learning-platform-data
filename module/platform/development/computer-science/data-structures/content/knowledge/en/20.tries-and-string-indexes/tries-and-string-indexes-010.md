# Suffix Trees and Representing Suffixes as Slices of the Original String

A **suffix tree** is a compressed trie containing all suffixes of a string. Instead of copying character strings onto every edge, each edge label can be stored as a pair of indices **[start, end)** referencing directly into the original string extended with a terminator symbol. This representation keeps the number of nodes at O(n), even though the total length of all suffixes is O(n²). Once the index is built, we can test for a substring pattern, find occurrence positions, and solve problems such as finding the longest repeated substring.

This lesson belongs to the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We will start from an uncompressed suffix trie, understand why a unique terminator symbol is needed, compress single-branch paths into edges, represent edge labels as slices of the original string, and then implement a simple construction version in Python. The lesson also analyzes pattern matching, position queries, repeated substrings, comparisons with suffix arrays, and the limitations of the simple construction.

## 1. What Is a Suffix of a String?

For a string S of length n, the **suffix** starting at position i is the portion of the string from i to the end:

\[
S[i:n],\quad 0\le i<n.
\]

Example with the string `banana`:

| Start position i | Suffix S[i:n] |
| ---: | --- |
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

There are n non-empty suffixes. Including the empty suffix S[n:n], there are n + 1 suffixes; in a suffix tree, a standard practice is to append a distinct terminator symbol and store all n + 1 suffixes of the extended string.

Suffixes are useful because every substring of S is a **prefix of at least one suffix**. Specifically, a substring starting at i and ending before j is a prefix of suffix S[i:n]. Consequently, indexing all suffixes lets us search for any substring pattern by following the pattern's characters from the root.

## 2. From a Trie of Suffixes to a Suffix Tree

If all suffixes are inserted into an ordinary character trie, each edge carries only one character:

~~~text
Suffixes of "aba$":

aba$
ba$
a$
$

Character trie:
root
├── "$"
├── "a"
│   ├── "$"
│   └── "b" ── "a" ── "$"
└── "b" ── "a" ── "$"
~~~

This trie shares common prefixes, yet it can contain very many intermediate nodes with only one child. For a string of length n, the total length of all suffixes is:

\[
n+(n-1)+\dots+1=\frac{n(n+1)}2=O(n^2).
\]

An uncompressed trie can require O(n²) nodes in the worst case. A **suffix tree** compresses every consecutive chain where intermediate nodes have only one child into a single multi-character edge.

~~~text
Compressed trie:

root
├── "$"
├── "a"
│   ├── "$"
│   └── "ba$"
└── "ba$"
~~~

The diagram illustrates the compression idea; exact structure depends on the suffix set. In a standard suffix tree, every edge has a non-empty label, outgoing branches from the same node start with distinct characters, and every suffix ends at a distinct leaf.

With n suffixes plus the terminator symbol, a suffix tree has O(n) leaves and O(n) internal nodes. Therefore the total number of nodes and edges is **O(n)**.

## 3. Why Is a Unique Terminator Symbol Needed?

Suppose the string is `banana`. One suffix can be a prefix of another suffix if there is no dedicated end symbol. We append a **sentinel** symbol that does not appear in the string, commonly denoted `$`:

~~~text
S = banana
T = banana$

Suffixes of T:
banana$
anana$
nana$
ana$
na$
a$
$
~~~

The `$` symbol appears only once and stands at the end. No suffix of T is a prefix of another suffix, so every suffix terminates at its own leaf. This symbol also separates actual data from the termination point.

In this lesson's Python code, we use `\0` as the sentinel and require the input not to contain that character. If an application permits arbitrary Unicode characters or binary data, represent the string as an integer sequence and use an out-of-range sentinel value rather than assuming a specific character.

**Do not include the sentinel in user-facing results:** it serves only the index structure. When returning occurrence positions, exclude the leaf representing the sentinel-only suffix.

## 4. Every Edge Is a Slice of the Original String

If edge labels are stored verbatim, the same character segment can be copied many times. Instead, a suffix tree stores a reference:

\[
[start,end)
\]

The edge label is literally:

\[
T[start:end].
\]

**Half-open index convention:** `start` is inclusive, `end` is exclusive. Edge label length equals `end − start`.

Example:

~~~text
T = "banana$"
index: 0 1 2 3 4 5 6
char:  b a n a n a $

start = 1
end   = 4

T[1:4] = "ana"
length = 4 - 1 = 3
~~~

Instead of allocating a new string `ana` for every edge, the node stores only two integers 1 and 4. When characters need comparing, read `T[start + offset]`.

Each edge therefore requires O(1) metadata, independent of label length. Total edges are O(n), so tree metadata is O(n); the source string T is stored once with O(n) characters.

## 5. Structure of a Node and a Leaf

A node in a suffix tree can be modeled with:

| Field | Meaning |
| --- | --- |
| start | Start position of the edge label in T |
| end | Half-open end position of the edge label in T |
| children | Map from edge's first character → child node |
| suffix_start | Suffix start position if this is a leaf; otherwise absent |

The root has no edge label and uses an empty range. Every child node has a non-empty edge label.

A node's children are looked up by **the first character of the edge label**. This ensures no two outgoing edges from the same node start with the same character; if two suffixes share a common prefix, that prefix must be represented by a shared edge before branching.

~~~text
                 root
                  |
             edge [2,5)
                  |
                node
               /    \
       edge [5,8)   edge [9,12)
           |             |
          leaf          leaf
      suffix_start   suffix_start
          = 2           = 7
~~~

Note: a leaf's `suffix_start` is the suffix start index in T, not the start position of the final edge label. These two concepts are distinct.

## 6. Example of Suffixes Sharing Prefixes

Consider T = `banana$`:

- `banana$`
- `anana$`
- `nana$`
- `ana$`
- `na$`
- `a$`
- `$`

Suffixes starting with `a` can share the leading label `a`; suffixes starting with `na` share the prefix `na`. Wherever two suffixes diverge, the tree creates a branching node.

~~~text
                  root
                /  |  \
              "a" "b" "n"
               |   |   |
             ...  ...  ...
                \
                 further branches
~~~

We do not need to build the whole tree by hand. The key points are: **common prefixes are stored once; edge labels can span multiple characters; suffixes terminate at distinct leaves**.

## 7. How to Search for a Pattern in a Suffix Tree

To check whether pattern P occurs in T:

1. Start at the root.
2. Select the edge whose first character matches the next character of P.
3. Compare P against the edge label, character by character.
4. If the entire edge label matches, descend to the child node and continue.
5. If P ends even in the middle of an edge label, the pattern still occurs: every leaf beneath that edge has a suffix starting with P.
6. If a character mismatches or no matching edge exists, the pattern does not occur.

Example searching for `ana` in `banana`:

~~~text
P = "ana"

root
  |
  | choose edge starting with 'a'
  v
match characters a-n-a along edge label/path
  |
  v
P matches -> found
~~~

It is unnecessary to reach a leaf to confirm **existence**. Once all of P has matched, we already know at least one suffix has P as a prefix.

## 8. Finding All Occurrence Positions

If pattern P matches up to a node or mid-edge position, every leaf in the corresponding subtree is a suffix starting with P. Therefore:

1. Locate P's ending position in the tree.
2. Traverse all leaves beneath that position.
3. Collect `suffix_start` from each leaf.
4. Exclude the sentinel position (position equal to n).
5. Sort positions ascending if the API requires text-order results.

For `banana`:

| Pattern | Start positions |
| --- | --- |
| `ana` | 1, 3 |
| `na` | 2, 4 |
| `ban` | 0 |
| `apple` | None |

If only a boolean is needed, stop as soon as a match is confirmed. If all positions are required, cost also depends on occurrence count z because the corresponding leaves must be visited.

## 9. Implementing Nodes with Reference Ranges

We start with a minimal node class. Do not store edge label strings; store only the range `[start, end)`:

~~~python
class SuffixNode:
    def __init__(self, start=0, end=0, suffix_start=None):
        self.start = start
        self.end = end
        self.suffix_start = suffix_start
        self.children = {}


root = SuffixNode()
~~~

The root uses `start = end = 0`. For child nodes, `start < end` always holds. A leaf node has `suffix_start` as the suffix index; an internal node has no `suffix_start`.

In larger implementations, `end` can be stored via a shared reference to current length or an appropriate integer scheme. This educational version uses two integer indices per edge to highlight how the source string is referenced.

## 10. Building a Suffix Tree by Inserting Suffixes One by One

There are several algorithms to construct a suffix tree. Linear-time algorithms such as **Ukkonen's** use suffix links and online extension mechanisms, though they are fairly intricate. To clearly see edge compression and range updates, we use a simple algorithm:

1. Append a unique sentinel to the end of the string.
2. Insert each suffix sequentially into the current compressed trie.
3. If no edge starts with the required character, create a leaf labeled with the remaining suffix.
4. If the current edge matches completely, descend to the child node.
5. If only part of the edge matches, split the edge into the common prefix and two distinct branches.

~~~text
Inserting a new suffix into an existing edge:

          old edge: [start, end)
                 |
                 v
           match l characters
                 |
           +-----+------+
           |            |
      common prefix   remainder
        [s,s+l)       [s+l,e)
           |
         new node
           |
       add new leaf for inserted suffix
~~~

The unique terminator guarantees no new suffix ends right in the middle of an existing edge label. Without a sentinel, the algorithm would need special handling when a suffix ends at an internal node.

## 11. Splitting an Edge at a Divergence Point

Suppose the current edge references `[a, b)` and the new suffix starts at position p. The two strings match on the first l characters, with 0 < l < b − a:

- Create a middle node labeled `[a, a+l)`.
- Shift the old edge's start to `[a+l, b)`.
- Attach the old edge beneath the middle node.
- Create a new leaf labeled `[p+l, |T|)`.

~~~text
Before:
parent
  |
  | [a,b) = "abcdef"
  v
 old_child

New suffix starts with "abcXYZ..."

After:
parent
  |
  | [a,a+3) = "abc"
  v
 middle
  | \
  |  \ [p+3, |T|) = "XYZ..."
  |   v
  |  new_leaf
  |
  | [a+3,b) = "def"
  v
 old_child
~~~

The two new edges must start with distinct characters; otherwise, the common prefix was not computed far enough.

This is the core operation maintaining the compressed trie. The middle node has at least two children after splitting, so it is a valid branching node.

## 12. Simple Suffix Tree Implementation in Python

The following code constructs a suffix tree by inserting suffixes one by one. All edge labels are half-open ranges in the same `self.text` string; no edge label copies are created.

~~~python
class SuffixNode:
    def __init__(self, start=0, end=0, suffix_start=None):
        self.start = start
        self.end = end
        self.suffix_start = suffix_start
        self.children = {}


class SuffixTree:
    def __init__(self, text):
        if "\0" in text:
            raise ValueError("Input must not contain the NUL sentinel character")

        self.original = text
        self.length = len(text)
        self.text = text + "\0"
        self.root = SuffixNode()

        for suffix_start in range(len(self.text)):
            self._insert_suffix(suffix_start)

    def _insert_suffix(self, suffix_start):
        node = self.root
        pos = suffix_start
        text_length = len(self.text)

        while pos < text_length:
            first_char = self.text[pos]
            child = node.children.get(first_char)

            if child is None:
                node.children[first_char] = SuffixNode(
                    pos, text_length, suffix_start
                )
                return

            edge_length = child.end - child.start
            matched = 0

            while (
                matched < edge_length
                and pos + matched < text_length
                and self.text[child.start + matched]
                    == self.text[pos + matched]
            ):
                matched += 1

            if matched == edge_length:
                pos += matched
                node = child
                continue

            # Two suffixes match a common prefix and then diverge.
            if matched == 0 or pos + matched >= text_length:
                raise AssertionError("Cannot split edge with unique sentinel")

            middle = SuffixNode(
                child.start,
                child.start + matched,
            )
            node.children[first_char] = middle

            # Move remainder of old edge beneath middle.
            child.start += matched
            middle.children[self.text[child.start]] = child

            # Remainder of new suffix forms a leaf.
            new_leaf_start = pos + matched
            middle.children[self.text[new_leaf_start]] = SuffixNode(
                new_leaf_start,
                text_length,
                suffix_start,
            )
            return

        # With a unique sentinel, two distinct suffixes cannot match completely.
        raise AssertionError("Suffix already exists or terminator missing")

    def _match_subtree(self, pattern):
        if "\0" in pattern:
            return None

        node = self.root
        pattern_pos = 0

        while pattern_pos < len(pattern):
            child = node.children.get(pattern[pattern_pos])
            if child is None:
                return None

            edge_pos = child.start
            while edge_pos < child.end and pattern_pos < len(pattern):
                if self.text[edge_pos] != pattern[pattern_pos]:
                    return None
                edge_pos += 1
                pattern_pos += 1

            if pattern_pos == len(pattern):
                # Pattern may end in the middle of an edge label.
                return child

            if edge_pos != child.end:
                return None

            node = child

        return node

    def contains(self, pattern):
        if pattern == "":
            return True
        return self._match_subtree(pattern) is not None

    def _collect_suffix_starts(self, subtree):
        starts = []
        stack = [subtree]

        while stack:
            node = stack.pop()
            if node.suffix_start is not None:
                starts.append(node.suffix_start)
            stack.extend(node.children.values())

        return starts

    def occurrences(self, pattern):
        if pattern == "":
            return list(range(self.length + 1))

        subtree = self._match_subtree(pattern)
        if subtree is None:
            return []

        starts = self._collect_suffix_starts(subtree)
        # Exclude sentinel-only suffix, then return positions in text order.
        return sorted(pos for pos in starts if pos < self.length)

    def longest_repeated_substring(self):
        # Iterative postorder traversal: stats[node] = (leaf count, smallest position).
        stats = {}
        stack = [(self.root, 0, False)]
        best_length = 0
        best_start = 0

        while stack:
            node, depth, expanded = stack.pop()

            if not expanded:
                stack.append((node, depth, True))
                for child in node.children.values():
                    child_depth = depth + child.end - child.start
                    stack.append((child, child_depth, False))
                continue

            if node.suffix_start is not None:
                leaf_count = 1
                first_start = node.suffix_start
            else:
                leaf_count = 0
                first_start = None
                for child in node.children.values():
                    child_count, child_first = stats[child]
                    leaf_count += child_count
                    if child_first is not None:
                        if first_start is None or child_first < first_start:
                            first_start = child_first

            stats[node] = (leaf_count, first_start)

            if (
                node is not self.root
                and leaf_count >= 2
                and depth > best_length
                and first_start is not None
                and first_start < self.length
            ):
                best_length = depth
                best_start = first_start

        return self.original[best_start:best_start + best_length]


tree = SuffixTree("banana")
assert tree.contains("ana")
assert tree.contains("banana")
assert not tree.contains("apple")
assert tree.occurrences("ana") == [1, 3]
assert tree.occurrences("na") == [2, 4]
assert tree.occurrences("ban") == [0]
assert tree.occurrences("apple") == []
assert tree.occurrences("") == list(range(7))
assert tree.longest_repeated_substring() == "ana"
~~~

This is a textbook implementation designed to clarify edge splitting and label referencing. It does not use suffix links, so it is not a linear-time construction algorithm. `contains` and `occurrences` read edge slices directly from the source string.

## 13. Why Is Suffix-by-Suffix Insertion O(n²)?

There are n + 1 suffixes in the sentinel-appended string. When inserting a suffix:

- We traverse one path in the tree.
- At each downward step, the number of matched characters increases.
- Total characters compared along the path does not exceed suffix length, i.e., O(n).
- Looking up an edge by first character in a dictionary takes O(1) expected time.

Thus each insertion takes O(n) time in the worst case; inserting n + 1 suffixes takes **O(n²) expected time** under the O(1) expected dictionary lookup model.

Node count remains O(n): each suffix creates at most one new leaf, and each split creates at most one new internal node. A compressed tree with L leaves has at most L − 1 non-root branching internal nodes because each internal node has at least two children.

Therefore:

| Component | Complexity of Simple Build |
| --- | --- |
| Number of suffixes | O(n) |
| Build time | O(n²) expected |
| Nodes/edges | O(n) |
| Edge slice metadata | O(n) |
| Source string | O(n) |

Do not conclude every suffix tree requires O(n²) to build. Algorithms such as **Ukkonen's** or **McCreight's** can build a suffix tree in O(n) time under suitable assumptions on the alphabet and transition lookup structure; they are considerably more complex.

## 14. Pattern Search Complexity

For a pattern P of length m:

- Each character of P is matched at most once along a path in the tree.
- The dictionary selects an edge by its first character.
- If a mismatch or missing edge occurs, report not found immediately.
- If P ends mid-edge, the entire subtree beneath that edge consists of matching suffixes.

Therefore, **existence checking** takes O(m) expected time with O(1) expected dictionary lookup, excluding input string normalization cost.

If all occurrence positions must be returned:

- Let z be the number of occurrences.
- Traversing the leaves of the matching subtree takes O(z) in a compressed tree because the subtree's internal node count is bounded by its leaf count.
- Sorting positions to return ascending results takes O(z log z).

Thus, `occurrences` in the example takes **O(m + z log z)** expected time and O(z) space for the result list. If position ordering is not required, leaves can be yielded via a generator, reducing result processing to O(m + z).

## 15. Finding the Longest Repeated Substring

A substring occurring at least twice corresponds to a common prefix of at least two suffixes. In a suffix tree:

- Each leaf represents one suffix.
- An internal node has at least two children, so it has at least two suffixes in its subtree.
- A node's string depth is the total length of edge labels on the path from the root to that node.
- The deepest internal node with at least two leaves gives a **longest repeated substring**.

With `banana`, the substring `ana` occurs at positions 1 and 3:

~~~text
Suffixes:
banana$
anana$
nana$
ana$
na$
a$
$

"ana" is the common prefix of suffixes starting at 1 and 3.
~~~

The two occurrences are allowed to **overlap**. For example, `aaa` occurs twice in `aaaa` at positions 0 and 1; this still counts as a repeated substring.

`longest_repeated_substring` in Section 12 runs an iterative postorder traversal to count leaves under each node and compute string depth. It runs in O(n) on the built suffix tree, using O(n) auxiliary space for the stats table.

## 16. Suffix Tree vs. Suffix Array

Another suffix index representation is the **suffix array**: storing suffix start positions in lexicographical order of the suffixes themselves.

For `banana$`, suffixes in lexicographical order:

| Order | Suffix | Position |
| ---: | --- | ---: |
| 1 | `$` | 6 |
| 2 | `a$` | 5 |
| 3 | `ana$` | 3 |
| 4 | `anana$` | 1 |
| 5 | `banana$` | 0 |
| 6 | `na$` | 4 |
| 7 | `nana$` | 2 |

The suffix array stores the index sequence `[6, 5, 3, 1, 0, 4, 2]` rather than a node-and-child tree. Comparison:

| Criterion | Suffix Tree | Suffix Array |
| --- | --- | --- |
| Representation | Compressed tree of suffixes | Sorted array of suffix positions |
| Theoretical space | O(n) nodes/edges, but high pointer overhead | O(n) integers, usually more compact |
| Pattern search | O(m + z) to find and report leaves, depending on output handling | O(m log n + z) with basic binary search |
| Common prefix queries | Expressed via node depth | Typically paired with an LCP array |
| Index construction | Linear algorithms exist but are complex | Many O(n log n) or linear algorithms |
| Best suited for | Structural queries over suffixes | Compact index, sequential storage, good cache behavior |

Suffix trees conveniently express prefix-sharing structure and subtree-based problems. Suffix arrays typically have a smaller memory footprint and serialize sequentially; paired with an **LCP array**, they support many powerful string queries.

## 17. Applications of Suffix Trees

Suffix trees can support:

- **Substring search:** determine whether a string occurs inside a text.
- **Listing occurrences:** retrieve all starting positions of a pattern.
- **Longest repeated substring:** find the longest common prefix of at least two suffixes.
- **String comparison:** find longest common prefixes between suffixes or text segments.
- **Longest common substring:** build a generalized index from multiple strings with distinct sentinels and track each leaf's source.
- **Repeating pattern detection:** find motifs or character sequences occurring repeatedly in data.

With multiple texts, use **distinct sentinels** for each text and record which source each leaf belongs to. Do not reuse the same sentinel across multiple strings if boundaries between them must be distinguished; otherwise, paths could accidentally span across data boundaries.

## 18. Characters, Bytes, and Unicode

In Python, `str` indices count **Unicode code points**, not UTF-8 bytes and not necessarily user-perceived characters. A visible character can consist of multiple code points (e.g., a letter combined with diacritics).

When building a suffix tree, standardize the unit:

- If data is Unicode text, index over code points of Python `str`.
- If exact byte indexing is needed for binary files or protocols, use `bytes` and a distinct byte sentinel.
- If queries operate on visible characters, normalize/segment grapheme clusters first and index over the resulting token sequence.

Unicode normalization (NFC/NFD), case sensitivity, and locale rules are application decisions. Do not automatically normalize inside the suffix tree, because doing so can shift indices relative to the original string.

## 19. Common Mistakes and Testing

### Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Storing edge labels by copying every substring | Space can blow up to O(n²) | Store `[start, end)` slices into the source string |
| Using inclusive `end` while computing length as half-open | Reads one character too many or too few | Use `[start, end)` consistently |
| Forgetting a unique sentinel | A suffix can end mid-edge/node | Append a symbol absent from data |
| Returning the sentinel as an occurrence position | Results contain index n, not an original character | Filter `suffix_start < n` |
| Comparing only the edge's first character | Misses mismatches inside long labels | Compare the entire slice to be matched |
| Assuming a pattern must end exactly at a node | Reports not found when pattern ends mid-edge | Return the edge's subtree once pattern finishes matching |
| Forgetting to shift `start` of old edge after splitting | Overlapping edges or wrong labels | Increment `child.start` by matched character count |
| Creating two children starting with the same character | Violates compressed trie invariant | Split precisely at the mismatch character |
| Thinking suffix-by-suffix insertion runs in O(n) | Underestimates build time | This simple version is O(n²) expected |
| Confusing suffix tree with suffix array | Misjudges query style and memory | Distinguish slice-labeled trees from position arrays |
| Leaving character unit unspecified | Offsets drift when working with Unicode/bytes | Choose code point, byte, or token explicitly |
| Using a sentinel present in the data | Suffix boundaries cease to be unique | Validate input or use an out-of-range token |

### Essential Test Cases

~~~python
# Empty string.
empty_tree = SuffixTree("")
assert empty_tree.contains("")
assert empty_tree.occurrences("") == [0]
assert empty_tree.occurrences("a") == []
assert empty_tree.longest_repeated_substring() == ""

# Single character.
single_tree = SuffixTree("a")
assert single_tree.occurrences("a") == [0]
assert single_tree.occurrences("aa") == []

# Repeated characters.
repeat_tree = SuffixTree("aaaa")
assert repeat_tree.occurrences("a") == [0, 1, 2, 3]
assert repeat_tree.occurrences("aa") == [0, 1, 2]
assert repeat_tree.longest_repeated_substring() == "aaa"

# No repeated characters.
plain_tree = SuffixTree("abc")
assert plain_tree.longest_repeated_substring() == ""

# Pattern ending mid-edge label.
banana_tree = SuffixTree("banana")
assert banana_tree.contains("ban")
assert banana_tree.contains("ana")
assert banana_tree.occurrences("ana") == [1, 3]
~~~

## 20. Construction Workflow and Self-Check Questions

When building or using a suffix tree:

1. **Choose the data unit:** code point, byte, or token; define text normalization.
2. **Append a unique sentinel:** ensure the sentinel does not appear in the data and exclude it from results.
3. **Define edge slices:** use half-open `[start, end)` intervals referencing the same source string.
4. **Maintain compressed trie invariants:** outgoing edges from a node start with distinct characters; non-root internal nodes have at least two children.
5. **Store `suffix_start` at leaves:** distinguish suffix positions from edge label positions.
6. **Search patterns:** match character by character along edge labels; patterns may end mid-edge.
7. **List positions:** traverse leaves of the matched subtree, drop the sentinel suffix, and sort if needed.
8. **Choose build algorithm:** suffix-by-suffix insertion is easy to learn yet O(n²); use Ukkonen/McCreight when linear construction is required.
9. **Test edge cases:** empty string, single character, repeated characters, absent pattern, overlapping matches, and Unicode.

### Self-Check Questions

1. How is the suffix starting at i of string S defined?
2. Why is every substring a prefix of some suffix?
3. For what reason can an uncompressed suffix trie require O(n²) nodes?
4. By what rule does a compressed suffix tree reduce node count to O(n)?
5. Why is a unique sentinel needed at the end of the string?
6. How is an edge label `[start, end)` read, and what is its length?
7. How does storing reference slices save memory compared to copying labels?
8. When inserting a new suffix, when must an edge be split?
9. After splitting an edge, why must the old edge's `start` be updated?
10. Why can a pattern end in the middle of an edge label and still be considered found?
11. How do we collect all occurrence positions of a pattern from the matched subtree?
12. Why does suffix-by-suffix insertion take O(n²) time yet only O(n) nodes?
13. How does the deepest internal node with at least two leaves relate to the longest repeated substring?
14. How does a suffix tree differ from a suffix array in representation and memory factor?
15. When handling Unicode, which unit do Python `str` indices represent?

**Key Takeaways:** A suffix tree is **a compressed trie of all suffixes** after appending a unique sentinel. Each edge stores a **[start, end)** slice of the same source string, so labels are never copied and node count is **O(n)**. Pattern search follows edges and can end mid-edge; all leaves below the match point yield occurrence positions. The suffix-by-suffix construction in this lesson clarifies edge splitting yet takes **O(n²) expected time**; advanced algorithms such as Ukkonen's achieve linear time under appropriate assumptions.
