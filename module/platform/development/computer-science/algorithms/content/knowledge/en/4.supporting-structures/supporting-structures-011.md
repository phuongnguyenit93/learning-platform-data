# Tries and Prefix Indexing Structures

When looking up thousands or millions of keys by **string prefix**, scanning the entire list on every keystroke becomes expensive. For instance, a search box needs words starting with `"an"`, a command palette needs commands prefixed by `"git "`, or a router looks up hierarchical path prefixes.

A **trie (prefix tree)** stores strings by shared leading characters. A path from the root to a node represents a prefix; an end-of-word marker identifies which paths form complete stored words/keys. A trie is a **supporting structure** for search, indexing, autocomplete, and string matching algorithms.

Lesson objectives: understand the node–edge model, distinguish complete words from prefixes, implement and verify operations, evaluate memory overhead, and decide when to choose a trie versus another indexing structure.

## 1. The prefix problem and specification to agree on

Suppose the set of distinct words is `S = {"an", "anh", "ăn", "bàn"}`. For the query `"an"`:

- **Exact word lookup:** Is `"an"` in `S`? Yes.
- **Prefix existence:** Does any word in `S` start with `"an"`? Yes.
- **Prefix count:** How many distinct words start with `"an"`? **2** words: `"an"`, `"anh"`.
- **Prefix enumeration:** Return `["an", "anh"]`; results may be capped at `k` items.
- **Word deletion:** Remove `"an"` while keeping `"anh"` if `"anh"` has not been deleted.

`"a"` is a prefix of `"an"` without necessarily being a stored complete word. Conversely, **substring search** is a different problem: `"nh"` appears inside `"anh"` yet is not a prefix. A standard trie does not answer arbitrary substring queries via the same root-path mechanism.

In this lesson, each word is stored **once** with set semantics: adding an existing word returns `false` without incrementing counters. Words added or removed must be non-`null` and non-empty; an **empty prefix** is allowed when querying across all stored words. Suggestions are ordered by **ascending Unicode code point**. No automatic case folding or Unicode normalization is performed.

## 2. Trie model

A trie is built from these components:

1. **Root node** representing the empty prefix.
2. **Parent-to-child edges** labeled with a single character unit (in the Java example below, a *Unicode code point*).
3. **Terminal flag** marking whether the path from the root forms a complete stored key.
4. **Optional metadata** such as word count in the subtree, search frequency, associated values, or ranking attributes.

Simplified illustration for `"an"`, `"anh"`, `"ăn"`:

~~~text
(root)
 ├─ a
 │   └─ n [terminal "an"]
 │       └─ h [terminal "anh"]
 └─ ă [separate branch]
     └─ n [terminal "ăn"]
~~~

`"an"` and `"anh"` share the path `a → n`. Node `n` is both the terminal node for `"an"` and has child `h` for the longer word. Node `a` is merely a prefix, not a complete word unless `"a"` is explicitly added.

**Structural invariant:** every node corresponds to a unique prefix formed along its path from the root; every outgoing edge from a given parent carries a unique label. A word exists only if traversing the entire string succeeds **and** the final node has its terminal flag set.

Each node does not need slots for all 26 letters or the full Unicode range. For large alphabets, a map `edge label → child node` stores only edges that actually exist.

## 3. Core operations and result semantics

| Operation | Rule | Things to watch |
| --- | --- | --- |
| `add(word)` | Walk characters, create missing edges, mark final node | Increment counts only when the word is newly added |
| `containsWord(word)` | Walk full `word` and check terminal flag | Path existence alone is insufficient |
| `hasPrefix(prefix)` | Walk to prefix node and check if any word exists beneath it | For empty prefix, `true` iff trie is non-empty |
| `countWithPrefix(prefix)` | Read distinct word count in prefix node's subtree | Can run in `O(prefix length)` if counts are cached |
| `suggest(prefix, limit)` | Reach prefix node, traverse subtrees to collect up to `limit` words | Ordering and ranking rules must be defined |
| `remove(word)` | Clear terminal flag, update counts, prune childless non-terminal nodes | Must not delete shared prefixes belonging to other words |

**Distinguishing `containsWord` from `hasPrefix`:** in a trie holding only `"anh"`, `containsWord("an") = false` because `"an"` was never added; yet `hasPrefix("an") = true` because `"anh"` starts with `"an"`.

**Empty prefix:** under this specification, `countWithPrefix("")` returns the total number of words in the trie, and `suggest("", k)` returns up to the first `k` words in the chosen order. `hasPrefix("")` is `false` when the trie has zero words, since it asks "does at least one word have this prefix?".

## 4. Why are terminal flags and subtree counts needed?

Consider adding `"an"` and `"anh"`. Relying solely on whether path `a → n` exists cannot tell if `"an"` was added on its own. The `terminal` flag resolves this ambiguity.

To answer "how many words start with prefix `p`?" quickly, each node can store `wordCount` — **the number of distinct complete words in its subtree**. Upon adding a new word, increment `wordCount` on the root and every node along the path. When adding a duplicate, do not increment. Upon successful deletion, decrement those counters.

Example after adding `"an"`, `"anh"`, `"ăn"`:

| Node/prefix | `terminal` | `wordCount` |
| --- | --- | ---: |
| Root `""` | `false` | 3 |
| `"a"` | `false` | 2 |
| `"an"` | `true` | 2 |
| `"anh"` | `true` | 1 |
| `"ă"` | `false` | 1 |
| `"ăn"` | `true` | 1 |

After deleting `"an"`, node `"an"` must remain because `"anh"` depends on it; its `terminal` flag becomes `false` and its `wordCount` drops to `1`. Prune a branch only when its subtree holds zero words. **Never delete a path just because the deleted word is a prefix of another word.**

## 5. Java 17+ implementation using Unicode code points

The code below is **a complete runnable program**. `TreeMap<Integer, Node>` stores edges ordered by Unicode code point, yielding deterministic traversal order. `String.codePoints()` iterates by code point, preventing non-BMP characters from splitting into two UTF-16 surrogate edges on valid Unicode strings.

The implementation enforces distinct-word set semantics; it supports adding, exact lookup, prefix check/count, limited autocomplete suggestions, and safe deletion. Suggestions use a `StringBuilder` that appends edge labels and backtracks after exploring each branch.

Save as file **PrefixTrieDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public final class PrefixTrieDemo {
    private static final class Node {
        final NavigableMap<Integer, Node> children = new TreeMap<>();
        boolean terminal;
        int wordCount;
    }

    private final Node root = new Node();

    private static void requireWord(String word) {
        if (word == null || word.isEmpty()) {
            throw new IllegalArgumentException("word must be non-null and non-empty");
        }
    }

    private static void requirePrefix(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("prefix must be non-null");
        }
    }

    private Node nodeFor(String prefix) {
        Node current = root;
        for (int point : prefix.codePoints().toArray()) {
            current = current.children.get(point);
            if (current == null) {
                return null;
            }
        }
        return current;
    }

    public boolean add(String word) {
        requireWord(word);
        Node current = root;
        List<Node> path = new ArrayList<>();
        path.add(current);

        for (int point : word.codePoints().toArray()) {
            current = current.children.computeIfAbsent(point, p -> new Node());
            path.add(current);
        }

        if (current.terminal) {
            return false;
        }

        current.terminal = true;
        for (Node node : path) {
            node.wordCount++;
        }
        return true;
    }

    public boolean containsWord(String word) {
        requireWord(word);
        Node node = nodeFor(word);
        return node != null && node.terminal;
    }

    public boolean hasPrefix(String prefix) {
        requirePrefix(prefix);
        Node node = nodeFor(prefix);
        return node != null && node.wordCount > 0;
    }

    public int countWithPrefix(String prefix) {
        requirePrefix(prefix);
        Node node = nodeFor(prefix);
        return node == null ? 0 : node.wordCount;
    }

    public List<String> suggest(String prefix, int limit) {
        requirePrefix(prefix);
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be non-negative");
        }

        List<String> found = new ArrayList<>();
        if (limit == 0) {
            return found;
        }

        Node node = nodeFor(prefix);
        if (node != null) {
            collect(node, new StringBuilder(prefix), limit, found);
        }
        return found;
    }

    private static void collect(Node node, StringBuilder text, int limit,
                                List<String> found) {
        if (found.size() >= limit) {
            return;
        }
        if (node.terminal) {
            found.add(text.toString());
        }
        for (Map.Entry<Integer, Node> edge : node.children.entrySet()) {
            if (found.size() >= limit) {
                break;
            }
            int previousLength = text.length();
            text.appendCodePoint(edge.getKey());
            collect(edge.getValue(), text, limit, found);
            text.setLength(previousLength);
        }
    }

    public boolean remove(String word) {
        requireWord(word);
        int[] points = word.codePoints().toArray();
        List<Node> path = new ArrayList<>();
        Node current = root;
        path.add(current);

        for (int point : points) {
            current = current.children.get(point);
            if (current == null) {
                return false;
            }
            path.add(current);
        }
        if (!current.terminal) {
            return false;
        }

        current.terminal = false;
        for (Node node : path) {
            node.wordCount--;
        }
        for (int i = points.length - 1; i >= 0; i--) {
            if (path.get(i + 1).wordCount != 0) {
                break;
            }
            path.get(i).children.remove(points[i]);
        }
        return true;
    }

    public static void main(String[] args) {
        PrefixTrieDemo trie = new PrefixTrieDemo();

        System.out.println(trie.add("an"));
        System.out.println(trie.add("anh"));
        System.out.println(trie.add("ăn"));
        System.out.println(trie.add("an"));
        System.out.println(trie.containsWord("a"));
        System.out.println(trie.hasPrefix("a"));
        System.out.println(trie.countWithPrefix("an"));
        System.out.println(trie.suggest("a", 10));
        System.out.println(trie.suggest("an", 1));
        System.out.println(trie.remove("an"));
        System.out.println(trie.containsWord("an"));
        System.out.println(trie.hasPrefix("an"));
        System.out.println(trie.countWithPrefix("an"));
        System.out.println(trie.suggest("an", 5));
        System.out.println(trie.remove("an"));
        System.out.println(trie.hasPrefix("z"));
        System.out.println(trie.countWithPrefix(""));
    }
}
~~~

Compile and run:

~~~bash
javac PrefixTrieDemo.java
java PrefixTrieDemo
~~~

Exact output for the `main` method:

~~~text
true
true
true
false
false
true
2
[an, anh]
[an]
true
false
true
1
[anh]
false
false
2
~~~

Step-by-step explanation:

- The first three `add` calls return `true`; adding duplicate `"an"` returns `false` without incrementing counters.
- `containsWord("a")` returns `false`; `hasPrefix("a")` returns `true` because `"a"` is a prefix of stored words.
- Before removal, two words `"an"` and `"anh"` start with `"an"`; suggestions for `"a"` yield both in Unicode code-point order.
- After `remove("an")`, exact lookup for `"an"` returns `false`, while prefix `"an"` remains valid because `"anh"` is still present.
- Calling `remove("an")` a second time returns `false`; `"z"` has no matches; counting `""` returns `2` for remaining `"anh"` and `"ăn"`.

## 6. Proving operation correctness

**Search:** starting at the root, each step follows the edge matching the next code point. Since each node has at most one outgoing edge per label, a string's path is unique. If an edge is missing, no key holds that prefix. Reaching the end, `terminal` accurately reflects whether the complete key was inserted and not yet removed.

**Insertion:** walking the full string creates any missing nodes. If the final node is already `terminal`, the word already exists and counts remain untouched. Otherwise, setting `terminal = true` and incrementing `wordCount` by `1` on every node along the path accurately adds one distinct word to every ancestor subtree.

**Deletion:** proceeds only if the final node is `terminal`. Clearing `terminal` and decrementing `wordCount` by `1` along the path maintains exact subtree counts. Walking backward, any subtree with `wordCount == 0` contains no complete words and can be detached from its parent; stopping upon hitting a positive `wordCount` preserves all sibling words sharing prefixes.

**Suggestions:** depth-first traversal starting from the prefix node. Whenever encountering a `terminal` node, the accumulated string is a valid word matching the prefix. Traversing child edges in ascending label order and emitting shorter words before longer extensions produces lexicographical output **by Unicode code point**. Halting once `limit` words are collected avoids scanning the entire subtree unnecessarily.

The central invariant is **`wordCount(node)` equals the number of terminal nodes in `node`'s subtree**. As long as insertions and deletions preserve this invariant, prefix-count queries simply read `wordCount` at the target node.

## 7. Complexity: key length and edge storage structure

Let `L` be the number of code points in the word being added/removed, `P` the code points in the prefix, `d` the maximum branching factor at a node, and `N` the total nodes in the trie (including the root).

| Operation | With `O(1)` average edge lookup (e.g., `HashMap`) | With `TreeMap` in the example |
| --- | --- | --- |
| Add a new word | `O(L)` | `O(L log(d + 1))` |
| Exact word lookup | `O(L)` | `O(L log(d + 1))` |
| Check or count prefix | `O(P)` | `O(P log(d + 1))` |
| Remove a word | `O(L)` | `O(L log(d + 1))` |
| Enumerate up to `k` words | Depends on visited nodes/edges and total length of emitted words | Same, plus ordered edge map traversal overhead |

When a node has no children, writing `log(d + 1)` avoids `log 0`; for small alphabets, branching lookup is effectively constant. `TreeMap` iterates children in sorted order without re-sorting per query.

**Structural space:** `O(N)` nodes and edges, where `N` does not exceed `1` plus the total length of all distinct words; shared prefixes reduce the actual node count. `TreeMap`, `Node` objects, and map entries carry per-node overhead, so a trie typically consumes **more RAM** than storing a compact list of strings, particularly when keys share few prefixes.

**Temporary space in the Java example:** `codePoints().toArray()` allocates an array sized to the string's code-point count; `add` and `remove` also collect the path list, using `O(L)` temporary space. `nodeFor` uses `O(P)` temporary space for the code-point array. `collect` uses recursion stack depth proportional to branch depth plus memory for emitted strings. Using code-point iterators avoids temporary arrays, and an explicit stack replaces recursion when strings can be very long.

**Suggest queries are not automatically `O(P + k)`:** they still traverse branches, copy output strings, and may visit non-terminal subtrees. When top-`k` by popularity is required instead of lexicographical order, additional ranking metadata, caching, or selection algorithms are needed.

## 8. Choosing a trie or another prefix indexing structure?

| Structure | How prefix queries work | Strengths | Limitations to consider |
| --- | --- | --- | --- |
| **Character-node trie** | Follow `P` characters, then traverse subtree | Direct prefix queries, shared paths | Many nodes/maps; high memory overhead |
| **Radix tree / compact trie** | Edges store multi-character segments | Compresses single-child chains into fewer nodes | Inserts/deletes must split or merge edges |
| **Sorted list** | Binary search for start bound, then scan matching keys | Simple storage, cache-friendly sequential scan | Insert/delete shifts are costly on arrays |
| **`TreeMap` / balanced BST by key** | `tailMap(prefix)`, iterate while keys start with `prefix` | Combines sorting with range queries | Lookup depends on key count and string comparisons |
| **`HashMap` on full keys only** | Usually must scan keys unless extra index exists | Fast average exact-key lookup | No native prefix support |
| **Map every prefix to word lists** | Direct lookup of precomputed list by prefix | Fast retrieval for small/static sets | Heavy data duplication and complex updates |

**No single structure fits all workloads.** For nearly static vocabularies needing sorted enumeration, a sorted array + binary search is simple and memory-lean. For frequent updates, continuous prefix queries, and heavy prefix sharing, a trie is stronger. For massive datasets, evaluate radix/compact tries, disk-backed indices, or dedicated search engines.

**Comparator note:** when using sorted string structures for prefix queries, the comparator must be compatible with `startsWith`. Locale-aware collators can order strings differently from code-point order; in that case, range bounds and filtering logic must align with the chosen comparator.

## 9. Unicode, normalization, and practical autocomplete

In Java, `String.length()` counts **UTF-16 code units**, not always code points. Iterating `char` by `char` splits supplementary characters outside the BMP into two surrogate edges. The example uses `codePoints()` to create one edge per code point. Even so, **code points differ from user-perceived characters (grapheme clusters)**: an accented letter may be encoded either as a single precomposed code point or as a base letter plus combining mark.

Two visually identical strings can have different Unicode sequences. If an application treats them as identical words, enforce a **consistent normalization policy** (such as NFC) on add, remove, and query. For case-insensitive matching, apply locale-appropriate case folding consistently on both writes and reads; normalizing on insert but forgetting on query causes missed lookups.

Because the example uses `TreeMap<Integer, Node>`, suggestion order follows Unicode code points, **not language-specific Vietnamese alphabetical collation**. If localized sorting or frequency-based ranking is needed, separate **finding prefix candidates** from **scoring and sorting suggestions**.

Production autocomplete systems also typically add: result limits, frequency/relevance ranking, incremental updates, debouncing/caching per keystroke, and input length limits to bound time and memory.

## 10. Common mistakes when implementing a trie

1. **Confusing prefixes with complete words:** finding path `"an"` does not prove `"an"` was added; always check `terminal`.
2. **Double-counting on duplicate inserts:** failing to check `terminal` before incrementing `wordCount` corrupts prefix counts and statistics.
3. **Over-pruning on deletion:** deleting node `"an"` when removing `"an"` breaks `"anh"`; keep nodes whose subtrees still hold words.
4. **Confusing prefixes with substrings:** querying `"nh"` does not match `"anh"` in a prefix trie even though `"nh"` is a substring.
5. **Inconsistent Unicode/casing rules:** inserting NFC while querying non-normalized text, or mixing `char` indexing with code points.
6. **Assuming `HashMap` has deterministic order:** standard hash maps provide no stable output order; the example uses `TreeMap` for explicit ordering.
7. **Overlooking memory overhead:** tries with long single-child chains consume significant memory; consider radix trees or compressed tries.
8. **Unbounded enumeration:** scanning every leaf and materializing all strings wastes resources when the caller wants only a few suggestions.
9. **Equating `wordCount` with path count:** `wordCount` tracks **distinct terminal words** in the subtree, not node count or `add` call count.
10. **Ignoring recursion depth:** extremely long strings can overflow the call stack in `collect`; switch to an explicit stack when long inputs are possible.

## 11. Testing a trie against specification

| Case | Operation | Expected result |
| --- | --- | --- |
| Empty trie | `hasPrefix("")`, `countWithPrefix("")` | `false`, `0` |
| Add word & duplicate | `add("an")`, then `add("an")` | `true`, then `false` |
| Prefix not yet a word | Add only `"anh"`, query `containsWord("an")` | `false` |
| Has descendant | Add only `"anh"`, query `hasPrefix("an")` | `true` |
| Shared branch | Add `"an"` and `"anh"`, remove `"an"` | `"anh"` remains present |
| Suggestion limit | `suggest("a", 0)` | Empty list |
| Missing prefix | `suggest("xyz", 5)` | Empty list |
| Single word left | Remove all other words | Root `wordCount == 1` |
| Invalid inputs | `add("")`, `containsWord(null)`, `suggest("a", -1)` | `IllegalArgumentException` |
| Ordering | Add `"ăn"`, `"anh"`, `"an"`, call `suggest("a", 10)` | `[an, anh]` by Unicode code point |

A useful differential test maintains a `TreeSet<String>` with compatible ordering in parallel. After short sequences of adds and deletes, compare `contains` per word, count entries matching `startsWith(prefix)`, and compare suggestion lists under the same comparator. When comparing orders, remember UTF-16 `String.compareTo` can differ from code-point order on non-BMP characters; either restrict test strings to compatible ranges or use a unified code-point comparator.

You can also assert **invariants**: root `wordCount` equals the number of distinct added-minus-removed words; for every node, `wordCount` equals `(terminal ? 1 : 0)` plus the sum of children's `wordCount`; after deleting one word, all other words remain searchable.

## 12. Self-practice and extensions

**Exercise 1 — Longest prefix:** given a query string, find the length of the longest prefix with a path in the trie. Be careful: "longest prefix with a path" differs from "longest complete word that is a prefix of the query." The second requires tracking the last `terminal` node seen along the path.

**Exercise 2 — Top-`k` by frequency:** every word carries a popularity score. Extend terminal nodes to store scores and design a way to find the top-`k` highest-scoring words in a subtree. Explain whether the entire subtree must be scanned and when caching top-`k` per node pays off.

**Exercise 3 — Compressed trie (radix tree):** if path `a → b → c → d` has single children at intermediate nodes and no intermediate terminals, compress it into a single edge labeled `"abcd"`. Describe edge splitting when inserting another word sharing part of that prefix.

**Exercise 4 — Unicode policy:** decide whether to apply NFC, case sensitivity, input length caps, and collation rules. Write tests using visually identical strings with differing Unicode representations.

**Self-check questions:** If `containsWord(p)` is `false` while `hasPrefix(p)` is `true`, what does that say about the node at the end of `p`'s path? When deleting a word that is a prefix of another word, what condition permits pruning nodes? Why does trie node count depend on the **number of distinct prefixes** rather than simply the number of words?

A trie solves problems effectively whenever **the prefix is the guiding key**. Once you lock down data contracts, terminal markers, subtree counts, edge-map costs, and Unicode policy, you can build a solid prefix index and choose the right variant for each system.
