# Word Break (Dictionary Segmentation) — Sequence Dynamic Programming

**Word break (dictionary segmentation)** is the problem of determining whether a string can be partitioned into **contiguous, non-overlapping segments without skipping any character**, such that each segment is a valid word in a dictionary. Many variants also ask to **count the number of segmentations**, **find one using the fewest words**, **reconstruct a solution**, or **list all segmentations**.

The problem belongs to **sequence dynamic programming** because deciding a split point at index `i` relates to solutions for the **prefix** or **suffix** before/after that point. The essence is not trying lots of spaces, but **memoizing results for already-solved prefixes**, avoiding re-solving the same prefix repeatedly.

Example:

~~~text
s = "catsanddog"
D = {"cat", "cats", "and", "sand", "dog"}

Two valid segmentations:
  cat | sand | dog
  cats | and | dog

Possible?                Yes
Distinct segmentations?  2
Fewest words?            3
~~~

**A word may be reused repeatedly** in the standard lesson examples. Every word in the dictionary must be **non-empty**. By convention, the empty string has **one empty segmentation** using 0 words; if a particular problem forbids empty segmentation, adjust the base case and specification accordingly.

## 1. Exact Problem Statement

Given a string **S** of length `n` in the chosen index unit, and a dictionary set **D** of **non-empty** strings. Find a sequence of boundaries:

**0 = p₀ < p₁ < ... < pₖ = n**

such that for every `j` from 1 to k, the slice **S[pⱼ₋₁:pⱼ]** belongs to D.

The original string is then segmented into:

**S[p₀:p₁] | S[p₁:p₂] | ... | S[pₖ₋₁:pₖ]**.

Important conditions:

- The words must cover **all of S**, without skipping a character at the start, middle, or end.
- Word order **preserves the character order of the original string**; this is not finding a subset of words that can be rearranged.
- Each word is matched **exactly** under the specified string comparison rules; do not silently strip accents, fix typos, or ignore whitespace.
- Since D is a **set**, listing the same word twice does not create two new segmentations.
- Two segmentations count as distinct if their **boundary sequences** differ. For example, `"aaaa"` can split as `"a|aaa"` or `"aa|aa"`, which are two distinct segmentations.
- The standard version **does not limit how many times each word is used**. If each word can be used at most once, string index alone as state may be insufficient; you must track remaining dictionary supply.

Common output variants:

| Variant | Question | Example value for `"catsanddog"` |
| --- | --- | --- |
| **Existence** | Does any segmentation cover all of S? | true |
| **Counting** | How many valid cut-position sequences exist? | 2 |
| **Minimum** | What is the fewest number of words needed? | 3 |
| **Reconstruction** | What is one concrete optimal segmentation? | [cat, sand, dog] |
| **Enumeration** | Which segmentations are valid? | Both ways shown above |

All these questions can use the same split-point graph, while their **aggregation operations** differ: OR, sum of ways, or min.

## 2. Prefix-Based DP State Design

Number the boundaries from **0 to n**. Index `i` represents the prefix **S[0:i)** of `i` characters under the algorithm's indexing convention.

Define:

- **`possible[i]`**: does at least one valid segmentation exist for prefix `S[0:i)`?
- **`ways[i]`**: number of valid segmentations of prefix `S[0:i)`.
- **`minWords[i]`**: minimum number of words to segment prefix `S[0:i)`; **∞** if unreachable.
- **`parent[i]`**: the cut index right before the last word in a solution achieving `minWords[i]`, used for reconstruction.

**Base conditions:**

~~~text
possible[0] = true
ways[0]     = 1
minWords[0] = 0
parent[0]   = unused

For i = 1..n:
    possible[i] = false
    ways[i]     = 0
    minWords[i] = infinity
    parent[i]   = undefined
~~~

Why **`ways[0]=1`**: there is **one** empty word sequence forming the empty string. This does not mean a word has been picked; it is the **identity element** for summing ways as words are attached.

### Recurrence by last word

Consider a cut point `j` with **0 ≤ j < i**. If **S[j:i) ∈ D**, we can segment prefix `S[0:j)` first and then append the last word `S[j:i)`.

Formulas:

**`possible[i]` = OR of `possible[j]` over all `j` where `S[j:i) ∈ D`.**

**`ways[i]` = sum of `ways[j]` over all `j` where `S[j:i) ∈ D`.**

**`minWords[i]` = `min(minWords[j] + 1)`** over all `j` with **`possible[j] = true`** and **`S[j:i) ∈ D`**.

If no candidate exists, `possible[i]` remains false, `ways[i]=0`, and `minWords[i]` remains ∞.

Two separate conditions must hold to transition from `j` to `i`: **the last word must exist in the dictionary** and **the preceding prefix must be segmentable**. Finding a word matching a suffix alone is not enough to conclude the whole string segments.

### Why aren't cases double-counted?

Every valid segmentation of `S[0:i)` has a **unique last cut point `j`**. Different `j` give different boundary sequences, so the solution groups do not overlap. Removing the last word `S[j:i)` from a segmentation yields a unique segmentation of prefix `S[0:j)`. Conversely, appending the last word to a prefix segmentation yields a unique segmentation of `S[0:i)`.

Hence summing **`ways[j]`** over valid last cut points counts **each segmentation exactly once**. This is why DP counting differs from iterating dictionary words carelessly and accidentally counting duplicate copies of a word.

## 3. Tracing the DP Table on `"catsanddog"`

Suppose:

~~~text
S = c a t s a n d d o g
i = 0 1 2 3 4 5 6 7 8 9 10  (boundaries)

D = {cat, cats, and, sand, dog}
~~~

Successful transitions:

- From **0 → 3** via `"cat"`.
- From **0 → 4** via `"cats"`.
- From **3 → 7** via `"sand"`.
- From **4 → 7** via `"and"`.
- From **7 → 10** via `"dog"`.

Diagram:

~~~text
           "cat"       "sand"       "dog"
      0 ----------> 3 ----------> 7 ----------> 10
       \                         ^
        \ "cats"        "and"   /
         ----------> 4 ---------
~~~

State table at key boundaries:

| Boundary i | Prefix | `possible[i]` | `ways[i]` | `minWords[i]` |
| ---: | --- | --- | ---: | ---: |
| 0 | "" | true | 1 | 0 |
| 3 | "cat" | true | 1 | 1 |
| 4 | "cats" | true | 1 | 1 |
| 7 | "catsand" | true | 2 | 2 |
| 10 | "catsanddog" | true | 2 | 3 |

Boundaries 1, 2, 5, 6, 8, 9 are unreachable under D and have `ways=0`. At boundary 7, both `"cat|sand"` and `"cats|and"` finish there, so `ways[7]=1+1=2`. Adding `"dog"` extends both to `ways[10]=2`.

If only existence is needed, you can return **true** as soon as `possible[10]` becomes true. If counting, do not stop upon finding the first way: you must aggregate **all** valid cut paths leading to n.

To get a **fewest-words** segmentation, store `parent` for transitions that improve `minWords`. When two candidates have equal word count, tie-breaking must be defined: keep the earlier-discovered option, pick lexicographic order, or another criterion.

## 4. Two Equivalent DP Implementation Directions

### Top-down: recursion with memoization

Define **`can(i)`** as "can the suffix starting at `i` be segmented completely?". Then:

~~~text
can(n) = true

can(i):
    if memo[i] is already computed: return memo[i]
    try every word w matching right from position i
    if can(i + length(w)) == true:
        memo[i] = true
        return true
    memo[i] = false
    return false
~~~

Because every word is non-empty, `i` strictly **increases** across recursive calls. Therefore there are no cyclic dependencies. Without memoization, the same suffixes can be re-solved many times, producing an **exponential** search tree.

Top-down is convenient when only a small fraction of states are visited, or when thinking in terms of choosing the **first word of the suffix**. Drawback: recursion depth can reach `O(n)`, risking stack overflow on very long strings in some environments.

### Bottom-up: filling the table left-to-right

Direct implementation of the ending-word recurrence:

~~~text
dp[0] = true

for i = 1..n:
    for j = 0..i-1:
        if dp[j] and S[j:i) in D:
            dp[i] = true
            break
~~~

For **counting**, replace OR with addition; for **min**, replace with min and save `parent`. Keep checking all valid cut points when counting all ways, never breaking early upon finding one way.

Another bottom-up approach is **pushing forward from reachable prefixes to next positions**:

~~~text
dp[0] = true

for start = 0..n-1:
    if dp[start] == false: continue

    for each word w matching at start:
        end = start + length(w)
        dp[end] = true
~~~

This direction pairs naturally with a **Trie**: from each reachable boundary, walk through the following characters and discover all words starting there.

**Important:** pull-based bottom-up (to `i`) and push-based bottom-up (from `start`) are merely **two execution orders** over the exact same transition edges. Both are valid because edges always go from smaller to larger positions (non-empty words).

## 5. Counting Segmentations and Large Numbers

With dictionary **D={"a","aa","aaa"}** and string **S="aaaa"**, the segmentations are:

~~~text
a | a | a | a
a | a | aa
a | aa | a
aa | a | a
aa | aa
a | aaa
aaa | a
~~~

**Total 7 ways.** Fewest words is 2, e.g. `"a|aaa"`, `"aa|aa"`, or `"aaa|a"`.

If the string has many `'a'`s and the dictionary has multiple word lengths, the number of ways grows very quickly. For instance, with `D={"a","aa"}`, the ways for a string of n `'a'`s follow a Fibonacci-like recurrence. For large n, counts can overflow **`int`** or **`long`**.

When the problem asks for **exact counts**, Java should use **`BigInteger`** if sizes allow. If the problem asks for **modulo M**, update:

**`ways[end] = (ways[end] + ways[start]) mod M`**.

Remember, however: **`ways[end] mod M = 0` does not prove `end` is unreachable**. The true count could be a non-zero multiple of M. When also needing **existence** or **min**, keep a separate `possible` flag or reachability state independent of modular counts.

### Dictionary containing "duplicates" of the same word

If the user supplies `D=["cat","cat","sand","dog"]`, listing `"cat"` twice does not mean `"cat|sand|dog"` has two distinct segmentations. If the spec treats the dictionary as a **set of valid words**, **deduplicate** or mark word endings in the Trie with a boolean, rather than counting duplicate input entries.

Only if a problem truly treats each dictionary entry as a **distinct option with its own identity** should the counting logic change. Standard Word Break counts by **cut boundaries**.

## 6. Finding Minimum Words and Reconstructing a Solution

For `S[0:i)`, define `minWords[i]` as the fewest words; initially `minWords[0]=0`, and all other positions **INF**.

When finding a word `S[j:i) ∈ D` with `j` reachable:

~~~text
candidate = minWords[j] + 1

if candidate < minWords[i]:
    minWords[i] = candidate
    parent[i] = j
~~~

Once done, if `minWords[n]` is INF then **no segmentation exists**. If a solution exists, start at `i=n` and repeat:

1. Read **`j=parent[i]`**.
2. Append word **`S[j:i)`** to the result list.
3. Set **`i=j`**.
4. When `i=0`, reverse the list since we walked backwards from the last word to the first.

Example **`"abcdef"`** with `D={"abcd","abc","def","e","f"}`:

- Segmentation **`abcd|e|f`** is valid, using **3 words**.
- Segmentation **`abc|def`** is valid, using **2 words**.
- Because the goal is min, DP returns **2**, even though the first word `"abcd"` is longer than `"abc"`.

A `possible` flag alone cannot reconstruct the segmentation; `parent` or recomputing/backtracking the DP table is needed to determine the choices. If the problem wants **all minimum-word segmentations**, store multiple predecessors or use a dedicated traceback algorithm.

### Tie-breaking rule

When multiple ways share the same `minWords`, this lesson uses a simple rule: **update `parent` only when finding a strictly smaller word count**. On ties, keep the earlier-discovered path. This result is **deterministic for a fixed traversal order**, yet **not necessarily lexicographically smallest**.

If a problem asks for "fewest-word segmentation that is lexicographically smallest", you cannot rely on an arbitrary tie-breaker; you must incorporate lexicographic ordering into path state/comparison or design a proven priority reconstruction.

## 7. Optimizing Word Lookups with a Trie

The basic formula checks every pair `(j,i)` with `0≤j<i`. There are **`O(n²)`** pairs. However, checking "is `S[j:i)` in the dictionary?" is not always `O(1)`.

In modern Java, **`String.substring`** allocates a new string and copies slice data proportional to segment length. Looking up in `HashSet<String>` also hashes the substring. Hence an implementation checking every substring can take up to **`O(n³)`** worst-case total time when accounting for substring creation and hashing, even though there are only `O(n²)` pairs.

A **Trie (prefix tree)** eliminates excessive substring creation:

- Each node corresponds to a prefix of one or more words.
- An edge is a character / Unicode code point.
- A node is marked **terminal** if the path from the root forms a complete word.
- From a reachable boundary `start`, walk through code points of `S[start:]` along Trie edges.
- Whenever hitting a terminal node at `end`, we have a valid word `S[start:end)` and can update `DP[end]`.
- When no matching edge exists, **stop immediately** at `start` because no dictionary word starts with the current prefix.

For example, a Trie containing `"cat"` and `"cats"`: reading `c→a→t`, the `"cat"` node is terminal; continuing to `s`, `"cats"` is also terminal. We get both cut points without allocating two full substrings.

### Cost in terms of maximum word length

Let:

- **n**: code point length of the input string;
- **L**: maximum code point length of a word in D;
- **S**: total code point length of dictionary words inserted into the Trie.

Building the Trie takes **O(S)** edge operations under an expected `O(1)` `Map` lookup model. For each `start`, we traverse at most L characters or stop on a missing edge, so at most **O(nL)** edge steps occur, plus O(n) DP states.

Thus time in the unit-cost Map-op and unit-arithmetic model is **O(S+nL)**, instead of testing substrings up to length n. Memory is **O(S+n)** for the Trie, input code points, and DP tables, **excluding `BigInteger` bit lengths** and output results.

If L is very large and words share long prefixes, `O(nL)` can still approach `O(n²)`. If D is large yet few words match, early termination in the Trie helps significantly.

**Note:** `BigInteger` addition cost scales with bit length, so actual bit time of the exact-counting variant can exceed the `O(nL)` operation model.

## 8. Java 17+: Complete Program Using Trie and DP

The program below answers all requirements **simultaneously**:

- **`possible`**: can the string be fully segmented?
- **`ways`**: **exact** number of segmentations, using `BigInteger`.
- **`minWords`**: fewest words if segmentable, or `-1` if no solution.
- **`oneMin`**: reconstructs one segmentation using the fewest words.

To support characters outside the Basic Multilingual Plane (such as emojis), the code operates on an array of **Unicode code points** from `String.codePoints()`, avoiding `char` indices that split a surrogate pair. Dictionary matching remains **exact**: the program does not auto-normalize Unicode or interpret language rules.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class DictionaryWordBreakDemo {

    record Answer(boolean possible, BigInteger ways,
                  int minWords, List<String> oneMin) {}

    static final class TrieNode {
        final Map<Integer, TrieNode> next = new HashMap<>();
        boolean terminal = false;
    }

    static Answer analyze(String text, Collection<String> dictionary) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(dictionary, "dictionary");

        // Build a trie. Repeated dictionary words do not create
        // extra segmentations: terminal is a boolean.
        TrieNode root = new TrieNode();
        for (String word : dictionary) {
            Objects.requireNonNull(word, "dictionary word");
            if (word.isEmpty()) {
                throw new IllegalArgumentException(
                        "Dictionary words must be nonempty");
            }

            TrieNode node = root;
            for (int cp : word.codePoints().toArray()) {
                node = node.next.computeIfAbsent(
                        cp, ignored -> new TrieNode());
            }
            node.terminal = true;
        }

        // Indices refer to Unicode code points, not UTF-16 char units.
        int[] codePoints = text.codePoints().toArray();
        int n = codePoints.length;

        boolean[] reachable = new boolean[n + 1];
        BigInteger[] ways = new BigInteger[n + 1];
        int[] minWords = new int[n + 1];
        int[] parent = new int[n + 1];

        Arrays.fill(ways, BigInteger.ZERO);
        Arrays.fill(minWords, Integer.MAX_VALUE);
        Arrays.fill(parent, -1);

        reachable[0] = true;
        ways[0] = BigInteger.ONE;
        minWords[0] = 0;

        // Forward DP: only traverse trie from reachable boundaries.
        for (int start = 0; start < n; start++) {
            if (!reachable[start]) {
                continue;
            }

            TrieNode node = root;
            for (int pos = start; pos < n; pos++) {
                node = node.next.get(codePoints[pos]);
                if (node == null) {
                    break;
                }
                if (!node.terminal) {
                    continue;
                }

                // A whole dictionary word spans [start, end).
                int end = pos + 1;
                reachable[end] = true;
                ways[end] = ways[end].add(ways[start]);

                int candidate = minWords[start] + 1;
                if (candidate < minWords[end]) {
                    minWords[end] = candidate;
                    parent[end] = start;
                }
            }
        }

        if (!reachable[n]) {
            return new Answer(false, BigInteger.ZERO, -1, List.of());
        }

        // Reconstruct the minimum-word segmentation backwards.
        List<String> pieces = new ArrayList<>();
        for (int end = n; end > 0; ) {
            int start = parent[end];
            if (start < 0) {
                throw new IllegalStateException("Broken parent chain");
            }
            pieces.add(new String(codePoints, start, end - start));
            end = start;
        }
        Collections.reverse(pieces);

        return new Answer(
                true, ways[n], minWords[n], List.copyOf(pieces));
    }

    public static void main(String[] args) {
        List<String> animals = List.of(
                "cat", "cats", "and", "sand", "dog");

        System.out.println("catsanddog: "
                + analyze("catsanddog", animals));
        System.out.println("catsandog: "
                + analyze("catsandog", animals));

        List<String> pineapple = List.of(
                "apple", "pen", "applepen", "pine", "pineapple");
        System.out.println("pineapplepenapple: "
                + analyze("pineapplepenapple", pineapple));

        System.out.println("aaaa: "
                + analyze("aaaa", List.of("a", "aa", "aaa")));
        System.out.println("cars: "
                + analyze("cars", List.of("car", "ca", "rs")));
        System.out.println("abcdef: "
                + analyze("abcdef", List.of("abcd", "abc", "def", "e", "f")));

        System.out.println("empty: "
                + analyze("", List.of("cat")));
        System.out.println("unicode: "
                + analyze("café🥭sữa", List.of("café", "🥭", "sữa")));
    }
}
~~~

Save to **UTF-8** encoded file **DictionaryWordBreakDemo.java**, compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 DictionaryWordBreakDemo.java
java DictionaryWordBreakDemo
~~~

Output in the auto-generated `toString()` format of Java records:

~~~text
catsanddog: Answer[possible=true, ways=2, minWords=3, oneMin=[cat, sand, dog]]
catsandog: Answer[possible=false, ways=0, minWords=-1, oneMin=[]]
pineapplepenapple: Answer[possible=true, ways=3, minWords=3, oneMin=[pine, applepen, apple]]
aaaa: Answer[possible=true, ways=7, minWords=2, oneMin=[a, aaa]]
cars: Answer[possible=true, ways=1, minWords=2, oneMin=[ca, rs]]
abcdef: Answer[possible=true, ways=2, minWords=2, oneMin=[abc, def]]
empty: Answer[possible=true, ways=1, minWords=0, oneMin=[]]
unicode: Answer[possible=true, ways=1, minWords=3, oneMin=[café, 🥭, sữa]]
~~~

**Part-by-part explanation:**

1. **`TrieNode`** uses `Map<Integer,TrieNode>` to link by **Unicode code point**. A terminal node means the path from the root forms a word. Because `terminal` is a boolean, duplicate words in the dictionary input do not multiply way counts.
2. **`reachable[start]`** verifies the prefix before `start` can be segmented. If false, no valid path goes from `start` to `end` to form a complete segmentation of prefix `end`.
3. Each time a **terminal is hit at `pos`**, the valid word ends at **`end=pos+1`**. Transitions go from smaller `start` to larger `end`, so DP is processed in valid order.
4. **`ways[end] += ways[start]`** adds the ways to segment the prefix before the matched word. Multiple `start`s can lead to the same `end`, so add rather than overwrite.
5. **`minWords[end]`** changes only when finding a *strictly smaller* word count. On ties, the earlier-discovered option is kept; since `start` increases in order, the example output is deterministic.
6. **`parent[end]`** records the `start` of the last word in the min-word option. At the end, trace `parent` backwards and call **`new String(codePoints,start,len)`** to recover words on exact code point boundaries.
7. If **`n=0`**, no transitions occur; `reachable[0]=true`, `ways[0]=1`, `minWords[0]=0`, and the word list is empty. If `n>0` and unsegmentable, `Answer` returns **`false/0/−1/[]`**.
8. The program **does not modify input strings** or the dictionary. Allocation cost is primarily the Trie, DP arrays, `codePoints` array, and recovered strings.

**The `"pineapplepenapple"` result** has three segmentations: `"pine|apple|pen|apple"`, `"pine|applepen|apple"`, and `"pineapple|pen|apple"`. The latter two use three words; with the code's update order, one min result is **`[pine, applepen, apple]`**.

## 9. Proof of DP Correctness

View boundaries **0,1,...,n** as vertices of a **directed acyclic graph (DAG)**. Draw an edge **i→j** when **i<j** and **S[i:j) ∈ D**. Each edge represents picking a word spanning position `i` to `j`.

Now:

- A **valid segmentation** corresponds bijectively to a path from vertex 0 to vertex n.
- A path from 0 to n corresponds bijectively to a cut-point sequence and hence a segmentation.
- Every edge increases position because words are non-empty, so there are **no cycles**.
- Iterating `i` ascending is a **topological order** of the graph.

### Proof for existence

Invariant: before processing `start`, `reachable[start]` is true if and only if a path exists from 0 to `start`. Base `reachable[0]=true` corresponds to the empty path. Every edge from `start` to `end` is applied when `reachable[start]=true`, marking `end` reachable by a valid path. Conversely, any path to `end` has a final edge `start→end`; since `start<end`, the prefix to `start` was already processed, and that edge marks `end`.

### Proof for count of ways

Invariant: `ways[i]` is the number of distinct paths from 0 to `i` after all predecessors smaller than `i` are processed. Paths to `end` are partitioned by **their final edge `start→end`**. The number of paths ending via that edge is `ways[start]`; summing over valid `start`s captures all paths without overlap. Base `ways[0]=1` corresponds to the single empty path.

### Proof for `minWords`

Each edge corresponds to **adding one word**, so word count equals edge count along the path. A shortest path (in edge count) to `end` must have a final edge `start→end`. Before that edge, the prefix path to `start` must be optimal; otherwise substituting a shorter path to `start` would improve the whole path. Thus:

**`minWords[end] = min(minWords[start]+1)`** over all valid edges.

Ascending traversal finishes predecessors before use. The `parent` chain records edges of a shortest path. Induction on index shows all three quantities are correct upon finishing at `n`.

**Note:** if each word has an arbitrary non-negative cost, the same DAG supports min-cost DP via **`minCost[start]+cost(word)`**. If a constraint cannot be represented solely by current position (such as word usage limits), this proof is no longer sufficient without augmenting the state.

## 10. Complexity and Implementation Choices

| Approach | Main work | Typical analyzed time | Auxiliary memory |
| --- | --- | --- | --- |
| Try all cuts without memo | Yes/no decision tree at boundaries | Can be **exponential** | Depends on recursion/results |
| DP over all `j<i`, assuming `O(1)` word check | `O(n²)` boundary pairs | **`O(n²)`** under `O(1)` word-check model | `O(n)` + dictionary |
| Java 17 DP creating substrings for every pair | `O(n²)` substrings, hashes, lookups | Up to **`O(n³)`** including string build/lookup cost | `O(n)` DP, temporary strings |
| Trie + forward DP | Build Trie then scan from reachable cuts | **`O(S+nL)`** expected Map ops | **`O(S+n)`**, excluding `BigInteger` size |
| DP iterating word set at each position | Try each word at each reachable position | Depends on word count and total match length | `O(n)` + dictionary |

In the table, **S** is total dictionary word length in code points, **L** is maximum word length, and **n** is input code point count.

**Exact counting cost:** total counts can grow huge. `BigInteger` performs addition proportional to bit count, not always constant time. Hence `O(S+nL)` bounds edge accesses and state updates in a unit-arithmetic model; actual bit-level time and `BigInteger` memory can be larger.

**Enumerating all ways cost:** even after computing the count with DP, printing all segmented sentences costs at least **output size**. If ways grow exponentially, no algorithm listing all segmentations can run in `O(n²)` for large n.

**Reconstructing one min way cost:** tracing `parent` backwards over the chosen words, then building strings from `codePoints` slices. Total code points recovered is `n`, so constructing output words takes **`O(n)`** overall.

## 11. Why Is Greedy Longest-Word-First Often Wrong?

A seemingly fast approach is, at the current position, always picking the **longest word** matching the remaining string, then advancing. This rule guarantees neither finding a valid solution nor using the fewest words.

### Counterexample for existence

~~~text
S = "cars"
D = {"car", "ca", "rs"}

Greedy longest-first:
  "car" | "s"    -> "s" is not in D -> fails

A valid segmentation:
  "ca" | "rs"    -> succeeds
~~~

Choosing `"car"` because it is longer than `"ca"` destroys the ability to segment the rest. A valid split point must be judged by **whether the entire suffix can be segmented**, not just the length of the current word.

### Counterexample for fewest words

~~~text
S = "abcdef"
D = {"abcd", "abc", "def", "e", "f"}

Greedy longest-first:
  "abcd" | "e" | "f" -> 3 words

Optimal:
  "abc" | "def"      -> 2 words
~~~

Greedy finds a valid segmentation yet is **suboptimal**. This is why `minWords` DP is needed instead of keeping a single local choice.

**Conclusion:** there is no "longest-word-first" strategy that works for every dictionary. A greedy strategy needs a proven structural condition (such as specific prefix properties), not length intuition.

## 12. Unicode, Case Sensitivity, Diacritics, and Whitespace

### UTF-16 `char` vs. Unicode code point

Java `String` stores data in UTF-16 units. A non-BMP character, like **🥭**, uses **two `char`s** while being **one code point**. Using `String.length()` and `charAt()` as "user character" indices can split right between the two halves of a surrogate pair.

The program in Section 8 uses **`text.codePoints().toArray()`** and a Trie keyed by `int` code point, so cut indices align with code points; **`new String(int[] codePoints, offset, count)`** recovers valid strings on code point boundaries.

Still, **code point differs from grapheme cluster**: a visible character may comprise multiple code points, such as a base letter plus combining mark. If an application must split on user-perceived units, proper grapheme segmentation rules are needed, not `codePoints` alone.

### Unicode normalization

Two visually identical strings can have different Unicode representations:

- `"é"` as one precomposed code point.
- `"e"` + combining acute accent as two code points.

**Exact** matching treats them as different. If business logic treats them as equivalent, normalize **both the input string and the dictionary** to the same form, e.g. **`Normalizer.Form.NFC`**, **before** running DP. When normalization changes lengths/boundaries, returned positions pertain to the normalized string unless mapped back to the original.

### Case and Vietnamese diacritics

Do not assume `"Cat"` equals `"cat"` or `"sua"` equals `"sữa"`. Case folding requires defining a **`Locale`** and business rules. Stripping diacritics silently can merge distinct words in the normalized dictionary, skewing counts.

### Whitespace and punctuation

Theoretical word break usually receives a whitespace-free string. If S contains spaces, the algorithm treats them as code points that must be covered: dictionary words must contain those spaces at matching spots, or a preprocessing step must strip/normalize spaces per **specification**. Do not silently discard punctuation/spaces and claim to have segmented the original string.

## 13. Common Variants

### Existence only

Use `boolean possible[]` and stop as soon as `possible[n]` becomes true, or use memoization. No `BigInteger`, `parent`, or minimum word count needed. In many cases, this variant is noticeably lighter.

### Count modulo M

Use `int`/`long` and take modulo on each addition. If M can be large, avoid overflow in the addition prior to modulo. Never infer existence from `waysModulo==0`.

### Count ways using exactly k words

One position dimension is insufficient; use state **`ways[i][k]`**. For a word from `start` to `end`, transition:

**`ways[end][k+1] += ways[start][k]`**.

Sum over suitable `k` per requirements. If `k` is bounded, account for **`O(nK)`** state complexity plus the cost of inspecting edges/words beyond state count.

### Count ways achieving the fewest words

Track **`minWords[i]`** and **`countMin[i]`** simultaneously:

- If `candidate < minWords[end]`: update `minWords[end]` and set `countMin[end]=countMin[start]`.
- If `candidate == minWords[end]`: add `countMin[start]`.
- If `candidate > minWords[end]`: do not add to optimal count.

Initialize `minWords[0]=0`, `countMin[0]=1`. For `"catsanddog"`, both ways use 3 words so **`countMin[n]=2`**. For `"aaaa"` and `D={"a","aa","aaa"}`, `minWords=2` while **`countMin[n]=3`** (`a|aaa`, `aa|aa`, `aaa|a`), different from **`ways[n]=7`**.

### Words with weights or costs

If each word `w` has cost `cost(w)`, replace `minWords` with **`minCost`** and update:

**`minCost[end] = min(minCost[end], minCost[start] + cost(w))`**.

Because edges increase position, the transition graph is a DAG; boundary-order DP still works even with negative costs, provided only finite paths from 0 to n are considered and no empty edges are added. To minimize word count then minimize cost, state/optimality comparison must compare a **tuple of criteria** in priority order.

### Output all segmented sentences

Precompute **`possibleSuffix[i]`** to prune branches leading to unsegmentable suffixes, then DFS all matching words and record word sequences. Output count can still be exponential; consider **capping solutions**, paginating, or counting only if full enumeration is not strictly required.

### Each word may be used at most once

The standard problem allows word reuse. If each dictionary entry has limited usage, the state must record remaining counts or used-word set; for tiny dictionaries, a bitmask works. A single position index `i` is **not enough**, because two paths reaching `i` using different word subsets have different future options.

### One dictionary, many query strings

You can **build the Trie once** and reuse it across multiple input strings. Each string still needs its own DP table, without rebuilding the Trie. If the dictionary updates frequently, ensure the Trie reflects the current version before serving queries.

## 14. Edge Cases and Test Suite

| String S | Dictionary D | Possible | Ways | Fewest words | One way |
| --- | --- | --- | ---: | ---: | --- |
| "" | {"cat"} | true | 1 | 0 | [] |
| "a" | {} | false | 0 | — | [] |
| "abc" | {"abc"} | true | 1 | 1 | [abc] |
| "catsanddog" | {"cat","cats","and","sand","dog"} | true | 2 | 3 | [cat,sand,dog] |
| "catsandog" | {"cat","cats","and","sand","dog"} | false | 0 | — | [] |
| "aaaa" | {"a","aa","aaa"} | true | 7 | 2 | [a,aaa] |
| "cars" | {"car","ca","rs"} | true | 1 | 2 | [ca,rs] |
| "abcdef" | {"abcd","abc","def","e","f"} | true | 2 | 2 | [abc,def] |
| "café🥭sữa" | {"café","🥭","sữa"} | true | 1 | 3 | [café,🥭,sữa] |

The dash "—" in the fewest-words column means **no solution**, not 0 words. In the sample API, `minWords` takes **`-1`** for that case.

### Randomized testing with a reference oracle

For short strings `n≤10` and a small dictionary, you can try **every cut position** via backtracking to get the full list of segmentations. Then cross-check:

1. Does `possible[n]` equal "number of segmentations > 0"?
2. Does `ways[n]` equal the number of segmentations?
3. Does `minWords[n]` equal the minimum word count among segmentations?
4. Does joining `oneMin` reproduce `S` identically?
5. Is every word in `oneMin` present in `D`?
6. When dictionary input has duplicate entries, does the count stay unchanged under set semantics?
7. On words with emojis or Vietnamese accents, does any cut split a surrogate pair?

Test strings that **fail near the end**, not only ones failing at the very first character. For example, `"catsandog"` has valid prefixes yet lacks a final word covering the rest.

## 15. Common Pitfalls

1. **Forgetting `ways[0]=1`.** Counting DP cannot form positive counts from the empty string.
2. **Confusing `[start,end)` bounds.** `end` is the index immediately after the word, not the last character's index.
3. **Returning true as soon as one word matches.** Must verify the prefix/suffix around that word also segments.
4. **Using greedy longest-first without proof.** `"cars"` and `"abcdef"` are counterexamples.
5. **Not memoizing visited suffixes.** Brute-force trial repeats the exact same subproblems exponentially.
6. **Counting a segmentation multiple times due to duplicate dictionary entries.** Standard version uses a set of words, not duplicate counts.
7. **Stopping after the first way when counting.** Valid only for existence, not counting.
8. **Using `int` or `long` for unbounded way counts.** Can overflow; use `BigInteger` or modulo per spec.
9. **Using `ways modulo == 0` to conclude non-existence.** Reachability and modular count must be tracked separately.
10. **Allowing empty words in an unlimited-reuse model.** Creates self-loops `i→i`, breaking DP order and causing infinitely many word sequences.
11. **Forgetting empty `S`.** Under lesson convention, there is one empty segmentation and `min=0`.
12. **Assuming every distinct word can be used once.** Standard version allows unlimited reuse; state must change if prohibited.
13. **Treating substring operations as `O(1)` in Java.** Creating/allocating/hashing substrings scales with length.
14. **Confusing Unicode code points with `char` or visible characters.** Can split emojis or combining marks wrongly.
15. **Normalizing only the dictionary without normalizing the input.** Both sides must use the same matching rules.
16. **Storing only `minWords` when asked to print the segmentation.** Must keep `parent` or reconstruct from DP tables.
17. **Claiming min-tie solution is lexicographically smallest.** Must design and implement a true tie-breaker.
18. **Enumerating all ways without checking output size.** Can exceed time/memory because counts grow exponentially.
19. **Missing null checks on dictionary elements.** In Java APIs, nulls need an explicit contract.
20. **Applying position-only DP when word usage counts or used sets are constrained.** Position alone lacks state for future choices.

## 16. Self-Check Questions

**Question 1.** With `S="leetcode"`, `D={"leet","code"}`, what are existence and fewest-words results?  
**Answer:** Existence=true, `minWords=2`, segmentation `[leet,code]`.

**Question 2.** Why is `ways[0]=1` instead of 0?  
**Answer:** There is one way to segment the empty string into an empty word sequence; this lets attaching the first word produce positive counts.

**Question 3.** In the `ways[i]` formula, why doesn't summing `ways[j]` over all `j` with `S[j:i) ∈ D` double-count?  
**Answer:** Every segmentation has a unique final cut point `j`; solution groups indexed by `j` are disjoint.

**Question 4.** Given `S="aaaa"`, `D={"a","aa","aaa"}`. How many segmentations and what is the minimum word count?  
**Answer:** 7 ways, minimum 2 words. There are 3 optimal two-word ways: `a|aaa`, `aa|aa`, `aaa|a`.

**Question 5.** Why must updating `minWords[end]` check that `minWords[start]` is reachable?  
**Answer:** If `start` cannot be segmented, we cannot extend a path through `start` with another word, and adding 1 to an infinity sentinel can overflow or create fake solutions.

**Question 6.** Does a dictionary listing `"cat"` twice increase the segmentation count in standard Word Break?  
**Answer:** No. The dictionary is treated as a set of valid words; segmentations are distinguished by cut positions, not dictionary entry multiplicity.

**Question 7.** Why does a Trie help match multiple words sharing prefixes?  
**Answer:** The Trie shares prefix edges; from `start` we walk the string once along edges and record terminal nodes, without creating new substrings for each ending index.

**Question 8.** If asked to list all segmentations of a very long string with many ways, does `O(nL)` DP guarantee listing them all in `O(nL)`?  
**Answer:** No. Enumeration costs proportional to total output size, which can be exponential, so you cannot look only at state-computation cost.

**Question 9.** For `"cars"` and `D={"car","ca","rs"}`, is greedy longest-word-first right?  
**Answer:** No. Greedy picks `"car"`, leaving `"s"` unsegmentable; DP finds `"ca|rs"`.

**Question 10.** With one dictionary queried across many inputs, what reuse optimization makes sense?  
**Answer:** Build the Trie once for the fixed dictionary version, then compute a fresh DP table for each input string.

## 17. Summary

**Word Break = dynamic programming over string cut boundaries.** State `i` describes processing prefix `S[0:i)`. Edge `i→j` is valid when slice `S[i:j)` is in the dictionary.

- **Existence:** **OR** of valid predecessors.
- **Counting:** sum **`ways`** of all predecessors; base **`ways[0]=1`**.
- **Fewest words:** **`min(minWords[prev]+1)`** and store **`parent`** for reconstruction.
- **Trie:** from each reachable boundary, walk matching prefixes to cut substring checks; operation time is typically **`O(S+nL)`**.
- **Empty string:** by convention has one empty segmentation; **the dictionary must not contain the empty word** in an unlimited-reuse model.
- **Unicode:** clarify index unit and normalization rules; in Java, code points avoid splitting surrogate pairs.
- **When problem rules change:** single-use words, weights, lexicographic order, or listing all ways require adjusting states, traceback, and complexity analysis.

Most importantly, **each prefix result is computed once and reused**. That eliminates redundant exponential trials while letting you switch between "is it segmentable?", "how many ways?", and "which is best?" simply by picking the right aggregation, base case, and traceback data.
