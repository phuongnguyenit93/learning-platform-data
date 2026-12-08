# Suffix Trees and String Indexing Concepts

A **suffix tree** is a data structure that indexes **all suffixes of a text** inside a **path-compressed trie**. Once the index is built for a fixed string `T`, we can search for a pattern `P` without rescanning all of `T` on each query: follow edge labels in the tree to check `P`, then collect the leaves in its subtree to find all occurrence positions of `P`. Under an appropriate edge-lookup model, **testing pattern existence** takes `O(|P|)`, and **listing k positions** takes `O(|P|+k)` before sorting output positions. The tree also helps solve **longest repeated substring**, **longest common substring across multiple strings**, pattern frequency statistics, and reusable **string index** designs across many queries.

This lesson belongs to **Advanced String Processing** in Computer Science Algorithms, focusing on **Suffix Trees and String Indexing Concepts**. Rather than merely naming the structure, we construct the tree from **suffixes**, explain why a **unique terminator** is required, show how edges compress into `[start,end)` slice references into the text, handle patterns ending **mid-edge**, count/retrieve occurrences from leaves, derive the longest repeated substring from branching nodes, check complexity, and implement a **standalone Java 17+** version. Finally, we compare against **suffix array, LCP, suffix automaton, suffix trie, and FM-index**, discuss when faster construction algorithms like Ukkonen are needed, address Unicode/offset subtleties, and verify with independent random testing.

**Important distinction upfront:** a **path-compressed suffix tree** has a **linear number of nodes and edges** relative to string length, yet **not every construction algorithm runs in linear time**. The Java implementation here uses **direct suffix-by-suffix insertion**, which is easy to verify but takes **`O(n²)` worst-case** build time. Specialized builders like Ukkonen can achieve **`O(n)`** under suitable alphabet assumptions, at the cost of an active point, suffix links, and complex invariants.

## 1. The Problem: Many Queries on the Same Text

Given a fixed text `T` of n characters in a chosen unit system, and many query patterns `P₁,P₂,...`, we often want to know:

- Does pattern P **occur** in T?
- If so, at **which starting positions**?
- How many occurrences are there, **counting overlaps**?
- Which pattern repeats most? How long is the **longest repeated substring**?
- How long a common prefix do any two positions share?
- In a multi-document system, which documents contain which patterns?

A single KMP search runs in `O(n+m)` where `m=|P|`, and is often the best choice for **one or a few queries**. However, when querying **tens of thousands of distinct patterns on the same text**, rescanning n characters per pattern is expensive. This leads to the core indexing idea:

**Preprocess T once to build an index; each query reads only the relevant part of the index.**

This is an explicit trade-off between **upfront build time and memory** versus **subsequent query time**.

### Substring vs. Subsequence vs. Suffix

- **Substring (contiguous slice):** consecutive characters in T. For `T="banana"`, `"ana"` is a substring at 1 and 3.
- **Subsequence (not necessarily contiguous):** allowed to skip positions. For example, `"bna"` is a subsequence of `"banana"` but **not** a substring.
- **Suffix:** contiguous slice from position i to the **end of T**, denoted `T[i..n−1]`.
- **Prefix:** contiguous slice from the start of T to some position.

Every substring `T[i..j]` is a **prefix of the suffix `T[i..n−1]`**. This is the theoretical bridge allowing indexing **all suffixes** to answer queries about **all contiguous substrings**.

## 2. Suffixes of “banana”

For `T="banana"`, n=6, 0-indexed:

| i | Suffix `T[i..n−1]` |
|---:|---|
| 0 | `banana` |
| 1 | `anana` |
| 2 | `nana` |
| 3 | `ana` |
| 4 | `na` |
| 5 | `a` |
| 6 | `""` (empty suffix) |

If we build a **trie** by inserting every suffix directly, each edge carries one character and suffixes sharing prefixes merge at the start of their paths. However, an uncompressed trie can have **`Θ(n²)` nodes/edges** in the worst case, because the total length of all suffixes is:

**`n+(n−1)+...+1=n(n+1)/2=Θ(n²)`.**

A true suffix tree uses **single-branch edge-chain compression** to keep only **branching points** and **leaves**. For example, a 50-character unbranched run can be represented by **one edge with a length-50 label**, instead of 50 intermediate nodes.

### Why Is a Unique Terminator Required?

Append a **terminator** `⊥` that does not occur anywhere in T:

**`T' = T ⧺ ⊥`**.

For `T="banana"`:

~~~text
0: banana⊥
1: anana⊥
2: nana⊥
3: ana⊥
4: na⊥
5: a⊥
6: ⊥
~~~

Every suffix of T' ends with **exactly one** terminator. Because of this symbol, no suffix is a **proper prefix** of another suffix: every suffix can be represented by its **own leaf**, including the empty suffix of T containing only `⊥`.

Without the terminator, suffix `"a"` would be a prefix of `"ana"`; tracking ending positions inside internal nodes would require extra terminal markers. Using a unique terminator simplifies both proofs and implementation.

**Very important:** `⊥` is an abstract symbol. If you literally use a character like `'$'` when the text already contains `'$'`, it is no longer unique and the structure can break. The Java code uses **integer value −1**, outside the valid Unicode code point range, so it can never collide with any valid character.

## 3. Path Compression: How Do Suffix Trie and Suffix Tree Differ?

An **uncompressed suffix trie** stores one character per edge and can grow quadratically in n. A **compressed suffix tree** keeps only:

1. **Root:** represents the empty string.
2. **Internal node:** a point with at least **two outgoing edges** starting with different characters.
3. **Leaf:** represents a suffix starting at a specific position `suffixStart=i`.
4. **Edge:** not necessarily one character; represents a **contiguous slice** of T'.

The tree satisfies: from any node, **no two child edges start with the same character**. This guarantees pattern search has a **unique choice** at each node.

### Storing Edge Labels Without Copying Strings

Never allocate a new `String label` for each edge. Store:

**`edge.start` and `edge.end`**, where **`[start,end)`** is a half-open interval into the shared T' array:

~~~text
T' = b a n a n a ⊥
     0 1 2 3 4 5 6

edge [1, 4)  = "ana"
edge [4, 7)  = "na⊥"
~~~

A label of length L still needs only two integers and a child pointer: **`O(1)` metadata per edge**, with no copying of L characters.

**Never** misinterpret `edge.end` as an **inclusive** ending index. Here `end` is **exclusive**, and the label length is:

**`edge.end−edge.start`**.

With UTF-16 surrogates or non-BMP code points, edge indices here are measured in **Unicode code points in `int[]`**, not `String.charAt` indices.

## 4. How Many Nodes and Leaves Does the Tree Have?

`T'=T⊥` has `n+1` suffixes, including the suffix starting at the terminator position. When each suffix corresponds to a leaf, the tree has exactly **`L=n+1` leaves**.

In a compressed tree where **every non-leaf internal node has at least two children** (in some models root may have one child, though with a terminator here several cases arise; the total bound holds across root handling), a tree with L leaves and internal nodes of degree ≥2 has at most `L−1` internal nodes, so:

**Nodes ≤ 2L−1 = 2n+1** when `n≥1` with a branching root.

When `n=0`, there is the root and one terminator leaf, i.e. **2 nodes**; thus the safe general bound **`≤2(n+1)`** covers the empty case too.

Edges = nodes−1, so also **O(n)**. If each node holds a `HashMap<Integer,Edge>`, theoretical space remains O(n) for map entries/edges, yet **Java memory constants can be large** due to object and `HashMap` overhead. A suffix array typically uses less RAM in practice.

**Do not infer O(n) build time from O(n) node count.** Naive suffix insertion may still scan/compare n characters per suffix, totaling O(n²).

## 5. Inserting a Suffix into the Compressed Tree

Iterate suffixes `T'[i..n]`, `i=0..n`, one by one. To insert the suffix starting at i:

1. Start at root with reading cursor `j=i` in T'.
2. At the current node, find the child edge whose **first character equals `T'[j]`**.
3. **No edge exists:** create an edge labeled `[j,n+1)` leading to a leaf with `suffixStart=i`. Done.
4. **Edge exists:** compare `T'[j...]` against code points on the edge label to find common length k.
5. If the **entire edge label** matches, descend to the child node, advance j by k, and continue.
6. If they diverge **mid-edge**, **split the edge**:
   - Create node `mid`.
   - Replace the old edge from `parent` to `child` with `parent→mid` carrying the **matched prefix** `[oldStart,oldStart+k)`.
   - Attach edge `mid→oldChild` carrying the **remainder** of the old label `[oldStart+k,oldEnd)`.
   - Create edge `mid→newLeaf` carrying the new suffix tail `[j+k,n+1)`.
   - Set `newLeaf.suffixStart=i`.
7. Never add or remove code points in T'; only **adjust edge interval bounds** and node links.

### Split Illustration

Suppose root already has an edge labeled `"banana⊥"`. Inserting `"ana⊥"` creates a new edge because `'a'≠'b'`. Inserting `"nana⊥"` creates another edge starting with `'n'`. Later, inserting `"ana⊥"` finds the existing `'a'` branch `"anana⊥"`; the two share prefix `"ana"` and diverge:

~~~text
                 "ana"
root -------> (mid)
               / \
            "na⊥" "⊥"
              /     \
         suffix 1  suffix 3
~~~

Node `mid` represents `"ana"`. The branch from `mid` to `suffixStart=1` carries `"na⊥"`; the branch to `suffixStart=3` carries only `"⊥"`. This is also why a branching point signals **a substring occurring at multiple positions**.

### Why Splitting Does Not Lose Old Suffixes

Before splitting, path `root→oldChild` carried label `oldLabel`. After splitting, the new path label is:

**`prefixOfOldLabel ⧺ suffixOfOldLabel = oldLabel`**.

Thus paths to **all old leaves** preserve their represented strings. The new path through `mid→newLeaf` represents the exact remainder of the inserted suffix. The invariant that all previous suffixes remain in the tree is preserved.

### Why Can the Code Assume Each New Suffix Ends in a Leaf?

Because terminator `⊥` is unique, **two suffixes at different positions cannot be equal or be proper prefixes of each other**. Hence when inserting a new suffix i, it must eventually enter a new branch or diverge mid-edge; it can never happen that a distinct suffix i runs out of characters at an existing leaf without creating a new leaf.

Omitting the terminator or using a terminator occurring naturally in the input breaks this assumption.

## 6. Searching a Pattern Without Scanning the Whole Text

Given the built tree of `T⊥`, to search pattern `P` of m code points:

1. Start at root with `i=0` in P.
2. Pick the edge whose first character equals `P[i]`.
3. Compare P's code points sequentially against the edge label's code points.
4. On any mismatch, **zero occurrences** ⇒ return empty.
5. If the edge label ends before P finishes, descend to the child node and continue.
6. Once **all of P** is consumed—even **mid-edge**—a path representing P has been found ⇒ P **exists** in T.
7. To retrieve all positions, traverse **all leaves under the target node of the matched edge**, collect their `suffixStart` values, and sort ascending if required by the API.

There is **no need** to force P to end precisely at a node. A pattern matching **part of a long edge's label** is still a valid substring of T.

### Why Is Every Leaf Below a Valid Occurrence?

A `root→leaf` path represents a full suffix `T'[i..]`. Having matched P along the path means P is a **prefix of the suffix at i**. Therefore:

**`T[i..i+m−1]=P`**,

meaning P occurs in T at position i. Conversely, if P occurs at i, then P is a prefix of suffix i, so the path from root to leaf `suffixStart=i` must traverse the segment representing P. Both directions prove the leaves below are **all occurrences**, missing none and adding no false positives.

### Examples on “banana”

For `T="banana"`:

| Pattern | Starting positions (0-based) |
|---|---|
| `ana` | `[1,3]` |
| `na` | `[2,4]` |
| `ban` | `[0]` |
| `a` | `[1,3,5]` |
| `banana` | `[0]` |
| `xyz` | `[]` |
| `bananas` | `[]` |

**Overlaps are counted.** `"ana"` at `1..3` and `3..5` both use `'a'` at index 3, yet they are **two occurrences with different starting positions**.

### Is Searching Really O(m)?

If asking only **`contains(P)`**, once the tree is built, walking edge labels inspects at most m code points ⇒ **expected O(m)** assuming O(1) expected edge lookup by first character in a map. When **listing k positions**, outputting k numbers takes at least **Ω(k)**; thus **O(m+k)** is achievable before sorting. Returning positions sorted numerically via `Collections.sort` adds **`O(k log k)`**.

Never advertise a function returning **all** positions as O(m), because the output itself can have size Θ(n), such as pattern `"a"` in `"aaaaa..."`.

## 7. A Tricky Case: Pattern Ending Mid-Edge

Consider an edge labeled `"abcdef"`, while the pattern is `"abc"`. After matching the first three code points, the pattern ends while `"def"` remains on the edge.

**Correct conclusion:** P exists in the text, because `root→(midpoint on edge)` represents P. Every leaf below the node at the **end of the edge** represents a suffix starting with `"abc"`.

If code reports a match only upon reaching an **edge's end**, it will miss many valid substrings, particularly on texts with few repeats where root edges are very long.

The code uses `i` for the pattern index and `pos` for the text-array index along the edge label. The loop stops as soon as **`i==pattern.length`**, even when `pos<edge.end`; it then collects leaves under `edge.child`.

### Pattern Longer Than Text

If P is longer than T, it certainly cannot be a substring of T. Because the tree ends suffixes with terminator `−1`, comparing P against a label containing `−1` will fail, as P contains only valid Unicode scalars (`≥0`) and cannot contain `−1`. The program returns `[]` without out-of-bounds access.

### Empty Pattern

The Java code adopts a clear, meaningful convention:

**The empty string occurs at every code-point boundary, totaling `n+1` positions `[0,1,...,n]`.**

For instance, `T="banana"` has 7 boundaries and `find("")=[0,1,2,3,4,5,6]`. For empty T, `find("")=[0]`. This is an **API convention**, not a mandatory property of all string libraries; another system might reject empty patterns if specified.

**Do not** include leaf `suffixStart=n` (the terminator-only suffix) in results for **nonempty patterns**. It corresponds only to the final boundary for the empty pattern convention.

## 8. Longest Repeated Substring: Inspecting Internal Nodes

A **repeated substring** is a substring occurring at **at least two distinct starting positions**. Under this definition, **occurrences are allowed to overlap**. For instance, `"aaaa"` occurs in `"aaaaa"` at positions 0 and 1; it is a repeated substring of length 4 despite overlapping intervals.

In a suffix tree with a terminator:

- Every **branching node** has at least two suffix leaves beneath it.
- The path label from root to that node is a common prefix of at least two suffixes ⇒ a substring occurring at least twice.
- That substring's length equals the **sum of edge label lengths** along `root→node`.
- Conversely, a longest repeated substring always corresponds to a **branching point**, because if two suffixes could still agree on one more character, their shared prefix could be extended; maximum repeat length stops where two suffixes diverge (equivalently, at a compressed internal node).

Therefore, the **longest repeated substring (LRS)** can be found by traversing the tree and selecting the **internal node with maximum path depth**. Any leaf below it provides a starting position, and calling `find` on that substring yields all occurrences.

### Examples

| Text | An LRS | Positions |
|---|---|---|
| `banana` | `ana` | `[1,3]` |
| `mississippi` | `issi` | `[1,4]` |
| `aaaaa` | `aaaa` | `[0,1]` |
| `🙂a🙂a` | `🙂a` | `[0,2]` in code points |
| `abcdef` | empty string (no nonempty repeat) | `[]` |

**LRS need not be unique:** multiple substrings can tie for maximum repeat length. The code below returns **one** LRS; because edges are stored in `HashMap`, no lexicographic tie-breaking is guaranteed among equal-length repeats. The fixed examples here have unique longest answers.

### Why Not Use Leaves for LRS?

A leaf represents a **full suffix**, which may have a very long `root→leaf` path yet only **one occurrence**. Only paths reaching **internal nodes with at least two suffix branches** guarantee a shared substring. Choosing the deepest node regardless of leaf status could return the entire text even when it occurs only once—violating the definition of repetition.

### Why Is the Terminator Never Included in LRS?

The terminator occurs only once at the end of `T'`. No two **distinct** suffixes can share symbol `⊥` as part of a common prefix, so it **never appears on the path to an internal node** in a valid suffix tree. Thus path depth of internal nodes directly measures substring length **in the original text**.

## 9. Simple Construction vs. Linear-Time Construction

### Inserting Suffix by Suffix: Easy to Understand, O(n²) Build Cost

There are `n+1` suffixes. Their total code-point length is:

**`Σ_{i=0}^n(n−i+1)=Θ(n²)`.**

Directly inserting one suffix may scan that suffix's length across multiple edge labels. Thus total build time of the simple version is **`O(n²)`**, even though only **`O(n)`** nodes/edges are created. This is a good choice for teaching, moderate data, and observing splits and correctness.

**Do not** use the naive builder when indexing strings of millions of code points or needing real-time updates; construction will become a bottleneck.

### Ukkonen: Incremental Idea with Suffix Links

**Ukkonen's algorithm** builds a suffix tree in **phases extending by one text character at a time**, using:

- **Implicit/explicit suffix trees:** intermediate phases need not have explicit leaves for every suffix; the final terminator yields an explicit tree.
- **Active point (`activeNode`, `activeEdge`, `activeLength`):** current position of the remaining suffix to process, potentially mid-edge.
- **Suffix links:** link an internal node representing `xα` to the location representing `α` (stripping the leading character), jumping quickly between related suffixes without returning to root and rescanning.
- **Remainder:** count of suffixes still needing insertion in the current phase.
- **Open-ended leaf edges:** leaves share a global `leafEnd` variable so they “grow” automatically with the text, avoiding per-leaf updates on every character.

With efficient edge lookup and appropriate alphabet handling, Ukkonen can achieve **O(n)** build time (expected under hashing, or bounded via alphabet transition structures) and O(n) space. It is far more intricate than direct suffix insertion; **the Java code in this lesson does not claim to be Ukkonen and does not have an O(n) build bound**.

Other classic linear algorithms include **Weiner** and **McCreight**. Choose linear-time construction only when data scale justifies the implementation and verification effort.

### Does “Online” Always Require Ukkonen?

Not necessarily. If data arrives in chunks and you only need to **find one known pattern** in a stream, **streaming KMP** maintains O(m) memory without indexing all data. A suffix tree makes sense when you want to **retain a large text corpus to serve many ad-hoc queries later**, or answer diverse substring questions. A dynamic online suffix tree must manage **growing index contents**, rather than taking a static tree built with an old terminator and casually appending characters.

## 10. Complete Java 17+: Compressed Suffix Tree, Search, and LRS

The following program builds a compressed suffix tree for **one fixed text**. It intentionally uses **naive suffix insertion** for clarity and easy debugging. It still maintains **O(n) node/edge storage** once built, never constructing an O(n²)-node uncompressed suffix trie.

**Contract:**

- Input is a non-null Java `String`, possibly empty.
- Compares **exact Unicode code points**; no NFC/NFD normalization, accent stripping, or case folding.
- If text or pattern contains an **unpaired UTF-16 surrogate**, the API throws `IllegalArgumentException` instead of silently substituting invalid Unicode codes.
- Terminator is integer **`−1`** in the code-point array, never appearing in user data.
- Every suffix i from `0..n` yields a leaf with `suffixStart=i`, including the terminator-only suffix at `i=n`.
- Nonempty patterns return **ascending** code-point starting positions **in original T**.
- Empty pattern returns **all `n+1` code-point boundaries**.
- `longestRepeated` returns **one longest repeated substring** (permitting overlaps) along with its occurrence positions.
- Uses **explicit stacks** when collecting leaves and finding LRS to avoid deep recursion stack overflows; tree construction is iterative. Extra traversal space is O(n).

### Data Classes

- `Node.out`: map from **edge's first code point** to `Edge` object.
- `Node.suffixStart`: suffix start index if leaf; `−1` if internal node.
- `Edge.start` and `Edge.end`: label slice **`[start,end)`** in the terminator-appended text array.
- `Edge.child`: target node of the edge.
- `SuffixTreeIndex.index[]`: all text code points plus sentinel `−1`.
- `nodeCount`: count of created nodes (for easy QA).
- `Repeat(value,positions)`: one LRS value and its occurrence positions.

Save as **`SuffixTreeIndexDemo.java`**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class SuffixTreeIndexDemo {
    private static final int TERMINATOR = -1;

    private record Repeat(String value, List<Integer> positions) {}
    private record Frame(Node node, int depth) {}

    private static final class Node {
        final Map<Integer, Edge> out = new HashMap<>();
        final int suffixStart; // -1 means internal node.

        Node(int suffixStart) {
            this.suffixStart = suffixStart;
        }
    }

    private static final class Edge {
        final int start;   // Inclusive index in index[].
        final int end;     // Exclusive index in index[].
        final Node child;

        Edge(int start, int end, Node child) {
            this.start = start;
            this.end = end;
            this.child = child;
        }
    }

    private static int[] strictCodePoints(String text) {
        if (text == null) {
            throw new IllegalArgumentException("Null text/pattern");
        }

        int[] buffer = new int[text.length()];
        int count = 0;

        for (int i = 0; i < text.length();) {
            char ch = text.charAt(i++);
            if (Character.isHighSurrogate(ch)) {
                if (i >= text.length()
                        || !Character.isLowSurrogate(
                                text.charAt(i))) {
                    throw new IllegalArgumentException(
                            "Invalid high surrogate");
                }
                buffer[count++] =
                        Character.toCodePoint(ch, text.charAt(i++));
            } else if (Character.isLowSurrogate(ch)) {
                throw new IllegalArgumentException(
                        "Invalid low surrogate");
            } else {
                buffer[count++] = ch;
            }
        }

        return Arrays.copyOf(buffer, count);
    }

    private static final class SuffixTreeIndex {
        private final int[] index; // Original code points + -1.
        private final int n;       // Original code point count.
        private final Node root = new Node(-1);
        private int nodeCount = 1;

        SuffixTreeIndex(String text) {
            int[] points = strictCodePoints(text);
            if (points.length == Integer.MAX_VALUE) {
                throw new IllegalArgumentException(
                        "Index too large for sentinel");
            }
            n = points.length;
            index = Arrays.copyOf(points, n + 1);
            index[n] = TERMINATOR;

            for (int start = 0; start <= n; start++) {
                addSuffix(start);
            }
        }

        int length() {
            return n;
        }

        int nodes() {
            return nodeCount;
        }

        private void addSuffix(int suffixStart) {
            Node current = root;
            int cursor = suffixStart;

            while (true) {
                Edge edge = current.out.get(index[cursor]);
                if (edge == null) {
                    Node leaf = new Node(suffixStart);
                    nodeCount++;
                    current.out.put(index[cursor],
                            new Edge(cursor, index.length, leaf));
                    return;
                }

                // Count common code points on this edge.
                int common = 0;
                while (edge.start + common < edge.end
                        && cursor + common < index.length
                        && index[edge.start + common]
                               == index[cursor + common]) {
                    common++;
                }

                if (edge.start + common == edge.end) {
                    // Matched all of this compressed edge.
                    cursor += common;
                    current = edge.child;
                    continue;
                }

                // Unique sentinel guarantees a different suffix
                // must diverge before its own end.
                if (cursor + common >= index.length) {
                    throw new IllegalStateException(
                            "Missing unique terminator");
                }

                Node middle = new Node(-1);
                nodeCount++;

                // Preserve the old suffixes under the new middle.
                Edge oldTail = new Edge(
                        edge.start + common,
                        edge.end, edge.child);
                middle.out.put(index[oldTail.start], oldTail);

                // New suffix branches off at the first mismatch.
                Node leaf = new Node(suffixStart);
                nodeCount++;
                Edge newTail = new Edge(
                        cursor + common, index.length, leaf);
                middle.out.put(index[newTail.start], newTail);

                // Replace parent's former edge with its prefix.
                current.out.put(index[edge.start],
                        new Edge(edge.start,
                                edge.start + common, middle));
                return;
            }
        }

        private void collectLeaves(Node from,
                                   List<Integer> result) {
            ArrayDeque<Node> stack = new ArrayDeque<>();
            stack.push(from);

            while (!stack.isEmpty()) {
                Node node = stack.pop();
                if (node.suffixStart >= 0) {
                    // The sentinel-only suffix does not match
                    // a nonempty Unicode pattern.
                    if (node.suffixStart < n) {
                        result.add(node.suffixStart);
                    }
                } else {
                    for (Edge edge : node.out.values()) {
                        stack.push(edge.child);
                    }
                }
            }
        }

        List<Integer> find(String pattern) {
            int[] p = strictCodePoints(pattern);

            if (p.length == 0) {
                List<Integer> boundaries = new ArrayList<>();
                for (int i = 0; i <= n; i++) {
                    boundaries.add(i);
                }
                return List.copyOf(boundaries);
            }

            Node current = root;
            int i = 0;

            while (i < p.length) {
                Edge edge = current.out.get(p[i]);
                if (edge == null) {
                    return List.of();
                }

                int pos = edge.start;
                while (pos < edge.end && i < p.length) {
                    if (index[pos] != p[i]) {
                        return List.of();
                    }
                    pos++;
                    i++;
                }

                if (i == p.length) {
                    // Pattern may END INSIDE this edge.
                    List<Integer> result = new ArrayList<>();
                    collectLeaves(edge.child, result);
                    Collections.sort(result); // Text order.
                    return List.copyOf(result);
                }

                // Edge ended before the query: descend.
                current = edge.child;
            }

            throw new IllegalStateException(
                    "Nonempty query ended without matching edge");
        }

        // Deepest internal node encodes one longest repeat.
        Repeat longestRepeated() {
            Node bestNode = null;
            int bestLength = 0;
            ArrayDeque<Frame> stack = new ArrayDeque<>();
            stack.push(new Frame(root, 0));

            while (!stack.isEmpty()) {
                Frame frame = stack.pop();
                for (Edge edge : frame.node().out.values()) {
                    int depth = frame.depth()
                            + edge.end - edge.start;

                    if (edge.child.suffixStart < 0) {
                        if (depth > bestLength) {
                            bestLength = depth;
                            bestNode = edge.child;
                        }
                        stack.push(new Frame(edge.child, depth));
                    }
                }
            }

            if (bestNode == null) {
                return new Repeat("", List.of());
            }

            // Find one suffix leaf below the selected node.
            ArrayDeque<Node> descend = new ArrayDeque<>();
            descend.push(bestNode);
            int suffixStart = -1;

            while (!descend.isEmpty() && suffixStart < 0) {
                Node node = descend.pop();
                if (node.suffixStart >= 0) {
                    suffixStart = node.suffixStart;
                } else {
                    for (Edge edge : node.out.values()) {
                        descend.push(edge.child);
                    }
                }
            }

            if (suffixStart < 0) {
                throw new IllegalStateException(
                        "Internal node without a suffix leaf");
            }

            // No internal path contains TERMINATOR.
            String value = new String(index,
                    suffixStart, bestLength);
            return new Repeat(value, find(value));
        }
    }

    private static void show(
            String label, String text, String... patterns) {
        SuffixTreeIndex tree = new SuffixTreeIndex(text);
        Repeat repeat = tree.longestRepeated();

        System.out.println(label
                + ": codePoints=" + tree.length()
                + ", nodes=" + tree.nodes()
                + ", longestRepeat=\"" + repeat.value()
                + "\" at " + repeat.positions());

        for (String pattern : patterns) {
            System.out.println(
                    "  find(\"" + pattern + "\") = "
                    + tree.find(pattern));
        }
    }

    public static void main(String[] args) {
        show("banana", "banana",
                "ana", "na", "", "banana", "xyz");

        show("mississippi", "mississippi",
                "issi", "ss", "pi");

        show("repeated", "aaaaa",
                "aa", "aaaa");

        show("unicode", "🙂a🙂a",
                "🙂a", "🙂", "");

        show("empty", "",
                "", "a");

        show("distinct", "abcdef",
                "abc", "cde", "z");
    }
}
~~~

Compile/run with **JDK 17+**, specifying UTF-8 source encoding for the emoji example:

~~~bash
javac -encoding UTF-8 SuffixTreeIndexDemo.java
java SuffixTreeIndexDemo
~~~

**Exact stdout for these examples:**

~~~text
banana: codePoints=6, nodes=11, longestRepeat="ana" at [1, 3]
  find("ana") = [1, 3]
  find("na") = [2, 4]
  find("") = [0, 1, 2, 3, 4, 5, 6]
  find("banana") = [0]
  find("xyz") = []
mississippi: codePoints=11, nodes=19, longestRepeat="issi" at [1, 4]
  find("issi") = [1, 4]
  find("ss") = [2, 5]
  find("pi") = [9]
repeated: codePoints=5, nodes=11, longestRepeat="aaaa" at [0, 1]
  find("aa") = [0, 1, 2, 3]
  find("aaaa") = [0, 1]
unicode: codePoints=4, nodes=8, longestRepeat="🙂a" at [0, 2]
  find("🙂a") = [0, 2]
  find("🙂") = [0, 2]
  find("") = [0, 1, 2, 3, 4]
empty: codePoints=0, nodes=2, longestRepeat="" at []
  find("") = [0]
  find("a") = []
distinct: codePoints=6, nodes=8, longestRepeat="" at []
  find("abc") = [0]
  find("cde") = [2]
  find("z") = []
~~~

### Reading Sample Output

**banana:** has `n+1=7` suffix leaves; the compressed tree has 11 nodes. `"ana"` occurs twice at 1 and 3; LRS is also `"ana"`. Empty pattern has 7 boundaries.

**mississippi:** `"issi"` occurs at 1 and 4, an LRS of length 4; `"ss"` occurs at 2 and 5; `"pi"` starts at 9.

**repeated:** `"aa"` in `"aaaaa"` occurs at 0, 1, 2, 3, all counted despite overlapping. `"aaaa"` repeats at 0 and 1, giving an LRS of length 4.

**unicode:** `"🙂a🙂a"` has length **4 Unicode code points** yet **6 UTF-16 code units** because each `🙂` takes two `char`s. Pattern `"🙂a"` occurs at code-point positions `0,2`. In UTF-16 `String` indexing, the second occurrence starts at code-unit index 3, **not** 2. The code intentionally returns 2 under its code-point contract.

**empty:** empty text still has one boundary and one terminator suffix. `find("")=[0]` per convention; no nonempty repeated substring exists.

**distinct:** no nonempty substring occurs at two positions, so `Repeat` returns empty value and empty positions (unlike `find("")`, which returns boundaries). Regular substring queries work normally.

### Using `find` for contains and count Questions

If only `contains(P)` is needed, `find` can be adapted to return boolean as soon as **P is fully consumed**, skipping leaf traversal and sorting. If only occurrence count is needed, precompute `leafCount` at each node; when the pattern ends mid-edge, occurrence count equals the leaf count under `edge.child` (excluding the sentinel-only leaf for nonempty patterns). This avoids enumerating k results and achieves O(m) query time.

The demo code always **finds all and sorts** for easy inspection and verification. Do not describe the `find` method itself as O(m) when k can be large.

## 11. Proof That the Implementation Represents All Suffixes Correctly

### Invariant After Each Insertion

After inserting suffixes starting at `0,1,...,i`, there are exactly `i+1` created leaves, each carrying a distinct `suffixStart`, and the `root→leaf` path label equals exact suffix `T'[suffixStart..n]`. Each node has at most one edge starting with any specific code point.

**Base case:** before insertion, root has no edges and no leaves; the invariant holds trivially.

**Insertion step i:**

- **No edge starting with `T'[cursor]`:** adds an edge carrying the remaining suffix to a new leaf; paths to existing leaves remain untouched.
- **Edge with matching first character and full label match:** descends without changing structure until reaching where a branch is needed.
- **Edge matches only partially:** splits into a shared prefix and two diverging tails from `mid`. Path labels to old leaves remain unchanged; the path label to leaf i equals the exact new suffix. The two edges from `mid` begin with **two distinct code points** at the mismatch point, preserving child-key uniqueness.

Thanks to the unique terminator, suffix i produces **one new leaf** rather than ending completely at another suffix's leaf. Thus the invariant holds after every insertion.

Finishing `i=n` yields `n+1` leaves, covering all suffixes of `T'`.

### Correctness of find

**If a position s is reported:** the algorithm matched all of P along edge labels from root to an edge; leaf s lies beneath that edge, so the path label to leaf s has prefix P. Because leaf s's label is `T'[s..]`, P occurs at s in T.

**If P occurs at s:** P is a prefix of suffix `T'[s..]`; path `root→leaf s` is among the indexed paths. Every character of P matches along that path, so the algorithm cannot take a wrong branch at a node (unique starting code points per edge) or report a mismatch before reading all of P. Leaf s lies in the collected subtree ⇒ s is reported.

**No duplicate positions:** each `suffixStart` is the ID of exactly one leaf; subtree collection visits each leaf once. If P has multiple overlapping occurrences, they correspond to **distinct** `suffixStart`s and are all reported.

### Correctness of longestRepeated

Every internal node has at least two leaves beneath it. Its `root→node` label is a common prefix of at least two differently positioned suffixes ⇒ a repeated substring. Conversely, any repeated substring has at least two occurrences, corresponding to two suffixes sharing a prefix. Their longest common prefix reaches their branching node, whose depth is ≥ the substring's length. Hence the deepest internal node equals the **optimal LRS length**. Selecting a leaf beneath provides a valid occurrence, and calling `find` retrieves all occurrences.

## 12. Complexity: Build, Query, Output, Storage

Let `n=|T|` in Unicode code points, `m=|P|`, and `k` = number of occurrences of P.

| Operation | Naive implementation in lesson | Notes |
|---|---|---|
| Convert T to code points | O(n) | Counts code points, scans UTF-16 |
| Build index by inserting all suffixes | **O(n²) worst-case** | Not Ukkonen |
| Nodes/edges after compression | **O(n)** | Has `n+1` leaves and O(n) internal nodes |
| Index memory | **O(n)** | Excludes `HashMap`/object constant factors |
| Check pattern existence | **O(m)** expected | Follows edges by first character via `HashMap` |
| List k positions unsorted | **O(m+k)** expected | Output itself has size k |
| Java `find` returning sorted positions | **O(m+k log k)** expected | `Collections.sort` |
| Traverse for LRS | **O(n)** on built tree | Picks deepest internal node |
| LRS with all sorted positions | `O(n + ℓ + k log k)` | `ℓ` = LRS length, calls `find` |
| Tree for empty text | 2 nodes | Root + terminator leaf |

The O(m) query bound assumes O(1) expected map lookup for a code point edge. Using a balanced alphabet structure with `O(log σ)` lookup adds that lookup factor at each branch; using fixed-size `σ` arrays per node raises space overhead to `O(nσ)` instead of O(n).

### Practical Cost and Memory

In Java, **each `Node` holds a `HashMap`**, each `Edge` is an object, and numerous references/entries incur memory overhead. Despite linear element counts, the tree can consume far more RAM than primitive-array suffix arrays. On large texts, measure **build time, query throughput, peak heap, GC pressure, and output size**, rather than relying solely on Big-O notation.

When a pattern is overly frequent—like `"a"` in a million `'a'`s—emitting and sorting `k≈n` positions dominates runtime. Store counts only if the application does not need positions.

## 13. Suffix Array and LCP: An Alternative Index

A **suffix array (SA)** is an array storing **starting positions of all suffixes**, sorted in **suffix lexicographic order**. Instead of storing a tree, it stores a single integer sequence of length `n+1` (if counting the terminator-only suffix).

For `T'=banana⊥`, treating `⊥` as smaller than all letters:

| i | SA[i] | Suffix | LCP with preceding suffix |
|---:|---:|---|---:|
| 0 | 6 | `⊥` | 0 |
| 1 | 5 | `a⊥` | 0 |
| 2 | 3 | `ana⊥` | 1 |
| 3 | 1 | `anana⊥` | 3 |
| 4 | 0 | `banana⊥` | 0 |
| 5 | 4 | `na⊥` | 0 |
| 6 | 2 | `nana⊥` | 2 |

**`SA=[6,5,3,1,0,4,2]`**.

The **LCP (Longest Common Prefix)** of two suffixes is the number of matching code points from the start of both suffixes. For instance, `LCP(ana⊥,anana⊥)=3`. The LCP array of **adjacent suffixes in SA** above is:

**`LCP=[0,0,1,3,0,0,2]`**,

with the first element set to 0 by convention.

### Searching a Pattern with a Suffix Array

All suffixes starting with the same pattern P form **one contiguous range** in SA under lexicographic order. Use **two binary searches** to find the start/end of the suffix range having prefix P, then emit the corresponding `SA[i]` entries.

- No full suffix strings are stored; comparisons read `SA[i]` against the original text array.
- Comparing at most m characters per binary search step yields query time often written **O(m log n+k)** to list k positions in **suffix lexicographic order**.
- To return positions in **text occurrence order**, **sort the k indices**, adding O(k log k) unless an auxiliary structure supports text order.
- SA has **O(n)** base memory with lower constants than tree nodes/objects; SA construction algorithms vary in complexity.
- LCP solves repeated substrings; the **maximum LCP between adjacent suffixes** equals the **LRS length**.

### Proof That max Adjacent LCP Equals LRS

If any two suffixes share a prefix of length `ℓ`, all suffixes sharing that prefix appear in one **contiguous block** of SA. Within a block of at least two suffixes, an **adjacent** pair must have `LCP≥ℓ`. Conversely, any `LCP>0` between two suffixes represents a repeated substring. Hence:

**`max_i LCP[i] = length of longest repeated substring`**.

In `"banana"`, `max LCP=3` ⇒ LRS length 3, matching the suffix tree.

### Which One to Use?

| Feature | Suffix tree | Suffix array + LCP |
|---|---|---|
| Structure | Compressed tree with slice labels | Index arrays |
| Pattern query | Follow labels, O(m) expected for existence | Binary search, typically O(m log n) |
| List occurrences | Traverse subtree leaves | Slice contiguous range in SA |
| LRS | Deepest internal node | Max LCP |
| Practical RAM | Many nodes/maps/objects | Primitive arrays, good locality |
| Simple construction | Suffix insertion O(n²) | Basic suffix sorting can be expensive |
| Optimal construction | Ukkonen/Weiner/McCreight | Specialized suffix-array algorithms |
| Disk serialization | Must serialize graph | Arrays serialize easily |
| Core lesson | Share suffix prefixes via tree compression | Lexicographic order and prefix intervals |

**Do not confuse:** a suffix array is not an array of copied suffix strings; it is an array of **starting positions** into the shared text.

## 14. Suffix Automaton, Suffix Trie, BWT/FM-Index

### Suffix Automaton (SAM)

A **suffix automaton** is a minimal finite automaton for **all substrings** of a string. It stores states, transitions, suffix links, and `maxLen`; it can be built online in O(n) under suitable data/transition assumptions with O(n) states and transitions. Given a pattern P, follow transitions to determine **whether P occurs**.

However, SAM **does not directly store all occurrence positions** like suffix tree leaves. To count or trace positions, you must add `endpos` metadata, propagate counts, or attach auxiliary structures. A bare SAM without sufficient metadata cannot directly return `[1,3]` for `"ana"`.

### Uncompressed Suffix Trie

Inserting all suffixes into a standard character trie is easy to code and visualize, yet can take **O(n²) space** and O(n²) time. A compressed suffix tree maintains **O(n) nodes/edges** by collapsing single-child chains into interval-labeled edges; that is the fundamental difference.

### BWT and FM-Index

The **Burrows–Wheeler Transform (BWT)** permutes a string in a way closely tied to suffix order; the **FM-index** is a compressed index built around BWT, rank/select primitives, and character counts, enabling **backward search** for patterns. It supports substring queries in **far less space** than an object-heavy tree, crucial in bioinformatics and massive text databases.

Yet an **FM-index is not merely “a suffix tree in an array”**: it relies on compressed rank/count queries, and **locating occurrences** typically requires **SA sampling** or extra decoding steps. When choosing a structure, distinguish **count, locate, extract, memory, and updates**.

### What Is a Regular Prefix Trie For?

A prefix trie stores **dictionary words/patterns** to look up prefixes in a dictionary. A suffix tree stores **all suffixes of a single text** to query any substring of that text. Both use character-labeled trees, yet the **indexed objects differ**: one indexes a set of independent words, the other indexes all suffixes of one text.

## 15. Other Applications of Suffix Indexing Concepts

1. **Substring existence:** test if P is in T in O(m) expected time after build.
2. **Occurrence count:** store `leafCount` per subtree and return occurrences of P in O(m) after locating the edge (without enumerating).
3. **Occurrence positions:** collect `suffixStart` leaves under the matched segment; sort if text order is needed.
4. **Longest repeated substring:** internal node with maximum path depth.
5. **Longest common substring of two strings:** build a **generalized suffix tree** with distinct terminators, mark nodes having leaves from both documents, and find the deepest doubly-marked node.
6. **LCP of two suffixes:** use the tree and **LCA** of leaves `suffixStart=i,j`; character depth of the LCA equals LCP. With proper LCA preprocessing, LCP queries run very fast after build.
7. **Common substrings across many documents:** tag each leaf with a document ID and track distinct document IDs per node.
8. **Bioinformatics:** find motifs/repeats in DNA/protein sequences; small alphabets simplify transitions while total text length can be huge.
9. **Duplicate text detection:** use suffix indices or fingerprints to find long shared segments, then filter by semantics/normalization.
10. **Compression:** long repeated segments guide data reuse; many real compressors use related structures without necessarily building a full suffix tree.

### Generalized Suffix Trees Need Distinct Terminators per Document

When indexing two strings A and B together, form:

**`A ⊥₁ B ⊥₂`**,

where `⊥₁` and `⊥₂` are **distinct** and absent from both inputs. Attach **document ID and local offset** to each leaf. Letting documents share one terminator without proper boundary handling allows tree paths to represent substrings **crossing document boundaries**, producing false positives.

The current Java code intentionally accepts **one text** and one terminator `−1`. For a generalized tree, extend the model with source IDs/offsets and distinct sentinels so matches never start in one document and end in another.

## 16. Unicode, Normalization, and Offset Units

In Java, `String` uses **UTF-16**:

- Standard BMP code points take one `char`.
- Non-BMP emoji like `🙂` take **two `char`s** (a surrogate pair).
- Some visually single characters span multiple code points, such as `e` + combining acute accent or ZWJ emoji sequences.

This tree **decodes text into `int[]` Unicode scalar values**, so all `edge.start/end`, `suffixStart`, and `find` outputs are measured in **code point offsets**. Consider `T="🙂a🙂a"`:

~~~text
Code points:  🙂   a   🙂   a
Indices:       0   1    2   3

UTF-16 units: [hi lo] a [hi lo] a
Indices:       0  1   2  3  4   5
~~~

Pattern `"🙂a"` occurs at code-point offsets **[0,2]**, yet at UTF-16 code-unit offsets **[0,3]**. Code-point offsets must never be passed directly to `String.substring`, which expects **UTF-16 indices** and could split a surrogate pair.

### Why Use Sentinel −1?

Unicode scalar values lie in `0..0x10FFFF` **excluding surrogate code points**. Value `−1` is **invalid as a Unicode code point**, so it can never collide with any real text character, even `'$'`, `'#'`, or `'⊥'`. When matching patterns, only nonnegative scalars are read, so queries can never match the terminator.

### Why Is strictCodePoints Needed?

`String.codePoints()` can emit an unpaired surrogate as a non-scalar code unit on malformed strings. The demo proactively validates high/low pairs and **rejects** malformed texts or patterns. This protects the “index over Unicode scalar values” contract instead of silently turning broken data into weird characters.

### NFC, NFD, and Visually Identical Characters

Two strings can look identical while having different code points:

- `é` (U+00E9) is one scalar.
- `e` (U+0065) + U+0301 is two scalars.

This tree matches **exact code points**; it **does not auto-normalize**. If canonical Unicode equivalence is needed, apply the **same normalization policy** to both text at build time and pattern at query time. Normalization can change code-point lengths, so returned offsets apply to the **normalized text**, not automatically the original source.

To return original source positions, build an **offset mapping table** or a pipeline preserving source metadata. Likewise for case folding or accent stripping: some transformations alter character counts/combinations.

### Byte Offsets and Grapheme Indices

A UTF-8 byte index can be built directly on bytes if matching **byte patterns**; the suffix tree mechanics stay identical while the alphabet is bytes and outputs are byte positions. A **grapheme cluster** can combine multiple code points, so code-point offsets are still not visual “editor character” positions. Never convert across offset systems with fixed multipliers.

## 17. Dynamic vs. Static String Indexing

The demo tree is built for a **fixed text** T with a trailing terminator. Appending character x to T to form `Tx` requires **moving the terminator to the new end**, changing the suffixes of the new string relative to the old one. You cannot simply keep the old tree, add one leaf for x, and pretend you have the new index.

A continuously updated system needs an explicit strategy:

- **Batch rebuild:** buffer new data and periodically rebuild the index; simple, though costly to rebuild.
- **Online suffix tree/automaton:** use algorithms supporting character-by-character updates, with complex implementation and intermediate state management.
- **Multi-segment indices:** index separate segments and handle cross-boundary queries specially; searching each segment in isolation misses boundary-spanning patterns.
- **Streaming matcher for fixed patterns:** no full-stream index needed; streaming KMP or streaming Aho–Corasick works better.

### When Not to Use a Suffix Tree

- Small text with only **one** query: `String.indexOf` or KMP is simpler.
- Checking a fixed set of patterns on a **continuous stream**: streaming Aho–Corasick beats indexing T.
- Tight RAM limits: suffix array, SA+LCP, or FM-index is preferable.
- Rapidly mutating data: a static tree needs rebuilding or a true online algorithm.
- **Fuzzy matching / edit distance:** literal suffix trees do not solve edit distance directly; additional algorithms are required.
- Regex/wildcards: not just following a single labeled path on the tree.
- Substrings by **words/semantics** rather than literal code points: define tokenization/normalization/semantics outside the index.

## 18. Independent Testing: Naive Search and Brute-Force LRS

A suffix index can have a **plausible node count** yet still fail on an edge label, a `suffixStart` leaf, or a split. To trust results, compare against **tree-free oracles** on small texts.

### Substring Query Oracle

Given code-point text `T[0..n−1]` and pattern `P[0..m−1]`:

1. If `m=0`, return all positions `0..n` under the same contract.
2. For each i from 0 to `n−m`, compare `T[i+j]` with `P[j]` for all j from 0 to `m−1`.
3. If all match, add i.
4. Compare the resulting list against `find(P)` from the tree.

This oracle costs **O(nm)**, yet uses no edge compression or `pi` arrays, making it **independent** of tree-manipulation bugs.

### Pairwise Suffix LRS Oracle

For every pair `i<j`:

1. Count largest k such that `T[i..i+k−1]=T[j..j+k−1]`.
2. Record the maximum length k across all pairs.
3. Any maximal common prefix is an LRS candidate; check that the tree's returned string has length k, occurs at least twice, and excludes the terminator.

This method is deliberately slow for small n; it uses no internal nodes, suffix links, or suffix arrays.

### Tree Structure Checks

After building `T⊥`:

- Count exactly **`n+1` leaves**.
- Verify each `suffixStart` `i∈[0,n]` appears once.
- Every edge has `0≤start<end≤n+1`.
- First code point `index[start]` equals the **key** stored in the parent's map.
- Every non-root internal node has at least **two branches**.
- Path label `root→leaf i` equals **`T'[i..n]`**.
- Each edge stores only **one interval**, never allocating substring copies.
- For `n≥1`, total nodes never exceed `2(n+1)`.
- `find` results are strictly increasing (since sorted by API), unique, and `≤n−m` for `m>0`.

### Random Data Generation

Over a small alphabet like `{a,b,c,🙂,ẫ,中}` with repeated characters, generate texts of length `0..21` code points. Then:

1. Build the tree.
2. Generate patterns of length `0..8`; sample some patterns from actual substrings to ensure hits.
3. Compare `find` against the naive oracle.
4. Compare LRS length against brute force over all suffix pairs.
5. Test empty text, single character, all identical characters, all distinct characters, and emoji texts.
6. Test `"banana"`, `"mississippi"`, `"aaaaa"`, `"ababa"`, and patterns longer than text.
7. Shuffle query order: the index is immutable after build, so answers must never change.
8. For Unicode, compare **code-point positions**, never using UTF-16 `String.indexOf` directly as an offset oracle.

With thorough property-based tests, mid-edge split bugs, wrong exclusive `end`, missing terminators, or dropped short-suffix leaves surface quickly.

### Essential Cases That Must Pass

| Text | Pattern | Expected |
|---|---|---|
| `banana` | `ana` | `[1,3]` |
| `banana` | `na` | `[2,4]` |
| `banana` | `""` | `[0,1,2,3,4,5,6]` |
| `mississippi` | `issi` | `[1,4]` |
| `aaaaa` | `aa` | `[0,1,2,3]` |
| `aaaaa` | `aaaa` | `[0,1]` |
| `🙂a🙂a` | `🙂a` | `[0,2]` |
| `abcdef` | `xyz` | `[]` |
| `""` | `""` | `[0]` |
| `""` | `a` | `[]` |

## 19. Common Mistakes

1. **Confusing a suffix tree with a dictionary trie of independent words:** a suffix tree indexes the suffixes of **one text**.
2. **Confusing substring and subsequence:** a literal suffix tree solves **contiguous** substrings, not character-skipping subsequences.
3. **Omitting the terminator:** a suffix can be a prefix of another, making leaves and ending positions hard to track or missing.
4. **Picking `'$'` as terminator when text contains `'$'`:** no longer unique, breaking structural proofs.
5. **Storing whole suffix strings on edges:** copies excessive data and loses `O(n)` space compression.
6. **Confusing `[start,end)` with `[start,end]`:** wrong lengths, reading one character too many or too few.
7. **Overwriting only the new edge during a split and dropping the old branch:** loses previously indexed suffixes.
8. **Failing to create an internal node mid-edge when needed:** two suffixes sharing a prefix are not represented accurately.
9. **Two edges at the same node starting with the same code point:** searches lose deterministic single-path lookup.
10. **Forgetting the terminator-only leaf at n:** breaks suffix count and empty-pattern rules.
11. **Storing `suffixStart` on an internal node from one suffix:** confuses branching nodes with leaves.
12. **Requiring patterns to end on a node:** misses patterns ending **mid-edge**.
13. **Collecting leaves of the whole tree instead of the matched subtree:** returns false positives.
14. **Claiming k occurrences are returned in O(m) ignoring output cost:** unrealistic when `k=Θ(n)`.
15. **Sorting positions without counting `O(k log k)`:** incomplete complexity analysis.
16. **Confusing O(n) node count with O(n) build time:** naive insertion is still O(n²).
17. **Calling a naive builder Ukkonen:** lacks active point, suffix links, and linear bound.
18. **Thinking suffix trees handle substrings differently from suffixes because paths reach leaves:** a pattern only needs to be a prefix **of some suffix**.
19. **Disallowing overlapping occurrences:** fails when finding `"aa"` in `"aaaaa"`.
20. **Picking the deepest leaf for LRS:** that can be the entire text occurring only once.
21. **Including the terminator in LRS:** not a valid substring of T.
22. **Assuming optimal LRS is unique:** code may return any one of several tied repeats.
23. **Leaving the empty pattern undefined:** different libraries choose different policies.
24. **Not distinguishing code points from UTF-16 `char`s:** wrong offsets with emoji.
25. **Calling UTF-16 `substring(index)` with code-point offsets:** can split surrogate pairs.
26. **Allowing unpaired surrogates without defining handling:** pattern and index diverge in alphabet semantics.
27. **Normalizing text without normalizing patterns:** inconsistent matches.
28. **Normalizing text then returning source offsets directly:** offsets have shifted.
29. **Combining documents with non-distinct terminators:** allows cross-boundary matches.
30. **Appending characters to text without updating the tree properly:** static index becomes stale.
31. **Applying a literal suffix tree to regex/fuzzy queries without algorithmic extensions:** fails requirements.
32. **Dropping distinct `suffixStart` per leaf when suffixes share prefixes:** fails to report all positions.
33. **Ignoring `HashMap` RAM overhead:** can exhaust heap well before theoretical n limits.
34. **Testing only existence without checking positions:** split bugs may appear only when listing leaves.
35. **Skipping all-`'a'` texts:** long shared prefixes readily expose terminator bugs.
36. **Skipping empty or longer-than-text patterns:** common boundary-index bugs.
37. **Comparing Unicode against a `String.indexOf` oracle ignoring unit differences:** false failures or missed bugs.
38. **Skipping verification that `root→leaf` labels match assigned suffixes:** node counts can look right while structure is broken.
39. **Thinking a suffix array copies all suffix strings:** it is an array of indices.
40. **Thinking a suffix automaton automatically stores all occurrence positions:** requires extra metadata or traversal.

## 20. Practice Exercises

**Exercise 1 — Drawing a suffix tree.** For `T="aba"`, append terminator `⊥` and insert suffixes `aba⊥,ba⊥,a⊥,⊥`. Draw the compressed tree with interval edge labels and tag `suffixStart` on every leaf. Verify leaf count is `n+1=4`.

**Exercise 2 — Counting occurrences without enumerating.** After build, post-order traverse and store `leafCount[node]`. Implement `count(P)` returning the leaf count of `edge.child` when the pattern ends mid-edge, without building a position `List`. For empty P, return `n+1` per convention.

**Exercise 3 — Checking if a string is a suffix.** Implement `isSuffix(P)` (whether P sits right at the end of T) and `isSubstring(P)`. Explain why an existing substring is not necessarily a suffix; the tree must verify ending at the leaf with position `n−m` to return `isSuffix`.

**Exercise 4 — Non-overlapping LRS.** Require two occurrences of a substring to be **disjoint**. Picking the deepest internal node alone is insufficient: at each node, track minimum and maximum `suffixStart` beneath it and check separation ≥ substring length. Design and prove the search, and compare against brute force.

**Exercise 5 — Banana suffix array.** Build SA and LCP for `banana⊥`, verifying `SA=[6,5,3,1,0,4,2]` and `LCP=[0,0,1,3,0,0,2]`. Locate `"ana"` via the prefix-matching suffix interval.

**Exercise 6 — Two documents.** Given `A="abracadabra"` and `B="cadab"`, build a generalized suffix tree with two distinct terminators, label leaves with document colors, and find the longest common substring. Ensure no substring crosses the A/B boundary.

**Exercise 7 — Unicode offsets.** For `T="🙂a🙂a"`, explain why code-point starts of `"🙂a"` are `[0,2]` whereas UTF-16 code-unit starts are `[0,3]`. Write a converter from code-point positions to UTF-16 `char` indices via `offsetByCodePoints` when Java substrings are genuinely required.

**Exercise 8 — Ukkonen.** Study active point, remainder, suffix links, and open-ended edges. Compare build time/memory between naive insertion and a specialized builder on long `"aaaa..."` and random strings; verify both return identical occurrences.

**Exercise 9 — KMP or suffix tree?** A massive stream arrives continuously and a single fixed pattern must be reported as soon as it matches. Propose streaming KMP with O(m) state and explain why retaining all data for a suffix tree is unnecessary.

**Exercise 10 — Case folding.** Design a case-insensitive index for multilingual data. Analyze Unicode case transformations, effects on text length, and mapping offsets back to the original without mixing code points and code units.

## 21. Pre-Use Checklist

- Does the problem ask for **contiguous substrings**, one text or multiple texts?
- Are there **many pattern queries** justifying index build cost?
- Have character units been explicitly chosen: UTF-8 bytes, UTF-16 units, or Unicode code points?
- Do text and patterns share the same normalization / case-folding policy?
- Is the terminator guaranteed **unable to collide** with valid characters?
- Are all **`n+1` suffixes** indexed, including the terminator-only suffix?
- Do edge labels use **`[start,end)`** over one shared text array without copying long strings?
- Does every internal node have at least two distinct branches starting with distinct code points?
- On an edge split, do paths to existing leaves preserve their exact suffix text?
- Does every leaf have its own `suffixStart` and does `root→leaf` spell the actual suffix?
- Does search permit patterns to end **mid-edge**, not only at nodes?
- When collecting occurrences, does traversal cover **only the matching subtree** and exclude the terminator-only leaf for nonempty P?
- Are policies for **empty patterns** and **overlapping matches** documented?
- Have `O(k)` output cost and `O(k log k)` sorting cost been accounted for?
- Have **O(n) storage** and **O(n²) naive build** been clearly distinguished?
- If fast build is needed, have Ukkonen or suffix arrays been considered?
- For LRS, is the **deepest internal node** selected rather than a leaf?
- Is it noted that LRS need not be unique, and whether overlaps are permitted?
- For generalized trees, are distinct terminators / document IDs / local offsets used?
- If text mutates, is there a rebuild plan or proper online index?
- Have naive query oracles and brute-force LRS checks been run on random texts?
- Have `"banana"`, `"mississippi"`, all-equal characters, all-distinct characters, empty text, and emoji been tested?
- Has actual RAM usage of `HashMap`/`Node` been measured for large n?

**Conclusion:** A suffix tree realizes a powerful indexing idea: **every substring of a text is a prefix of some suffix**, so indexing all suffixes in a **path-compressed trie** supports arbitrary substring queries. Appending a unique terminator creates a dedicated leaf per suffix; representing edge labels as intervals into a shared text array preserves **O(n) node and edge counts**. Queries follow edge labels and collect leaves beneath the matched point, returning all occurrence positions including overlaps; the deepest internal node identifies a longest repeated substring. Always separate **O(n) memory structure** from **construction algorithm**: suffix-by-suffix insertion is O(n²), whereas Ukkonen can run in linear time under appropriate assumptions. In real systems, choosing among suffix tree, suffix array/LCP, suffix automaton, and FM-index depends on query types, query volume, RAM, mutability, and consistent Unicode/offset handling.
