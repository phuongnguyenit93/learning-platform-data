# Failure Links and Reporting Multiple Co-Terminating Patterns

> **Topic:** Computer Science Algorithms → **String Searching**.  
> **Objective:** Understand the **Aho–Corasick** failure-link mechanism, how to scan text using the trie and failure links, and specifically how to **report all patterns ending at the same position** via output links. Also covers counting occurrences without emitting every match, handling duplicate pattern IDs, Unicode, Java 17 testing, and complexity.

## 1. Problem Definition

Given text `T` and a list of **non-empty** patterns:

`P[0], P[1], ..., P[k−1]`.

Each pattern carries an **ID equal to its list index**. Two IDs can share identical text, such as `P[0]=he` and `P[5]=he`.

We need **every occurrence** in the form:

`(patternId, start, endExclusive)`.

The interval `[start,endExclusive)` is the matched slice of `T`, 0-based, **excluding `endExclusive`**. Thus `endExclusive−start` equals the pattern length in the same character unit.

One ending position can correspond to **multiple distinct patterns**. One pattern can also appear multiple **overlapping** times. In this lesson, when patterns have identical content under different IDs, each ID generates **its own match event**.

### 1.1. Running Example

Patterns in order:

| ID | Pattern |
|---:|---|
| 0 | `he` |
| 1 | `she` |
| 2 | `his` |
| 3 | `hers` |
| 4 | `e` |
| 5 | `he` |
| 6 | `ers` |
| 7 | `rs` |
| 8 | `s` |
| 9 | `hers` |

Text `T = "ushers"`:

```text
Index:  0 1 2 3 4 5
Text:   u s h e r s
```

Results:

```text
[1,2)  ID 8: s
[1,4)  ID 1: she
[2,4)  ID 0: he
[2,4)  ID 5: he
[3,4)  ID 4: e
[2,6)  ID 3: hers
[2,6)  ID 9: hers
[3,6)  ID 6: ers
[4,6)  ID 7: rs
[5,6)  ID 8: s
```

Total **10 match events**. Notably, `endExclusive=4` has **4 events**, and `endExclusive=6` has **5 events**.

If an algorithm prints only the **longest pattern**, only the **current terminal node**, or only **one ID** per node, it drops matches. That is the central problem of this lesson.

## 2. Trie and State Meaning

Aho–Corasick starts with a **trie**, a tree storing all **prefixes** of the patterns.

- `root` represents the empty string.
- `next[v][c]` points to the node representing `label(v)` followed by character `c`, if that trie edge exists.
- `label(v)` is the character sequence along the path from `root` to `v`.
- `depth(v)=|label(v)|`.
- `terminalIds[v]` is the **list of pattern IDs ending directly at `v`**. A terminal node can hold multiple IDs for duplicate-content patterns.

Example:

```text
(root)
  ├─ h ─ e* ─ r ─ s*
  │     └ ...
  ├─ s ─ h ─ e*
  ├─ e*
  └─ r ─ s*

* marks a terminal node for one or more IDs
```

With the 10 patterns above, node `he` stores IDs `[0,5]`; node `hers` stores IDs `[3,9]`.

A trie handles shared prefixes, yet searching with only a trie by restarting at each text position can take excessive time. **Failure links** reuse the already-scanned suffix instead of starting over.

### 2.1. Scan State Invariant

After reading a prefix of the text, the Aho–Corasick `state` node represents:

**The longest suffix of the text read so far that is also a prefix of at least one pattern.**

If the next character `c` has a trie edge from `state`, follow it. Otherwise, try shorter suffixes via failure links.

For example, after reading `she`, `state` is node `she`. Reading `'r'` next finds no trie edge `she→r`; however, suffix `he` has an edge to `her`, so the next `state` is `her`.

## 3. Failure Link: Longest Useful Suffix

For each non-root node `v`, define:

`fail[v] = the node representing the longest proper suffix of label(v) that is also a prefix present in the trie`.

A **proper suffix** cannot equal the entire string; hence `depth(fail[v]) < depth(v)`. If no such suffix exists, it points to `root`.

### 3.1. Example Links

For the running pattern set:

- `fail["she"] = "he"`.
- `fail["he"] = "e"`.
- `fail["e"] = root`.
- `fail["hers"] = "ers"`.
- `fail["ers"] = "rs"`.
- `fail["rs"] = "s"`.
- `fail["s"] = root`.

Failure chain from `hers`:

```text
hers → ers → rs → s → root
```

These nodes represent **currently matching suffixes**, not arbitrary positions.

### 3.2. Failure Link vs. Output Link

`fail[v]` can point to a **non-terminal** node. Its main role is guiding state transitions when an **edge is missing**.

Meanwhile, when reporting every co-terminating pattern, we want to jump directly among **terminal** nodes on the fail chain. For that we build `outputLink[v]`, explained in Section 5.

Do not confuse them: failure links ensure **searching can continue**, while output links ensure **no matching pattern is missed**.

### 3.3. Why Are There No Infinite Fail Loops?

Every non-root node's failure link moves to a node of strictly smaller depth. Because depth is a non-negative integer, following `fail` eventually reaches `root`. Only `root` has `fail[root]=root` by convention.

## 4. Building Failure Links with BFS

Build the entire trie first, then construct failure links.

Initialize:

- `fail[root]=root`.
- For direct children of `root`: `fail[child]=root`.
- Enqueue all direct children of `root` into the BFS queue.

When processing trie edge `u --c--> v`:

1. Start at `f=fail[u]`.
2. While `f!=root` and node `f` has no edge `c`, set `f=fail[f]`.
3. If `f` has edge `c`, set `fail[v]=next[f][c]`.
4. If even `root` lacks edge `c`, set `fail[v]=root`.

```text
buildFailures():
    queue = all direct children of root
    fail[root] = root
    fail[child of root] = root

    while queue is not empty:
        u = popFront(queue)

        for each trie edge u --c--> v:
            f = fail[u]
            while f != root and next[f][c] does not exist:
                f = fail[f]

            if next[f][c] exists:
                fail[v] = next[f][c]
            else:
                fail[v] = root

            pushBack(queue, v)
```

Using **depth-ordered BFS** is essential: when processing `v`, links of all shallower nodes used to compute `fail[v]` are already finalized.

### 4.1. Computing `fail` of `she`

`she` is the child of `sh` on character `'e'`.

Given `fail["sh"]="h"`. From `"h"` there is edge `'e'` to `"he"`, so:

`fail["she"]="he"`.

Node `"he"` is terminal, and `fail["he"]="e"` is also terminal. At the same ending point of `she`, patterns `she`, `he`, and `e` all match.

### 4.2. Computing `fail` of `hers`

Following prefixes present in the trie:

```text
fail[hers] = ers
fail[ers]  = rs
fail[rs]   = s
fail[s]    = root
```

At the end of text `ushers`, `state` is `hers`, so all IDs at `hers`, `ers`, `rs`, and `s` must be reported.

### 4.3. Do Not Insert New Patterns After Building While Keeping Old Fail Links

Adding a new pattern introduces prefixes/suffixes that can invalidate earlier nodes' failure links. The clean, correct approach is **rebuilding** the automaton whenever the dictionary changes; dynamic dictionaries need specialized structures to avoid full rebuilds.

## 5. Reporting Co-Terminating Patterns with `outputLink`

Each node `v` has:

`terminalIds[v]`: IDs of patterns whose string **exactly equals** `label(v)`.

Definition:

`outputLink[v] = the nearest terminal node along the fail chain starting from fail[v]`.

If no such terminal node exists, `outputLink[v]=root` (sentinel). Because empty patterns are disallowed in these programs, `root` is non-terminal.

During BFS when computing `fail[v]`, we immediately compute:

```text
f = fail[v]
if terminalIds[f] is non-empty:
    outputLink[v] = f
else:
    outputLink[v] = outputLink[f]
```

Since `f` is shallower than `v`, `outputLink[f]` is already computed.

### 5.1. Proper Emit Operation

After scanning each character and updating `state`:

```text
emit terminalIds[state]

v = outputLink[state]
while v != root:
    emit terminalIds[v]
    v = outputLink[v]
```

Every `outputLink` hop lands on **a terminal node containing at least one ID**, so output-reporting time is proportional to emitted matches rather than the length of a fail chain containing many non-terminal nodes.

### 5.2. Output of `she`

At `end=4`, `state` is `she`:

```text
node she : terminalIds = [1]
   ↓ outputLink
node he  : terminalIds = [0,5]
   ↓ outputLink
node e   : terminalIds = [4]
   ↓ outputLink
root     : stop
```

Results in this order: IDs **1,0,5,4**. Sharing `end=4`, their starts are `1,2,2,3` respectively.

### 5.3. Output of `hers`

At `end=6`:

```text
hers : [3,9]
  ↓
ers  : [6]
  ↓
rs   : [7]
  ↓
s    : [8]
  ↓
root
```

Results: IDs **3,9,6,7,8** — five events at a single ending point.

### 5.4. Two Alternative Approaches

**Walking the entire fail chain on emission:** starting at `state`, repeatedly set `v=fail[v]` and inspect `terminalIds` at every node. Correct, yet may inspect many **non-terminal** nodes.

**Copying all outputs from fail nodes:** during build, compute:

`outputs[v] = terminalIds[v] concatenated with outputs[fail[v]]`.

During scan, simply emit `outputs[state]`. Easy to write, yet long output lists can get **replicated across many nodes**, inflating build time and memory—quadratic in trie size in the worst case.

For large dictionaries, keeping `terminalIds` and `outputLink` is usually much more memory-efficient.

## 6. Scanning Text and Indexing Results

Start with `state=root`. For each character `c` of `T` at index `i`:

```text
while state != root AND next[state][c] does not exist:
    state = fail[state]

if next[state][c] exists:
    state = next[state][c]
else:
    state = root

endExclusive = i + 1

emit terminalIds[state]
follow outputLink chain and emit every terminalIds
```

If pattern `p` has length `len[p]`, output:

`start=endExclusive−len[p]`.

### 6.1. Execution Trace for `ushers`

| Index | Char | State After Transition | Emitted Patterns |
|---:|---|---|---|
| 0 | u | root | None |
| 1 | s | s | s: ID 8 |
| 2 | h | sh | None |
| 3 | e | she | she:1, he:0, he:5, e:4 |
| 4 | r | her | None |
| 5 | s | hers | hers:3, hers:9, ers:6, rs:7, s:8 |

Total 10 matches. Pattern ID 2 `his` **never occurs**.

`endExclusive` positions are `2,4,6`, not `1,3,5`. If an **inclusive** end is required, convert upon output: `endInclusive=endExclusive−1`.

### 6.2. Do Not Reset State After a Match

For instance `ana` occurs twice in `banana`: `[1,4)` and `[3,6)`, which **overlap**. Jumping straight back to `root` after reporting the first match would miss the second. Aho–Corasick keeps its `state` and failure links normally.

### 6.3. Do Not Infer Length from Pattern ID

One terminal node can hold multiple IDs, and duplicate-content IDs share the same length. Always look up `lengths[id]` from the original patterns to compute `start` accurately in the same index unit.

## 7. Java 17 — Aho–Corasick with Failure and Output Links

The code below is a **standalone** program:

- Trie and `next` maps use Unicode **code points**.
- Duplicate-content patterns keep **every ID**.
- Builds failure links and `outputLink` via BFS.
- Scans text and emits the current node plus all terminal suffixes.
- Match positions use `[startCp,endCp)` in **code points**.
- Empty patterns are rejected; zero patterns yield an automaton with only `root`.

Save as **`AhoCorasickOutputLinksDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class AhoCorasickOutputLinksDemo {
    static final class Node {
        final Map<Integer, Integer> next = new HashMap<>();
        final List<Integer> terminalIds = new ArrayList<>();
        int fail = 0;
        int outputLink = 0;
    }

    record Hit(int id, String pattern, int startCp, int endCp) {}

    static final class Automaton {
        final List<Node> nodes = new ArrayList<>();
        final String[] patterns;
        final int[] lengths;

        Automaton(String[] input) {
            patterns = input.clone();
            lengths = new int[patterns.length];
            nodes.add(new Node()); // Root ID 0.

            for (int id = 0; id < patterns.length; id++) {
                if (patterns[id] == null || patterns[id].isEmpty()) {
                    throw new IllegalArgumentException(
                            "Each pattern must be nonempty");
                }

                int[] codes = patterns[id].codePoints().toArray();
                lengths[id] = codes.length;
                int state = 0;
                for (int cp : codes) {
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
            buildLinks();
        }

        void buildLinks() {
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            for (int child : nodes.get(0).next.values()) {
                nodes.get(child).fail = 0;
                nodes.get(child).outputLink = 0;
                queue.addLast(child);
            }

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Map.Entry<Integer, Integer> step
                        : nodes.get(u).next.entrySet()) {
                    int cp = step.getKey();
                    int child = step.getValue();

                    int f = nodes.get(u).fail;
                    while (f != 0
                            && !nodes.get(f).next.containsKey(cp)) {
                        f = nodes.get(f).fail;
                    }
                    int target = nodes.get(f).next.getOrDefault(cp, 0);
                    nodes.get(child).fail = target;

                    nodes.get(child).outputLink =
                            !nodes.get(target).terminalIds.isEmpty()
                            ? target : nodes.get(target).outputLink;
                    queue.addLast(child);
                }
            }
        }

        void emit(List<Hit> result, int node, int endCp) {
            for (int id : nodes.get(node).terminalIds) {
                result.add(new Hit(id, patterns[id],
                        endCp - lengths[id], endCp));
            }
        }

        List<Hit> scan(String text) {
            int[] chars = text.codePoints().toArray();
            List<Hit> result = new ArrayList<>();
            int state = 0;

            for (int i = 0; i < chars.length; i++) {
                int cp = chars[i];

                while (state != 0
                        && !nodes.get(state).next.containsKey(cp)) {
                    state = nodes.get(state).fail;
                }
                state = nodes.get(state).next.getOrDefault(cp, 0);

                int endCp = i + 1;
                emit(result, state, endCp);

                for (int suffix = nodes.get(state).outputLink;
                     suffix != 0;
                     suffix = nodes.get(suffix).outputLink) {
                    emit(result, suffix, endCp);
                }
            }
            return result;
        }
    }

    static void printHit(Hit h) {
        System.out.println("[" + h.startCp() + ","
                + h.endCp() + ") #" + h.id() + " " + h.pattern());
    }

    public static void main(String[] args) {
        String[] patterns = {
            "he", "she", "his", "hers", "e",
            "he", "ers", "rs", "s", "hers"
        };
        Automaton ac = new Automaton(patterns);
        String text = "ushers";
        List<Hit> hits = ac.scan(text);

        System.out.println("Text: " + text);
        System.out.println("Code-point length: "
                + text.codePointCount(0, text.length()));
        System.out.println("Matches: " + hits.size());
        for (Hit h : hits) printHit(h);

        String unicode = "a😀a";
        Automaton emoji = new Automaton(
                new String[]{"😀", "a😀", "😀a", "a"});
        System.out.println("Unicode code points: "
                + unicode.codePointCount(0, unicode.length()));
        System.out.println("Unicode UTF-16 units: " + unicode.length());
        for (Hit h : emoji.scan(unicode)) printHit(h);

        System.out.println("Empty text matches: "
                + ac.scan("").size());
        System.out.println("Zero patterns matches: "
                + new Automaton(new String[0]).scan("ushers").size());
    }
}
```

Run:

```bash
javac -encoding UTF-8 AhoCorasickOutputLinksDemo.java
java AhoCorasickOutputLinksDemo
```

Stdout:

```text
Text: ushers
Code-point length: 6
Matches: 10
[1,2) #8 s
[1,4) #1 she
[2,4) #0 he
[2,4) #5 he
[3,4) #4 e
[2,6) #3 hers
[2,6) #9 hers
[3,6) #6 ers
[4,6) #7 rs
[5,6) #8 s
Unicode code points: 3
Unicode UTF-16 units: 4
[0,1) #3 a
[0,2) #1 a😀
[1,2) #0 😀
[1,3) #2 😀a
[2,3) #3 a
Empty text matches: 0
Zero patterns matches: 0
```

### 7.1. Is This Exact Output Order Mandatory?

No. This code emits **the current node first**, then terminal suffixes in decreasing length. At a terminal node with duplicate strings, IDs appear in **pattern insertion order**.

If a task requires sorting by `start` or `patternId`, sort the output afterward. To **verify the multiset of events**, sort `(start,end,id)` tuples so presentation order differences are not mistaken for correctness bugs.

### 7.2. Interpreting Unicode Indices

In Java, `"😀".length()==2` because emoji use two UTF-16 code units, whereas `"😀".codePointCount(0,2)==1`.

The program uses `codePoints().toArray()`, so:

`"a😀a"` has **3 code points** and **4 UTF-16 units**.

Positions `[startCp,endCp)` in the output are **code-point offsets**. Before calling `String.substring`, convert to UTF-16 offsets with:

`text.offsetByCodePoints(0, codePointOffset)`.

Never pass a code-point index directly to `substring`, or it can split a surrogate pair.

### 7.3. Why Reject Empty Patterns?

An empty pattern can be defined to match at **every boundary** between characters, i.e., `n+1` positions for an `n`-character text. That requires special handling for `root` and emitting the initial boundary before the first character.

These demo programs choose the **non-empty pattern** contract so `root` acts as a sentinel without unintended empty matches.

### 7.4. Is Unicode Normalization Needed?

Aho–Corasick compares **exact code-point sequences**. Visually identical strings can differ in Unicode representation (precomposed characters vs. base+combining mark). If case-insensitivity or canonical equivalence is desired, transform **both patterns and text** under the same rule; if lengths change, store an index map back to original text offsets.

## 8. Proving `outputLink` Reports All Valid Matches and No False Ones

### 8.1. Every Match Has a Terminal on the Failure Chain

Suppose pattern `p` ends at `end` in the text. Then `p` is a suffix of the text read so far and forms a path from `root` to a terminal node in the trie.

The `state` after reading that character is the **longest suffix** of the scanned text that is a trie prefix. Any pattern `p` matching at `end` is a suffix of that `state`. All such trie-prefix suffixes appear along the failure-link chain from `state`.

Hence `p`'s terminal node is either **`state` itself or a failure ancestor** of `state`.

### 8.2. `outputLink` Skips Exactly Non-Terminal Nodes

BFS sets `outputLink[v]` to the **nearest terminal on the failure chain**, or inherits `outputLink[fail[v]]` when `fail[v]` is non-terminal. By induction on depth, no terminal ancestor is ever skipped.

Traversing `state` and following `outputLink` therefore visits **every terminal node on the failure chain** without wasting steps on non-terminal nodes.

### 8.3. No False Matches

Each ID is stored only at the node matching that exact pattern. Whenever a node appears on `state`'s failure chain at text position `end`, its label is a **suffix of the text**, so emitting its IDs is valid.

### 8.4. No Duplicate ID Emissions at the Same `end`

Failure links strictly decrease depth, so no cycles exist. Each terminal node is visited at most once along the `outputLink` chain; each ID is added **once at its own terminal node**.

Thus a given ID is never emitted twice at the same `end`. Distinct IDs with identical text still produce **two valid separate events**.

## 9. Cost of Trie, Fail Links, and Output Reporting

Let:

- `n`: number of code points in the text.
- `L`: total code-point length of all patterns, including duplicates.
- `S`: number of trie nodes, always `S≤L+1`.
- `D`: maximum pattern length.
- `z`: total number of match events, counting multiple IDs at the same position.

**Trie construction:** O(L) expected time and O(L) space with map transitions.

**Sparse fail construction as in the demo:** each trie edge can step along multiple failure links, up to depth `D`. A simple safe bound is **O(L·D) expected time**. Do not claim this sparse `while`-fallback implementation runs in O(L) worst-case without qualification.

For a fixed alphabet of `σ` symbols, a **complete transition table** automaton can be built in O(Sσ) time and space; this eliminates fallback loops during scanning at the cost of O(Sσ) entries.

**Scanning text:** traversing a trie edge increases depth by at most 1; following `fail` decreases depth by at least 1. Total fail steps during the entire scan are **amortized O(n)**. Every `outputLink` hop lands on a node with at least one ID to emit. With expected O(1) HashMap lookup:

**Scan time including reporting all matches: O(n+z) expected.**

Memory for the sparse automaton: `O(L+k)` including IDs, nodes, failure links, and output links; storing the full result list requires an extra **O(z)**. Streaming results via a callback avoids holding `z` results in memory.

### 9.1. Why Can't O(n) Be Promised When All Matches Must Be Printed?

With patterns `a, aa, aaa, ..., a` repeated `k` times and text of `n` `'a'`s, up to Θ(nk) events can occur. Merely printing `z` events takes Ω(z) time.

When only **occurrence counts** per pattern are needed rather than all positions, we can avoid depending on `z` using the technique in the next section.

### 9.2. Map vs. Small Alphabet Array

For 26 lowercase Latin letters, `int[26]` transitions per node are very fast with worst-case O(1) lookup, at the cost of more slots for large tries.

For broad Unicode, sparse `Map<Integer,Integer>` avoids assuming `'a'..'z'`; however, HashMap lookup is **O(1) average/expected**, not a strict worst-case guarantee.

## 10. Counting Matches Only: Reverse Propagation on the Failure Tree

If only `count[id]`—the occurrence count of each pattern—is needed without individual `[start,end)` spans:

Idea:

1. For each pattern `id`, record `terminalNode[id]` as its final node in the trie.
2. After scanning each text character, increment `visits[state]++`.
3. After scanning finishes, process all non-root nodes `v` **in reverse BFS order** and add:

   `visits[fail[v]] += visits[v]`.

4. Return `count[id] = visits[terminalNode[id]]`.

### 10.1. Proving the Formula

At any ending position `end`, every matching pattern has its terminal node along the current `state`'s fail chain. Incrementing `visits[state]++` records **one visit to the current state**.

Propagating `visits` from `state` to `fail[state]`, and onward up the chain, adds one to **every suffix state** on the failure chain. Once propagation finishes, `visits` at each pattern's terminal node equals the exact number of ending positions where that pattern matched.

We must iterate in **reverse BFS order** because failure links point from deeper nodes to shallower nodes: a shallower node must pass its sum upward only after receiving all contributions from deeper nodes.

### 10.2. Duplicate IDs and Suffix Matches

ID 0=`he` and ID 5=`he` share the same terminal node, so their counts are equal. Yet there remain **two output entries**.

For `ushers`, counts by ID are:

`[1, 1, 0, 1, 1, 1, 1, 1, 2, 1]`.

Pattern `his` never appears ⇒ count 0. Pattern `s` appears at `[1,2)` and `[5,6)` ⇒ count 2.

### 10.3. Counting Complexity

After failure-link preprocessing, scanning takes O(n) expected time. Reverse BFS takes O(S); reading `k` terminal nodes takes O(k). Total:

**O(n+S+k) expected**, **independent of `z`**.

This technique excels when outputs are huge and only per-pattern-ID counts are needed.

## 11. Java 17 — Counting Occurrences via Reverse Failure Propagation

The program below is **standalone** and needs no `outputLink`. It stores `terminalNode[]` and the trie's BFS order.

Save as **`AhoCorasickFailureCountDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class AhoCorasickFailureCountDemo {
    static final class Node {
        final Map<Integer, Integer> next = new HashMap<>();
        int fail = 0;
    }

    static final class Counter {
        final List<Node> nodes = new ArrayList<>();
        final List<Integer> bfsOrder = new ArrayList<>();
        final int[] terminalNode;

        Counter(String[] patterns) {
            nodes.add(new Node());
            terminalNode = new int[patterns.length];

            for (int id = 0; id < patterns.length; id++) {
                String pattern = patterns[id];
                if (pattern == null || pattern.isEmpty()) {
                    throw new IllegalArgumentException("Empty pattern");
                }

                int state = 0;
                for (int cp : pattern.codePoints().toArray()) {
                    Integer child = nodes.get(state).next.get(cp);
                    if (child == null) {
                        child = nodes.size();
                        nodes.get(state).next.put(cp, child);
                        nodes.add(new Node());
                    }
                    state = child;
                }
                terminalNode[id] = state;
            }
            buildFailureTree();
        }

        void buildFailureTree() {
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            bfsOrder.add(0);

            for (int child : nodes.get(0).next.values()) {
                nodes.get(child).fail = 0;
                queue.addLast(child);
            }

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                bfsOrder.add(u);

                for (Map.Entry<Integer, Integer> step
                        : nodes.get(u).next.entrySet()) {
                    int cp = step.getKey();
                    int child = step.getValue();

                    int f = nodes.get(u).fail;
                    while (f != 0
                            && !nodes.get(f).next.containsKey(cp)) {
                        f = nodes.get(f).fail;
                    }
                    nodes.get(child).fail =
                            nodes.get(f).next.getOrDefault(cp, 0);
                    queue.addLast(child);
                }
            }
        }

        long[] count(String text) {
            long[] visits = new long[nodes.size()];
            int state = 0;

            for (int cp : text.codePoints().toArray()) {
                while (state != 0
                        && !nodes.get(state).next.containsKey(cp)) {
                    state = nodes.get(state).fail;
                }
                state = nodes.get(state).next.getOrDefault(cp, 0);
                visits[state]++;
            }

            for (int i = bfsOrder.size() - 1; i >= 1; i--) {
                int u = bfsOrder.get(i);
                visits[nodes.get(u).fail] += visits[u];
            }

            long[] counts = new long[terminalNode.length];
            for (int id = 0; id < counts.length; id++) {
                counts[id] = visits[terminalNode[id]];
            }
            return counts;
        }
    }

    public static void main(String[] args) {
        String[] patterns = {
            "he", "she", "his", "hers", "e",
            "he", "ers", "rs", "s", "hers"
        };
        Counter ac = new Counter(patterns);

        long[] counts = ac.count("ushers");
        System.out.println("Counts in ushers: "
                + Arrays.toString(counts));
        System.out.println("Total matches in ushers: "
                + Arrays.stream(counts).sum());
        System.out.println("Empty text counts: "
                + Arrays.toString(ac.count("")));

        Counter overlap = new Counter(
                new String[]{"a", "aa", "aaa", "aaaa", "aaaaa"});
        System.out.println("Overlapping counts in aaaaa: "
                + Arrays.toString(overlap.count("aaaaa")));

        Counter emoji = new Counter(
                new String[]{"😀", "a😀", "😀a", "a"});
        System.out.println("Unicode counts in a😀a: "
                + Arrays.toString(emoji.count("a😀a")));

        System.out.println("No patterns counts: "
                + Arrays.toString(new Counter(new String[0])
                        .count("anything")));
    }
}
```

Run:

```bash
javac -encoding UTF-8 AhoCorasickFailureCountDemo.java
java AhoCorasickFailureCountDemo
```

Stdout:

```text
Counts in ushers: [1, 1, 0, 1, 1, 1, 1, 1, 2, 1]
Total matches in ushers: 10
Empty text counts: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
Overlapping counts in aaaaa: [5, 4, 3, 2, 1]
Unicode counts in a😀a: [1, 1, 1, 2]
No patterns counts: []
```

### 11.1. Why Reverse BFS?

Propagating top-down from `root` could process `"s"` **before** `"hers"` sends its counts along `hers→ers→rs→s`, undercounting `"s"`. Reverse BFS guarantees deeper states propagate before shallower states finalize.

### 11.2. When Only Counts Are Needed, Don't Store `List<Hit>`

In the enumerating scanner, `List<Hit>` can grow to size `z`. With `Counter`, aside from the automaton and input text, only `visits[S]` and `counts[k]` are needed, avoiding allocating match objects. On inputs with dense nested matches, the memory and speed difference is huge.

## 12. Java 17 — Brute-Force Oracle Checking All Matches

To catch missed-output bugs, a simple oracle **using neither trie nor fail** directly compares every pattern against every text slice ending at `end`.

Compare Aho–Corasick against brute force over sorted `(start,end,id)` tuples; do not convert to a `Set`, which could hide duplicate-emission bugs.

The program below also demonstrates an Aho–Corasick variant that **copies fail-node outputs** instead of using `outputLink`. This is easy to check against brute force, though it can use more memory on large dictionaries.

Save as **`AhoCorasickBruteCrossCheckDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

public class AhoCorasickBruteCrossCheckDemo {
    record Hit(int start, int end, int id) {}

    static final class Node {
        final Map<Integer, Integer> next = new HashMap<>();
        final List<Integer> outputs = new ArrayList<>();
        int fail = 0;
    }

    static final class Aho {
        final List<Node> nodes = new ArrayList<>();
        final int[] lengths;

        Aho(String[] patterns) {
            nodes.add(new Node());
            lengths = new int[patterns.length];

            for (int id = 0; id < patterns.length; id++) {
                if (patterns[id] == null || patterns[id].isEmpty()) {
                    throw new IllegalArgumentException("Empty pattern");
                }

                int[] codes = patterns[id].codePoints().toArray();
                lengths[id] = codes.length;
                int state = 0;
                for (int cp : codes) {
                    Integer child = nodes.get(state).next.get(cp);
                    if (child == null) {
                        child = nodes.size();
                        nodes.get(state).next.put(cp, child);
                        nodes.add(new Node());
                    }
                    state = child;
                }
                nodes.get(state).outputs.add(id);
            }

            ArrayDeque<Integer> queue = new ArrayDeque<>();
            for (int child : nodes.get(0).next.values()) {
                nodes.get(child).fail = 0;
                queue.addLast(child);
            }

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Map.Entry<Integer, Integer> step
                        : nodes.get(u).next.entrySet()) {
                    int cp = step.getKey();
                    int child = step.getValue();
                    int f = nodes.get(u).fail;

                    while (f != 0
                            && !nodes.get(f).next.containsKey(cp)) {
                        f = nodes.get(f).fail;
                    }
                    int fallback =
                            nodes.get(f).next.getOrDefault(cp, 0);
                    nodes.get(child).fail = fallback;
                    nodes.get(child).outputs.addAll(
                            nodes.get(fallback).outputs);
                    queue.addLast(child);
                }
            }
        }

        List<Hit> scan(String text) {
            List<Hit> found = new ArrayList<>();
            int state = 0;
            int[] codes = text.codePoints().toArray();

            for (int i = 0; i < codes.length; i++) {
                int cp = codes[i];
                while (state != 0
                        && !nodes.get(state).next.containsKey(cp)) {
                    state = nodes.get(state).fail;
                }
                state = nodes.get(state).next.getOrDefault(cp, 0);

                int end = i + 1;
                for (int id : nodes.get(state).outputs) {
                    found.add(new Hit(end - lengths[id], end, id));
                }
            }
            return found;
        }
    }

    static List<Hit> brute(String[] patterns, String text) {
        int[] codes = text.codePoints().toArray();
        int[][] pats = new int[patterns.length][];
        for (int id = 0; id < patterns.length; id++) {
            pats[id] = patterns[id].codePoints().toArray();
        }

        List<Hit> matches = new ArrayList<>();
        for (int end = 1; end <= codes.length; end++) {
            for (int id = 0; id < pats.length; id++) {
                int[] p = pats[id];
                if (p.length > end) continue;

                boolean equal = true;
                for (int j = 0; j < p.length; j++) {
                    if (codes[end - p.length + j] != p[j]) {
                        equal = false;
                        break;
                    }
                }
                if (equal) {
                    matches.add(new Hit(end - p.length, end, id));
                }
            }
        }
        return matches;
    }

    static List<Hit> normalized(List<Hit> matches) {
        List<Hit> result = new ArrayList<>(matches);
        result.sort(Comparator.comparingInt(Hit::end)
                .thenComparingInt(Hit::start)
                .thenComparingInt(Hit::id));
        return result;
    }

    static void check(String[] patterns, String text) {
        List<Hit> expected = normalized(brute(patterns, text));
        List<Hit> actual = normalized(new Aho(patterns).scan(text));
        if (!expected.equals(actual)) {
            throw new IllegalStateException(
                    "Mismatch for text=" + text
                    + " expected=" + expected
                    + " actual=" + actual);
        }
    }

    static String randomWord(Random rng, int length) {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < length; i++) {
            s.append((char) ('a' + rng.nextInt(3)));
        }
        return s.toString();
    }

    public static void main(String[] args) {
        String[] patterns = {
            "he", "she", "his", "hers", "e",
            "he", "ers", "rs", "s", "hers"
        };
        check(patterns, "ushers");
        System.out.println("Sample matches: "
                + new Aho(patterns).scan("ushers").size());

        String[] emoji = {"😀", "a😀", "😀a", "a"};
        check(emoji, "a😀a");
        System.out.println("Unicode matches: "
                + new Aho(emoji).scan("a😀a").size());

        Random rng = new Random(3742026L);
        int cases = 2000;

        for (int tc = 0; tc < cases; tc++) {
            int k = rng.nextInt(7);
            String[] pats = new String[k];

            for (int id = 0; id < k; id++) {
                if (id > 0 && rng.nextInt(4) == 0) {
                    pats[id] = pats[rng.nextInt(id)];
                } else {
                    pats[id] = randomWord(rng, 1 + rng.nextInt(4));
                }
            }

            String text = randomWord(rng, rng.nextInt(16));
            check(pats, text);
        }

        System.out.println("Random cases checked: " + cases);
        System.out.println("All matches equal brute force: true");
    }
}
```

Run:

```bash
javac -encoding UTF-8 AhoCorasickBruteCrossCheckDemo.java
java AhoCorasickBruteCrossCheckDemo
```

Stdout:

```text
Sample matches: 10
Unicode matches: 5
Random cases checked: 2000
All matches equal brute force: true
```

### 12.1. Why Check Both Positions and IDs?

Comparing only match counts can mask “one missing result, one extra result” errors. The oracle must compare **every `(start,end,id)` tuple**. Sorting avoids forcing the trie's emission order to match brute force's ID loop order.

### 12.2. Why a Fixed Random Seed?

`Random(3742026L)` ensures the same test suite runs identically every time, making failures reproducible. Alphabet `a,b,c` generates heavy shared prefixes, suffixes, and overlapping matches. The generator also deliberately produces **duplicate patterns with distinct IDs**.

## 13. Streaming and Unicode

Aho–Corasick can scan a stream without holding the entire text once the automaton is built.

Maintain `state` and `processedCodePoints` across chunks:

1. Read code point `c`.
2. Advance `state` via trie/fail.
3. Increment `processedCodePoints`.
4. Emit all terminals at `state`/`outputLink`.
5. A hit for ID `p` has `end=processedCodePoints`, `start=end−lengths[p]`.

**Never reset `state` between chunks.** A pattern can start at the end of the previous chunk and finish at the start of the next.

### 13.1. Chunks Can Split a Surrogate Pair

In Java, emoji like `😀` take **two UTF-16 code units**. If a stream is split into arbitrary `String` chunks, the high surrogate can end chunk 1 while the low surrogate starts chunk 2. Calling `codePoints()` on each chunk separately fails to recombine them across the boundary.

Maintain **a pending high surrogate** or use a stateful decoder to supply valid code points to the automaton. The same rule applies when reading UTF-8 byte streams where a code point splits across read buffers.

### 13.2. Consistent Text and Pattern Normalization

If applying NFC or lowercase/casefold, apply the exact same rule to both text and patterns. When transformations change length, positions in the normalized string no longer match original text offsets; to print original offsets, keep an **index mapping**. The programs here perform exact code-point matching.

## 14. Common Mistakes and Fixes

### Mistake 1 — Storing Only a Terminal Boolean

`terminal=true` cannot represent two distinct IDs for `he`. Use `List<Integer> terminalIds`.

### Mistake 2 — Reporting Only the Current State Node

Misses suffix patterns of longer patterns: after `she`, `he` and `e` must also be emitted. Use `outputLink` or merged outputs.

### Mistake 3 — Checking Direct `fail` Once Only

After `hers`, `ers`, `rs`, `s` all apply; you cannot check `fail[hers]` once and stop.

### Mistake 4 — Assuming Every Failure Link Points to a Terminal Node

`fail` can point to non-terminal nodes; `outputLink` exists specifically to skip them when emitting results.

### Mistake 5 — Building `fail` with Arbitrary DFS

A deep node can depend on a shallower node's uncomputed `fail`. Build with depth-ordered BFS or an order respecting dependencies.

### Mistake 6 — Wrong Suffix Definition

`fail` must be a **proper suffix** that is also a trie prefix, not an arbitrary suffix.

### Mistake 7 — Root Fail Causing an Infinite Loop

Setting `fail[root]=root` requires the fallback `while` loop to stop at `root`; never loop infinitely when `root` lacks a transition.

### Mistake 8 — `outputLink` Pointing to Itself

`outputLink` must point to a **strictly shallower** terminal failure ancestor or `root` sentinel; a self-loop makes emission hang forever.

### Mistake 9 — Resetting `state` After a Match

Misses overlapping matches like `ana` in `banana`. Never reset `state` after emitting.

### Mistake 10 — Jumping to `root` Immediately on Mismatch

Backup paths can continue: from `she` on `r`, transition via `he` to `her`.

### Mistake 11 — Forgetting to Emit After Every Character

Checking terminals only at the end of the whole text drops every match ending earlier.

### Mistake 12 — Deduplicating Patterns When Per-ID Output Is Required

Two `he` patterns at IDs 0 and 5 are **two outputs** whenever matched. Do not merge them silently.

### Mistake 13 — Using `.length()` When Outputting Code-Point Indices

An emoji has length 2 Java `char`s yet 1 code point. Compute pattern length with `codePoints()` so offsets remain consistent.

### Mistake 14 — Confusing Inclusive End with Exclusive End

In `ushers`, `she` is `[1,4)` with `endExclusive=4`; do not print `[1,3)`.

### Mistake 15 — Accepting Empty Patterns Without Defining Them

An empty pattern can match at `n+1` boundaries. These demos **reject empty patterns** for clarity.

### Mistake 16 — Failing to Handle `k=0`

With zero patterns, the scanner has only `root` and returns empty results.

### Mistake 17 — Failing to Handle Empty Text

With non-empty patterns, empty text produces 0 matches and an all-zero counts array.

### Mistake 18 — Counting Only Direct Terminal Visits

When a longer state matches and patterns are suffixes, visits must be propagated up the fail chain to count accurately.

### Mistake 19 — Propagating Counts with Forward BFS

Shallower nodes propagate before receiving contributions from deeper nodes, undercounting. Use **reverse BFS**.

### Mistake 20 — Promising O(n) When Printing `z` Results

Actual complexity is O(n+z) expected during scanning with `outputLink`.

### Mistake 21 — Promising Sparse Fail Construction Is Always O(L) Worst-Case

Using `while` fallback can visit multiple failure ancestors per trie edge; a simple bound is O(L·D) expected.

### Mistake 22 — Copying Outputs at Every Node Regardless of Memory

Can duplicate many IDs across many suffix states. `outputLink` saves memory for large dictionaries.

### Mistake 23 — Mixing Byte, Char, and Code-Point Indices

UTF-8 input, Java UTF-16, and logical Unicode code points have different units. Pick one offset contract and convert properly.

### Mistake 24 — Not Preserving State Across Stream Chunks

Drops patterns crossing chunk boundaries. Keep `state` and cumulative code points across chunks.

### Mistake 25 — Ignoring Split Surrogates

Decode Unicode across stream chunks rather than treating isolated surrogate halves as two separate code points.

### Mistake 26 — Adding Patterns After Building Without Updating Fail Links

New prefixes/suffixes invalidate old failure links. Rebuild the automaton or use a dynamic structure.

### Mistake 27 — Oracle Comparing Results via a `Set`

A `Set` hides duplicate-emission bugs. Sort result lists and compare ID, `start`, `end`, and multiplicity.

### Mistake 28 — Ignoring Pattern Input Order

When output requires IDs, `terminalIds` must retain original IDs even for duplicate strings.

## 15. Testing Edge Cases

| Case | Expected |
|---|---|
| No patterns | 0 events; empty counts array |
| Empty text | 0 events for non-empty patterns |
| Pattern longer than text | 0 events |
| Duplicate text with distinct IDs | Each ID produces a separate event |
| Pattern is suffix of another | All reported at same `end` |
| Long fail chain `hers→ers→rs→s` | No terminal suffix missed |
| Text contains char outside trie | Safe fallback to `root` |
| Mismatch while suffix has transition | Follow `fail` then transition, do not reset blindly |
| Overlapping matches | All events preserved |
| Text `"aaaa"` with patterns `a,aa,aaa` | Counts `[4,3,2]` |
| Emoji `"a😀a"` | Indexed as 3 code points, not 4 |
| Duplicate `"hers"` | Both IDs at `[2,6)` |
| Counts only, no positions needed | Use reverse failure propagation |
| Huge match output | Stream/callback instead of holding `List<Hit>` |
| Chunk split mid-match | Carry `state` across chunks |
| Chunk split mid-surrogate | Decode code points before scanning |

### 15.1. Overlapping Patterns

For `T="banana"`, pattern `ana` occurs at `[1,4)` and `[3,6)`. Both share index 3; never use “find one match then jump past it” logic.

### 15.2. Nested Patterns

With patterns `a`, `aa`, `aaa` and text `aaaa`, a single end boundary can finish **three patterns**. This concise case catches bugs that report only the current terminal.

## 16. Exercises with Answers

### Exercise 1 — Fail Definition

Given node `"she"` and `"he"` in the trie, what is `fail("she")`?

**Answer:** `"he"`.

### Exercise 2 — Failure Chain

Pattern set contains `hers`, `ers`, `rs`, `s`. What is the fail chain?

**Answer:** `hers→ers→rs→s→root`.

### Exercise 3 — Co-Terminating at `end=4`

How many matches occur in `ushers` at `endExclusive=4` with the running pattern set?

**Answer:** 4 events for IDs 1, 0, 5, 4.

### Exercise 4 — Co-Terminating at `end=6`

How many matches occur at `endExclusive=6`?

**Answer:** 5 events for IDs 3, 9, 6, 7, 8.

### Exercise 5 — Total Matches

How many total ID-level match events occur across `ushers`?

**Answer:** 10.

### Exercise 6 — Must Suffixes Be Reported?

At state `she`, is printing ID 1 alone complete?

**Answer:** No; IDs 0 and 5 for `he` and ID 4 for `e` also match.

### Exercise 7 — Single Terminal Boolean?

With two identical patterns having distinct IDs, is a boolean `terminal` sufficient to report each ID?

**Answer:** No. A list of terminal IDs is needed.

### Exercise 8 — What Is `outputLink`?

**Answer:** The nearest terminal node on the fail chain after the current node, or the `root` sentinel.

### Exercise 9 — Why Does `fail` Reduce Depth?

**Answer:** `fail` represents a **proper suffix**, strictly shorter than `label(node)`.

### Exercise 10 — `she` Then `r`

When state `she` lacks edge `r` while `fail` `he` has edge `r`, where does it transition?

**Answer:** State `her`.

### Exercise 11 — Computing `start`

Pattern `she` of length 3 at `end=4` has what `start`?

**Answer:** 1.

### Exercise 12 — Pattern `e` at `end=4`

What is `start`?

**Answer:** 3.

### Exercise 13 — Count of `s`

How many times does `"s"` appear in `ushers`?

**Answer:** 2.

### Exercise 14 — Absent Pattern

What is the count of `his`?

**Answer:** 0.

### Exercise 15 — Duplicate `he`

What are the counts of ID 0 and ID 5?

**Answer:** Both equal 1, at two distinct array indices.

### Exercise 16 — Reverse BFS

Why not propagate counts top-down from `root`?

**Answer:** Shallower nodes could propagate before receiving contributions from deeper nodes, undercounting.

### Exercise 17 — Emission Complexity

Scanning `n` characters and reporting `z` events: can it always take only O(n)?

**Answer:** No. Reporting `z` events takes at least Ω(z); with `outputLink` it is O(n+z) expected.

### Exercise 18 — Counting Complexity

Once failure links are built, how long does counting all patterns via reverse propagation take?

**Answer:** O(n+S+k) expected.

### Exercise 19 — `a,aa,aaa`

Counts in `aaaa`?

**Answer:** `[4,3,2]`.

### Exercise 20 — Empty Pattern

How does the demo code handle empty patterns?

**Answer:** Rejects them to avoid ambiguity over `n+1` boundaries.

### Exercise 21 — Emoji

How many UTF-16 units and Unicode code points are in `"a😀a"`?

**Answer:** 4 UTF-16 units and 3 code points.

### Exercise 22 — `String.substring`

Can a code-point `start` be passed directly to `substring`?

**Answer:** No; convert to a UTF-16 offset via `offsetByCodePoints`.

### Exercise 23 — Output Copying

What is the drawback of copying outputs from failure parents?

**Answer:** It can replicate many IDs across many nodes, increasing time and memory.

### Exercise 24 — Stream Chunks

A pattern starts in chunk 1 and finishes in chunk 2. Should `state` be reset?

**Answer:** No; preserve `state` and processed code-point offset across chunks.

### Exercise 25 — Dictionary Updates

Does adding a new pattern after building fail links require rebuilding?

**Answer:** Usually yes, because new suffix/prefix structures alter failure links and output links.

## 17. End-of-Lesson Checklist

1. Agreed that every pattern has its own ID, even duplicate strings?
2. Chosen the index unit: byte, char, or code point?
3. Empty patterns either rejected or given an explicit convention?
4. Trie contains all patterns before failure links are built?
5. `root` and `root`'s direct children have correct fail links?
6. Fail links built via depth-ordered BFS?
7. `fail` is the longest proper suffix that is also a trie prefix?
8. On mismatch, follows `fail` instead of resetting prematurely to `root`?
9. After each character, emits `terminalIds` at `state`?
10. Emits all terminal suffixes along `outputLink`?
11. `outputLink` guaranteed to point strictly shallower?
12. Multiple IDs stored at the same terminal node?
13. Overlapping matches preserved?
14. `[start,end)` computed using lengths in the same unit as indices?
15. Tested `she→he→e` and `hers→ers→rs→s`?
16. Tested IDs of duplicate `he` and duplicate `hers`?
17. Tested empty text and empty dictionary?
18. When only counts are needed, used reverse failure propagation?
19. Distinguished O(n+z) from O(n+S+k)?
20. Accounted for fail-construction cost based on transition representation?
21. Tested Unicode emoji and code-point offsets?
22. Handled decoder splitting surrogate pairs across stream chunks?
23. Used a fixed seed for randomized oracle tests?
24. Oracle compares **every tuple** `(start, end, ID)`?
25. Avoided deduplicating into a `Set` that hides multiplicity bugs?
26. Rebuilt all fail/output links when dictionary changes?
27. For huge `z`, streamed/callback output or count-only?
28. Sorted output afterward if a specific order is required?

**Takeaway:** `fail[v]` leads to the **longest proper suffix of node `v` that is also a prefix in the trie**. `outputLink[v]` leads to the **nearest terminal node along the failure chain**. After each text character, emit terminals of the current `state` and **all terminal suffix nodes** via `outputLink`; thus multiple co-terminating patterns and duplicate-content patterns with distinct IDs are all reported. When only occurrence counts are needed, tally `visits[state]` during scanning and **propagate upward in reverse BFS order along the failure tree** to count efficiently.
