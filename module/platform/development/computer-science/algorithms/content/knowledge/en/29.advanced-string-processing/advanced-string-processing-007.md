# Counting Distinct Substrings and Occurrences

## Scope and Objectives

In **Advanced String Processing**, two questions often appear together yet are **not synonymous**:

1. How many **contiguous, nonempty, distinct substrings** does a string s have (*distinct nonempty substrings*)?
2. How many **times** does a specific substring p appear in s (*number of occurrences*)?

For example, `s = "ababa"` has **9 distinct nonempty substrings**, whereas the total number of **occurrences** across all nonempty substrings is **15**, since some substrings occur multiple times. In particular, `p = "aba"` occurs **twice** at positions 0 and 2, even though the two occurrences **overlap**.

This lesson builds a solution using a **suffix automaton (SAM)** — a finite state machine representing all substrings of the text while enabling occurrence counting grouped by shared ending-position sets (*endpos equivalence*).

You will learn:

- To distinguish **substring** (contiguous) from **subsequence** (not necessarily contiguous), **total substring occurrences** from **distinct substrings**, and **number of distinct patterns** from **frequency per pattern**.
- How to count distinct substrings via the suffix automaton formula: `sum(len[v]-len[link[v]])`.
- How to count pattern occurrences by initializing `occ=1` for newly created states, `occ=0` for **clones**, and accumulating along suffix links from longer states to shorter ones.
- Why all strings represented by the same SAM state share the **exact same occurrence frequency**.
- How to handle empty patterns, empty texts, repeated strings, overlapping matches, alphabet limits, and large integers.
- A runnable **Java 17+** implementation with verified sample output.
- How suffix automata compare with naive enumeration, suffix array + LCP, KMP, and rolling hash.

---

## 1. Clarify Definitions Before Computing

### 1.1. Contiguous Substring

For a string s of length n, a substring is a **contiguous** slice of characters:

\[
s[l..r),\quad 0\le l<r\le n.
\]

The notation `s[l..r)` takes positions from l through `r−1`. The slice length equals `r-l`.

For instance, `s="abc"` has **nonempty** substrings:

```text
"a", "b", "c", "ab", "bc", "abc"
```

`"ac"` is **not** a substring of `"abc"` because `a` and `c` are not adjacent. However, `"ac"` is a **subsequence**. This lesson counts **only** substrings, not subsequences.

### 1.2. Total Occurrences of All Nonempty Slices

Each boundary pair `(l,r)` with `0≤l<r≤n` defines **one occurrence** of a substring. The number of such pairs is:

\[
n+(n-1)+\cdots+1
=\boxed{\frac{n(n+1)}2}.
\]

For n=5, the total is 15.

This is **not** the distinct substring count whenever different slices yield the same string value.

### 1.3. Distinct Nonempty Substrings

Two slices at different positions are **counted only once** if their character sequences match.

For example, `s="aaaa"`:

```text
Distinct substrings: "a", "aa", "aaa", "aaaa"
Distinct count: 4
```

Meanwhile, the total number of occurrences of all substrings is:

\[
4\cdot5/2=10.
\]

This is the difference between **set cardinality of string values** and **cardinality of positional occurrences**.

### 1.4. Occurrences of a Single Pattern

Given text s of length n and pattern p of length `m>0`, an occurrence is an index i satisfying:

\[
0\le i\le n-m,\quad s[i..i+m)=p.
\]

**Overlapping matches are counted.**

Example:

```text
s = "aaaa"
p = "aa"

Match positions: 0, 1, 2
occ("aa") = 3
```

If only non-overlapping matches were allowed, the answer would differ; that is a problem with an additional constraint.

### 1.5. Empty Pattern and Empty String

**Consistent convention in this lesson:**

- We count **distinct nonempty substrings**, so the empty string `""` is **not** added to the distinct count.
- If `""` needs to be included as one distinct substring, add **1** to the result, even when s is empty.
- The number of occurrences of the empty pattern equals the number of **boundaries between characters**: `n+1`. Hence `occ("")=n+1`.
- When s is empty, distinct **nonempty** substrings equal 0; `occ("")=1`; every nonempty pattern occurs 0 times.

Conventions for counting the empty pattern can vary by problem statement. The Java API here chooses `n+1` to avoid ambiguity.

---

## 2. Verification Examples Before Learning the Algorithm

### 2.1. The String "ababa"

Listing by length:

| Length | Distinct substrings | Distinct count |
| ---: | --- | ---: |
| 1 | `a, b` | 2 |
| 2 | `ab, ba` | 2 |
| 3 | `aba, bab` | 2 |
| 4 | `abab, baba` | 2 |
| 5 | `ababa` | 1 |

Total:

\[
2+2+2+2+1=\boxed{9}.
\]

Frequencies:

| Substring | Occurrence count |
| --- | ---: |
| a | 3 |
| b | 2 |
| ab | 2 |
| ba | 2 |
| aba | 2 |
| bab | 1 |
| abab | 1 |
| baba | 1 |
| ababa | 1 |

There are **5** distinct substrings occurring **at least twice**: `a,b,ab,ba,aba`.

Total occurrences in the table:

\[
3+2+2+2+2+1+1+1+1=15,
\]

which equals `5\cdot6/2`. This serves as a very useful **testing invariant**.

### 2.2. The String "banana"

S has n=6, so total positional nonempty slices are:

\[
6\cdot7/2=21.
\]

Listing distinct substrings:

| Length | Distinct values |
| ---: | --- |
| 1 | `b, a, n` |
| 2 | `ba, an, na` |
| 3 | `ban, ana, nan` |
| 4 | `bana, anan, nana` |
| 5 | `banan, anana` |
| 6 | `banana` |

Distinct count:

\[
3+3+3+3+2+1=\boxed{15}.
\]

Sample frequencies:

```text
"banana"   -> 1
"ana"      -> 2  (positions 1 and 3)
"na"       -> 2  (positions 2 and 4)
"an"       -> 2  (positions 1 and 3)
"a"        -> 3  (positions 1, 3, 5)
"n"        -> 2  (positions 2, 4)
"x"        -> 0
""         -> 7  (empty pattern convention)
```

There are **5** distinct substrings occurring at least twice: `a,n,an,na,ana`. The occurrences of `"ana"` at positions 1 and 3 **overlap at one character**, yet still count twice.

### 2.3. Single Repeated Character String

For `s="aaaa"`, distinct substrings and frequencies are:

| Substring | Count |
| --- | ---: |
| a | 4 |
| aa | 3 |
| aaa | 2 |
| aaaa | 1 |

Thus:

- Distinct nonempty substrings = **4**.
- Distinct substrings occurring at least twice = **3**.
- Total occurrences = `4+3+2+1=10`.

Repeated-character strings are an essential test case for catching **missed overlapping matches** or confusing “distinct count” with “occurrence count”.

---

## 3. The Naive Approach and Why Advanced Structures Are Needed

### 3.1. Enumerating Every Slice

With n characters there are `n(n+1)/2` nonempty slices. Two nested loops can be used:

```text
set = {}
for l = 0..n-1:
    for r = l+1..n:
        set.add(s[l..r))
answer = set.size()
```

An extension uses `Map<String,Integer>` to increment each substring's count and then query frequencies.

### 3.2. Cost of Enumeration

There are O(n²) pairs `(l,r)`, yet in modern Java creating a substring **copies O(slice length)** characters. The sum of lengths over all slices is:

\[
\sum_{m=1}^n m(n-m+1)
=\boxed{\frac{n(n+1)(n+2)}6},
\]

which is **Θ(n³)**. Therefore, one should not claim this `HashSet<String>` approach is always O(n²) time.

Memory usage can also grow huge because many distinct strings are allocated; exact limits depend on `String` storage and how many slices are actually distinct.

### 3.3. Hashing Is Not Absolute

An improvement uses **rolling hash** to compute slice hashes in O(1) after O(n) prefix/power preprocessing. One can count distinct hashes, but:

- Two different strings **can still share the same hash**.
- If **exact accuracy** is required, equal hashes cannot be taken as proof of equal strings.
- Eliminating collisions via character comparison adds verification steps, affecting time.

Hashing helps in many problems, whereas **suffix automaton** gives an **exact, deterministic** counting formula independent of collision probability.

---

## 4. What Is a Suffix Automaton (SAM)?

A **suffix automaton** of string s is a directed finite state machine containing:

- A root state 0, representing the empty string.
- Character-labeled transition edges.
- Each state v storing `len[v]` and `link[v]`.
- In code, `next[v][c]` is the destination state after reading character c.

Starting at the root and reading a string p along transitions:

- If every transition exists, p is **a substring of s**.
- If a transition is missing, p **does not occur** in s.

SAM can be built **incrementally**, processing s character by character from left to right. Over a fixed alphabet, the number of states is **O(n)**, at most **2n−1 states for `n≥1`** (for `n=1`, 2 states; hence the bound is often written at most 2n for all `n≥1`). The empty string has just the root state.

### 4.1. Field len[v]

`len[v]` is the **maximum length** of a substring represented by state v.

For example, a state with `len=5` whose suffix link points to a state with `len=2` represents lengths 3, 4, 5 — **3 distinct strings**.

### 4.2. Field link[v]

`link[v]` is the **suffix link**, connecting state v to the state representing the longest proper suffix belonging to a **different `endpos` class**.

For every non-root state v:

\[
len[link[v]]<len[v].
\]

Root has `link[0]=-1`.

A suffix link is not a character transition; it connects **suffix classes** and is used both when building SAM and when accumulating occurrence counts.

### 4.3. End Positions

For a nonempty substring p of s, define:

\[
endpos(p)=\{r\mid s[r-|p|+1..r+1)=p\}.
\]

This is the set of **ending indices** of all occurrences of p in s.

Example `s="ababa"`:

```text
endpos("aba") = {2, 4}
endpos("ba")  = {2, 4}
endpos("a")   = {0, 2, 4}
```

Because `"aba"` and `"ba"` share the exact same ending positions, they have the **exact same occurrence count = 2**.

Substrings sharing the same `endpos` belong to the same **`endpos` equivalence class**, represented by **a single SAM state**.

### 4.4. One State Can Represent Multiple Strings

This is the easiest point to misunderstand: **each SAM state does not correspond to a single string**.

For v other than root, strings represented by v have consecutive lengths:

\[
len[link[v]]+1,\ len[link[v]]+2,\ \ldots,\ len[v].
\]

The number of distinct substrings represented by v is:

\[
\boxed{\Delta(v)=len[v]-len[link[v]].}
\]

These groups are **disjoint by string value**, and their union equals the entire set of **nonempty** substrings of s.

### 4.5. Transitions and Suffix Links Have Different Roles

- Use `next` to **read a pattern p** from root and locate its state.
- Use `link` to **relate suffix classes**, update structure, and propagate counts.
- Never follow suffix links when reading the next character of a pattern; doing so solves a different problem.

---

## 5. Building SAM from Left to Right

Maintain variable `last`: the state representing the entire prefix of s built so far. Initially:

```text
root = 0
len[root] = 0
link[root] = -1
last = root
```

Whenever appending character c to the end of the prefix, create state `cur`:

```text
len[cur] = len[last] + 1
occ[cur] = 1
```

Setting `occ=1` at `cur` denotes **one new ending position** of the current prefix. Do not propagate anything at this step.

### 5.1. Adding Missing Transitions

Start `p=last`. While `p!=-1` and p lacks a transition on c, add:

```text
next[p][c] = cur
p = link[p]
```

Follow suffix links so every earlier suffix lacking a c-transition now transitions to `cur`.

### 5.2. Reaching Past Root

If p becomes −1, no prior state already handled an appropriate c-transition. Then:

```text
link[cur] = root
```

### 5.3. Encountering an Existing Transition

Let `q=next[p][c]`.

There are two cases:

- If `len[p]+1==len[q]`, simply set `link[cur]=q`.
- If `len[p]+1<len[q]`, state q represents a class whose length span is too wide for the new link. Create a **clone**.

### 5.4. What Is a Clone?

Create state `clone`:

- Copy all transitions of q.
- Copy q's old suffix link.
- Set `len[clone]=len[p]+1`.
- Set `occ[clone]=0` because `clone` **does not correspond to a new prefix ending position**.
- Redirect c-transitions previously pointing to q along the relevant suffix-link chain to `clone`.
- Set `link[q]=clone` and `link[cur]=clone`.

Cloning is an **`endpos`-class split** preserving SAM invariants, not reading another new character from the text.

### 5.5. Why Does Clone Have occ=0?

Every time a real character from the text is read, we create exactly one `cur` representing the new prefix, corresponding to **one new ending position**. A clone merely duplicates a state to split structure, **adding no position in the text**.

Assigning `occ[clone]=1` before propagating along suffix links **overcounts** occurrences. This is a subtle bug because `countDistinct` can still look right while occurrence counts are wrong.

### 5.6. SAM Construction Pseudocode

```text
EXTEND(c):
    cur = newState()
    len[cur] = len[last] + 1
    occ[cur] = 1

    p = last
    while p != -1 and next[p][c] missing:
        next[p][c] = cur
        p = link[p]

    if p == -1:
        link[cur] = root
    else:
        q = next[p][c]

        if len[p] + 1 == len[q]:
            link[cur] = q
        else:
            clone = newState()
            next[clone] = copy(next[q])
            len[clone] = len[p] + 1
            link[clone] = link[q]
            occ[clone] = 0

            while p != -1 and next[p][c] == q:
                next[p][c] = clone
                p = link[p]

            link[q] = clone
            link[cur] = clone

    last = cur
```

At the end of each insertion, `last=cur`. After processing all n characters, the automaton recognizes every substring of s.

---

## 6. Distinct Substring Counting Formula

For every state v other than root, the number of distinct substrings represented by v is:

\[
\Delta(v)=len[v]-len[link[v]].
\]

Because `endpos` classes partition all nonempty substrings into disjoint groups:

\[
\boxed{
DistinctNonEmpty(s)
=
\sum_{v\ne root}
\bigl(len[v]-len[link[v]]\bigr).
}
\]

### 6.1. Why Isn't It Simply Number of States − 1?

A single state can represent **multiple strings** across a range of lengths. Counting only states misses distinct strings sharing the same `endpos`.

Precisely the difference `len[v]-len[link[v]]` tells how **many distinct string values** belong to that state.

### 6.2. Upper Bound on the Result

A string of length n has `n(n+1)/2` nonempty positional slices, so:

\[
0\le DistinctNonEmpty(s)\le\frac{n(n+1)}2.
\]

When n is large, `n(n+1)/2` **overflows 32-bit `int`**. Therefore, the Java program uses **`long`** for distinct substring counts and total occurrences.

### 6.3. Building by Prefix

When appending a new character to the end of s, any newly appearing substrings must **end at the newly appended character**, i.e., new suffixes of the prefix.

In the updated SAM, the number of new substrings at this step equals:

\[
len[last]-len[link[last]].
\]

Summing across prefixes also yields the final distinct count. However, summing over **all states** above is more convenient when `endpos`/`occ` are also needed.

---

## 7. Counting Occurrences of Every Substring

### 7.1. Initial occ Is Not Final Frequency

When creating `cur` for each new character, set:

```text
occ[cur] = 1
```

When creating a clone:

```text
occ[clone] = 0
```

Right after SAM construction finishes, these values are **not yet** the occurrence counts of strings in each state. We must **propagate counts along suffix links**.

### 7.2. Propagating from Longer States to Shorter States

Because:

\[
len[link[v]]<len[v],
\]

sort states in **decreasing** order of `len`. For each v other than root:

```text
occ[link[v]] += occ[v]
```

Meaning: every ending position contributing to v's class also contributes to its suffix class `link[v]`.

Processing in **decreasing** length order ensures that when v passes its count to `link[v]`, v has already received all contributions from longer descendants.

### 7.3. Result at Each State

After propagation:

\[
\boxed{occ[v]=|endpos(v)|.}
\]

Every substring p recognized at state v has **exact occurrence count `occ[v]`** in the text.

### 7.4. Finding the Frequency of Pattern p

To answer `countOccurrences(p)`:

1. If p is empty, return `n+1` per this lesson's convention.
2. Start at the root state.
3. For each character c of p, follow edge `next[state][c]`.
4. If an edge does not exist, return 0.
5. Once p is read completely, return `occ[state]`.

Query time:

\[
\boxed{O(|p|)}
\]

for a fixed alphabet with O(1) transition lookup.

There is no need to rescan all of s for each pattern. This is a major advantage when answering **many frequency queries** on the same text.

### 7.5. The Empty Pattern Is an Exception

Root represents the empty string, yet `occ[root]` after propagation must not be returned directly as `n+1`. By convention the empty pattern occurs at **n+1 boundaries**, whereas initializing `occ` on n prefix additions accumulates **n ending positions** at root.

Thus the code must explicitly handle:

```java
if (pattern.isEmpty()) {
    return textLength + 1L;
}
```

before traversing transitions. This is not a “counting bug”, but a **difference in how `endpos` of the empty string is defined**.

---

## 8. Two Aggregate Quantities from len and occ

A state v other than root represents `Delta(v)` distinct substrings, all sharing the same occurrence count `occ[v]`.

### 8.1. Distinct Substrings Occurring at Least Twice

\[
\boxed{
RepeatedDistinct(s)=
\sum_{\substack{v\ne root\\occ[v]\ge2}}
\Delta(v).
}
\]

This is the count of **distinct string values** with at least two occurrences, **not** the total number of repeated position pairs.

For example, `"ababa"` has 5 distinct repeated substrings: `a,b,ab,ba,aba`.

### 8.2. Total Occurrences of All Nonempty Substrings

\[
\boxed{
TotalOccurrences=
\sum_{v\ne root}\Delta(v)\cdot occ[v].
}
\]

Each state holds `Delta` distinct strings, each occurring `occ` times, so their product is the number of occurrences contributed by that class.

We must have:

\[
\boxed{
\sum_{v\ne root}\Delta(v)\cdot occ[v]
=\frac{n(n+1)}2.
}
\]

The right-hand side is the total number of pairs `(l,r)` with `l<r`, i.e., total nonempty **positional** slices.

This is a **very strong testing invariant**: if the left-hand sum differs from `n(n+1)/2`, something is wrong in SAM construction, cloning, or `occ` propagation.

### 8.3. Example

For `"banana"`:

- `DistinctNonEmpty` = **15**.
- `RepeatedDistinct` = **5**.
- `TotalOccurrences` = **21**.
- `countOccurrences("ana")` = **2**.
- `countOccurrences("a")` = **3**.

Although there are 15 distinct substrings, there are 21 total occurrences across all positional slices.

---

## 9. Sorting States by len to Propagate occ

State IDs can be sorted with `Comparator.comparingInt(v -> len[v])`, yet since `0≤len[v]≤n`, we can use linear-time **counting sort** by length.

### 9.1. Counting by Length

```text
count[length] = number of states with len equal to length
```

Compute prefix sums to locate the index range of each length group in `order`. Scan state IDs and place each ID into its proper slot.

### 9.2. Reverse Traversal

After counting sort, `order` has **nondecreasing** `len`. Iterate from the end of `order` back to the start (excluding root):

```text
for id in order reversed except root:
    if link[id] >= 0:
        occ[link[id]] += occ[id]
```

Because every suffix link points to a state with **strictly smaller** `len`, contributions always flow in the right direction.

### 9.3. Why Not Propagate While Appending Characters?

When subsequent characters are appended, SAM may create clones and redirect suffix links. Accumulating `occ` too early and then modifying links without incremental maintenance breaks consistency.

The approach that is easiest to prove and implement is:

1. Build the **entire** SAM structure.
2. Initialize `occ` for real states and clones **at creation time**.
3. Finally, **propagate once** in decreasing order of `len`.

---

## 10. Standalone Java 17+ Program

The version below targets texts and patterns consisting of **lowercase Latin letters `a..z`**. To keep the structure easy to study, each state holds an `int[26]` transition array. Out-of-range characters are explicitly rejected rather than silently indexing incorrectly.

With a fixed 26-letter alphabet, building SAM and propagating `occ` take **O(n)** time, storing O(n) states and O(26n) transition cells, which is O(n) space in n.

File: **`DistinctSubstringOccurrenceDemo.java`**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class DistinctSubstringOccurrenceDemo {

    public static final class SuffixAutomaton {
        private static final int ALPHABET = 26;

        private static final class State {
            int len = 0;
            int link = -1;
            final int[] next = new int[ALPHABET];
            long occ = 0;

            State() {
                Arrays.fill(next, -1);
            }
        }

        private final List<State> states = new ArrayList<>();
        private final int textLength;
        private int last = 0;

        public SuffixAutomaton(String text) {
            Objects.requireNonNull(text, "text");

            for (int i = 0; i < text.length(); i++) {
                toIndex(text.charAt(i));
            }

            textLength = text.length();

            // Root state: empty string.
            states.add(new State());

            for (int i = 0; i < text.length(); i++) {
                extend(toIndex(text.charAt(i)));
            }

            propagateOccurrences();
        }

        private static int toIndex(char ch) {
            if (ch < 'a' || ch > 'z') {
                throw new IllegalArgumentException(
                        "Only lowercase a..z is supported");
            }
            return ch - 'a';
        }

        private void extend(int c) {
            int cur = states.size();
            State current = new State();
            current.len = states.get(last).len + 1;
            current.occ = 1;
            states.add(current);

            int p = last;

            while (p != -1 && states.get(p).next[c] == -1) {
                states.get(p).next[c] = cur;
                p = states.get(p).link;
            }

            if (p == -1) {
                current.link = 0;
            } else {
                int q = states.get(p).next[c];

                if (states.get(p).len + 1
                        == states.get(q).len) {
                    current.link = q;
                } else {
                    int clone = states.size();
                    State copy = new State();
                    State original = states.get(q);

                    copy.len = states.get(p).len + 1;
                    copy.link = original.link;

                    System.arraycopy(
                            original.next, 0,
                            copy.next, 0, ALPHABET);

                    // Clone is NOT a new ending position.
                    copy.occ = 0;
                    states.add(copy);

                    while (p != -1
                            && states.get(p).next[c] == q) {
                        states.get(p).next[c] = clone;
                        p = states.get(p).link;
                    }

                    original.link = clone;
                    current.link = clone;
                }
            }

            last = cur;
        }

        private void propagateOccurrences() {
            int n = textLength;
            int size = states.size();

            int[] count = new int[n + 1];

            for (State state : states) {
                count[state.len]++;
            }

            for (int len = 1; len <= n; len++) {
                count[len] += count[len - 1];
            }

            // States ordered by nondecreasing len.
            int[] order = new int[size];

            for (int v = size - 1; v >= 0; v--) {
                int length = states.get(v).len;
                order[--count[length]] = v;
            }

            // Longer endpos classes contribute to
            // their shorter suffix-link classes.
            for (int i = size - 1; i > 0; i--) {
                int v = order[i];
                int parent = states.get(v).link;

                if (parent >= 0) {
                    states.get(parent).occ +=
                            states.get(v).occ;
                }
            }
        }

        private long lengthContribution(int v) {
            State state = states.get(v);
            return (long) state.len
                    - states.get(state.link).len;
        }

        public long countDistinctNonEmpty() {
            long total = 0;

            for (int v = 1; v < states.size(); v++) {
                total += lengthContribution(v);
            }

            return total;
        }

        public long countRepeatedDistinctNonEmpty() {
            long total = 0;

            for (int v = 1; v < states.size(); v++) {
                if (states.get(v).occ >= 2) {
                    total += lengthContribution(v);
                }
            }

            return total;
        }

        public long totalNonEmptyOccurrences() {
            long total = 0;

            for (int v = 1; v < states.size(); v++) {
                total += lengthContribution(v)
                        * states.get(v).occ;
            }

            return total;
        }

        public long occurrences(String pattern) {
            Objects.requireNonNull(pattern, "pattern");

            // Validate the complete query even if its
            // first prefix does not occur in the text.
            for (int i = 0; i < pattern.length(); i++) {
                toIndex(pattern.charAt(i));
            }

            if (pattern.isEmpty()) {
                return (long) textLength + 1L;
            }

            int v = 0;

            for (int i = 0; i < pattern.length(); i++) {
                int c = toIndex(pattern.charAt(i));
                int nextState = states.get(v).next[c];

                if (nextState == -1) {
                    return 0;
                }

                v = nextState;
            }

            return states.get(v).occ;
        }

        public int stateCount() {
            return states.size();
        }
    }

    public static void main(String[] args) {
        SuffixAutomaton first =
                new SuffixAutomaton("ababa");

        System.out.println(
                "ababa distinct nonempty: "
                        + first.countDistinctNonEmpty());
        System.out.println(
                "ababa repeated distinct: "
                        + first.countRepeatedDistinctNonEmpty());
        System.out.println(
                "ababa total nonempty occurrences: "
                        + first.totalNonEmptyOccurrences());
        System.out.println(
                "ababa occ(aba): "
                        + first.occurrences("aba"));
        System.out.println(
                "ababa occ(ba): "
                        + first.occurrences("ba"));
        System.out.println(
                "ababa occ(a): "
                        + first.occurrences("a"));
        System.out.println(
                "ababa occ(bab): "
                        + first.occurrences("bab"));
        System.out.println(
                "ababa occ(c): "
                        + first.occurrences("c"));
        System.out.println(
                "ababa occ(empty): "
                        + first.occurrences(""));

        SuffixAutomaton banana =
                new SuffixAutomaton("banana");

        System.out.println(
                "banana distinct nonempty: "
                        + banana.countDistinctNonEmpty());
        System.out.println(
                "banana repeated distinct: "
                        + banana.countRepeatedDistinctNonEmpty());
        System.out.println(
                "banana total nonempty occurrences: "
                        + banana.totalNonEmptyOccurrences());
        System.out.println(
                "banana occ(ana): "
                        + banana.occurrences("ana"));
        System.out.println(
                "banana occ(na): "
                        + banana.occurrences("na"));
        System.out.println(
                "banana occ(a): "
                        + banana.occurrences("a"));
        System.out.println(
                "banana occ(banana): "
                        + banana.occurrences("banana"));
        System.out.println(
                "banana states: " + banana.stateCount());

        SuffixAutomaton same =
                new SuffixAutomaton("aaaa");

        System.out.println(
                "aaaa distinct nonempty: "
                        + same.countDistinctNonEmpty());
        System.out.println(
                "aaaa occ(aa): "
                        + same.occurrences("aa"));

        SuffixAutomaton empty =
                new SuffixAutomaton("");

        System.out.println(
                "empty distinct nonempty: "
                        + empty.countDistinctNonEmpty());
        System.out.println(
                "empty occ(empty): "
                        + empty.occurrences(""));

        boolean invalidTextRejected = false;

        try {
            new SuffixAutomaton("baNaNa");
        } catch (IllegalArgumentException ex) {
            invalidTextRejected = true;
        }

        System.out.println(
                "nonlowercase text rejected: "
                        + invalidTextRejected);

        boolean invalidPatternRejected = false;

        try {
            first.occurrences("A");
        } catch (IllegalArgumentException ex) {
            invalidPatternRejected = true;
        }

        System.out.println(
                "nonlowercase pattern rejected: "
                        + invalidPatternRejected);
    }
}
```

### Compile and Run

Use JDK 17 or newer:

```bash
javac DistinctSubstringOccurrenceDemo.java
java DistinctSubstringOccurrenceDemo
```

**Standard output:**

```text
ababa distinct nonempty: 9
ababa repeated distinct: 5
ababa total nonempty occurrences: 15
ababa occ(aba): 2
ababa occ(ba): 2
ababa occ(a): 3
ababa occ(bab): 1
ababa occ(c): 0
ababa occ(empty): 6
banana distinct nonempty: 15
banana repeated distinct: 5
banana total nonempty occurrences: 21
banana occ(ana): 2
banana occ(na): 2
banana occ(a): 3
banana occ(banana): 1
banana states: 10
aaaa distinct nonempty: 4
aaaa occ(aa): 3
empty distinct nonempty: 0
empty occ(empty): 1
nonlowercase text rejected: true
nonlowercase pattern rejected: true
```

### 10.1. Meaning of the Data Fields

- `State.len`: maximum length of a substring in this `endpos` class.
- `State.link`: suffix link to the longest suffix class outside the current class.
- `State.next[c]`: transition on character c from the alphabet `a..z`.
- `State.occ`: **before propagation** is 1 on states created when reading a new character, 0 on clones; **after propagation** is the occurrence count of every string in that class.
- `last`: state of the full prefix processed so far.
- `textLength`: length n needed for the counting array, empty-pattern convention, and statistics.

### 10.2. Why Store Transitions in int[26]?

The sample assumes a fixed 26-letter lowercase alphabet, making edge lookup O(1). Each state allocates a 26-element array independent of text length.

This is an **intentional assumption** for simple Java 17 code. Any character outside `'a'..'z'` is rejected; do not pass Unicode, uppercase letters, whitespace, or Vietnamese diacritics expecting automatic support.

If general Unicode strings are needed:

- You can encode into **code point** sequences and **compress the alphabet** if all characters are known upfront.
- Or replace `int[26]` with a transition map keyed by character/code point.
- You must distinguish **UTF-16 code unit**, **Unicode code point**, and **grapheme cluster** indices when returning positions.

This sample **returns only counts**, not positions, so it avoids external index-mapping issues. Even so, the alphabet rule must be stated explicitly.

### 10.3. Why Validate the Query Before Searching?

The code scans the pattern to validate all characters belong to `a..z` before traversing edges. Thus, a query containing an invalid character **always throws `IllegalArgumentException`**, even if an earlier valid prefix already lacked a transition.

Checking character-by-character and returning 0 immediately upon a missing edge could silently **fail to catch invalid characters** in the remainder of the query. That is an API contract choice rather than a mathematical requirement of SAM.

### 10.4. Why Use long?

The distinct count can reach `n(n+1)/2`. If `n=100000`, the upper bound equals **5,000,050,000**, exceeding `int`.

Hence totals and `occ` are stored as `long`. State counts, `len`, and IDs stay `int` because Java array/list indices use `int` and practical data sizes have limits.

### 10.5. Why Does Clone Not Add occ?

A clone does not appear as a new prefix in the text. It merely splits a state during suffix-link adjustment. `copy.occ=0` is essential; setting `copy.occ=1` inflates frequencies while the distinct formula may still look plausible.

### 10.6. Why Propagate occ After Construction Completes?

Suffix links can change when clones are created. Only after all characters are inserted is the structure stable. Counting sort by `len` guarantees **every longer state passes its count to its shorter link** before that link passes counts further up.

### 10.7. Why Does banana Have 10 States?

`S="banana"` has 6 characters, yet several `endpos` classes split via cloning. The constructed SAM has **10 states** (including root), different from both character count and the 15 distinct substrings.

There is no rule saying “one state equals one substring”. State count stays O(n), while distinct count can reach O(n²).

---

## 11. Proof of the Distinct Counting Formula

A SAM represents substrings of s via paths from root. Two distinct strings reach the same state v precisely when they lie in the same `endpos` class.

Each state v other than root represents strings of lengths:

\[
len[link[v]]+1,\ldots,len[v].
\]

At each length in this interval, v represents **exactly one specific substring**; distinct lengths yield distinct strings.

Thus the number of substrings represented by v equals:

\[
len[v]-len[link[v]].
\]

No substring lies in two different `endpos` classes simultaneously; the classes partition the entire set of nonempty substrings. Summing over `v≠root`:

\[
DistinctNonEmpty(s)=
\sum_{v>0}(len[v]-len[link[v]]).
\]

### 11.1. Two Steps to Check the Proof on Examples

For `s="ababa"`:

- Distinct count is 9 by the SAM formula.
- Direct enumeration by length in Section 2 also gives 9.

For `s="banana"`:

- SAM formula yields 15.
- Listing distinct strings in Section 2 gives 15.

Examples do not replace a general proof, yet they offer practical verification of SAM invariants.

### 11.2. Why Can the Formula Yield More Than the State Count?

Because each state contributes `Delta(v)`, which can be 2, 3, ... rather than 1. A state is an **equivalence class**, not a trie node holding a single string.

---

## 12. Proof of Occurrence Counting

### 12.1. When Reading a New Character, What Increments?

Each new character of the text creates one **new ending position**. State `cur` of the new prefix gets `occ[cur]=1`, marking “a prefix ends here”.

With n characters, exactly n terminal marks are placed on the n newly created states; clones receive no marks because they create no new positions.

### 12.2. Why Propagate Along Suffix Links?

All suffixes of a prefix **end at the end of that prefix**. Their `endpos` classes follow the suffix-link chain from the prefix state to root.

Thus a prefix's terminal mark must contribute to:

- The prefix's own state.
- Suffix-link states representing proper suffixes.
- All the way up to root.

The total contribution received at v equals the number of ending positions of every string in class v:

\[
occ[v]=|endpos(v)|.
\]

### 12.3. Why Does Decreasing len Order Matter?

For every non-root v, `len[link[v]]<len[v]`. Propagating in decreasing length order guarantees every longer descendant has already sent its count to v before v sends its count to its parent.

If propagating by state creation ID, a clone can appear **after** a state linking into it, leaving late contributions unpropagated. Never rely on IDs or creation order; sort explicitly by `len`.

### 12.4. Why Do All Strings in the Same State Have Equal Occurrences?

By definition of `endpos` classes: every equivalent string represented by v shares the **exact same set of ending positions**. Each string's occurrence count equals the cardinality of that set, which is `occ[v]`.

Hence a pattern p reaching v via transitions occurs exactly `occ[v]` times, regardless of which length in v's interval it has.

### 12.5. Total Occurrences Equal n(n+1)/2

Each ending position r in s has `r+1` nonempty slices ending there. Summing occurrence counts across **all distinct substring values** counts each positional slice once in the frequency of its string value.

Therefore:

\[
\sum_{p\in DistinctNonEmptySubstrings(s)}occ(p)
=\sum_{r=0}^{n-1}(r+1)
=\frac{n(n+1)}2.
\]

Grouping p by state v gives:

\[
\sum_{v>0}\Delta(v)\,occ[v]
=\frac{n(n+1)}2.
\]

This is simultaneously a mathematical theorem and a **test oracle** for the code.

---

## 13. Suffix Array + LCP: Another Way to Count Distinct Substrings

A **suffix array (SA)** sorts all suffixes `s[i..n)` lexicographically. A suffix of length k has k nonempty prefixes, each being a substring of s.

Summing all suffix lengths gives:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

positional candidates.

However, many prefixes across different suffixes overlap in content. Once suffixes are sorted lexicographically, prefixes shared with the preceding suffix are measured by the **longest common prefix (LCP)**.

### 13.1. Formula

Let `LCP[i]` be the longest common prefix length of the suffix at position i and the suffix immediately before it in SA, with `LCP[0]=0`:

\[
\boxed{
DistinctNonEmpty(s)
=
\frac{n(n+1)}2-\sum_{i=1}^{n-1}LCP[i].
}
\]

Each suffix in SA order contributes only prefixes **longer than its LCP with the preceding suffix**, since shorter ones already appeared in the preceding suffix group.

### 13.2. Example banana

Sorted suffixes:

| Order | Suffix | LCP with preceding suffix |
| ---: | --- | ---: |
| 0 | a | 0 |
| 1 | ana | 1 |
| 2 | anana | 3 |
| 3 | banana | 0 |
| 4 | na | 0 |
| 5 | nana | 2 |

Sum of LCP:

\[
1+3+0+0+2=6.
\]

There are 21 positional slices total, so:

\[
DistinctNonEmpty("banana")=21-6=\boxed{15}.
\]

### 13.3. Counting Occurrences with a Suffix Array

All suffixes starting with pattern p lie **contiguously** in lexicographic order. You can locate the matching index range using two binary searches in SA.

- Each suffix in the matching range corresponds to one **starting position** of p.
- The range width equals `occ(p)`.
- If a list of positions is desired, those starting indices can be returned.

Comparing a suffix against p can take `O(|p|)`; with standard SA, range queries usually run in `O(|p| log n)` without extra LCP optimizations.

### 13.4. Choosing SAM vs. Suffix Array

- **SAM:** O(n) build for a fixed alphabet; O(n) distinct count; `O(|p|)` pattern frequency; well suited for **many substring queries**.
- **SA + LCP:** sorts suffixes with an appropriate algorithm (often O(n log n) in simpler builders), O(n) LCP, distinct count via subtracting LCP sum; great for lexicographic ordering and suffix-position tasks.

Both structures give exact answers without collision assumptions.

---

## 14. Common Mistakes

1. **Confusing substring with subsequence**, counting non-contiguous characters.
2. **Confusing total positional slices `n(n+1)/2` with distinct count**, ignoring duplicate values.
3. **Missing overlapping matches**, e.g. `"aa"` in `"aaaa"` must be 3.
4. **Treating each SAM state as one string**, forgetting `len[v]-len[link[v]]`.
5. **Including the empty string in distinct count** when the problem asks for nonempty substrings.
6. **Returning `occ(root)` for the empty pattern** instead of applying the `n+1` convention.
7. **Setting `occ=1` on clones**, inflating occurrence counts.
8. **Setting `occ=1` only on the final state**, forgetting every new prefix adds an ending position.
9. **Accumulating `occ` in state-ID order**, failing to ensure suffix links are processed after descendants.
10. **Propagating before SAM construction completes**, then modifying clones/suffix links without recomputing.
11. **Forgetting to clone when `len[p]+1<len[q]`**, breaking `endpos` invariants.
12. **Copying `len[q]` to `clone`**, whereas `clone` must have `len=len[p]+1`.
13. **Not copying q's transitions or suffix link to `clone`**, causing missing paths in the automaton.
14. **Forgetting to set `link[q]` and `link[cur]` to `clone`**, corrupting suffix links.
15. **Redirecting all transitions to q**, instead of only matching ones along the suffix-link chain.
16. **Not initializing `next=-1`**, causing default 0 to look like a transition to root.
17. **Querying from `last` instead of `root`**, breaking substring checks.
18. **Following suffix links when reading a pattern**, whereas queries must use `next` transitions.
19. **Using `int` for distinct counts**, overflowing on large n.
20. **Assuming `long` allows arbitrary sizes**, ignoring RAM, array, and state-count limits.
21. **Feeding uppercase/spaces/Unicode into an `a..z` version**, failing without alphabet validation.
22. **Confusing UTF-16 code units with code points** when extending to Unicode.
23. **Confusing repeated distinct substring count with total repeated occurrences**, two distinct quantities.
24. **Trusting equal hashes as absolute string equality**, ignoring collisions.
25. **Using `HashSet<String>` and claiming guaranteed O(n²)**, ignoring string allocation/copy costs.
26. **Skipping empty-text tests**, where only root exists and empty query must return 1.
27. **Skipping single-repeated-character tests**, hiding propagation bugs.
28. **Not checking weighted occurrence sum**, missing the invariant `sum Delta·occ=n(n+1)/2`.
29. **Assuming SAM directly lists match positions**, whereas `occ` stores only counts; listing positions requires extra data/mechanisms.
30. **Counting patterns absent from the text**, whereas queries failing transitions must return 0.

---

## 15. Independent Testing and Verification

### 15.1. Brute-Force Oracle for Short Strings

For small n, build a completely independent frequency table:

```text
NAIVE_FREQUENCIES(s):
    freq = empty map

    for l = 0..n-1:
        for r = l+1..n:
            p = s[l..r)
            freq[p] = freq.getOrDefault(p,0) + 1

    return freq
```

From this map compute:

```text
distinct = freq.size()
repeatedDistinct = count p with freq[p] >= 2
totalOccurrences = sum(freq.values())
occ(pattern) = freq.getOrDefault(pattern,0)
```

Handle the empty pattern separately via the `n+1` convention since the oracle enumerates only **nonempty** slices.

Brute force is slow, yet **algorithmically independent**, making it an ideal oracle for short inputs.

### 15.2. Required Test Suite

| Text | Distinct nonempty | Total occurrences | Query / expected |
| --- | ---: | ---: | --- |
| `""` | 0 | 0 | `occ("")=1` |
| `"a"` | 1 | 1 | `occ("a")=1` |
| `"aaaa"` | 4 | 10 | `occ("aa")=3` |
| `"ababa"` | 9 | 15 | `occ("aba")=2` |
| `"banana"` | 15 | 21 | `occ("ana")=2` |
| `"abc"` | 6 | 6 | `occ("ab")=1` |
| `"abcabc"` | 15 | 21 | `occ("abc")=2` |
| `"abababba"` | 23 | 36 | `occ("bab")=2` |
| `"abc"` | 6 | 6 | `occ("xyz")=0` |
| `"abc"` | 6 | 6 | `occ("")=4` |

### 15.3. Correctness Properties of the Counts

For every text s:

1. `0≤distinct≤n(n+1)/2`.
2. `0≤repeatedDistinct≤distinct`.
3. `totalOccurrences==n(n+1)/2`.
4. Nonempty query p has `occ(p)≥1` **if and only if** p is a substring of s.
5. `occ(p)≤n-|p|+1` when `|p|>0` and `|p|≤n`.
6. For patterns longer than text, `count=0`.
7. For the empty pattern, `count=n+1` per convention.
8. Non-root states satisfy `len[link[v]]<len[v]`.
9. Clones start with `occ=0`; prefix `cur` states start with `occ=1`.
10. After propagation, all valid `occ` values are nonnegative.
11. `numberOfStates≤2n` for `n≥1` in standard SAM.
12. If text consists of `'a'` repeated n times, `distinct=n` and `occ("a"^k)=n-k+1` for `1≤k≤n`.

### 15.4. Random Testing on Small Alphabets

Use alphabet `{a,b,c}` and n from 0 to 8:

1. Generate many random strings.
2. Build SAM.
3. Run the brute-force oracle `Map<String,Integer>`.
4. Compare `distinct`, `repeatedDistinct`, and `totalOccurrences`.
5. For every key in the map, verify `occurrences(key)==freq[key]`.
6. Generate additional absent patterns to verify returning 0.
7. Verify empty query returns `n+1`.

Clone or propagation bugs may **stay hidden** on non-repeating strings, yet surface on texts with repeated suffix structures like `"banana"`. Always keep both random tests and targeted cases.

### 15.5. Why Test Multiple Kinds of Strings?

- **All distinct characters:** almost every new slice is distinct.
- **All identical characters:** high frequencies, few distinct substrings.
- **Periodic strings** such as `"ababa"`: overlapping matches.
- **Strings with clones** such as `"banana"`: tests `endpos`-class splitting.
- **Empty string:** tests no states beyond root.
- **Non-existent patterns:** tests missing transitions.
- **Out-of-alphabet characters:** verifies explicit API rejection contract.

---

## 16. Choosing an Approach Based on Requirements

### 16.1. Only Counting Distinct Substrings of One String

- For small n, enumerating slices into a set is easy to code, though RAM-heavy.
- For large n requiring absolute exactness, SAM or suffix array + LCP fits well.
- If a problem accepts hashing with small collision probability, prefix/rolling hash can be used under an explicit risk-acceptance contract, stating its limitations clearly.

### 16.2. Many Queries Asking “How Many Times Does p Occur?”

Build SAM **once** on text s. Then each query p follows `next` and returns `occ[state]`:

\[
Preprocess=O(n),\quad Query=O(|p|)
\]

for a fixed alphabet.

If there is only one query, using **KMP** to count matches (including overlaps) in `O(n+|p|)` can be simpler to program.

### 16.3. Needing to List All Pattern Positions

The SAM in this lesson stores **counts only**. To retrieve all starting indices, you can use:

- KMP to scan the full text and emit matches.
- Suffix array to find the suffix range starting with the pattern, then output positions.
- Extending SAM with `endpos` sets via specialized storage/traversal, keeping memory and time costs in mind.

Never try to deduce positions from a single `occ` number.

### 16.4. Needing the Longest Repeated Substring

You can use SAM: states v with `occ[v]≥2` represent repeated substrings. The maximum length of a repeated substring is:

\[
\max_{v:\,occ[v]\ge2}len[v].
\]

If the actual string content is needed, store/recover a representative ending position and extract a slice of the corresponding length. This is another application of the built structure.

### 16.5. Needing Distinct Counts Across Multiple Texts

The current SAM handles **one fixed text**. When the text changes, rebuild; do not reuse occurrences or suffix links from an older text.

There exists **generalized suffix automaton** for multiple texts, requiring dedicated separation, ownership, and occurrence rules. It is not equivalent to concatenating texts with an arbitrary delimiter and applying the single-text formula unmodified.

---

## 17. Self-Check Exercises

### Exercise 1 — Definitions
Distinguish substring and subsequence. Is `"ac"` a substring of `"abc"`?

### Exercise 2 — Positional Slices
How many nonempty positional slices does a string of length n have? For n=6, what is the number?

### Exercise 3 — Basic Distinct
List the distinct nonempty substrings of `"aaaa"`.

### Exercise 4 — Occurrences
How many times does `"aa"` occur in `"aaaa"` if overlaps are counted?

### Exercise 5 — Ababa
Count distinct substrings of `"ababa"` and frequencies of `"aba"`, `"ba"`, `"a"`.

### Exercise 6 — Banana
Count distinct substrings of `"banana"` and frequencies of `"ana"`, `"na"`, `"a"`.

### Exercise 7 — Empty Pattern
Under this lesson's convention, what is `occ("")` for a text of length n? What about an empty text?

### Exercise 8 — Len and Link
A state v has `len[v]=8` and `len[link[v]]=3`. How many distinct substrings does it represent?

### Exercise 9 — Distinct Formula
Write the formula for `DistinctNonEmpty` from SAM states.

### Exercise 10 — Endpos
What ending positions belong to `endpos("aba")` in `"ababa"`?

### Exercise 11 — One State, Multiple Strings
Why can `"ba"` and `"aba"` in `"ababa"` share the same `endpos` class?

### Exercise 12 — Clone
Should a clone be assigned `occ=1` when created? Why or why not?

### Exercise 13 — Propagation
Why must `occ[v]` be added to `occ[link[v]]` in decreasing order of `len`?

### Exercise 14 — Query
How does SAM return the occurrence count of a pattern p in `O(|p|)`?

### Exercise 15 — Total Frequency
Prove `sum Delta(v)*occ[v]=n(n+1)/2`.

### Exercise 16 — Repeated Distinct
Write the formula for the number of distinct substrings occurring at least twice.

### Exercise 17 — Java Type
Why should distinct results use `long` when n is large?

### Exercise 18 — Alphabet Limit
Can the Java code accept `"Banana"` or Vietnamese accented strings? If Unicode is needed, what must change?

### Exercise 19 — State Count
Does the number of SAM states equal the number of distinct substrings? For `"banana"`, how many states does the code print?

### Exercise 20 — Suffix Array
Write the distinct formula using sum of suffix lengths minus sum of adjacent LCPs in SA order.

### Exercise 21 — Banana SA
For `"banana"`, what are `n(n+1)/2` and total LCP? Compute distinct.

### Exercise 22 — Rolling Hash
Why are two matching hashes insufficient to prove two substrings are equal?

### Exercise 23 — Algorithm Comparison
If only one pattern needs to be counted in one text and distinct count is not needed, when is KMP more convenient than SAM?

### Exercise 24 — Many Queries
Given Q patterns of lengths `m_1,\ldots,m_Q` on the same text of length n, what is the total time using SAM?

### Exercise 25 — Oracle
Describe a brute-force check verifying both distinct count and per-pattern occurrences on short texts.

### Exercise 26 — All-Equal String
For a text of `'a'` repeated n times, what are distinct nonempty substrings and `occ("a"^k)`?

### Exercise 27 — Match Positions
Why is having only `occ[v]` insufficient to list all starting positions of a pattern?

### Exercise 28 — Invariant Testing
Name three key independent checks to catch bugs when implementing SAM.

### Suggested Answers

1. Substrings are contiguous; subsequences preserve order while allowing skipped characters. `"ac"` is not a substring of `"abc"`.
2. `n(n+1)/2`; for n=6, 21.
3. `a,aa,aaa,aaaa`; 4 distinct.
4. Three times: starting at 0, 1, 2.
5. Distinct=9; `occ("aba")=2`, `occ("ba")=2`, `occ("a")=3`.
6. Distinct=15; `occ("ana")=2`, `occ("na")=2`, `occ("a")=3`.
7. `n+1`; empty text returns 1.
8. `8-3=5` strings, of lengths `4..8`.
9. `sum_{v>root}(len[v]-len[link[v]])`.
10. `{2,4}` in 0-based indexing.
11. Both share the same ending-position set `{2,4}`, so they lie in the same `endpos` class.
12. No. Cloning only splits a state class without adding a new prefix ending position; it must be set to 0.
13. Suffix links always lead to states with smaller `len`; propagating from long to short ensures parents receive all contributions before passing them on.
14. Follow transitions of p from root; return 0 on a missing edge, or `occ[v]` once read completely.
15. Each state represents `Delta` distinct strings, each occurring `occ` times; summing all occurrences counts every pair `l<r`, totaling `n(n+1)/2`.
16. `sum_{v>root,occ[v]>=2}(len[v]-len[link[v]])`.
17. For `n=100000`, positional slices reach `5,000,050,000`, overflowing `int`.
18. No; the sample accepts only `a..z`. Use dynamic alphabet mapping or code points with map transitions if needed.
19. No. For `"banana"`, the program builds 10 states including root, while distinct count is 15.
20. `n(n+1)/2-sum_{i=1}^{n-1}LCP[i]`.
21. Total slices = 21, total LCP = 6, distinct = 15.
22. Hashes have collisions, so two distinct strings can share a hash; verify explicitly or use an exact structure.
23. KMP is worst-case `O(n+m)` and simpler to implement than SAM for a single query.
24. `O(n)` build plus `O(sum m_i)` queries; total `O(n+sum m_i)` for a fixed alphabet.
25. Iterate all `(l,r)` with `l<r`, insert substring into a map and increment count; `distinct=map.size`, occurrences from map.
26. Distinct = n; `occ("a"^k)=n-k+1` for `1≤k≤n`.
27. `occ` is merely the cardinality of the `endpos` class, not individual positions; listing positions needs extra structure or scanning.
28. Compare distinct count against brute force; compare every frequency against a map; check `sum Delta·occ=n(n+1)/2`, plus clone and empty-string tests.

---

## Key Takeaways

A string of length n has **`n(n+1)/2` nonempty positional substring occurrences**, while the count of **distinct substring values** can be far smaller. A **suffix automaton** groups substrings sharing the same ending-position set (*endpos class*) into state v.

Two core formulas:

\[
\boxed{
DistinctNonEmpty(s)=
\sum_{v\ne root}(len[v]-len[link[v]]).
}
\]

\[
\boxed{
occurrences(p)=occ[stateReachedBy(p)].
}
\]

To obtain exact `occ`, create real states when appending each character with **`occ=1`**, create **clones with `occ=0`**, and **accumulate from longer states to shorter ones along suffix links**. Verify with the invariant:

\[
\sum_{v\ne root}(len[v]-len[link[v]])occ[v]
=\frac{n(n+1)}2.
\]

Over fixed alphabet `a..z`, SAM takes O(n) construction time/space, O(n) distinct counting, and `O(|p|)` per frequency query, including **overlapping** matches. If you need distinct counts and prefer a sorted suffix structure, **suffix array + LCP** offers an alternative formula. Never confuse distinct count with total occurrences, and handle **empty patterns, integer width, and alphabet constraints** explicitly.
