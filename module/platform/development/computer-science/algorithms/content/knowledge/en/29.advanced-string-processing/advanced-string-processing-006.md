# Suffix Automaton and Representing Substrings

A **Suffix Automaton** (commonly written **SAM**, also known as a *suffix automaton* or *directed acyclic word graph* in substring-matching contexts) is a compact data structure for representing **all contiguous substrings** of **a fixed string**. A string s of length n can have up to `n(n+1)/2` substrings **differing by start/end position**; enumerating them directly would be prohibitively expensive. SAM groups multiple substrings into the same **equivalence state** because they share the same set of ending positions in s, and uses character-labeled edges to recognize any substring via a path from the root.

SAM is particularly useful for **Advanced String Processing** problems such as checking whether a string is a substring of s, counting distinct substrings, counting occurrences of a substring (including overlaps), finding the longest repeated substring, finding the **longest common substring** with a second string, or selecting the k-th lexicographically smallest substring.

This lesson provides the **endpos definition**, the three SAM extension cases, why a **clone state** is needed, exact worked tables, substring counting formulas, frequency and lexicographic handling, proofs, and complexity analysis. The Java 17+ section builds SAM over **Unicode code points** and includes an independent test suite across **500 random Unicode cases**.

**Most important takeaway:** A **SAM state is not synonymous with a single substring**. One state represents **multiple substrings of different lengths sharing the same set of ending positions**. A specific substring is identified by a **labeled path from the root**; that path may end at a state shared with other substrings.

## 1. Terminology: Substring, Suffix, Subsequence

Given `s="banana"`:

- **Substring (contiguous slice):** a contiguous segment of characters: `"ana"`, `"ban"`, `"nan"`, `"banana"` are substrings.
- **Suffix:** a substring ending at the end of the string: `"a"`, `"na"`, `"ana"`, `"nana"`, `"anana"`, `"banana"`, and the empty string.
- **Prefix:** a substring starting at the beginning of the string: `"b"`, `"ba"`, `"ban"`, `"bana"`, `"banan"`, `"banana"`, and the empty string.
- **Subsequence (not necessarily contiguous):** allowed to skip intermediate characters. For example, `"bnn"` can be a subsequence of `"banana"`, but is not a substring.

SAM in this lesson recognizes **contiguous substrings** and does not directly solve longest common subsequence.

With 0-based indexing and half-open intervals `[l,r)`, substring `s[l..r)` consists of characters at positions `l,l+1,...,r−1`. For `0≤l<r≤n`, there are `n(n+1)/2` nonempty pairs `(l,r)`, yet **many pairs can yield the same substring content**. For instance, `"aaaa"` has 10 nonempty positional slices, but only 4 **distinct substrings by content**: `"a"`, `"aa"`, `"aaa"`, `"aaaa"`.

**Two goals to separate:** Counting **distinct substrings** counts unique contents; counting **occurrences** counts positions of a given content. SAM supports both, using two different pieces of information.

## 2. endpos: The Core Equivalence Relation

For a nonempty substring x of s, define:

```text
endpos(x) =
  set of all indices i such that
  s[i-|x|+1 ... i] = x
```

Indices here are **inclusive ending positions** (0-based). A single x can have multiple ending positions if x occurs multiple times.

Example `s="ababa"`, positions:

```text
0 1 2 3 4
a b a b a
```

We have:

```text
endpos("a")   = {0,2,4}
endpos("b")   = {1,3}
endpos("ab")  = {1,3}
endpos("ba")  = {2,4}
endpos("aba") = {2,4}
endpos("bab") = {3}
```

Two nonempty substrings are considered **endpos-equivalent** when they share the same set of ending positions:

```text
x ~ y  <=>  endpos(x) = endpos(y)
```

In the example:

- `"b"` and `"ab"` share `endpos={1,3}`; they lie in **one class**.
- `"ba"` and `"aba"` share `endpos={2,4}`; they lie in **another class**.
- `"a"` has `endpos={0,2,4}`; its class differs from the two above.

**SAM has one state per endpos equivalence class of nonempty substrings, plus the root for the empty string.** Hence the number of states is only O(n), even though distinct substrings can be Θ(n²).

### 2.1. Why Do Substrings in the Same endpos Class Form a Contiguous Range of Lengths?

Consider two substrings x,y with the same `endpos` and `|x|<|y|`. Because they end at the exact same positions, x must be a **suffix** of y. Every suffix z of y whose length lies between `|x|` and `|y|` also has the same `endpos`: every occurrence of y gives an occurrence of z, and every occurrence of z ending at a position in `endpos(x)` must have the same longer context in the class.

Result: The substrings represented by a state v have lengths covering **every integer in a contiguous interval**:

```text
minLen(v) = len(link(v)) + 1
maxLen(v) = len(v)

Lengths(v) =
  {minLen(v), minLen(v)+1, ..., len(v)}
```

Here `len(v)` is the length of the **longest** substring in the class, and `link(v)` is the state of the class containing the longest proper suffix **outside** class v.

This is why the distinct-substring counting formula becomes simple: each state `v≠root` contributes exactly `len(v)-len(link(v))` substring contents.

### 2.2. Suffix Link Invariant

For every `v≠root`:

```text
0 <= len(link(v)) < len(v)
```

Following suffix links always **decreases length**, so the suffix-link structure forms a tree rooted at `root` (viewing each state as having an edge to its link). Suffix link edges are **distinct** from character transition edges: the former govern suffix/endpos-class relationships, while the latter recognize substrings by reading characters.

## 3. What Do States and Edges Store?

A common SAM implementation uses the fields:

| Field | Meaning |
| --- | --- |
| `next[c]` | Next state when appending character/code point c |
| `len` | Maximum length of a substring in the class |
| `link` | State of the longest proper suffix outside the class |
| `firstPos` | One ending position of the longest substring belonging to the state |
| `occ` | Occurrence count, after propagating through suffix links |
| `clone` | Marks a cloned state created when splitting a class |

Root has ID 0, `len=0`, and `link=-1`. In the sample code, positions are measured in Unicode code points, not bytes or UTF-16 `char`s.

### 3.1. What Does a Transition Mean?

If walking a sequence of characters x from the root succeeds for all transitions, x is a substring of s. The path is uniquely determined by the characters because each state has **at most one transition per specific character**.

For example, in `SAM("ababa")`:

```text
root --a--> ... --b--> ... --a--> ...
```

a path reading `"aba"` exists because `"aba"` is a substring. However, `"aa"` does not occur in `"ababa"`, so a transition is missing when reading `"aa"`.

**Not every path from the root maps to a distinct state.** Two paths with different labels can end at the **same state** and share the same `endpos`, such as `"b"` and `"ab"` in `"ababa"`. Therefore, you must not treat **number of states minus 1** as the number of distinct substrings.

### 3.2. The Transition Graph Is Acyclic

Traversing a character-labeled edge from state u to v appends a character to the substring read so far. In a standard SAM, `len(v)>len(u)` for every such transition. Hence the transition graph is a **directed acyclic graph (DAG)** ordered by length, though not necessarily a tree.

Consequences:

- Path counts can be computed via dynamic programming on the DAG.
- The k-th lexicographic substring can be found using path counts after each edge.
- States can be processed in increasing or decreasing order of `len` via counting sort.

### 3.3. firstPos Differs from “Chronologically Earliest Occurrence”

A state v may store `firstPos` as an ending position available when constructing the automaton. It is **a valid representative**, not necessarily the **earliest position in the text**.

To recover the longest substring of v from s:

```text
start = firstPos[v] - len[v] + 1
endExclusive = firstPos[v] + 1
```

with indices measured in the same code point units. When cloning q, copying `firstPos` of q still yields a valid representative slice of the new length, since the clone represents shorter suffixes of q's long string.

## 4. Building SAM Online by Appending One Character at a Time

SAM can be built by scanning s left to right, appending one new character to the end of the processed prefix at each step. Let `last` be the state representing **the entire current prefix**.

When appending character c at position i:

1. Create a new state `cur` with `len[cur]=len[last]+1`, `firstPos=i`, and `occ[cur]=1` (a new prefix ends at i).
2. From `p=last`, follow suffix links backward. For states p lacking a transition on c, add `p --c--> cur`.
3. If `p=−1` (past root) is reached, set `link[cur]=root`.
4. If an existing transition `p --c--> q` is encountered, check lengths.
5. If `len[p]+1=len[q]`, set `link[cur]=q`.
6. If `len[p]+1<len[q]`, create a **clone** to split an equivalence class.
7. Finally, `last=cur`.

### 4.1. Case A: Traversing All Suffix Links Without Seeing Edge c

If every state along `last`'s suffix-link chain lacks edge c, no proper suffix ending in c existed previously. Transitions are added to `cur`; the longest proper suffix outside the new class is the empty string. Set:

```text
link[cur] = root
```

This is the simple case, e.g., when character c has never appeared appropriately in any prior prefix.

### 4.2. Case B: Edge p --c--> q Exists and Lengths Are Adjacent

If:

```text
len[p] + 1 == len[q]
```

then q already has its maximum length equal to the substring length created by appending c from class p. No `endpos` class split is needed. Simply set:

```text
link[cur] = q
```

Newly added transitions from states lacking c still point to `cur`; `link[cur]` points to q to represent the proper suffix.

### 4.3. Case C: Creating a Clone

If edge `p --c--> q` already exists, yet:

```text
len[p] + 1 < len[q]
```

then q groups substrings that, after appending the new character, **no longer share the same `endpos` relation** as before. We cannot point `link[cur]=q` directly, because `len[q]` exceeds the target proper suffix length.

Create state `clone`:

```text
len[clone]      = len[p] + 1
next[clone]     = copy(next[q])
link[clone]     = old link[q]
firstPos[clone] = firstPos[q]
occ[clone]      = 0
```

**A clone does not represent a new prefix ending at insertion time**, so initially `occ=0`. This is a very common bug when implementing occurrence counting.

Next:

- Follow suffix links backward from p.
- While transition c points to q, redirect it to `clone`.
- Set `link[q]=clone` and `link[cur]=clone`.

Now `clone` represents the shorter part of the class, while q represents the longer part. Copying q's other transitions to `clone` preserves existing substrings.

**Cloning is not always needed.** Cloning is required only when an existing transition satisfies `len[q]>len[p]+1`. Cloning unconditionally can corrupt state counts/links or cause unnecessary bloat.

### 4.4. An Intuitive Picture

Before cloning, state q may represent several substrings sharing `endpos` in the prefix built so far. Upon appending a character, the shorter substrings in class q gain a new ending position, whereas the longer ones do not. **The `endpos` set splits into two groups.**

Cloning creates a separate class for the shorter group; q keeps the longer group. Suffix links point to `clone` to reflect the updated suffix relation accurately. The `endpos` invariant is preserved after every character.

## 5. Essential Example: Why Does "abb" Require a Clone?

Build SAM incrementally for `s="a"`, then `"ab"`, then `"abb"`.

After `"ab"`, there is a state q representing `"ab"`, and the path `root→"b"` also leads to q: at that point `"ab"` and `"b"` share `endpos={1}`, so they belong to the same class.

When appending the final `'b'`:

```text
text = "abb"

endpos("ab") = {1}
endpos("b")  = {1,2}
```

The two substrings are no longer equivalent! We must **clone q** to give `"b"` its own class.

In the standard implementation, the final states are:

| ID | len | link | Length range [min,max] | occ | Clone? |
| ---: | ---: | ---: | --- | ---: | --- |
| 0 | 0 | −1 | root (empty string) | 3* | No |
| 1 | 1 | 0 | [1,1] | 1 | No |
| 2 | 2 | 4 | [2,2] | 1 | No |
| 3 | 3 | 4 | [2,3] | 1 | No |
| 4 | 1 | 0 | [1,1] | 2 | **Yes** |

(*`occ` of root in the code's propagation equals the number of nonempty prefix endings, equal to n; do not use it as the occurrence count of the empty substring.*)

Substrings partitioned by state:

```text
State 1: "a"
State 2: "ab"
State 3: "bb", "abb"
State 4: "b"

Total 1+1+2+1 = 5 distinct substrings.
```

Which matches the set:

```text
{"a", "b", "ab", "bb", "abb"}
```

An important observation: **state 3** holds both `"bb"` and `"abb"`, because both end at position 2 and share `endpos={2}`. Not every state corresponds to a single label string.

### 5.1. Transitions After Cloning

Following the insertion procedure in the Java code:

```text
root --a--> state 1
root --b--> state 4  (clone)

state 1 --b--> state 2
state 2 --b--> state 3
state 4 --b--> state 3

link[state 2] = state 4
link[state 3] = state 4
link[state 4] = root
```

Edge `root --b--> clone` recognizes substring `"b"` at both positions. `"ab"` still follows `root --a-->1 --b-->2` intact. Both `"bb"` and `"abb"` lead to state 3, directly illustrating **multiple substrings landing on one state**.

### 5.2. Why a Clone Cannot Start with occ=1

When appending `'b'` at position 2, we create **only one new prefix**: `"abb"` ending at 2. State `cur=3` receives `occ=1`. Clone state 4 is merely a node created to split the equivalence class, not a newly added prefix; setting `occ[clone]=1` immediately would, after suffix-link accumulation, **count a non-existent extra occurrence**.

Correct rule: **`cur=1, clone=0`**, then propagate contributions from prefix states along suffix links. Consequently `"b"` gets `occ=2`, matching reality.

## 6. Counting Distinct Substrings

For each state `v≠root`, substring lengths in class v are:

```text
len(link[v])+1, len(link[v])+2, ..., len[v]
```

The count of lengths is:

```text
contribution(v) = len[v] - len[link[v]]
```

Because each length in a class yields exactly one substring, and every nonempty substring belongs to one class, we obtain:

```text
DISTINCT(s) =
    SUM_{v != root} (len[v] - len[link[v]])
```

Simply iterate once over all states after building SAM, in O(numberOfStates)=O(n).

### 6.1. Example "ababa"

The states of `SAM("ababa")` require no clones; in a standard construction order:

| State | len | link | Length range | Substrings contributed | Substrings in class |
| ---: | ---: | ---: | --- | ---: | --- |
| 0 | 0 | −1 | root | 0 | Empty string |
| 1 | 1 | 0 | [1,1] | 1 | a |
| 2 | 2 | 0 | [1,2] | 2 | b, ab |
| 3 | 3 | 1 | [2,3] | 2 | ba, aba |
| 4 | 4 | 2 | [3,4] | 2 | bab, abab |
| 5 | 5 | 3 | [4,5] | 2 | baba, ababa |

Total:

```text
1 + 2 + 2 + 2 + 2 = 9
```

Distinct substring set, in lexicographic order by code points:

```text
a
ab
aba
abab
ababa
b
ba
bab
baba
```

There are **9 distinct substrings**, even though positional slices total `5×6/2=15`.

### 6.2. Example "banana"

For `s="banana"` (6 code points):

```text
number of SAM states = 10
number of distinct nonempty substrings = 15
occ("ana") = 2
```

The 15 distinct substrings grouped by starting character:

```text
Starting with b:
    b, ba, ban, bana, banan, banana         (6)

Starting with a:
    a, an, ana, anan, anana                  (5)

Starting with n:
    n, na, nan, nana                         (4)

Total = 6+5+4 = 15
```

Note that substrings are counted **by content**, not multiplied by repeated positions. `"ana"` occurs at `[1,4)` and `[3,6)`, yet contributes **one** distinct substring.

### 6.3. Use long, Not int, for Counts

There are at most `n(n+1)/2` distinct substrings. For sufficiently long strings, this exceeds `int`; in Java, use `long`. If strings were ever massive enough to exceed `long`, `BigInteger` would be needed, though `String`/array length limits and RAM already cap n within `int`.

For empty `s`, SAM has only the root and the **nonempty** substring count is 0.

## 7. Checking Substring Existence

A simple membership check:

```text
contains(pattern):
    state = root
    for each character c of pattern:
        if next[state][c] does not exist:
            return false
        state = next[state][c]
    return true
```

Reason: every path from the root represents a substring of s, and every substring has a corresponding path. You do not follow suffix links when querying a **given pattern**: simply follow transitions from the root.

Time:

```text
O(|pattern|)
```

measured in characters/code points, assuming O(1) average Map lookup.

**Example `s="ababa"`:**

```text
contains("aba")   = true
contains("bab")   = true
contains("aa")    = false
contains("abc")   = false
contains("")      = true   (empty substring convention)
```

The Java code intentionally defines `contains("")=true` by mathematical convention: the empty string is a substring of every string, including the empty string.

**Do not interpret the ending state as a single text position.** SAM merges multiple occurrences; membership only answers yes/no, not all positions.

## 8. Counting Substring Occurrences

Distinguish two things:

- During SAM construction, a new state `cur` is created for **each prefix** of s, so initialize `occ[cur]=1`.
- Clone state `clone` does not correspond to a new prefix, so initialize `occ[clone]=0`.

After construction completes, to obtain `|endpos(v)|`, propagate counts from longer states down suffix links:

```text
order states by len increasing
for each v in order REVERSED (except root):
    occ[link[v]] += occ[v]
```

You must iterate in **decreasing order of `len`**, because `len[link[v]]<len[v]`. Adding in arbitrary order risks propagating from a state before it receives all contributions from its suffix-link children.

### 8.1. Why Does This Formula Work?

Every ending position i in s produces a prefix `s[0..i]` with state `cur_i`. Place one count mark on that state. Every suffix of that prefix corresponds to classes reachable by following suffix links from `cur_i`. Thus, summing all count marks up the suffix-link tree gives state v exactly one mark per position i where a substring in class v ends at i.

Hence after propagation:

```text
occ[v] = |endpos(v)|
```

For a nonempty query q, follow transitions from root along q; if it reaches state v, the occurrence count of q equals `occ[v]`. Every substring in class v shares the **same `endpos`**, so sharing the count is exact.

### 8.2. Examples

```text
s = "ababa"
occ("a")   = 3      // ends at 0,2,4
occ("aba") = 2      // [0,3), [2,5)
occ("bab") = 1      // [1,4)
occ("aa")  = 0      // no transition
```

```text
s = "aaaa"
occ("a")   = 4
occ("aa")  = 3
occ("aaa") = 2
occ("aaaa")= 1
```

**Overlapping counts are required** under this definition: `"aa"` occurs 3 times in `"aaaa"` starting at 0, 1, 2.

### 8.3. The Empty String Needs a Separate Policy

By substring convention, the empty string has **n+1 boundaries** in a string of length n. However, `occ[root]` in the code's prefix-state accumulation equals n, because only n **nonempty** prefixes were inserted.

Therefore, never return `occ[root]` as “the occurrence count of the empty string”. In the program:

- `contains("")` returns `true`.
- `occurrences("")` **throws `IllegalArgumentException`** to avoid an ambiguous convention.
- If an application wants `n+1` for the empty pattern, handle it explicitly in the API rather than reading `occ[root]`.

### 8.4. When Individual Occurrence Positions Are Needed

`occ[v]` is only a **count**; it does not store all positions directly. To list ending positions of a substring, you can record positions at prefix states and collect them over the **suffix-link tree**, or add auxiliary structures for efficient position queries. Outputting K positions still requires Ω(K) output time.

Do not conclude “since `firstPos` holds one position, all `occ` occurrences are at that position.” `firstPos` is merely one representative, not the `endpos` set.

## 9. Second Method to Count Substrings: Path Counting on the Transition DAG

Because the transition graph is a DAG and every path from root has a unique label sequence, the number of distinct substrings equals the **number of nonempty paths starting from root**, stopping at any state.

Let:

```text
ways[v] =
    number of NONEMPTY paths starting from state v
```

For each edge from v to u labeled c, we have:

1. The path consisting of just c: **1** way.
2. Paths starting with c followed by a nonempty path from u: **`ways[u]`** ways.

Thus:

```text
ways[v] = SUM_{(v --c--> u)} (1 + ways[u])

distinctSubstrings = ways[root]
```

This formula counts **paths**, not states. Differently labeled edges represent substrings starting with different characters, avoiding double counting; for the same label, a state's transition is deterministic, so no two distinct paths share the same label sequence.

### 9.1. DP Evaluation Order

Every transition `v→u` leads to a state with larger `len`. Thus `ways` can be computed in **decreasing order of `len`** (longer states first, shorter states later), or via memoized DFS on the transition DAG. The Java code uses counting sort by `len` for O(n) ordering, then iterates backward.

**Independent of the suffix-link formula:** Both `sum(len−len(link))` and `ways[root]` can cross-check each other. For `"ababa"`, both return 9; for `"banana"`, both return 15.

### 9.2. Do Not Confuse “Paths from Root” with “Arbitrary Paths”

A path starting from a non-root state carries a label sequence, yet to represent **substrings of s with complete context labels**, we count paths from **root**. `ways[v]` is solely the count of **suffix extensions** supporting the root total and k-th selection; it is not automatically the substring count of any arbitrary sub-context.

## 10. k-th Lexicographically Distinct Substring

To find the k-th **nonempty** substring (1-based) in lexicographic order over **Unicode code points**, we can use `ways[]` to skip entire branches.

At state v:

1. Retrieve characters c of outgoing transitions in ascending order.
2. For edge `c→u`, the number of substrings starting with character c from here is `1+ways[u]`.
3. If k exceeds that count, subtract it from k and skip the entire branch.
4. If k falls inside the branch, append c to the answer.
5. The substring ending right at the current prefix is the first item in the branch; if `k=1`, return immediately.
6. If `k>1`, decrement k by 1, set `v=u`, and continue extending.

Pseudocode:

```text
kthDistinct(k):
    ways = countNonemptyPathsPerState()
    require 1 <= k <= ways[root]

    answer = ""
    v = root

    loop:
        for c in sortedOutgoingLabels(v):
            u = next[v][c]
            branch = 1 + ways[u]

            if k > branch:
                k -= branch
                continue

            append c to answer
            if k == 1:
                return answer

            k -= 1
            v = u
            break
```

For `s="ababa"`, the sorted list is:

```text
1  a
2  ab
3  aba
4  abab
5  ababa
6  b
7  ba
8  bab
9  baba
```

So:

```text
kthDistinct(1) = "a"
kthDistinct(5) = "ababa"
kthDistinct(6) = "b"
kthDistinct(9) = "baba"
```

If `k=0` or `k>9`, the program **throws an explicit error** instead of accessing invalid transitions or returning an arbitrary string.

### 10.1. Unicode Code Point Order vs. Natural-Language Order

The code sorts **code point** integers in ascending `Integer` order. This is a deterministic order suited to algorithmic tasks, though not equivalent to every language-specific dictionary order or `java.text.Collator`. If a problem requires diacritic/case-insensitive or locale-based ordering, redefine the comparator and ensure the structure operates consistently under that criterion.

### 10.2. Cost of kth in the Java Code

The code computes `ways[]` once per `kth` call: `O(states+transitions)`. Then, along the answer path, each visited state sorts its outgoing labels. A coarse upper bound for one query is `O(E log σ_max + result length)` across visited states, where E is total transitions and `σ_max` is maximum out-degree; for small alphabets, this is typically fast.

If many `kth` queries are expected, **`ways[]` and sorted edge lists can be cached** after building the automaton to avoid recomputation. The sample code prioritizes clarity and minimal mutable state.

## 11. Longest Repeated Substring

To find a substring occurring **at least twice**, including overlapping occurrences:

1. Build SAM and propagate `occ[]`.
2. Scan states `v≠root` having `occ[v]≥2`.
3. Pick v maximizing `len[v]`.
4. Use `firstPos[v]` to reconstruct the representative of length `len[v]` from s.

Because all substrings in class v share the same `occ`, picking the longest substring in the class is optimal among substrings represented by that class.

```text
bestState = argmax len[v]
            subject to v != root and occ[v] >= 2

result = s[firstPos[v]-len[v]+1 .. firstPos[v]+1)
```

If no state has `occ≥2` and `len>0`, return the empty string.

Examples:

```text
s = "ababa"
longestRepeated = "aba"  (length=3, occurs=2)

s = "aaaa"
longestRepeated = "aaa"  (length=3, occurs=2)

s = "abc"
longestRepeated = ""     (no nonempty repeated substring)
```

**Note on “non-overlapping”:** The condition `occ≥2` here **permits overlaps**. If a problem requires two **non-overlapping** occurrences, knowing `occ` alone is insufficient; extreme start/end positions or another method is needed to verify minimum separation between occurrences.

## 12. Longest Common Substring (LCS) of Two Strings

**Longest Common Substring** is the longest **contiguous** substring appearing in both A and B. It **differs from Longest Common Subsequence**, which allows skipping characters.

Given:

```text
A = "banana"
B = "ananas"

Longest common substring = "anana"
Length = 5 code points
```

Solving with SAM:

1. Build SAM of A.
2. Scan B from left to right.
3. Maintain state u and variable `matched`, the length of the **longest suffix of the scanned prefix of B recognized in SAM(A)**.
4. If u has a transition on the next character c, advance state and increment `matched`.
5. If edge c is missing, follow suffix links to shorten the matched suffix; each step sets `matched=len[new state]`.
6. If even root lacks edge c, set `matched=0`, `state=root`.
7. Track the maximum `matched` and its ending position in B.

Pseudocode:

```text
u = root
matched = 0
best = 0
bestEnd = 0

for i = 0..|B|-1:
    c = B[i]

    while u != root and next[u][c] absent:
        u = link[u]
        matched = len[u]

    if next[u][c] exists:
        u = next[u][c]
        matched += 1
    else:
        u = root
        matched = 0

    if matched > best:
        best = matched
        bestEnd = i + 1

answer = B[bestEnd-best .. bestEnd)
```

### 12.1. Why Is matched Not Simply len[u] at Every Step?

One state represents multiple substrings of varying lengths. While scanning B, the currently matched segment may be **shorter than `len[u]`** even though it lands on u. We must track `matched` separately. Only when falling back along a suffix link due to a missing transition do we reset `matched` to `len[u]` of the newly chosen suffix class.

Always setting `matched=len[u]` after every transition could **overstate the matched length** when the path from B has not accumulated that many matching characters.

### 12.2. Time Analysis

Each character of B is processed once; suffix-link steps decrease `matched`, while successful transitions increase it by one. Since `matched≥0`, total suffix-link traversals are amortized `O(|B|)`. With `O(1)` average Map lookup, scanning B takes **`O(|B|)`** after building SAM of A.

If either string is empty or they share no nonempty common substring, return the empty string and length 0.

## 13. Unicode Code Points and Indexing in Java

A Java `char` is a UTF-16 **code unit**, not necessarily a complete Unicode code point. The character 🙂 lies outside the BMP, occupying **two `char`s** yet only **one code point**.

The code uses:

```java
int[] cps = input.codePoints().toArray();
```

Each `next` edge in SAM carries an `int` code point. Variables `len`, `firstPos`, and `matched` all measure in **code point indices**, not UTF-16 offsets.

When reconstructing a substring from the code point array:

```java
new String(codePoints, startCp, lengthCp)
```

Java constructs the string cleanly from code points without splitting a surrogate pair.

### 13.1. Unicode Example

Given:

```text
s = "a🙂a🙂"

Code points:  [a, 🙂, a, 🙂]
N = 4
UTF-16 code units = 6
```

Distinct substrings:

```text
a
🙂
a🙂
🙂a
a🙂a
🙂a🙂
a🙂a🙂
```

Total = **7**. `"🙂"` occurs twice; `"a🙂"` also occurs twice. SAM built over code points has 5 states on this sample string.

If reporting code point positions, convert them to UTF-16 offsets before slicing a `String` with `substring(int,int)`. Never use code point indices blindly as `char` indices. This code returns result strings via `new String(int[],...)`, avoiding that bug.

### 13.2. Unicode Normalization and Character Comparison

SAM performs **exact matching** on the supplied code points. If a letter can be represented either as a precomposed character or as base+combining mark, visually identical strings may have different code point sequences. If the application wants them treated as equivalent, normalize **both source string and query** under the same policy such as NFC.

If case-insensitivity is desired, define a consistent lowercase/case-folding policy. Such transformations can alter code point counts and offsets, so if positions in the original text are needed, maintain an inverse offset map.

The code assumes valid Unicode strings; for malformed inputs with unpaired surrogate code units, enforce validation/sanitization at the application boundary.

## 14. Complete Java 17+ Implementation

File name: **`SuffixAutomatonDemo.java`**. Runs standalone with no libraries beyond the JDK.

Features:

- Online SAM construction from a `String` by code points, including clone handling.
- Counting sort of states by `len`, followed by `occ[]` propagation along suffix links.
- `contains(query)`: substring membership; empty query accepted.
- `occurrences(query)`: overlapping occurrence count for **nonempty** queries; empty query rejected by API contract.
- `distinctByLinks()`: sum of `len−len(link)` formula.
- `distinctByPaths()`: counts nonempty paths from root on the transition DAG; used as an independent cross-check.
- `kthDistinct(k)`: 1-based k-th distinct substring in code-point lexicographic order.
- `longestRepeatedSubstring()`: longest substring occurring at least twice, permitting overlaps.
- `longestCommonSubstring(other)`: scans a second string via suffix links and returns the substring, code point length, and code point start index in `other`.
- `randomCrossCheck()`: 500 small tests over an alphabet with ASCII and emoji, comparing against brute force for **substring set, frequencies, kth, LCS, and longest repeated length**.

### 14.1. Full Code

```java
import java.util.*;

public class SuffixAutomatonDemo {
    static final class State {
        final Map<Integer, Integer> next = new HashMap<>();
        int len = 0;
        int link = -1;
        int firstPos = -1;
        long occ = 0;
        boolean clone = false;
    }

    record Lcs(String substring, int lengthCp, int startInOtherCp) {}

    static final class SAM {
        private final List<State> states = new ArrayList<>();
        private final int[] source;
        private int last = 0;

        SAM(String input) {
            Objects.requireNonNull(input, "input");
            source = input.codePoints().toArray();
            states.add(new State()); // root: len=0, link=-1
            for (int i = 0; i < source.length; i++) {
                extend(source[i], i);
            }
            propagateOccurrences();
        }

        private void extend(int cp, int position) {
            int cur = states.size();
            State fresh = new State();
            fresh.len = states.get(last).len + 1;
            fresh.firstPos = position;
            fresh.occ = 1; // every prefix end contributes once
            states.add(fresh);

            int p = last;
            while (p != -1
                    && !states.get(p).next.containsKey(cp)) {
                states.get(p).next.put(cp, cur);
                p = states.get(p).link;
            }

            if (p == -1) {
                fresh.link = 0;
            } else {
                int q = states.get(p).next.get(cp);
                if (states.get(p).len + 1 == states.get(q).len) {
                    fresh.link = q;
                } else {
                    int clone = states.size();
                    State copied = new State();
                    State original = states.get(q);
                    copied.len = states.get(p).len + 1;
                    copied.link = original.link;
                    copied.firstPos = original.firstPos;
                    copied.clone = true;
                    copied.next.putAll(original.next);
                    // Clones do not terminate an inserted prefix.
                    copied.occ = 0;
                    states.add(copied);

                    while (p != -1
                            && Objects.equals(
                                    states.get(p).next.get(cp), q)) {
                        states.get(p).next.put(cp, clone);
                        p = states.get(p).link;
                    }

                    original.link = clone;
                    fresh.link = clone;
                }
            }
            last = cur;
        }

        // Counting sort by len: O(n + states).
        private int[] statesByLength() {
            int n = source.length;
            int[] frequency = new int[n + 1];
            for (State s : states) {
                frequency[s.len]++;
            }
            for (int i = 1; i <= n; i++) {
                frequency[i] += frequency[i - 1];
            }
            int[] order = new int[states.size()];
            for (int id = states.size() - 1; id >= 0; id--) {
                int length = states.get(id).len;
                order[--frequency[length]] = id;
            }
            return order;
        }

        private void propagateOccurrences() {
            int[] order = statesByLength();
            for (int i = order.length - 1; i >= 1; i--) {
                int u = order[i];
                int suffix = states.get(u).link;
                states.get(suffix).occ += states.get(u).occ;
            }
        }

        int stateCount() {
            return states.size();
        }

        int transitionCount() {
            int total = 0;
            for (State s : states) {
                total += s.next.size();
            }
            return total;
        }

        boolean contains(String query) {
            Objects.requireNonNull(query, "query");
            int u = 0;
            for (int cp : query.codePoints().toArray()) {
                Integer next = states.get(u).next.get(cp);
                if (next == null) {
                    return false;
                }
                u = next;
            }
            return true; // empty string is a substring by convention
        }

        long occurrences(String query) {
            Objects.requireNonNull(query, "query");
            if (query.isEmpty()) {
                throw new IllegalArgumentException(
                        "occurrences of empty query not supported");
            }
            int u = 0;
            for (int cp : query.codePoints().toArray()) {
                Integer next = states.get(u).next.get(cp);
                if (next == null) {
                    return 0L;
                }
                u = next;
            }
            return states.get(u).occ; // overlapping occurrences counted
        }

        long distinctByLinks() {
            long result = 0L;
            for (int u = 1; u < states.size(); u++) {
                State current = states.get(u);
                result += (long) current.len
                        - states.get(current.link).len;
            }
            return result;
        }

        // Number of nonempty paths starting at each state.
        private long[] pathCounts() {
            long[] ways = new long[states.size()];
            int[] order = statesByLength();
            for (int i = order.length - 1; i >= 0; i--) {
                int u = order[i];
                for (int v : states.get(u).next.values()) {
                    ways[u] += 1L + ways[v];
                }
            }
            return ways;
        }

        long distinctByPaths() {
            return pathCounts()[0];
        }

        // 1-based order under Unicode code-point lexicographic order.
        String kthDistinct(long k) {
            long[] ways = pathCounts();
            if (k <= 0 || k > ways[0]) {
                throw new IllegalArgumentException(
                        "k outside distinct substring count");
            }
            int u = 0;
            StringBuilder answer = new StringBuilder();

            while (true) {
                int[] letters = states.get(u).next.keySet()
                        .stream().mapToInt(Integer::intValue)
                        .sorted().toArray();
                boolean found = false;

                for (int cp : letters) {
                    int v = states.get(u).next.get(cp);
                    long count = 1L + ways[v];
                    if (k > count) {
                        k -= count;
                        continue;
                    }
                    answer.appendCodePoint(cp);
                    if (k == 1L) {
                        return answer.toString();
                    }
                    k--; // consume substring ending at this edge
                    u = v;
                    found = true;
                    break;
                }
                if (!found) {
                    throw new AssertionError("invalid path count");
                }
            }
        }

        String longestRepeatedSubstring() {
            int best = 0;
            for (int i = 1; i < states.size(); i++) {
                State s = states.get(i);
                if (s.occ >= 2 && s.len > states.get(best).len) {
                    best = i;
                }
            }
            State s = states.get(best);
            if (s.len == 0) {
                return "";
            }
            int begin = s.firstPos - s.len + 1;
            return new String(source, begin, s.len);
        }

        Lcs longestCommonSubstring(String other) {
            Objects.requireNonNull(other, "other");
            int[] chars = other.codePoints().toArray();
            int u = 0;
            int matched = 0;
            int best = 0;
            int bestEnd = 0;

            for (int i = 0; i < chars.length; i++) {
                int cp = chars[i];
                while (u != 0 && !states.get(u).next.containsKey(cp)) {
                    u = states.get(u).link;
                    matched = states.get(u).len;
                }

                Integer next = states.get(u).next.get(cp);
                if (next == null) {
                    u = 0;
                    matched = 0;
                } else {
                    u = next;
                    matched++;
                }
                if (matched > best) {
                    best = matched;
                    bestEnd = i + 1;
                }
            }
            return new Lcs(
                    new String(chars, bestEnd - best, best),
                    best, bestEnd - best);
        }
    }

    static Map<String, Long> bruteCounts(String text) {
        int[] cps = text.codePoints().toArray();
        Map<String, Long> result = new HashMap<>();
        for (int start = 0; start < cps.length; start++) {
            for (int end = start + 1; end <= cps.length; end++) {
                String sub = new String(cps, start, end - start);
                result.merge(sub, 1L, Long::sum);
            }
        }
        return result;
    }

    static int compareCodePoints(String a, String b) {
        int[] x = a.codePoints().toArray();
        int[] y = b.codePoints().toArray();
        for (int i = 0; i < Math.min(x.length, y.length); i++) {
            int c = Integer.compare(x[i], y[i]);
            if (c != 0) {
                return c;
            }
        }
        return Integer.compare(x.length, y.length);
    }

    static int bruteLcsLength(String left, String right) {
        int[] cps = right.codePoints().toArray();
        int result = 0;
        for (int start = 0; start < cps.length; start++) {
            for (int end = start + 1; end <= cps.length; end++) {
                String candidate =
                        new String(cps, start, end - start);
                if (left.contains(candidate)) {
                    result = Math.max(result, end - start);
                }
            }
        }
        return result;
    }

    static void randomCrossCheck() {
        Random rng = new Random(20261110L);
        int[] alphabet = {'a', 'b', 'c', 0x1F642};

        for (int trial = 0; trial < 500; trial++) {
            StringBuilder a = new StringBuilder();
            StringBuilder b = new StringBuilder();
            int n = rng.nextInt(10);
            int m = rng.nextInt(10);

            for (int i = 0; i < n; i++) {
                a.appendCodePoint(alphabet[rng.nextInt(alphabet.length)]);
            }
            for (int i = 0; i < m; i++) {
                b.appendCodePoint(alphabet[rng.nextInt(alphabet.length)]);
            }

            String left = a.toString();
            String right = b.toString();
            SAM sam = new SAM(left);
            Map<String, Long> count = bruteCounts(left);

            if (sam.distinctByLinks() != count.size()
                    || sam.distinctByPaths() != count.size()) {
                throw new AssertionError(
                        "distinct mismatch in trial " + trial);
            }

            int maxStates = n == 0 ? 1 : (n == 1 ? 2 : 2 * n - 1);
            if (sam.stateCount() > maxStates) {
                throw new AssertionError("too many states");
            }

            for (Map.Entry<String, Long> e : count.entrySet()) {
                if (!sam.contains(e.getKey())
                        || sam.occurrences(e.getKey()) != e.getValue()) {
                    throw new AssertionError(
                            "occurrences mismatch trial " + trial);
                }
            }
            if (!sam.contains("")) {
                throw new AssertionError(
                        "empty substring membership mismatch");
            }

            List<String> sorted = new ArrayList<>(count.keySet());
            sorted.sort(SuffixAutomatonDemo::compareCodePoints);
            for (int k = 1; k <= sorted.size(); k++) {
                if (!sam.kthDistinct(k).equals(sorted.get(k - 1))) {
                    throw new AssertionError(
                            "kth mismatch trial " + trial);
                }
            }

            int expectedRepeated = 0;
            for (Map.Entry<String, Long> e : count.entrySet()) {
                if (e.getValue() >= 2) {
                    expectedRepeated = Math.max(
                            expectedRepeated,
                            e.getKey().codePointCount(
                                    0, e.getKey().length()));
                }
            }
            String repeated = sam.longestRepeatedSubstring();
            int repeatLength =
                    repeated.codePointCount(0, repeated.length());
            if (repeatLength != expectedRepeated
                    || (!repeated.isEmpty()
                        && sam.occurrences(repeated) < 2)) {
                throw new AssertionError(
                        "longest repeated mismatch");
            }

            Lcs lcs = sam.longestCommonSubstring(right);
            if (lcs.lengthCp() != bruteLcsLength(left, right)
                    || !left.contains(lcs.substring())
                    || !right.contains(lcs.substring())
                    || lcs.substring().codePointCount(
                            0, lcs.substring().length())
                        != lcs.lengthCp()) {
                throw new AssertionError(
                        "LCS mismatch trial " + trial);
            }
        }
        System.out.println(
                "Random exhaustive: PASS (500 Unicode cases)");
    }

    public static void main(String[] args) {
        SAM alternating = new SAM("ababa");
        System.out.println(
                "ababa: states=" + alternating.stateCount()
                + ", transitions=" + alternating.transitionCount()
                + ", distinct=" + alternating.distinctByLinks()
                + ", dp=" + alternating.distinctByPaths());
        System.out.println(
                "ababa membership: aba=" + alternating.contains("aba")
                + ", aa=" + alternating.contains("aa"));
        System.out.println(
                "ababa occurrences: a=" + alternating.occurrences("a")
                + ", aba=" + alternating.occurrences("aba")
                + ", bab=" + alternating.occurrences("bab"));
        System.out.println(
                "ababa kth: 1=" + alternating.kthDistinct(1)
                + ", 5=" + alternating.kthDistinct(5)
                + ", 6=" + alternating.kthDistinct(6)
                + ", 9=" + alternating.kthDistinct(9));
        String repeated = alternating.longestRepeatedSubstring();
        System.out.println(
                "ababa repeated: " + repeated
                + " occurs=" + alternating.occurrences(repeated));

        SAM banana = new SAM("banana");
        System.out.println(
                "banana: states=" + banana.stateCount()
                + ", distinct=" + banana.distinctByLinks()
                + ", ana=" + banana.occurrences("ana"));
        Lcs common = banana.longestCommonSubstring("ananas");
        System.out.println(
                "LCS banana/ananas: " + common.substring()
                + " length=" + common.lengthCp()
                + " startInOther=" + common.startInOtherCp());

        SAM repeats = new SAM("aaaa");
        System.out.println(
                "aaaa: states=" + repeats.stateCount()
                + ", distinct=" + repeats.distinctByLinks()
                + ", aa=" + repeats.occurrences("aa")
                + ", repeat=" + repeats.longestRepeatedSubstring()
                + ", kth4=" + repeats.kthDistinct(4));

        SAM empty = new SAM("");
        System.out.println(
                "empty: states=" + empty.stateCount()
                + ", distinct=" + empty.distinctByLinks()
                + ", hasEmpty=" + empty.contains("")
                + ", hasA=" + empty.contains("a"));

        String smile = new String(Character.toChars(0x1F642));
        SAM unicode = new SAM("a" + smile + "a" + smile);
        System.out.println(
                "unicode: states=" + unicode.stateCount()
                + ", distinct=" + unicode.distinctByLinks()
                + ", smile=" + unicode.occurrences(smile)
                + ", aSmile=" + unicode.occurrences("a" + smile));

        try {
            alternating.kthDistinct(0);
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid k: " + ex.getMessage());
        }
        try {
            alternating.occurrences("");
        } catch (IllegalArgumentException ex) {
            System.out.println("Empty count: " + ex.getMessage());
        }

        randomCrossCheck();
    }
}
```

### 14.2. Compile and Run

Save the code to **`SuffixAutomatonDemo.java`**. Use JDK 17 or newer:

```bash
javac SuffixAutomatonDemo.java
java SuffixAutomatonDemo
```

**Exact stdout:**

```text
ababa: states=6, transitions=6, distinct=9, dp=9
ababa membership: aba=true, aa=false
ababa occurrences: a=3, aba=2, bab=1
ababa kth: 1=a, 5=ababa, 6=b, 9=baba
ababa repeated: aba occurs=2
banana: states=10, distinct=15, ana=2
LCS banana/ananas: anana length=5 startInOther=0
aaaa: states=5, distinct=4, aa=3, repeat=aaa, kth4=aaaa
empty: states=1, distinct=0, hasEmpty=true, hasA=false
unicode: states=5, distinct=7, smile=2, aSmile=2
Invalid k: k outside distinct substring count
Empty count: occurrences of empty query not supported
Random exhaustive: PASS (500 Unicode cases)
```

### 14.3. Explanation of Each Output Group

**ababa states/transitions:** There are 6 states (root + five prefix states) and 6 transitions. Distinct substrings via suffix links is 9, and DP on the transition DAG also returns 9. Two independent counting methods agree.

**ababa membership:** `"aba"` occurs, while `"aa"` does not occur in s. Checked by following transitions from root without scanning every position.

**ababa occurrences:** `"a"` occurs 3 times, `"aba"` twice, and `"bab"` once; overlapping occurrences are counted.

**ababa kth:** Four queries in code-point lexicographic order return `"a"`, `"ababa"`, `"b"`, `"baba"`, matching the list in Section 10.

**ababa repeated:** Longest repeated substring is `"aba"` of length 3, occurring twice at `[0,3)` and `[2,5)`.

**banana:** Has 10 states, 15 distinct substrings, and `"ana"` occurs twice. Clone states are needed to split differing `endpos` classes.

**LCS banana/ananas:** Longest contiguous common substring is `"anana"` of length 5 code points, starting at index 0 in `"ananas"`.

**aaaa:** Four distinct substrings, `"aa"` occurs 3 times, `"aaa"` is the longest repeated substring, and the 4th substring is `"aaaa"`.

**empty:** With an empty source string, only the root exists, with no nonempty substrings; by convention `contains("")=true`, `contains("a")=false`.

**unicode:** `"a🙂a🙂"` has 4 code points, 5 states, 7 distinct substrings. Emoji `"🙂"` and `"a🙂"` both occur twice. The code reconstructs substrings by code points without splitting surrogate pairs.

**Invalid k / Empty count:** The API intentionally rejects k outside `[1,distinct]` and frequency queries for the empty string, preventing ambiguous results.

**Random exhaustive:** 500 random pairs of small strings over `'a'`, `'b'`, `'c'`, and emoji 🙂, each under 10 code points long. The test harness enumerates all substrings by brute force, then cross-checks `countDistinct` via both formulas, `occurrences` for every substring, every `kth` in Unicode code-point order, optimal repeated length, and longest common substring length. It prints `PASS` only if **every check matches**; otherwise it throws `AssertionError`.

## 15. Complexity Analysis and Memory Limits

Let n be the number of Unicode code points in the source string, and m be the length of the query or second string.

### 15.1. Number of States and Transitions

For the SAM of **a single string**:

- `n=0`: root only, 1 state.
- `n=1`: root and one character state, 2 states.
- `n≥2`: at most **2n−1** states.
- Transitions are also O(n); a standard upper bound for `n≥3` is **3n−4**.

Thus, despite Θ(n²) distinct substrings, SAM keeps **O(n)** states and transitions.

The Java code uses `HashMap` for transitions and creates one new state per source character; some extensions also create one clone. Because there are only O(n) clones, total states remain O(n).

### 15.2. Construction and Propagation

In a standard implementation with O(1) average Map lookup, SAM construction runs in **expected O(n)** time via an amortized argument for suffix-link walks and transition redirections. With a fixed alphabet and array transitions, it is stated as O(n) time.

Counting sort by `len` takes `O(n + numberOfStates)=O(n)`. Propagating `occ` along suffix links takes `O(numberOfStates)=O(n)`.

Memory for source code points, states, suffix links, and transitions is expected O(n) in elements, though `HashMap` adds a relatively large constant factor.

**Implementation warning:** The Java code uses `HashMap` for Unicode flexibility at the cost of many objects and Maps; for very large n, real memory usage can be high despite O(n) Big-O complexity. You can optimize using compact transition storage, alphabet compression, or arrays for small alphabets, balancing actual runtime and memory.

### 15.3. Query Operations

| Query | Typical time | Extra space |
| --- | --- | --- |
| `contains(query)` | O(m) average | O(m) for codepoint array allocation |
| `occurrences(query)` | O(m) average | O(m) for codepoint array allocation |
| `distinctByLinks()` | O(n) | O(1) beyond existing states |
| `distinctByPaths()` | O(n) | O(n) for order/ways arrays |
| `kthDistinct(k)` | O(n) DP + outgoing sort cost along trace path | O(n) |
| `longestRepeatedSubstring()` | O(n) + result length | O(result length) |
| `longestCommonSubstring(other)` | O(m) average after build | O(m) for codepoint array |

For `kthDistinct`, because the code sorts outgoing labels **on each query**, a coarse bound on path sorting is `O(E log σ_max)`, where E is total transitions and `σ_max` is maximum out-degree. For many `kth` queries, cache `order` and `ways`. Never call `kth` millions of times in a loop and assume preprocessing is O(1) per query.

### 15.4. When Checking Only One Substring, Is SAM Always Best?

No. If there is only a single query m on a single text n, KMP or an appropriate single-pattern matcher is simpler. SAM shines when **one source string is fixed**, many substring queries arrive, or **global statistics** are needed—such as distinct count, repeated substrings, or LCS against multiple other strings.

If multiple patterns must be searched simultaneously **against a new text each time**, Aho–Corasick built over the **pattern set** is the alternative direction. Both use automata, yet the preprocessed target and query questions differ.

## 16. SAM Compared with Suffix Tree, Suffix Array, and Other Structures

| Structure | What is preprocessed? | Where it excels |
| --- | --- | --- |
| **Suffix Automaton** | One string s | Substring membership, distinct count, occurrences, LCS, repeated, kth |
| **Suffix Array** | One string s, sorting suffixes | Binary search/LCP pattern matching, suffix ordering, order-based queries |
| **Suffix Tree** | One string s, path-compressed suffix trie | Representing suffixes and substrings in a compressed tree |
| **Suffix Trie** | All uncompressed suffixes | Intuitive, though potentially Θ(n²) nodes |
| **KMP / Z-function** | Pattern or single string | Single-pattern matching, borders/periods/prefixes |
| **Aho–Corasick** | Set of multiple patterns | Scanning text to find multiple patterns simultaneously |
| **Generalized suffix automaton** | Multiple strings with boundary handling | Multi-string problems, requiring extra design |

SAM is **not** a suffix trie: its transitions form a DAG where differently labeled paths can converge into the same state via `endpos` equivalence. Nor is SAM a suffix tree: a suffix tree compresses multi-character edges, whereas SAM uses single-code-point transitions and suffix links; the two structures have deep mathematical connections yet distinct implementations.

### 16.1. What If the Source String Changes?

Standard online SAM supports **appending characters at the end** via `extend`, updating links and transitions. However, this Java code **finalizes occurrence propagation in the constructor** after construction and provides no subsequent mutation API. To append after propagation, you must restructure base `occ`/propagation or rebuild—never mutate `occ` directly and assume old statistics remain valid.

Deleting characters, inserting in the middle, or editing arbitrary positions is a different problem; do not treat static SAM as supporting arbitrary edits.

### 16.2. Combining Multiple Strings with a Separator

If you concatenate multiple strings using a separator absent from inputs, the combined SAM can recognize substrings **crossing the boundary**, which do not exist in any original string. For multi-string tasks, mark boundaries and filter out cross-boundary substrings, or use an appropriate generalized SAM design.

For example, concatenating `"ab#cd"`: `"b#c"` is a substring of the combined string, yet not of `"ab"` or `"cd"`. Never take `distinctCount` of the concatenated string directly as the total distinct substrings of the source strings.

## 17. Common Pitfalls

1. **Treating each state as a single unique substring.** A state can represent multiple lengths in `len(link)+1..len`.
2. **Counting distinct substrings as `states − 1`.** The true formula is `sum(len[v]−len[link[v]])`.
3. **Confusing substring with subsequence.** SAM represents **contiguous** slices.
4. **Confusing suffix links with character transitions.** Links encode `endpos` suffix hierarchy; transitions read substrings.
5. **Setting root's link to 0 without a termination check.** Can loop infinitely along suffix links; the code uses −1 for root.
6. **Forgetting to update `last=cur` when adding a character.** Subsequent prefixes build incorrectly.
7. **Failing to add transitions at all states p lacking the character along the suffix-link chain.** Misses paths for some new substrings.
8. **Setting `link[cur]=q` when `len[p]+1<len[q]`.** Fails to split the class with a clone; `len`/`link` break.
9. **Cloning even when `len[p]+1==len[q]`.** Adds unnecessary states and corrupts the structure.
10. **Forgetting to copy q's `next` map into `clone`.** Existing substring paths vanish.
11. **Forgetting to copy old `link[q]` into `clone`.** Breaks the suffix-link tree.
12. **Forgetting to redirect `link[q]` and `link[cur]` to `clone`.** The two new classes are mislinked.
13. **Not redirecting transitions on c pointing to q along the suffix-link chain.** Shorter paths still route to the long state q.
14. **Redirecting every transition on c without checking its target is q.** Corrupts unrelated transitions that must stay intact.
15. **Setting `occ[clone]=1`.** Overcounts a non-existent prefix.
16. **Summing `occ` only over non-clone states without propagating through clones.** Misses occurrences of shorter substrings.
17. **Propagating `occ` in increasing `len` order.** Parent states may not have received counts from descendants yet.
18. **Using `occ[root]` as the empty-string count `n+1`.** In the code, `occ[root]=n`, not `n+1`.
19. **Counting substring occurrences as the number of incoming transitions to a state.** Unrelated to `endpos`.
20. **Ignoring overlapping matches.** `"aa"` in `"aaaa"` occurs 3 times, not 2.
21. **Using `int` for distinct count when n is large.** Can overflow `2³¹−1`.
22. **Using `[len(link),len]` as a state's length range.** The correct left endpoint is **`len(link)+1`**.
23. **Forgetting to exclude root from the distinct sum.** Root represents the empty string and contributes no nonempty substring.
24. **Running transition-DAG DP in increasing `len` order.** `ways[u]` depends on `ways[v]` of longer states; process in reverse.
25. **Counting arbitrary paths in the DAG instead of paths from root.** Counts label sequences lacking valid starting context.
26. **Wrong lexicographic order in `kthDistinct`.** Outgoing labels at each state must be sorted with the right comparator.
27. **Passing 0-based k into a 1-based `kth` formula.** Off-by-one error.
28. **Not subtracting one for the substring ending right at the edge character in `kth`.** Skips shorter prefix substrings.
29. **Setting `matched=len[u]` after every transition in LCS.** A state spans multiple lengths; tracking `matched` separately is essential.
30. **Following a suffix link in LCS without updating `matched`.** Overstates the matched path length.
31. **Confusing LCS substring with longest common subsequence.** Subsequences may skip characters.
32. **Using `occ≥2` alone to conclude two occurrences are non-overlapping.** Check positions if overlaps are forbidden.
33. **Treating `firstPos` as the earliest occurrence.** It is merely a representative, not necessarily `min(endpos)`.
34. **Using `String.length()` as the code point count for emoji.** Non-BMP characters use two UTF-16 units.
35. **Slicing `String` via `substring` with code-point offsets.** Can split a surrogate pair; use `new String(int[],...)`.
36. **Normalizing the query without normalizing the source.** Unicode matching misses equivalent forms.
37. **Assuming Unicode code-point order is every language's dictionary order.** Locale collation is a separate criterion.
38. **Thinking clones raise state count to O(n²).** Standard SAM produces O(n) clones.
39. **Thinking paths from root are bounded by state count.** The DAG can have Θ(n²) distinct labeled paths with only O(n) nodes.
40. **Sharing one transition map reference between q and `clone` instead of copying.** Mutating one wrongly alters the other.
41. **Extending further after `occ` propagation without reorganizing.** State counts get added multiple times.
42. **Joining strings with a separator and forgetting to filter cross-separator substrings.** Reports substrings belonging to no source string.
43. **Skipping empty strings and length-1 strings in tests.** `n=0,1` have edge-case state count bounds.
44. **Skipping repetitive strings like `"aaaa"` and clone-heavy strings like `"abb"`/`"banana"`.** Many bugs surface only in clones/`occ`.
45. **Skipping independent oracle testing.** Distinct counts, formulas, and LCS can silently fail without small brute-force tests.

## 18. Self-Practice Exercises with Answers

**Exercise 1.** What kind of substrings does SAM represent?

**Answer:** **Contiguous substrings** of a source string, not non-contiguous subsequences.

**Exercise 2.** What is `endpos(x)`?

**Answer:** The set of (inclusive) ending indices of all occurrences of substring x in the source string.

**Exercise 3.** When do two substrings belong to the same SAM state?

**Answer:** When they share the **same `endpos` set**; they form an `endpos` equivalence class.

**Exercise 4.** In `"ababa"`, what are `endpos("b")` and `endpos("ab")`?

**Answer:** Both equal `{1,3}`, so they belong to the same `endpos` class.

**Exercise 5.** In `"ababa"`, what are `endpos("ba")` and `endpos("aba")`?

**Answer:** Both equal `{2,4}`, so they share one state.

**Exercise 6.** What lengths does a state `v≠root` represent?

**Answer:** All integer lengths from `len(link[v])+1` to `len[v]`.

**Exercise 7.** Why is cloning needed when `len[p]+1<len[q]`?

**Answer:** An `endpos` class must split into shorter and longer halves to preserve suffix-link and transition invariants after appending a character.

**Exercise 8.** Which fields does `clone` copy from q and which does it modify?

**Answer:** Copies transitions, old `link`, and `firstPos`; sets `len[clone]=len[p]+1`, `occ[clone]=0`; redirects c-transitions pointing to q and sets `link[q]` and `link[cur]` to `clone`.

**Exercise 9.** Why is `occ[clone]=0`?

**Answer:** A clone merely splits an `endpos` class and does not represent a newly appended prefix; setting 1 would overcount.

**Exercise 10.** In `"abb"`, how many distinct substrings are there?

**Answer:** 5: `"a"`, `"b"`, `"ab"`, `"bb"`, `"abb"`.

**Exercise 11.** A state has `len=7` and `len(link)=3`. How many distinct substrings does it contribute?

**Answer:** `7−3=4`, corresponding to lengths 4, 5, 6, 7.

**Exercise 12.** What is the distinct-substring formula using suffix links?

**Answer:** `Σ_{v≠root}(len[v]−len[link[v]])`.

**Exercise 13.** How many distinct substrings does `"ababa"` have?

**Answer:** 9.

**Exercise 14.** How many distinct substrings does `"banana"` have?

**Answer:** 15.

**Exercise 15.** How does SAM check whether `"aba"` is a substring of `"ababa"`?

**Answer:** Start at root and follow transitions `'a'`, `'b'`, `'a'`; if all three exist, return `true`.

**Exercise 16.** How long does it take to check a query of length m on a built SAM?

**Answer:** O(m) on average with O(1) average Map lookups.

**Exercise 17.** Why must `occ` propagate in decreasing order of `len`?

**Answer:** Suffix links lead to states with smaller `len`; longer states must pass all counts to shorter states before those shorter states pass counts further up.

**Exercise 18.** In `"aaaa"`, how many times does `"aa"` occur?

**Answer:** 3 times, at `[0,2)`, `[1,3)`, `[2,4)`, with overlaps.

**Exercise 19.** In `"ababa"`, how many times do `"aba"` and `"bab"` occur?

**Answer:** `"aba"` occurs 2 times, `"bab"` occurs 1 time.

**Exercise 20.** How are `contains("")` and `occurrences("")` defined in the code?

**Answer:** `contains("")=true` by empty-substring convention; `occurrences("")` throws an exception to avoid confusion with `occ[root]`.

**Exercise 21.** What is the `ways[v]` formula counting nonempty paths?

**Answer:** `ways[v]=Σ_{v--c→u}(1+ways[u])`; `distinct count=ways[root]`.

**Exercise 22.** Why can `ways` be computed in decreasing `len` order?

**Answer:** Every transition goes to a state with larger `len`, so downstream values are already computed.

**Exercise 23.** In `"ababa"`, what are the 5th and 9th distinct substrings in code-point lexicographic order?

**Answer:** 5th is `"ababa"`, 9th is `"baba"`.

**Exercise 24.** In `kth`, why does each branch `c→u` have `1+ways[u]` choices?

**Answer:** One substring stops right after c, plus every string formed by appending a nonempty path starting at u.

**Exercise 25.** What is the longest repeated substring in `"ababa"`?

**Answer:** `"aba"` of length 3, occurring twice (overlapping).

**Exercise 26.** What is the longest repeated substring of `"aaaa"`?

**Answer:** `"aaa"` of length 3, occurring twice starting at 0 and 1.

**Exercise 27.** What is the longest common contiguous substring of `"banana"` and `"ananas"`?

**Answer:** `"anana"` of length 5.

**Exercise 28.** When LCS scanning B misses a transition, what must it do?

**Answer:** Follow suffix links until a transition exists or root is reached; at each fallback step set `matched=len[new state]`, then retry the current character.

**Exercise 29.** Why shouldn't `matched=len[state]` always be set in LCS?

**Answer:** A state may hold multiple substrings of different lengths; the actual suffix of B currently matched can be shorter than `len[state]`.

**Exercise 30.** For `"a🙂a🙂"`, how many code points, UTF-16 code units, and distinct substrings are there?

**Answer:** 4 code points, 6 UTF-16 code units, 7 distinct substrings.

**Exercise 31.** Maximum SAM states for a string of length `n≥2`?

**Answer:** At most `2n−1`.

**Exercise 32.** Why can SAM have O(n) states yet represent Θ(n²) distinct substrings?

**Answer:** Each state represents multiple substrings of different lengths, and the transition DAG can have many differently labeled paths converging at the same state.

**Exercise 33.** If you only need to search one pattern in one text, is SAM always the best choice?

**Answer:** No. KMP or single-pattern search can be simpler; SAM excels when one source string receives many queries or needs global substring statistics.

**Exercise 34.** When concatenating `"ab#cd"`, does substring `"b#c"` belong to either source string?

**Answer:** No. It exists only in the concatenated string; multi-string tasks must handle boundaries properly.

**Exercise 35.** Describe a small test suite to catch clone/`occ` bugs.

**Answer:** Use `"abb"`, `"banana"`, `"aaaa"`, `"ababa"`, empty string, and Unicode; enumerate all substrings by brute force, comparing distinct counts, per-substring frequencies, `kth`, and LCS against a second string.

## 19. Memorization Checklist

- [ ] Verify the problem asks for contiguous substrings, not subsequences.
- [ ] Understand a state is an **endpos-equivalence class**, not one substring.
- [ ] Root has `len=0, link=−1`; `last` is the state of the full current prefix.
- [ ] On extend, create `cur` with `len=oldLen+1` and initial `occ=1`.
- [ ] Walk suffix links to add missing transitions for the character.
- [ ] If `q` has `len[p]+1==len[q]`, set `link[cur]=q`.
- [ ] If `len[p]+1<len[q]`, create `clone`, copy `next`/`link`/`firstPos`, and set `occ=0`.
- [ ] Redirect c-transitions pointing to q along the suffix-link chain, and update `link` of q and `cur` to `clone`.
- [ ] Count distinct substrings via sum of `len[v]−len[link[v]]`, not state count.
- [ ] Count occurrences after propagating state counts in decreasing `len` order.
- [ ] Follow transitions from root to check substring membership and locate the end state.
- [ ] Count DAG paths via `ways[v]=Σ(1+ways[to])`.
- [ ] For `kth`, sort edges by code point and skip whole branches via `ways`.
- [ ] For repeated substring, select the state with `occ≥2` and largest `len`.
- [ ] For LCS, scan string B while tracking `matched` separately, falling back via suffix links.
- [ ] For Unicode, unify all `len`/`firstPos` in code points or your chosen unit.
- [ ] Distinguish the empty string in membership vs. occurrence counts.
- [ ] Test empty strings, length 1, repetitions, clone cases, emoji, and brute-force cross-checks.
- [ ] Claim only the optimality or complexity matching the actual API/implementation used.

## Conclusion

A **Suffix Automaton** represents all substrings of a fixed string using only **O(n)** states and transitions. Its core insight is not storing each substring in a separate node, but **grouping substrings with identical ending-position sets (`endpos`)** into one state spanning lengths `len(link)+1..len`, connecting classes via **suffix links**, and **cloning** whenever an existing class must split upon adding a character.

From those invariants follow powerful formulas and operations:

- **Distinct substring count:** `Σ(len[v]−len[link[v]])`.
- **Occurrence count:** propagate `occ` along suffix links, then look up the query's ending state.
- **k-th lexicographic substring:** DP path counts on the transition DAG.
- **Longest repeated substring:** pick a state with `occ≥2` and maximum `len`.
- **Longest common substring:** scan the second string, falling back via suffix links when a transition is missing.

When studying and implementing SAM, focus on mastering **cloning** through the `"abb"` example and distinguishing **state / endpos class / path from root**. That is the key to never confusing state count with substring count, and to handling frequencies, lexicographic ranking, and LCS correctly in **Advanced String Processing**.
