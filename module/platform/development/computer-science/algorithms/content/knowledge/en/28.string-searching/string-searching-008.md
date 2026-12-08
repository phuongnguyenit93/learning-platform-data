# Multi-Pattern Searching with Aho–Corasick

**Aho–Corasick** is an algorithm for searching **multiple string patterns simultaneously** in a single text. Rather than running a single-pattern search (such as KMP) separately for each keyword, Aho–Corasick constructs a finite-state machine (*automaton*) from the entire pattern set and then scans the text in one direction. The automaton uses three core components:

1. **Trie:** stores shared prefixes across all patterns.
2. **Failure link:** when the next character cannot extend the current trie path, transitions to the longest prefix that can still match a suffix of the text read so far.
3. **Output link:** quickly locates other patterns that also end at the current position because they are **suffixes** of a longer pattern.

Common applications include multi-keyword text search, dictionary-based content scanning, signature detection, string analysis, and matching target patterns in logs. Within **String Searching**, it is a foundational tool when the **number of patterns is large**, patterns share prefixes/suffixes, and **all occurrences**—including overlapping ones—must be detected.

This lesson implements Aho–Corasick for **non-empty patterns**, supporting duplicate patterns under distinct IDs, patterns that are suffixes of other patterns, overlapping occurrences, Unicode by **code point**, and reporting both code-point and UTF-16 positions. The Java 17+ program verifies its output against brute force across **500 random cases**.

**Objectives:** After this lesson, you will be able to build the trie, compute fail/output links via BFS, scan text with exact state transitions, emit all matches without double-counting, prove correctness, analyze complexity of the sparse implementation, and choose appropriate optimizations.

## 1. Problem Statement

Given a set or list `P=[p0,p1,...,p(k−1)]` of `k` **string patterns**, and a `text` of length `T` characters in the chosen unit. Find all pairs:

```text
(patternId, startPosition)
```

such that the text segment starting at that position **equals the entire pattern** corresponding to `patternId`.

A complete match record should specify:

- **Pattern ID:** ID by index in the input list; when two patterns have identical text but different IDs, both can be reported.
- **Start position:** inclusive start of the occurrence.
- **End position:** exclusive end (*half-open interval*).
- **Unit convention:** indices in code points, UTF-16 code units, bytes, or another standard unit; never mix units.

If a match is `[start,end)`, its length equals `end−start` in the **same measurement unit**.

### 1.1. Classic Example

Pattern list:

```text
p0 = "he"
p1 = "she"
p2 = "his"
p3 = "hers"

text = "ahishers"
```

0-based indexing:

```text
Position: 0 1 2 3 4 5 6 7
Text:     a h i s h e r s
```

Exact occurrences:

| Detection Order | Pattern ID | Pattern | Slice `[start,end)` |
| ---: | ---: | --- | --- |
| 1 | p2 | his | [1,4) |
| 2 | p1 | she | [3,6) |
| 3 | p0 | he | [4,6) |
| 4 | p3 | hers | [4,8) |

At ending position `end=6`, **both `"she"` and `"he"`** match. Checking only whether the current state terminates `"she"` while forgetting suffix patterns would **miss `"he"`**.

**Occurrences can overlap.** Never jump forward by the entire length of a matched pattern after finding one, as doing so drops valid results.

### 1.2. Why Can Searching Each Pattern Individually Be Expensive?

Direct approach: for each pattern `p`, run a single-pattern search across the whole text. Using KMP, total time is roughly:

```text
O( SUM length(pattern) + k * T + Z )
```

where `Z` is the total number of reported occurrences.

When `k` is large, the `k*T` term becomes significant. Aho–Corasick **shares the text scan across all patterns**: after preprocessing the pattern set, the text is scanned once by the automaton.

**`Z` cannot be ignored:** if `Z` true matches occur, merely listing all `Z` results requires at least Ω(Z) output time and space. For example, a text of many `'a'`s with patterns `"a"`, `"aa"`, `"aaa"`, ... generates vast numbers of overlapping occurrences.

## 2. Trie: Compressing Shared Prefixes

A **trie** is a rooted tree where each edge is labeled with one character unit (in this code, a **Unicode code point**). Every path from the root to a node represents a prefix of at least one pattern.

Insert each pattern by stepping character by character:

```text
state = root
for each character c in pattern:
    if trie[state] has no edge c:
        create a child node
    state = child(state, c)
mark state as terminal for this pattern ID
```

For the four patterns `"he"`, `"she"`, `"his"`, `"hers"`, the trie looks like:

```text
root
 ├─ h
 │   ├─ e    [p0: "he"]
 │   │   └─ r
 │   │       └─ s    [p3: "hers"]
 │   └─ i
 │       └─ s        [p2: "his"]
 └─ s
     └─ h
         └─ e        [p1: "she"]
```

Each node stores:

- `next`: Map from character/code point to child node ID.
- `fail`: ID of the node representing the longest proper suffix that also exists in the trie.
- `outputLink`: ID of the **nearest pattern-ending node** on the fail chain, or `−1` if none exists.
- `terminalIds`: list of pattern IDs that **end directly at this node**.

**A terminal node can hold multiple IDs.** For example, input `["aa","aa"]` has two duplicate patterns with IDs `p0,p1`. The trie needs only one path `"a"→"a"`, while the final node stores `terminalIds=[0,1]`.

### 2.1. Why Is a Plain Trie Not Enough?

A trie recognizes patterns from a given start position, but when scanning text and hitting a mismatch, we need to know where to fall back to **preserve the matched suffix**. Returning to `root` and advancing without checking suffixes would miss patterns starting **inside the already-scanned slice**.

Aho–Corasick adds failure links to jump between prefixes without restarting comparisons at every text position.

## 3. Failure Link: Preserving the Longest Useful Suffix

Let `label(v)` denote the character sequence along the path from `root` to node `v` in the trie. For any non-root node, `fail[v]` points to the node whose label equals the **longest proper suffix** of `label(v)` that is also a **prefix of at least one pattern**.

“Proper suffix” means a suffix **strictly shorter than the entire string**. If no non-empty suffix is a pattern prefix, `fail` points to `root` (the empty string).

For example, at node `"she"`, proper suffixes of `"she"` are:

```text
"he", "e", ""
```

Since `"he"` is also a path in the trie (and pattern `p0`), we have:

```text
fail[state("she")] = state("he")
```

Thus upon reaching the final `'e'` of `"she"`, we can also report **`"he"`** via the fail/output chain.

### 3.1. Example of Partial Matching After Failure

Suppose the text read so far leaves the automaton at the state representing `"ab"`. The next character is `'a'`, yet node `"ab"` **has no `'a'` edge**. If prefix `"a"` exists in the trie, following fail from `"ab"` leads to `"a"` (if `"a"` is the longest valid proper suffix of `"ab"`), and then checking the new character can proceed. If needed, fail steps continue down to `root`.

The key is not merely “stepping back a few characters,” but **knowing precisely which suffix of the processed text can still be a pattern prefix**.

### 3.2. Fail of Root and Its Direct Children

By convention:

```text
fail[root] = root

for each direct child v of root:
    fail[v] = root
```

For deeper nodes, we must locate the longest proper suffix existing in the trie. This is why **BFS by trie depth** is used: when processing a node, fail links of its parent and all shallower nodes are already computed.

### 3.3. Formula for Building Fail on Edge `u --c--> v`

Suppose `f=fail[u]`. Look for a continuation on character `c`:

```text
f = fail[u]

while f != root AND no trie edge (f, c):
    f = fail[f]

if trie edge (f, c) exists:
    fail[v] = trieChild(f, c)
else:
    fail[v] = root
```

The `while` loop tests prefixes representing **progressively shorter suffixes** of `label(u)` to see which can append `c`. When found, the resulting child node's label is the longest valid proper suffix of `label(v)`.

**Never set `fail[v]=fail[u]` blindly.** The transition must account for the newly appended character `c`, or suffix information is lost.

### 3.4. Why Is BFS Necessary?

Computing `fail[v]` for child `v` of `u` requires `fail[u]` (and shorter fail ancestors) to be known already. BFS processes nodes in increasing depth order, guaranteeing the parent's `fail[u]` is ready.

An arbitrary DFS computing a node's `fail` from another node not yet initialized can produce broken links. A valid alternative uses memoized recursion along dependencies, but BFS is simpler and standard.

## 4. Output Link: Never Missing Suffix Patterns

At a text position, the current state may terminate a long pattern, while **one or more nodes on its fail chain** also terminate shorter patterns.

We must report:

1. Patterns ending **directly at the current state**.
2. Patterns ending at **terminal suffixes** of that state.

Walking the entire fail chain at every position even when no matches exist wastes work. Storing `outputLink[v]` points directly to the first terminal node on `v`'s fail chain, or `−1` if none exists.

Once `fail[v]` is computed:

```text
f = fail[v]

if terminalIds[f] is not empty:
    outputLink[v] = f
else:
    outputLink[v] = outputLink[f]
```

For direct children of `root`, `outputLink=−1` because **empty patterns are disallowed**, so `root` is not terminal.

### 4.1. Why Isn't Output Link the Same as Fail Link?

A fail link points to the **longest valid trie prefix/suffix**, which **might not end any pattern**.

An output link skips **non-terminal** fail nodes, jumping straight to the **nearest suffix pattern** to emit. An automaton uses fail links for state transitions and output links for emitting matches.

Example:

```text
p0 = "a"
p1 = "ba"
p2 = "aba"

text = "aba"
```

When scanning reaches `end=3`:

- State `"aba"` terminates `p2`.
- Suffix `"ba"` terminates `p1`.
- Suffix `"a"` terminates `p0`.

All three must be reported:

```text
p2 ("aba")@[0,3)
p1 ("ba") @[1,3)
p0 ("a")  @[2,3)
```

Earlier, at `end=1`, `p0 @[0,1)` was already reported. Total **4 occurrences**.

### 4.2. Keeping Separate Terminal Lists Instead of Merging Outputs into Every Node

An alternative merges all fail outputs into `v`'s output list during preprocessing. That simplifies scanning, yet can **duplicate many pattern IDs across many nodes**, inflating memory and build time—especially with patterns like `"a"`, `"aa"`, `"aaa"`, ... sharing numerous suffixes.

In this lesson:

- `terminalIds[v]` stores only IDs ending **directly** at `v`.
- `outputLink[v]` leads to the next **terminal fail** node.
- During scanning, follow `outputLink` from `state` and emit patterns in order.

This avoids copying pattern IDs into every state. Each `outputLink` visit to a terminal node produces at least one match, charging emission work directly to `Z`, the number of reported occurrences.

## 5. Scanning Text with the Automaton

Assume the trie, fail links, and output links are built.

Initially:

```text
state = root
```

For each code point `c` in the text, from left to right:

1. If the current `state` has no edge `c`, follow `fail` until finding edge `c` or reaching `root`.
2. If edge `c` exists, move to that child; if `root` also lacks edge `c`, stay at `root`.
3. After consuming **exactly one code point** of text, emit all terminal pattern IDs at the current `state`.
4. Continue along `outputLink` to report all suffix patterns.

Pseudocode:

```text
state = root
for pos from 0 to T-1:
    c = text[pos]

    while state != root AND no trieEdge(state,c):
        state = fail[state]

    if trieEdge(state,c) exists:
        state = trieChild(state,c)
    else:
        state = root

    // end = pos+1, exclusive
    u = state
    while u != NONE:
        for patternId in terminalIds[u]:
            end = pos+1
            start = end - patternLength[patternId]
            emit(patternId, start, end)

        u = outputLink[u]
```

**Note:** do not consume `c` **on each fail step**. Following `fail` changes the **automaton state** while still processing **the same character `c`**. Only after taking a trie transition (or failing at `root`) do we advance to the next text character.

### 5.1. Why Does a Single Scan Find All Starting Positions?

The automaton `state` at position `i` summarizes the **longest suffix of `text[0..i]` that is also a prefix of some pattern**. Every pattern ending at `i` is a suffix of `text[0..i]`, so that pattern corresponds either to the **current `state`** or to a **terminal node along `state`'s fail chain**. Output links visit exactly those relevant terminal nodes.

Thus there is no need to start a fresh search at each text index; suffix progress is carried inside the state.

### 5.2. Pattern Length and Match Position

If a pattern of length `L` code points finishes right after character index `pos`, then:

```text
endCp   = pos + 1
startCp = endCp - L
```

This is the half-open range `[startCp,endCp)`. When working with Java `String` UTF-16 indices, never confuse code-point length with UTF-16 length when patterns contain non-BMP characters.

## 6. Overlapping Matches and Duplicate Patterns

### 6.1. Overlapping Patterns

Given:

```text
patterns = ["a", "aa", "aaa"]
text     = "aaaa"
```

Occurrences:

| Pattern | Matched Slices | Count |
| --- | --- | ---: |
| `"a"` | `[0,1),[1,2),[2,3),[3,4)` | 4 |
| `"aa"` | `[0,2),[1,3),[2,4)` | 3 |
| `"aaa"` | `[0,3),[1,4)` | 2 |

Total **9 matches**, even though the text has only four characters. Never jump past a matched pattern as non-overlapping search functions sometimes do.

### 6.2. Duplicate Patterns with Distinct IDs

Suppose input is:

```text
p0 = "a"
p1 = "aa"
p2 = "aaa"
p3 = "aa"

text = "aaaa"
```

`p1` and `p3` have the **same content** yet are **two distinct input pattern IDs**. When reporting by pattern ID, each occurrence of `"aa"` yields one match for `p1` **and** one match for `p3`.

Counts by ID become:

```text
p0 "a"   : 4
p1 "aa"  : 3
p2 "aaa" : 2
p3 "aa"  : 3

Total Z = 4+3+2+3 = 12
```

In the trie, duplicate patterns share one terminal node, which stores **both IDs**. If a task asks only for **distinct keyword strings**, deduplicate upfront and keep a mapping if original IDs are later needed; never silently alter output semantics.

### 6.3. Output Order in the Sample Code

The Java code below emits:

1. Results in **ascending end position**, because the text is scanned left to right.
2. At the same end position, **longer patterns first**, stepping from the deepest terminal state through `outputLink` to shorter suffixes.
3. When multiple IDs share a terminal node (duplicates), in **input ID order**.

This order is convenient for testing, **not a mandatory requirement** of every Aho–Corasick library. To sort by `start` or by `ID`, add an explicit sorting step or suitable reporter.

## 7. Unicode and Positions in Java

A Java `char` is a **UTF-16 code unit**, not always a complete Unicode character. Characters outside the BMP such as emoji `🙂` have code points requiring **two UTF-16 `char`s**.

In this lesson:

- The trie and automaton transition on **Unicode code points** (`int`), obtained via `String.codePoints()`.
- Pattern length `lengthCp` is the code-point count, not `String.length()`.
- Results report both **`startCp`/`endCp`** (code-point indices) and **`startUtf16`/`endUtf16`** (offsets usable with Java `String` slicing).
- The code uses `Character.charCount(cp)` to build a prefix table of UTF-16 offsets for the text.

### 7.1. Emoji Example

Let:

```text
smile = "🙂"
text = "a🙂a🙂"

p0 = "🙂"
p1 = "a🙂"
p2 = "🙂a"
p3 = "🙂"    // duplicate of p0 with distinct ID
```

In code points, `text` has 4 elements:

```text
Code-point positions:    0    1    2    3
Text:                    a    🙂    a    🙂

UTF-16 offsets:       0    1    3    4    6
```

Meaning of the offset table:

- Code-point index 0 starts at UTF-16 offset 0.
- First emoji starts at UTF-16 offset 1, ends at offset 3.
- Second `"a"` starts at UTF-16 offset 3.
- Last emoji starts at offset 4 and ends at offset 6.

Match `p1="a🙂"` at the start of the text has:

```text
cp range    = [0,2)
utf16 range = [0,3)
```

Computing `endUtf16=startUtf16+lengthCp=2` by mistake would **slice the emoji's surrogate pair in half**. Always map both start and end code-point offsets to UTF-16 offsets.

### 7.2. Normalization and Case Sensitivity

Aho–Corasick matches **exact character units fed into the automaton**. If case-insensitive search or Unicode normalization is required:

1. Normalize **both patterns and text** under the same rule.
2. Build the automaton on the normalized strings.
3. Match on the normalized strings.
4. To return **offsets in the original text**, build a position map from normalized positions back to original positions, since Unicode normalization/case folding can change length or code-point counts.

Never lowercase only the patterns while leaving the text untouched. Also, `String.toLowerCase(Locale.ROOT)` applies Java's Unicode lowercasing rather than full locale-independent case folding for every language and search specification.

**Word boundaries** are not implied by substring matching either. To match whole words only (skipping `"he"` inside `"the"`), add explicit word-boundary checks respecting Unicode and language rules.

### 7.3. Strings Containing Unpaired Surrogates

A Java `String` can hold unpaired surrogates; `codePoints()` handles them per API rules, though they are not valid Unicode scalar values. If a task requires valid Unicode text only, validate/normalize input in a preprocessing layer. The demo assumes valid application Unicode strings.

## 8. Building Failure Links with BFS: Step by Step

Consider a trie containing `"he"`, `"she"`, `"his"`, `"hers"`.

### 8.1. Root and Direct Children

`root` has edges `'h'` and `'s'`. Child nodes `"h"` and `"s"` both get `fail=root`. They cannot have a non-empty suffix shorter than one character that is also a pattern prefix.

### 8.2. Node `"sh"`

Node `"sh"` has parent `"s"` and edge `'h'`. From `fail("s")=root`, edge `root --'h'--> "h"` exists, so:

```text
fail("sh") = "h"
```

Thus after reading a segment ending in `"sh"`, suffix `"h"` remains useful for continuing characters.

### 8.3. Node `"she"`

From `fail("sh")="h"`, appending `'e'` follows edge `"h" --'e'--> "he"`. Hence:

```text
fail("she") = "he"
```

Because `"he"` terminates `p0`, we get:

```text
outputLink("she") = "he"
```

Upon reading `"she"` in text, we can emit `p1="she"` and then `p0="he"`.

### 8.4. Not Every Fail Node Is Terminal

If a node `v` has `fail[v]` pointing to a valid prefix that does **not** end a pattern, `outputLink[v]` skips through `outputLink[fail[v]]` to reach a deeper terminal on the suffix chain. Separating the two links lets us:

- Use `fail` for navigation when an edge is missing.
- Use `outputLink` solely to visit patterns that actually terminate.

If no terminal exists on the fail chain, `outputLink=-1` and emission stops.

### 8.5. Why Not Merge All Outputs into Terminal Nodes?

You can, yet for nested patterns `"a"`, `"aa"`, `"aaa"`, ... the number of pattern IDs copied along fail links can vastly exceed the original pattern count. Output links save **automaton memory** while still emitting every match when needed.

## 9. Proof of Correctness

### 9.1. State Invariant After Each Character

After processing text character at index `i`, `state` represents:

> **The longest suffix of `text[0..i]` that is also a prefix of at least one pattern in the trie.**

**Base case:** before reading text, `state=root` represents the empty string. The empty suffix is a prefix of every pattern.

**Inductive step:** assume `state` before reading character `c` is the longest trie-prefix suffix of the text read so far. If `state` has edge `c`, stepping along the trie appends `c` and yields the new longest trie-prefix suffix.

If edge `c` is missing, a new suffix can become a pattern prefix only if the suffix **before `c`** of the text read so far is also a pattern prefix. The fail chain enumerates candidate trie-prefix suffixes in strictly decreasing length. Finding the first node with edge `c` gives the longest possible trie-prefix suffix after appending `c`. If none has it, transition to `root`.

Thus the invariant holds after every character.

### 9.2. No False Matches

Every ID in `terminalIds[u]` is a pattern inserted along the exact trie path to `u`. Whenever `u` is the current `state` or a terminal node on `state`'s `outputLink` chain, `label(u)` is a suffix of the text read so far and equals that pattern. `start=end−lengthCp` identifies the exact slice ending at `end`. Hence every emitted hit is a true occurrence.

### 9.3. No Missed Matches

Consider any pattern `p` ending at `end`. Because `p` is a suffix of `text[0..end)` and also a trie path, `p`'s terminal node must appear among the trie-prefix suffixes of the current `state`. Either it is `state` itself (emitted via `terminalIds[state]`) or a shorter suffix on the fail chain (reached via `outputLink`). Hence every match is emitted.

### 9.4. No Duplicate Emissions for the Same ID

Every trie node has a unique depth; a fail link always leads to strictly smaller depth, so `outputLink` chains are acyclic. Each pattern ID is inserted into its terminal node once per input entry. Thus at a fixed end position, a given ID is emitted at most once. Duplicate patterns **with distinct IDs** are emitted as distinct hits — intentionally, not as accidental double-counting.

### 9.5. Correctness of BFS Fail Construction

BFS ensures that when processing edge `u --c--> v`, `fail[u]` is already correct. Any proper suffix of `label(v)=label(u)+c` that is also a pattern prefix has the form `suffix(label(u))+c`, where `suffix(label(u))` is a node on `u`'s fail chain (or `root`). Stepping from `fail[u]` backward guarantees the first node with edge `c` has the largest depth, since the fail chain is ordered by decreasing suffix length. That node is `fail[v]`.

`outputLink[v]` is computed from `fail[v]`, so by induction it points to the nearest terminal on the fail chain, or `−1`. Both link types are built accurately.

## 10. Complexity — Distinguishing Sparse and Dense Implementations

Let:

- `L`: total length of **all patterns** in code points.
- `H`: code-point length of the longest pattern.
- `K`: number of input patterns, including duplicate IDs.
- `N`: number of trie nodes, `N≤L+1`.
- `T`: text length in code points.
- `Z`: total number of emitted matches, counted per **pattern ID**.

### 10.1. Building the Trie

Each code point of each pattern traverses one trie edge, so with O(1) expected-time map lookup:

```text
Trie construction: O(L) expected time
Node/edge memory:  O(L)
Terminal IDs:      O(K)
```

If `K=0`, the trie contains only `root` and searching any text returns empty.

### 10.2. Sparse Fail/Output Link Construction in the Java Code

The code uses `HashMap<Integer,Integer>` for outgoing edges and runs a `while` loop along the fail chain when computing `fail[v]`. A **single trie edge** can take up to O(H) steps in the worst case if many suffixes are tested. Thus a **conservative and accurate upper bound for this sparse implementation** is:

```text
BFS fail/output construction:
    O(L * H) Map operations in the worst case
    O(L) link memory
```

Many sources state Aho–Corasick preprocessing is O(L×|Σ|), or O(L) for a fixed alphabet when transitions/automata are materialized appropriately. Distinguish carefully: storing a **complete transition table** at every node (or properly memoizing goto transitions) yields preprocessing linear in automaton table size at the cost of roughly O(N×|Σ|) space for the dense table.

**Do not claim the sparse HashMap implementation here always builds fail links in O(L) across all inputs**, because the per-edge fallback loop is not memoized into a complete transition table.

### 10.3. Scanning Text

Each successful trie transition increases `state` depth by at most 1; each fail step decreases depth by at least 1. Across the entire text, total fail steps due to missing edges are **amortized O(T)**, since depth stays non-negative. With O(1) expected HashMap lookup, navigation costs:

```text
O(T) expected time
```

Each `outputLink` step to a terminal node emits at least one match, so match reporting costs O(Z). Therefore:

```text
Scan + emit: O(T + Z) expected
```

This is the core payoff: instead of scanning text `K` times, we scan once with the automaton plus time proportional to actual matches.

### 10.4. Memory in the Complete Program

Automaton: `O(L+K)` for trie, links, terminal IDs, lengths, and patterns. To return `List<Hit>`, the code also allocates:

- Text code-point array: O(T).
- UTF-16 prefix offset table: O(T).
- Result list of `Z` hits: O(Z).

Total space of the **program returning `List<Hit>`** is:

```text
O(L + K + T + Z)
```

Using a callback/consumer to process each match immediately instead of accumulating all `Hit`s avoids O(Z) result memory. True streaming without holding the whole text or offset prefix table requires tracking global offsets and machine state across chunks, as discussed in Section 12.

### 10.5. When `Z` Is Large

If `text="aaaa...a"` of length `T` and `patterns=["a","aa",...,"a"*H]`, total matches equal:

```text
Z = SUM_{len=1..H} max(0,T-len+1)
```

When `H≤T`:

```text
Z = H*(T+1) - H*(H+1)/2
```

`Z` can reach Θ(T*H), even though text scanning reads only `T` code points. You cannot optimize enumerating all matches down to O(T) if the **problem requires listing all `Z` hits**. If only asking “does at least one pattern appear?”, “how many distinct pattern IDs matched?”, or total counts, collection/counting can be optimized accordingly.

## 11. Complete Java 17+ Program

File: **`AhoCorasickDemo.java`**.

Design choices:

- Uses `int` Unicode code points instead of Java `char`.
- `root` has ID `0`; remaining nodes are numbered sequentially upon trie insertion.
- Each node has a character→child Map, terminal pattern ID list, `fail`, and `outputLink`.
- Builds fail/output links via BFS using sparse maps rather than fixed alphabet tables.
- Finds all matches, returning both code-point and UTF-16 offsets.
- Duplicate-text patterns keep **distinct IDs**, never deduplicated silently.
- **Empty patterns are rejected** to avoid defining matches at every boundary; an empty pattern list is valid and returns an empty hit list.
- Empty text returns empty results for all non-empty patterns.
- Emission order: ascending end position, longer patterns first at equal `end`, duplicate IDs in input order.
- Independent brute-force test compares the **entire `Hit` list**, not just counts.

### 11.1. Standalone Code

```java
import java.util.*;
import java.util.stream.*;

public class AhoCorasickDemo {
    record Hit(
            int patternId, String pattern,
            int startCp, int endCp,
            int startUtf16, int endUtf16) {}

    static final class Node {
        final Map<Integer, Integer> next = new HashMap<>();
        final List<Integer> terminalIds = new ArrayList<>();
        int fail = 0;
        int outputLink = -1;
    }

    static final class Automaton {
        private final List<Node> nodes = new ArrayList<>();
        private final List<String> patterns;
        private final int[] lengths;

        Automaton(List<String> input) {
            Objects.requireNonNull(input, "patterns");
            for (String p : input) {
                Objects.requireNonNull(p, "pattern must not be null");
                if (p.isEmpty()) {
                    throw new IllegalArgumentException(
                            "empty pattern is not supported");
                }
            }
            patterns = List.copyOf(input);
            lengths = new int[patterns.size()];
            nodes.add(new Node()); // root = state 0

            for (int id = 0; id < patterns.size(); id++) {
                int[] units = patterns.get(id).codePoints().toArray();
                lengths[id] = units.length;
                int state = 0;
                for (int cp : units) {
                    Integer child = nodes.get(state).next.get(cp);
                    if (child == null) {
                        child = nodes.size();
                        nodes.get(state).next.put(cp, child);
                        nodes.add(new Node());
                    }
                    state = child;
                }
                nodes.get(state).terminalIds.add(id);
            }
            buildFailureLinks();
        }

        private void buildFailureLinks() {
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            // Root's immediate children have fail=root.
            for (int child : nodes.get(0).next.values()) {
                nodes.get(child).fail = 0;
                nodes.get(child).outputLink = -1;
                queue.addLast(child);
            }

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Map.Entry<Integer, Integer> edge
                        : nodes.get(u).next.entrySet()) {
                    int cp = edge.getKey();
                    int v = edge.getValue();
                    int fallback = nodes.get(u).fail;

                    while (fallback != 0
                            && !nodes.get(fallback)
                                    .next.containsKey(cp)) {
                        fallback = nodes.get(fallback).fail;
                    }

                    Integer candidate =
                            nodes.get(fallback).next.get(cp);
                    int f = candidate == null ? 0 : candidate;

                    nodes.get(v).fail = f;
                    Node suffix = nodes.get(f);
                    nodes.get(v).outputLink =
                            !suffix.terminalIds.isEmpty()
                                    ? f : suffix.outputLink;
                    queue.addLast(v);
                }
            }
        }

        int stateCount() {
            return nodes.size();
        }

        List<Hit> search(String text) {
            Objects.requireNonNull(text, "text");
            int[] cps = text.codePoints().toArray();
            int[] offset = new int[cps.length + 1];

            for (int i = 0; i < cps.length; i++) {
                offset[i + 1] = offset[i]
                        + Character.charCount(cps[i]);
            }

            List<Hit> hits = new ArrayList<>();
            int state = 0;
            for (int pos = 0; pos < cps.length; pos++) {
                int cp = cps[pos];

                while (state != 0
                        && !nodes.get(state)
                                .next.containsKey(cp)) {
                    state = nodes.get(state).fail;
                }
                Integer next = nodes.get(state).next.get(cp);
                state = next == null ? 0 : next;

                // Longest suffix first, then shorter terminal
                // suffixes through outputLink. Duplicates preserved.
                for (int u = state; u != -1;
                        u = nodes.get(u).outputLink) {
                    for (int id : nodes.get(u).terminalIds) {
                        int endCp = pos + 1;
                        int startCp = endCp - lengths[id];
                        hits.add(new Hit(
                                id, patterns.get(id),
                                startCp, endCp,
                                offset[startCp], offset[endCp]));
                    }
                }
            }
            return hits;
        }
    }

    static String shortHits(List<Hit> hits) {
        return hits.stream()
                .map(h -> "p" + h.patternId()
                        + "(" + h.pattern() + ")@["
                        + h.startCp() + "," + h.endCp() + ")")
                .toList().toString();
    }

    static String unicodeHits(List<Hit> hits) {
        return hits.stream()
                .map(h -> "p" + h.patternId()
                        + "@cp[" + h.startCp()
                        + "," + h.endCp()
                        + ")/utf16[" + h.startUtf16()
                        + "," + h.endUtf16() + ")")
                .toList().toString();
    }

    static int[] counts(List<Hit> hits, int patternCount) {
        int[] result = new int[patternCount];
        for (Hit hit : hits) {
            result[hit.patternId()]++;
        }
        return result;
    }

    // Independent brute-force oracle, including duplicate IDs.
    static List<Hit> brute(List<String> patterns, String text) {
        int[] cps = text.codePoints().toArray();
        int[] offset = new int[cps.length + 1];
        for (int i = 0; i < cps.length; i++) {
            offset[i + 1] = offset[i]
                    + Character.charCount(cps[i]);
        }

        List<Hit> result = new ArrayList<>();
        for (int end = 1; end <= cps.length; end++) {
            List<Hit> atEnd = new ArrayList<>();
            for (int id = 0; id < patterns.size(); id++) {
                int[] p = patterns.get(id).codePoints().toArray();
                int start = end - p.length;
                if (start < 0) {
                    continue;
                }

                boolean equal = true;
                for (int j = 0; j < p.length; j++) {
                    if (cps[start + j] != p[j]) {
                        equal = false;
                        break;
                    }
                }
                if (equal) {
                    atEnd.add(new Hit(
                            id, patterns.get(id),
                            start, end, offset[start], offset[end]));
                }
            }
            atEnd.sort(
                    Comparator.<Hit>comparingInt(
                            h -> h.endCp() - h.startCp())
                            .reversed()
                            .thenComparingInt(Hit::patternId));
            result.addAll(atEnd);
        }
        return result;
    }

    static void randomizedCrossCheck() {
        Random rng = new Random(20261110L);
        String alphabet = "abc";

        for (int trial = 0; trial < 500; trial++) {
            int textLength = rng.nextInt(15);
            StringBuilder text = new StringBuilder();
            for (int i = 0; i < textLength; i++) {
                text.append(alphabet.charAt(
                        rng.nextInt(alphabet.length())));
            }

            int count = rng.nextInt(7);
            List<String> patterns = new ArrayList<>();
            for (int id = 0; id < count; id++) {
                int length = 1 + rng.nextInt(5);
                StringBuilder p = new StringBuilder();
                for (int k = 0; k < length; k++) {
                    p.append(alphabet.charAt(
                            rng.nextInt(alphabet.length())));
                }
                patterns.add(p.toString());
            }

            List<Hit> actual =
                    new Automaton(patterns).search(text.toString());
            List<Hit> expected =
                    brute(patterns, text.toString());
            if (!actual.equals(expected)) {
                throw new AssertionError(
                        "trial " + trial
                        + " text=" + text
                        + " patterns=" + patterns
                        + " actual=" + actual
                        + " expected=" + expected);
            }
        }
        System.out.println(
                "Random cross-check: PASS (500 cases)");
    }

    public static void main(String[] args) {
        List<String> classicPatterns =
                List.of("he", "she", "his", "hers");
        Automaton classic = new Automaton(classicPatterns);
        System.out.println(
                "Classic states: " + classic.stateCount());
        System.out.println(
                "Classic hits: "
                        + shortHits(classic.search("ahishers")));

        List<String> overlapPatterns =
                List.of("a", "aa", "aaa", "aa");
        Automaton overlap = new Automaton(overlapPatterns);
        List<Hit> overlaps = overlap.search("aaaa");
        System.out.println(
                "Overlap hits: " + overlaps.size()
                + " counts=" + Arrays.toString(
                        counts(overlaps, overlapPatterns.size())));
        System.out.println(
                "Overlap text aaa: "
                        + shortHits(overlap.search("aaa")));

        List<String> suffixPatterns =
                List.of("a", "ba", "aba");
        System.out.println(
                "Suffix hits: "
                        + shortHits(new Automaton(suffixPatterns)
                                .search("aba")));

        String smile =
                new String(Character.toChars(0x1F642));
        List<String> unicodePatterns =
                List.of(smile, "a" + smile, smile + "a", smile);
        Automaton unicode = new Automaton(unicodePatterns);
        System.out.println(
                "Unicode hits: "
                        + unicodeHits(unicode.search(
                                "a" + smile + "a" + smile)));

        System.out.println(
                "No patterns: "
                        + new Automaton(List.of())
                                .search("abc").size());
        System.out.println(
                "Empty text: "
                        + classic.search("").size());

        try {
            new Automaton(List.of("a", ""));
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Empty pattern rejected: " + ex.getMessage());
        }

        randomizedCrossCheck();
    }
}
```

### 11.2. Compile and Run

Use **JDK 17 or later**. Save the code into the exact filename:

```bash
javac AhoCorasickDemo.java
java AhoCorasickDemo
```

**Exact stdout:**

```text
Classic states: 10
Classic hits: [p2(his)@[1,4), p1(she)@[3,6), p0(he)@[4,6), p3(hers)@[4,8)]
Overlap hits: 12 counts=[4, 3, 2, 3]
Overlap text aaa: [p0(a)@[0,1), p1(aa)@[0,2), p3(aa)@[0,2), p0(a)@[1,2), p2(aaa)@[0,3), p1(aa)@[1,3), p3(aa)@[1,3), p0(a)@[2,3)]
Suffix hits: [p0(a)@[0,1), p2(aba)@[0,3), p1(ba)@[1,3), p0(a)@[2,3)]
Unicode hits: [p1@cp[0,2)/utf16[0,3), p0@cp[1,2)/utf16[1,3), p3@cp[1,2)/utf16[1,3), p2@cp[1,3)/utf16[1,4), p1@cp[2,4)/utf16[3,6), p0@cp[3,4)/utf16[4,6), p3@cp[3,4)/utf16[4,6)]
No patterns: 0
Empty text: 0
Empty pattern rejected: empty pattern is not supported
Random cross-check: PASS (500 cases)
```

### 11.3. Explaining the Output

**Classic states: 10:** There are 10 trie nodes, including `root` and nodes corresponding to unique prefixes of `"he"`, `"she"`, `"his"`, `"hers"`. The automaton can have more nodes than patterns because a long pattern traverses many nodes.

**Classic hits:** Finds `"his"` `[1,4)`, `"she"` `[3,6)`, `"he"` `[4,6)`, and `"hers"` `[4,8)`. At `end=6`, `"she"` is reported before `"he"` because it is longer. Without `outputLink`, `"he"` could be missed here.

**Overlap hits:** For `patterns=["a","aa","aaa","aa"]`, `text="aaaa"`, there are **12 matches**, with per-ID counts `[4,3,2,3]`. Both `p1` and `p3` are `"aa"`, so each occurrence of `"aa"` emits both IDs.

**Overlap text aaa:** Printed in full to show emission order: `end=1` has `"a"`; `end=2` has both `"aa"`s then `"a"`; `end=3` has `"aaa"`, both `"aa"`s, then `"a"`. No overlapping matches are skipped.

**Suffix hits:** With `"a"`, `"ba"`, `"aba"` on `"aba"`, at `end=3` all three suffix patterns are emitted: `"aba"`, `"ba"`, `"a"`; counting `"a"` at `end=1`, total 4 hits.

**Unicode hits:** Each ID reports exact code-point and UTF-16 ranges. Emoji `🙂` takes one code point yet two UTF-16 code units. Duplicate emoji patterns `p0` and `p3` are reported separately.

**No patterns:** An empty pattern list is valid; the trie contains only `root`, and search returns 0 hits. This **differs** from an input containing **one empty-string pattern**.

**Empty text:** No position exists where a non-empty pattern can end, so 0 hits are returned.

**Empty pattern rejected:** Empty patterns are rejected intentionally. To support empty patterns, define explicitly whether they match at `T+1` text boundaries or under another rule and add dedicated logic; never mark `root` terminal blindly and scan normally.

**Random cross-check:** Uses a fixed seed to generate 500 small tests on alphabet `"abc"`, including empty texts, empty pattern lists, duplicate patterns, nested patterns, and overlapping patterns. Each test compares the **entire `Hit` list** against brute force, including ID, start/end code points, start/end UTF-16 offsets, and order. On any single failure, an `AssertionError` is thrown and `PASS` is not printed.

### 11.4. Why Keep a Raw `Node` Map Instead of a 26-Letter Array?

The code uses `Map<Integer,Integer>` to support arbitrary Unicode code points without restricting inputs to `'a'..'z'`. When inputs use only 26 lowercase ASCII letters, an `int[26]` per `Node` offers faster worst-case O(1) lookup and lower constant factors, trading `nodes × 26` memory. For a 256-byte alphabet or huge code-point spaces, a sparse trie often saves memory at nodes with few children.

**Never allocate `int[65536]` per `Node` lightly:** node counts can be huge and memory explodes. Full Unicode also has code points exceeding 65535.

## 12. Multi-Chunk Scanning and Streaming Output

Aho–Corasick suits large text streams because the automaton needs only its **current `state`** to continue. You can maintain:

- Automaton state after the previous chunk.
- Total global code points consumed.
- If UTF-16 offsets are required, total UTF-16 offset plus enough data to compute match start offsets.
- Emitted results or an immediate callback consumer.

**Never reset `state` to `root` at the start of each chunk.** If a pattern begins at the end of chunk A and ends at the start of chunk B, resetting drops the cross-boundary match.

Example:

```text
pattern = "abcd"
chunk1 = "xxab"
chunk2 = "cdyy"
```

After `chunk1`, the automaton sits at the state representing `"ab"`. Preserving this state while scanning `chunk2` detects `"abcd"` across the chunk boundary.

### 12.1. Extra State Needed for Start Offsets

If only `patternId` and end position are needed, `state` plus a global end counter suffice. For code-point start/end, `start=end−patternLength`. For **UTF-16 start offsets** in a stream without buffering the whole text, retain the UTF-16 lengths of the **last `H` code points** (or a ring buffer of `H+1` boundary positions). Having only current total UTF-16 offset and **code-point** length of the pattern is insufficient when patterns can contain surrogate pairs.

Furthermore, splitting input into Java `String` chunks can **split a surrogate pair across two chunks**. A proper streaming decoder must reassemble/track code-point decoding state across chunk boundaries instead of calling `codePoints()` independently per chunk when split surrogates can occur.

### 12.2. This Java Code Is Not a Streaming Scanner

`search(String text)` in the demo builds the code-point array and UTF-16 prefix offset table for the **entire text**, then returns `List<Hit>`. It does **not yet expose a `feed(chunk)` API**, so do not claim it runs in O(H) scanner space. Streaming is a natural extension when processing huge files, long logs, or network feeds.

## 13. Common Problem Variants

### 13.1. Reporting Only Which Patterns Appeared

If only the set of pattern IDs having at least one match is needed, storing every `Hit` is unnecessary. Mark `seen[id]` when emitting terminals and return the seen IDs. Scanning cost still depends on `outputLink` traversal; further optimizations can visit each matched pattern once, while preserving semantics for duplicate IDs.

### 13.2. Counting Occurrences Per Pattern

Incrementing `counts[id]++` whenever an ID is emitted yields occurrence counts (including overlaps). In `text="aaaa"`, `"aa"` occurs **three** times, not two. Use `long` when `T` is large and counts can exceed `int`.

When patterns are numerous with many suffix terminals, **counting** can sometimes be optimized via state visit tallies propagated along the failure tree instead of emitting every match; however, propagation order and terminal-ID mapping must be implemented properly. Do not substitute that counting trick when the task requires **listing exact start/end positions**.

### 13.3. Earliest Match Only

If only existence of any match is needed, scanning can stop as soon as any terminal or `outputLink` terminal is reached. If the **match with the smallest start position** is requested, “first match by ascending end” need not have the smallest start: a long pattern starting earlier can finish after a short pattern starting later. Define tie-breaking/priority rules and organize logic accordingly.

### 13.4. Whole-Word Matching

Aho–Corasick finds **substrings**, without checking word boundaries automatically. `"he"` can be emitted inside `"the"`. To keep whole words only, filter positions before/after the match using application word-boundary rules; if checking the character **after `end`** is required, emission may need to wait until the next character or end of text arrives.

### 13.5. Pattern Weights, Priorities, and Scoring

If each pattern carries a weight, scores can be summed on occurrences or chosen by priority. Specify **whether overlapping matches all add score**, whether repeated occurrences of one pattern count multiple times, and how duplicates behave. The automaton supplies the matches; **score aggregation logic** is a separate layer.

### 13.6. Dynamic Dictionaries

Standard Aho–Corasick builds the automaton after the pattern set is known. Adding or removing patterns can invalidate existing fail/output links; you cannot merely insert a trie edge and assume the remaining links remain valid. For frequently changing dictionaries, consider batch rebuilds, grouped automata, or specialized dynamic structures.

## 14. Comparing Aho–Corasick with Other Techniques

| Technique | Primary Task | How It Works |
| --- | --- | --- |
| **Naive matching** | One or a few tiny patterns | Direct comparison at every start position |
| **KMP** | Single pattern in a text | Uses prefix function/failure to avoid re-comparing |
| **Rabin–Karp** | Hash-based pattern search | Compares slice hashes, verifies when needed against collisions |
| **Trie** | Storing many strings and prefixes | Follows edges from root; insufficient alone for optimal scanning |
| **Aho–Corasick** | Many patterns over one text | Trie + fail + output, scans via automaton |
| **Suffix array / suffix automaton** | Many queries over one fixed text | Preprocesses the **text** instead of the pattern set |
| **Regex engine** | More flexible pattern languages | Supports repetition/alternation/constraints; algorithm varies by engine |

### 14.1. Relation to KMP

**Single-pattern** KMP uses prefix/suffix structure to know where to resume after a mismatch. Aho–Corasick generalizes that idea to **a trie containing many patterns**, with fail links moving the state to the appropriate shared prefix.

Do not equate every Aho–Corasick fail link with “stepping back one character” in KMP. They represent **different prefix states across a trie**, requiring BFS to construct cleanly.

### 14.2. When Prefer Suffix Arrays Over Aho–Corasick?

If the text is very large and **fixed**, while pattern queries arrive **later**, preprocessing the text into a suffix array, suffix automaton, or another index is often appropriate. When the **pattern set is fixed** and must scan many incoming texts or streams, building one reusable Aho–Corasick automaton is usually advantageous.

This is not an absolute rule; choice depends on position requirements, query volume, data sizes, alphabet, and resources.

## 15. Common Mistakes

1. **Building only a trie and scanning once without fail links.** Misses patterns starting mid-text after a mismatch.
2. **Setting `fail[v]=fail[parent[v]]` without checking the final edge character.** Fail must find a suffix able to extend by that character.
3. **Using arbitrary DFS before dependent fails exist.** Depth-ordered BFS directly guarantees prerequisites are ready.
4. **Setting fail of root's child to itself.** Causes infinite loops on missing edges; root's children must fail to root.
5. **Advancing the text index while following fail.** Must retry **the same character** after changing state.
6. **Accessing a null child at root on missing edge.** When root lacks the edge, state stays at root and moves to the next text character.
7. **Emitting terminals only at the current state.** Misses suffix patterns such as `"he"` after `"she"`.
8. **Walking every fail state to emit without skipping non-terminals, wasting work.** Use `outputLink` to jump directly to terminal nodes when optimizing reporting.
9. **Merging all outputs into every node regardless of space.** Nested suffix patterns can copy vast numbers of IDs.
10. **Confusing fail links and output links.** Fail links drive navigation; output links emit suffix patterns.
11. **Forgetting to emit duplicate-text patterns with distinct IDs.** When input is an ID list, all matching IDs must be emitted.
12. **Emitting the same ID twice at the same end due to merging outputs AND walking `outputLink`.** Pick one reporting strategy or deduplicate cleanly.
13. **Allowing only one terminal ID per node.** Fails to support duplicate pattern IDs.
14. **Using inclusive end in formulas written for exclusive end.** Off-by-one errors in start/end.
15. **Computing `start=end−String.length()` when scanning code points.** Non-BMP strings have UTF-16 length different from code-point length.
16. **Mixing byte, char/UTF-16, and code-point positions.** Cannot convert simply by adding a constant.
17. **Using `charAt` and assuming every `char` is a Unicode character.** Non-BMP characters use surrogate pairs.
18. **Not normalizing both patterns and text with the same rule.** Can miss matches or match inconsistently.
19. **Normalizing Unicode and returning offsets as if lengths stayed constant.** Maintain a map back to original text.
20. **Silently treating substring search as whole-word search.** Aho–Corasick does not enforce word boundaries.
21. **Skipping overlapping matches by jumping `pos` past matched length.** Wrong whenever all occurrences are required.
22. **Failing on empty text.** With non-empty patterns, return empty results cleanly without errors.
23. **Assuming an empty pattern matches once without defining positions.** Choose an explicit policy; this code rejects it.
24. **Failing on an empty pattern list.** Valid result is an empty `Hit` list.
25. **Hardcoding a 26-letter alphabet for arbitrary Unicode input.** Most code points outside `'a'..'z'` cannot be represented.
26. **Allocating a 65,536-entry array per `Node` without considering space.** Risks OOM and still misses non-BMP code points.
27. **Treating `HashMap` iteration order as the output specification.** Not guaranteed; code output order comes from text progression and `outputLink`, not HashMap BFS order.
28. **Ignoring output count `Z` in complexity.** Listing `Z` matches requires at least Ω(Z).
29. **Claiming sparse fail construction is always O(L) while ignoring the per-edge fallback loop.** Worst-case can be O(LH) without memoizing goto transitions.
30. **Confusing trie node count with pattern count.** A long pattern creates many states; node count can reach `L+1`.
31. **Counting total `Z` and calling it distinct matched patterns.** One pattern can match repeatedly, and duplicate IDs also contribute.
32. **Resetting the automaton to root per chunk in streaming.** Drops matches starting in an earlier chunk and ending in a later one.
33. **Splitting `String` chunks inside a surrogate pair and calling `codePoints` independently.** Corrupts split code points and offsets.
34. **Reading a node's `outputLink` before its suffix node's fail/output are built.** Must build in BFS order.
35. **Confusing consumed text end position with trie state ID.** State represents prefix/suffix progress, not text index.
36. **Mutating patterns after building without rebuilding links.** Automaton no longer matches the dictionary.
37. **Using a mutable object as a transition map key without stability.** Breaks state lookup.
38. **Testing only patterns without shared prefixes.** Fails to test trie compression and fail links.
39. **Testing only patterns without suffix relationships.** Fails to test `outputLink`.
40. **Testing only strings without repeated characters.** Misses overlaps, self-similar patterns, and long fail chains.
41. **Assuming matches arrive sorted by `start`.** Online scanning naturally orders by ascending `end`; ordering by `start` requires extra work.
42. **Assuming the first match by `end` also has the smallest `start`.** With varying pattern lengths, the two orders can differ.
43. **Losing the pattern ID mapping when deduplicating/normalizing.** Prevents reporting required IDs.
44. **Using `int` for huge match counts when counting only.** Prefer `long` or `BigInteger` as data sizes warrant.
45. **Skipping independent oracle testing.** Fail/output bugs frequently surface only on tricky prefix/suffix combinations.

## 16. Practice Exercises with Answers

**Exercise 1.** What problem does Aho–Corasick solve?

**Answer:** Searching simultaneously for multiple patterns in a single text, emitting all occurrences by pattern ID and position, including overlaps.

**Exercise 2.** What are the three core components of the automaton?

**Answer:** Trie, failure links, and output/terminal reporting (often with output links to jump quickly to terminal suffixes).

**Exercise 3.** In the trie, what does each node represent?

**Answer:** The label string on the path from root to that node, i.e., a prefix of at least one pattern.

**Exercise 4.** Why are fail links needed?

**Answer:** When the current state lacks an outgoing edge for character `c`, fail locates the longest suffix that is still a pattern prefix so processing can continue on **the same `c`**, avoiding missing matches starting mid-scan.

**Exercise 5.** What are `fail[root]` and `fail` of root's direct children?

**Answer:** `fail[root]=root` by convention; direct children have `fail=root`.

**Exercise 6.** Why build fail links using BFS?

**Answer:** A child's fail link depends on its parent's fail, and `outputLink` depends on the fail/outputLink of shorter suffix nodes; depth-ordered BFS ensures dependencies are already computed.

**Exercise 7.** Given patterns `"he"`, `"she"`, `"his"`, `"hers"`, why must `"he"` be emitted when `"she"` is matched?

**Answer:** `"he"` is a suffix of `"she"` and is a pattern; `fail("she")` points to `"he"`, and `outputLink` reaches that terminal.

**Exercise 8.** On text `"ahishers"`, which matches occur?

**Answer:** `"his"` `[1,4)`, `"she"` `[3,6)`, `"he"` `[4,6)`, `"hers"` `[4,8)`.

**Exercise 9.** Given `patterns=["a","ba","aba"]`, `text="aba"`. How many total matches?

**Answer:** 4: `"a"` `[0,1)`, `"aba"` `[0,3)`, `"ba"` `[1,3)`, `"a"` `[2,3)`.

**Exercise 10.** Why is checking terminals at the current state alone insufficient?

**Answer:** Shorter patterns can be suffixes of the longer state without terminating directly at that state; `outputLink` must be traversed.

**Exercise 11.** If `patterns=["a","aa","aaa"]`, `text="aaaa"`, how many total matches?

**Answer:** `4+3+2=9`.

**Exercise 12.** If a duplicate `"aa"` pattern is added and reporting is per ID, how many total matches on `"aaaa"`?

**Answer:** 12, because each of the three `"aa"` occurrences must be emitted for both distinct IDs.

**Exercise 13.** Why shouldn't you jump past the whole pattern after a match?

**Answer:** Because subsequent occurrences can overlap; e.g., `"aa"` in `"aaaa"` occurs three times at starts 0, 1, 2.

**Exercise 14.** What is `outputLink[v]`?

**Answer:** The nearest terminal node on `v`'s fail chain, or `−1` if none exists; it skips non-terminal fail nodes during reporting.

**Exercise 15.** If `fail[v]` is non-terminal, how is `outputLink[v]` computed?

**Answer:** `outputLink[v]=outputLink[fail[v]]`.

**Exercise 16.** Which length unit computes `start` in the sample code?

**Answer:** Unicode code-point count, since the automaton transitions on code points; `startCp=endCp−lengthCp`.

**Exercise 17.** In Java, how many UTF-16 `char`s does a non-BMP emoji occupy?

**Answer:** Typically 2 `char`s, yet 1 Unicode code point. Never treat `String.length()` as code-point length.

**Exercise 18.** For `text="a🙂a🙂"`, what are the UTF-16 offsets at code-point boundaries?

**Answer:** `[0,1,3,4,6]`.

**Exercise 19.** What are the code-point and UTF-16 ranges of `"a🙂"` at the start of the text?

**Answer:** `cp[0,2)`, `utf16[0,3)`.

**Exercise 20.** For case-insensitive search, is lowercasing only the patterns enough?

**Answer:** No; apply the corresponding normalization policy to both patterns and text, and map offsets back to original text if normalization changes length.

**Exercise 21.** Can one terminal node store multiple pattern IDs?

**Answer:** Yes, when inputs contain duplicate strings and distinct IDs must be preserved.

**Exercise 22.** Why don't we need to report all non-terminal fail nodes?

**Answer:** They exist only to guide state transitions and represent no complete pattern; `outputLink` skips them.

**Exercise 23.** Which structure does the Java code use for trie edges?

**Answer:** `HashMap<Integer,Integer>` mapping code points to child node IDs, supporting sparse Unicode alphabets.

**Exercise 24.** With total pattern length `L`, at most how many trie nodes are created?

**Answer:** `L+1` including root, since each inserted code point creates at most one new node.

**Exercise 25.** Why shouldn't sparse fail construction in the code be claimed to always run in O(L)?

**Answer:** Each trie edge may traverse multiple fail links when searching for a matching transition; a conservative bound is O(LH) where `H` is the maximum pattern length.

**Exercise 26.** What is the complexity of scanning text and listing all matches in terms of `T` and `Z`?

**Answer:** O(T+Z) expected with O(1) average HashMap lookup and amortized fail traversal; `Z` cannot be removed if every match must be output.

**Exercise 27.** Why can there be more than `T` results?

**Answer:** Multiple patterns/suffixes can end at the same position and matches can overlap; e.g., patterns `a,aa,aaa...` on a run of `a`s.

**Exercise 28.** If the pattern list is empty while text is non-empty, what is the result?

**Answer:** An empty `Hit` list; the trie has only `root`.

**Exercise 29.** How are empty patterns handled in the program?

**Answer:** Rejected with `IllegalArgumentException`. To support them, define match count/positions at string boundaries explicitly.

**Exercise 30.** If text is empty and all patterns are non-empty, what is the match count?

**Answer:** 0.

**Exercise 31.** When scanning multiple chunks, why not reset the automaton per chunk?

**Answer:** A pattern can start in an earlier chunk and end in a later chunk; state must carry across chunks.

**Exercise 32.** When returning global UTF-16 offsets during streaming, what needs attention?

**Answer:** Track global UTF-16 offset, keep recent code-point boundary lengths (at least covering the longest pattern), and reassemble surrogate pairs split across chunks.

**Exercise 33.** Does Aho–Corasick automatically find “whole words”?

**Answer:** No; it finds substrings. Add explicit word-boundary filtering when whole-word matches are required.

**Exercise 34.** When updating the dictionary (adding a pattern), can old fail/output links stay unchanged?

**Answer:** Never assume so; adding a pattern can alter many suffix/prefix relations. Rebuild or use a proven dynamic structure.

**Exercise 35.** When consider a suffix array instead of Aho–Corasick?

**Answer:** When the text is fixed and many queries arrive later, indexing the text may fit better; when patterns are fixed across many texts, Aho–Corasick is usually advantageous.

## 17. Summary Table and Implementation Checklist

| Item | Rule |
| --- | --- |
| Problem | Many patterns in one text |
| Foundation | Trie of shared prefixes |
| Scanned unit | Unicode code points in the Java version |
| `fail[v]` | Longest proper suffix of `label(v)` that is also a trie prefix |
| `fail[root]` | `root` by convention |
| `fail` of root's children | `root` |
| Building `fail` | Depth-ordered BFS on the trie |
| `outputLink[v]` | Nearest terminal fail node, or `−1` |
| Missing edge `c` | Follow `fail` and retry **the same `c`** |
| Present edge `c` | Advance trie edge and consume `c` once |
| Emitting matches | Current terminal + terminals along `outputLink` |
| Match range | `[endCp−lengthCp,endCp)` |
| Duplicate patterns | Keep multiple IDs at the same terminal if required |
| Overlaps | Emit every valid slice |
| Empty pattern | Rejected per program contract |
| Empty pattern list | Valid, zero matches |
| Empty text | Zero matches for non-empty patterns |
| Unicode UTF-16 | Use prefix offsets to map cp→char |
| Case/normalization | Apply to both patterns and text, map original offsets |
| Build trie | O(L) expected with Map |
| Build sparse fail | Conservative O(LH) bound in sample code |
| Scan and emit | O(T+Z) expected |
| Automaton memory | O(L+K) |
| `List<Hit>` memory | Additional O(T+Z) in demo |
| Streaming | Keep state and offsets; never reset between chunks |
| Test oracle | Brute-force all start/end pairs on small tests |

## Conclusion

**Aho–Corasick** combines a **trie** to share prefixes, **failure links** to fall back to the appropriate prefix suffix upon mismatch, and **output links** to emit all shorter patterns that are suffixes of the current state. With this automaton, the text is scanned in one forward pass, detecting multiple patterns simultaneously—including overlapping occurrences and duplicate-content patterns with distinct IDs.

The critical points when implementing it yourself are:

1. **Build fail links accurately with BFS** and retry the same character when following fail.
2. **Never miss suffix patterns**: emit terminals at the current state and all terminals along `outputLink`.
3. **Define position units clearly** (code points, UTF-16, or bytes), and handle duplicates, empty patterns, and overlaps properly.
4. **Analyze the chosen structure accurately**: the sparse Java version scans text in O(T+Z) expected time, whereas building fail links via repeated fallback has a worst-case bound depending on `H`; dense/memoized automata carry different trade-offs.

Once you grasp the invariant “state is the longest suffix of the text read so far that is also a pattern prefix,” you can systematically extend this matcher into keyword counters, signature scanners, streaming detectors, or multi-text pattern indices with verifiable correctness.
