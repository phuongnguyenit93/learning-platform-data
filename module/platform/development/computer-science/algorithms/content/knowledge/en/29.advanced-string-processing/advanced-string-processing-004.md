# The LCP Array and Kasai's Algorithm

The **LCP array (Longest Common Prefix array)** stores the length of the **longest common prefix of two adjacent suffixes in lexicographic order**. Once a string's **suffix array (SA)** is built, **Kasai's algorithm** constructs the LCP array in **O(n)** time and O(n) auxiliary space.

This is a foundational topic in **Advanced String Processing**, used to count distinct substrings, find the longest repeated substring, answer LCP queries between arbitrary suffixes, analyze repeated segments, and serve as preprocessing for many string-matching problems.

Three ideas must be understood clearly:

1. The **Suffix array** sorts the string's suffixes in lexicographic order.
2. The **LCP array** stores only the LCP between **two adjacent suffixes in SA**, not two adjacent positions in the original text.
3. **Kasai** iterates over **suffix starting positions in original order `0,1,...,n−1`**, using the **rank** array to find each suffix's location in SA and reusing already-known matched character counts.

Mnemonic: **SA gives order, rank gives inverse position, and Kasai gives LCP between adjacent suffixes in SA.**

In this lesson, Java indices are **0-based** and strings are processed by **UTF-16 code units**, matching `String.length()`, `charAt()`, `substring()`, and `compareTo()`. This is an intentional definition: if a problem requires positions by Unicode code points, the data must be converted beforehand.

## 1. Suffixes and Lexicographic Order

For a string `s` of length n, a **suffix** starting at position i is denoted:

**Sᵢ = s[i..n−1]**.

It includes the character at i and runs to the end of the string. In Java's half-open indexing, that suffix is **`s.substring(i)`**.

For `s = "banana"`, n=6:

| Starting position i | Suffix s[i..] |
| ---: | --- |
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

Sorting suffixes in standard lexicographic order, where **a shorter string precedes a longer one if it is its prefix**:

| Lexicographic rank r | SA[r] | Suffix |
| ---: | ---: | --- |
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

Suffix array:

**SA = [5, 3, 1, 0, 4, 2]**.

`SA[r]` is the **starting position of the r-th suffix**, not a character or its original position order in the string.

### Do Not Append an Actual Sentinel Character to the Original String

Some suffix array algorithms append a special terminator character, such as `'$'`, along with the empty suffix. In this lesson, we **do not append a real sentinel** and **do not include the empty suffix in SA**: there are exactly n suffixes starting at `0..n−1`.

When building SA by comparing rank pairs, positions past the end of the string receive a **virtual rank −1**, smaller than every valid character value. This is solely a comparison convention and adds no character to the original data.

If a problem uses an SA of length n+1 containing the empty suffix, the LCP array indices will shift. Verify the convention before applying formulas.

## 2. LCP of Two Strings and Two Suffixes

**LCP(A,B)** is the number of consecutive matching characters from the **beginning** of two strings.

Examples:

- `LCP("anana","ana") = 3` because both begin with `"ana"`.
- `LCP("banana","nana") = 0` because their first characters differ.
- `LCP("aaaa","aa") = 2`.
- `LCP("abc","abc") = 3`.
- `LCP("abc","abx") = 2`.

Definition:

**LCP(Sᵢ,Sⱼ) = largest k such that s[i..i+k) = s[j..j+k).**

It cannot extend past the end of either suffix:

**0 ≤ LCP(Sᵢ,Sⱼ) ≤ min(n−i,n−j)**.

If i=j, the two suffixes are identical:

**LCP(Sᵢ,Sᵢ)=n−i**.

In Java, computing the LCP of two suffixes directly can use a `while` loop:

~~~java
int k = 0;
while (i + k < s.length()
        && j + k < s.length()
        && s.charAt(i + k) == s.charAt(j + k)) {
    k++;
}
~~~

The direct method can take O(n) for a single pair. The LCP array for **all adjacent pairs in SA** is built by Kasai in **O(n)** total time, not O(n²).

## 3. LCP Array Definition Under This Lesson's Convention

Several indexing variants exist, so let us state ours explicitly:

**LCP[0]=0**.

For **1≤r<n**:

**LCP[r] = LCP(suffix starting at SA[r−1], suffix starting at SA[r]).**

In other words, `LCP[r]` measures the match between the suffix at **row r−1 and row r in the suffix array**.

For `s="banana"`:

| r | SA[r] | Suffix | LCP[r] with preceding row's suffix |
| ---: | ---: | --- | ---: |
| 0 | 5 | a | 0 |
| 1 | 3 | ana | 1 |
| 2 | 1 | anana | 3 |
| 3 | 0 | banana | 0 |
| 4 | 4 | na | 0 |
| 5 | 2 | nana | 2 |

So:

**LCP = [0, 1, 3, 0, 0, 2]**.

For example, `LCP[2]=3` because `SA[1]=3` (`"ana"`) and `SA[2]=1` (`"anana"`) share the common prefix `"ana"`.

`LCP[5]=2` because `SA[4]=4` (`"na"`) and `SA[5]=2` (`"nana"`) share the common prefix `"na"`.

### Another Convention

Some textbooks define **`height[r] = LCP(SA[r],SA[r+1])`** for `0≤r<n−1`. That array has n−1 elements, or a trailing 0.

The two definitions are **shifted by one position**. The Java code and all formulas below strictly use **`LCP[0]=0, LCP[r]=LCP(SA[r−1],SA[r])`**.

## 4. Why Is Computing Each LCP Naively Slow?

Once SA is built, a naive approach is:

~~~text
for r = 1 .. n-1:
    i = SA[r-1]
    j = SA[r]
    k = 0
    while i+k < n and j+k < n
          and s[i+k] == s[j+k]:
        k++
    LCP[r] = k
~~~

If the string has many repeated characters, adjacent suffix pairs can share long prefixes. For example:

~~~text
s = aaaaa
suffix order:
a
aa
aaa
aaaa
aaaaa
LCP = [0,1,2,3,4]
~~~

Naive computation performs `1+2+3+4` successful character matches, and in general can take **Θ(n²)** on a string `"aaaa...a"` of length n.

Kasai avoids **resetting k=0 and rescanning from scratch** for every pair. It relies on a special invariant: when moving from the suffix starting at i to the suffix starting at i+1, **the LCP length to check is never smaller than the already-known value minus 1**.

## 5. The rank Array: Inverse Mapping of SA

Define:

**rank[i] = position r such that SA[r]=i**.

Thus:

**rank[SA[r]] = r** and **SA[rank[i]] = i**.

For `"banana"`, `SA=[5,3,1,0,4,2]`:

| i | Suffix | rank[i] |
| ---: | --- | ---: |
| 0 | banana | 3 |
| 1 | anana | 2 |
| 2 | nana | 5 |
| 3 | ana | 1 |
| 4 | na | 4 |
| 5 | a | 0 |

**rank = [3,2,5,1,4,0]**.

Note that `rank` here is the **inverse suffix array**. In SA construction by doubling, there is also a temporary `rank` array representing **equivalence classes of prefixes of length 2ᵏ**. Although related, the two must **not be conflated** when explaining or implementing:

- **Doubling rank:** changes temporarily during SA construction.
- **Inverse SA rank:** final array telling Kasai a suffix's position in SA.

### Looking Up the Preceding Suffix in Lexicographic Order

If `rank[i]=r>0`, the suffix immediately preceding `Sᵢ` in SA starts at:

**j=SA[r−1]**.

Kasai compares `Sᵢ` with `Sⱼ`. If `rank[i]=0`, suffix `Sᵢ` is lexicographically smallest and has no preceding suffix; no comparison is needed and we set `h=0`.

## 6. Kasai's Core Idea: Decreasing k by at Most One

Suppose at the suffix starting at i, we know **`LCP(Sᵢ, its predecessor in SA)=h`**, with `h>0`.

Let the predecessor of `Sᵢ` be `Sⱼ`. Since `h>0`, both suffixes start with the same character. After **dropping the first character**, we get:

**`Sᵢ₊₁` and `Sⱼ₊₁` share at least their first `h−1` characters.**

From `Sⱼ < Sᵢ` and equal first characters, it follows that **`Sⱼ₊₁ < Sᵢ₊₁`** in lexicographic order.

The **immediate** predecessor of `Sᵢ₊₁` in SA is the largest among all suffixes smaller than `Sᵢ₊₁`. Since some suffix smaller than `Sᵢ₊₁` already shares a prefix of length `h−1`, the immediate predecessor of `Sᵢ₊₁` must also share at least that prefix, because **strings sharing a prefix of length k form a contiguous range in lexicographic order**.

Therefore:

**LCP of `Sᵢ₊₁` with its immediate predecessor in SA ≥ h−1**, whenever `h>0`.

In other words, when advancing the starting position from i to i+1, we do not need to re-compare the first `h−1` characters already guaranteed to match.

### Maintaining Variable k

- After computing LCP for suffix i, if `k>0`, execute **`k--`** before processing suffix i+1.
- For the next suffix, use `k` as the **initial lower bound**, then compare further characters in the `while` loop.
- If suffix i has rank 0, set `k=0` since it has no predecessor in SA.

In Kasai, `k` denotes the **number of characters currently known to match**, not a suffix position or doubling round index.

### Important Details

Do not carry `k` over from the old pair without subtracting 1. Both new suffixes dropped one leading character, so only **`k−1`** leading characters are guaranteed to match.

Do not let `k` go negative: use **`if(k>0) k--`**.

Do not replace `rank[i]` with `rank[i−1]`; Kasai iterates over suffixes by **`i=0..n−1`**, while the lexicographic predecessor is **`SA[rank[i]−1]`**.

## 7. Kasai Pseudocode: O(n) Given SA

Assume s has n characters and SA is a **valid permutation of `0..n−1`** sorted lexicographically by suffix.

~~~text
KASAI(s, SA):
    n = length(s)
    rank[0..n-1] = new array
    LCP[0..n-1] = 0

    for r = 0 .. n-1:
        rank[SA[r]] = r

    k = 0

    for i = 0 .. n-1:
        r = rank[i]

        if r == 0:
            k = 0
            continue

        j = SA[r-1]

        while i+k < n and j+k < n
              and s[i+k] == s[j+k]:
            k++

        LCP[r] = k

        if k > 0:
            k--

    return LCP
~~~

**Key point:** the `for` loop **iterates i in original text order**, not r in SA order. Only when moving from i to i+1 does the property that k decreases by at most 1 apply.

If the outer loop iterated over `r=0..n−1`, consecutive suffixes in SA could start at arbitrary distant text positions, so reusing k via that formula would be invalid.

### Required Data

- `s`: original string.
- `SA`: properly sorted suffix array.
- `rank`: inverse SA.
- `LCP`: output array, length n.
- `k`: maintained matched-character count.

Both `rank` and `LCP` take O(n) memory. There is no need to store separate `String` objects for each suffix.

## 8. Tracing Kasai on "banana"

We have:

~~~text
s     = banana
SA    = [5, 3, 1, 0, 4, 2]
rank  = [3, 2, 5, 1, 4, 0]

Final LCP = [0, 1, 3, 0, 0, 2]
~~~

Stepping through **i in the original string**:

| i | Suffix i | rank[i] | j=SA[rank[i]−1] | Comparison | LCP[rank[i]] | k after decrement |
| ---: | --- | ---: | ---: | --- | ---: | ---: |
| 0 | banana | 3 | 1 | banana / anana | 0 | 0 |
| 1 | anana | 2 | 3 | anana / ana | 3 | 2 |
| 2 | nana | 5 | 4 | nana / na | 2 | 1 |
| 3 | ana | 1 | 5 | ana / a | 1 | 0 |
| 4 | na | 4 | 0 | na / banana | 0 | 0 |
| 5 | a | 0 | — | no predecessor | — | 0 |

Notice the order in which **`LCP` entries are filled** is at indices r: **`3,2,5,1,4`**, not `1,2,3,4,5`.

For example, when i=1, `LCP=3`, and Kasai decrements k to 2. At i=2, suffix `"nana"` and predecessor `"na"` are already guaranteed to match in their **first two characters**, so `LCP=2` is obtained without restarting comparisons from position 0.

### How to Read the Table

The column "k after decrement" is `k` **prepared for iteration i+1**, not the stored LCP value. The true LCP value at `rank[i]` is recorded **before decrementing**.

## 9. Proving Kasai Runs in O(n)

A common source of confusion: Kasai still has a character-comparing **`while` loop** inside an n-element `for` loop. However, **not every `while` loop starts k from 0**, so the total does not become O(n²).

Examine variable k:

1. Initially k=0.
2. Each successful character match in the `while` loop increments k by 1.
3. After each suffix, the algorithm decrements k by **at most 1** (or resets k=0 if `rank[i]=0`).
4. In every state, `0≤k≤n`.
5. Since k cannot be negative, the total number of increments of k across all n outer iterations is bounded by **O(n)**: any increments must be paid for by at most n unit decrements plus a final remainder of at most n. Resetting k=0 happens only for the **single smallest suffix** in SA, so it causes at most one reset.

Each outer iteration also performs at most one mismatching comparison or boundary termination before exiting the `while` loop.

Thus total comparisons are O(n), and the entire algorithm is:

**Kasai time = O(n)**.

Extra memory:

**rank[n] + LCP[n] = O(n)**.

### Distinguishing from Suffix Array Construction Time

Kasai requires **SA to already be available**. If SA is built using an O(n log²n) algorithm and then Kasai runs in O(n), the whole pipeline still takes:

**O(n log²n + n) = O(n log²n)**.

Do not state “the example algorithm builds both SA and LCP in O(n)” when SA construction has a higher cost.

Advanced SA algorithms like SA-IS or DC3 can achieve O(n) in suitable models, but **Kasai itself does not build SA**.

## 10. Building the Suffix Array for the Demo: Doubling

To make a standalone runnable Java program, this lesson uses **prefix doubling** to build SA before calling Kasai.

In the round with block length k:

- Each suffix is compared by the pair:

**(rank[i], rank[i+k])**,

where out-of-bounds positions receive rank **−1**.

- Two pairs are compared lexicographically: first component first, second component on ties.
- After sorting suffix positions by pairs, assign new group ranks: equal pairs get the same rank; differing pairs get a new rank.
- Double k: `1,2,4,8,...` until all ranks are distinct or the block length covers the string.

Each round compares rank pairs in O(1). The Java code uses **`Arrays.sort(Integer[], comparator)`**, taking **O(n log n)** per round; across O(log n) rounds:

**SA build time = O(n log²n)**, **extra memory O(n)** besides Java's boxed `Integer[]` objects.

If radix/counting sort is used to sort rank pairs each round, SA can be built in **O(n log n)** under appropriate alphabet and integer-operation assumptions.

### A Subtle Bug on Ties

When two rank pairs are equal, the comparator must return **0**. If position i is used to break ties inside the comparator and **that same comparator is used to assign new rank groups**, equivalent pairs may get split into different ranks.

In the code, group assignment inspects only the **two rank components** of the pair, not position i as a distinguishing key.

### Why Is Out-of-Bounds Rank = −1?

Because all valid character ranks are nonnegative. When a suffix ends earlier, the missing tail is considered smaller than the next character of a longer suffix, ensuring **a shorter prefix string comes before a longer string**.

## 11. Application 1 — Counting Distinct Substrings

A string of length n has:

**n(n+1)/2** nonempty substrings if distinguished by **start and end positions**, before deduplicating identical contents.

A suffix starting at i has **n−i nonempty prefixes**, each being a substring of the original string.

Traversing suffixes in SA from smallest to largest, prefixes of the suffix at rank r that **appeared previously** have lengths 1 through **`LCP[r]`**. Thus this suffix contributes:

**(n−SA[r]) − LCP[r]** new substrings.

Summing over all suffixes:

**distinctSubstrings(s) = n(n+1)/2 − Σ LCP[r]**.

### Example "banana"

n=6, total positional substrings:

**6·7/2 = 21**.

`LCP=[0,1,3,0,0,2]`, sum of LCP:

**0+1+3+0+0+2=6**.

Thus distinct substrings:

**21−6=15**.

### Example "aaaaa"

Total positional segments `5·6/2=15`, yet distinct substrings are only:

`"a"`, `"aa"`, `"aaa"`, `"aaaa"`, `"aaaaa"`.

`LCP=[0,1,2,3,4]`, sum 10. Result:

**15−10=5**.

### Overflow Warning in Java

The formula should use **`long`**:

~~~java
long total = (long) n * (n + 1L) / 2L;
for (int h : lcp) total -= h;
~~~

If written `n*(n+1)/2` using **`int`**, multiplication can overflow even when the final result fits in `long`.

## 12. Application 2 — Longest Repeated Substring

A substring occurs at **two different starting positions** if and only if it is a common prefix of at least two suffixes.

In lexicographic order, suffixes sharing a prefix form a contiguous range. If two suffixes share a prefix of length L, the SA segment between them contains at least one **adjacent pair** sharing a prefix of length ≥L.

Thus:

**Longest repeated substring length = max LCP[r]**, over `r=1..n−1`.

To obtain an illustrative substring, find an r maximizing `LCP[r]` and extract:

**`s.substring(SA[r], SA[r]+LCP[r])`**.

### Examples

- `"banana"`: max LCP=3, longest repeated substring **`"ana"`**, occurring at positions 1 and 3.
- `"mississippi"`: max LCP=4, longest repeated substring **`"issi"`**, occurring at positions 1 and 4.
- `"aaaaa"`: max LCP=4, longest repeated substring **`"aaaa"`**, occurring at 0 and 1.
- `"abc"`: max LCP=0, no repeated **nonempty** substring.

Under this definition, the two occurrences **are allowed to overlap**. If a problem requires two **disjoint** segments, taking max LCP alone is **insufficient**; position separation must also be checked.

### When Multiple Answers Exist

Multiple substrings may tie for maximum length. The Java code scans LCP from left to right and updates only on **strictly greater** lengths, returning a deterministic answer based on traversal order.

If a problem requires the **lexicographically smallest** answer on ties, state and prove the appropriate tie-breaking rule; if it asks for the earliest occurrence, use a different criterion.

## 13. Application 3 — LCP of Any Two Suffixes Using RMQ

The LCP array directly stores only the LCP of **adjacent suffixes in SA**. However, we can find the LCP of two suffixes starting at **any positions i and j**.

Let:

**a=rank[i]**, **b=rank[j]**.

Assume `a<b`. Then:

**LCP(Sᵢ,Sⱼ) = min(LCP[a+1], LCP[a+2], ..., LCP[b])**.

If `a>b`, swap the two ranks. If `i=j`, the answer is **`n−i`**.

### Why Take the Minimum?

Suffixes are sorted lexicographically. Every string in the SA interval from rank a to rank b shares with both endpoints a prefix at least as long as the **minimum of the adjacent LCPs** over that interval.

Conversely, if the two endpoints share a prefix of length L, every suffix between them in lexicographic order also has that prefix of length L. Hence all adjacent LCPs in the range are at least L.

Both directions establish equality.

### Example with "banana"

`SA=[5,3,1,0,4,2]`, `rank=[3,2,5,1,4,0]`, `LCP=[0,1,3,0,0,2]`.

- LCP of suffixes starting at **1** (`"anana"`) and **3** (`"ana"`): ranks are 2 and 1, `min(LCP[2])=3`.
- LCP of suffixes starting at **2** (`"nana"`) and **4** (`"na"`): ranks 5 and 4, `min(LCP[5])=2`.
- LCP of suffixes starting at **0** (`"banana"`) and **2** (`"nana"`): ranks 3 and 5, `min(LCP[4],LCP[5])=min(0,2)=0`.
- LCP of suffix starting at **0** with itself: **`n−0=6`**.

### Range Minimum Query (RMQ)

To query minimums over many LCP intervals:

- **Direct scan:** O(n) per query, no extra structure.
- **Segment Tree:** O(n) preprocessing, O(log n) query, O(n) extra space.
- **Sparse Table:** O(n log n) preprocessing, **O(1)** query, O(n log n) extra space, well suited because the LCP array is **static** once built.

The Java code uses a **Sparse Table** to demonstrate O(1) LCP queries for two suffixes after preprocessing.

### Index Formula Warning

The RMQ interval is:

**`[min(rank[i],rank[j])+1, max(rank[i],rank[j])]`**, **inclusive** on both ends.

Using `[a,b]` instead of `[a+1,b]` under `LCP[0]=0` can erroneously return 0 for suffixes that actually share a common prefix.

## 14. Application 4 — Comparing Slices, Searching, and Advanced Structures

### Comparing Two Equal-Length Substrings

Given two valid slices `[i,i+len)` and `[j,j+len)` within the string, we can ask:

**LCP(Sᵢ,Sⱼ) ≥ len**?

If true, the two slices are equal. With `rank + RMQ` prepared, this check takes O(1).

If asking for **lexicographic order** of two substrings, compare the first character after their common prefix, unless one slice ends first. LCP finds the first differing position in O(1) after preprocessing.

### Searching a Pattern Using Suffix Array

Once SA is built, use **two binary searches** over suffix order to locate the range of suffixes starting with `pattern`:

- Every suffix having `pattern` as a prefix forms **one contiguous range** in SA.
- Compute lower bound and upper bound with a proper prefix comparator.
- Because each direct pattern-suffix comparison may inspect O(m) characters, finding the range can take **O(m log n)**.

This can be optimized further with LCP or other structures, which is an application of SA; Kasai **does not itself replace binary search**.

### Related Advanced Problems

- Longest common substring between two strings: build a **generalized suffix array** for the concatenated string with safe separator/sentinels, checking LCP of suffixes from different strings.
- Finding substrings occurring at least k times: analyze SA windows/intervals with sufficiently large minimum LCP.
- Lexicographically smallest repeated substring: combine LCP with tie-breaking rules.
- Analyzing periodicity and building LCP interval structures.
- Suffix tree: deeply connected to SA+LCP; however, one should not equate an LCP vector alone with a full suffix tree without constructing the corresponding structure.

### Separators for Multiple Strings

If concatenating `A + '#' + B`, the character `'#'` must **not collide with original data**. Arbitrarily picking `'#'` can fail if the input also contains `'#'`. A safer approach operates on **integer code sequences** using distinct sentinels outside the alphabet, or escapes/encodes the data.

## 15. Java 17+: Complete Program SA + Kasai + Sparse Table

The program below builds:

1. **SA** via prefix doubling + `Arrays.sort` comparator: O(n log²n).
2. **LCP** via **Kasai's algorithm: O(n)**.
3. Final **rank** to locate suffixes in SA: O(n).
4. **Sparse Table RMQ** on LCP: O(n log n) preprocessing, O(1) query.
5. Methods to count distinct substrings and extract the longest repeated substring.

This is a **standalone** program using only the Java 17 standard library, needing no stdin. To avoid ambiguity, all output positions are **0-based UTF-16 indices**; an empty string has `SA=[]` and `LCP=[]`.

**Save file: `KasaiLcpDemo.java`**

~~~java
import java.util.Arrays;
import java.util.Objects;

public class KasaiLcpDemo {

    // Suffix array: O(n log^2 n) with comparator-based doubling.
    static int[] buildSuffixArray(String s) {
        int n = s.length();
        Integer[] order = new Integer[n];
        int[] rank = new int[n];
        int[] nextRank = new int[n];

        for (int i = 0; i < n; i++) {
            order[i] = i;
            rank[i] = s.charAt(i); // UTF-16 code-unit order.
        }

        for (int step = 1; step < n; step *= 2) {
            final int shift = step;
            final int[] old = rank;

            Arrays.sort(order, (a, b) -> {
                int cmp = Integer.compare(old[a], old[b]);
                if (cmp != 0) return cmp;

                int left = a + shift < n
                        ? old[a + shift] : -1;
                int right = b + shift < n
                        ? old[b + shift] : -1;
                return Integer.compare(left, right);
            });

            int groups = 1;
            nextRank[order[0]] = 0;

            for (int i = 1; i < n; i++) {
                int prev = order[i - 1];
                int curr = order[i];

                int prevSecond = prev + step < n
                        ? rank[prev + step] : -1;
                int currSecond = curr + step < n
                        ? rank[curr + step] : -1;

                if (rank[prev] != rank[curr]
                        || prevSecond != currSecond) {
                    groups++;
                }

                nextRank[curr] = groups - 1;
            }

            int[] temp = rank;
            rank = nextRank;
            nextRank = temp;

            if (groups == n) break;
        }

        int[] sa = new int[n];
        for (int i = 0; i < n; i++) {
            sa[i] = order[i];
        }
        return sa;
    }

    // Kasai: O(n) given a correct suffix array.
    static int[] buildKasai(String s, int[] sa) {
        int n = s.length();
        int[] inverse = new int[n];
        int[] lcp = new int[n];

        for (int r = 0; r < n; r++) {
            inverse[sa[r]] = r;
        }

        int k = 0;

        for (int i = 0; i < n; i++) {
            int r = inverse[i];

            if (r == 0) {
                k = 0;
                continue;
            }

            int j = sa[r - 1];

            while (i + k < n && j + k < n
                    && s.charAt(i + k) == s.charAt(j + k)) {
                k++;
            }

            lcp[r] = k;
            if (k > 0) k--;
        }

        return lcp;
    }

    static final class SparseMin {
        final int[] lg;
        final int[][] table;

        SparseMin(int[] a) {
            int n = a.length;
            lg = new int[n + 1];

            for (int i = 2; i <= n; i++) {
                lg[i] = lg[i / 2] + 1;
            }

            int levels = n == 0 ? 0 : lg[n] + 1;
            table = new int[levels][];

            if (n > 0) {
                table[0] = a.clone();

                for (int k = 1; k < levels; k++) {
                    int length = 1 << k;
                    int half = length >>> 1;
                    table[k] = new int[n - length + 1];

                    for (int i = 0; i + length <= n; i++) {
                        table[k][i] = Math.min(
                                table[k - 1][i],
                                table[k - 1][i + half]);
                    }
                }
            }
        }

        int min(int left, int right) {
            int n = lg.length - 1;

            if (left < 0 || left > right || right >= n) {
                throw new IndexOutOfBoundsException(
                        "Invalid RMQ interval");
            }

            int len = right - left + 1;
            int k = lg[len];

            return Math.min(
                    table[k][left],
                    table[k][right - (1 << k) + 1]);
        }
    }

    static final class Index {
        final String text;
        final int[] sa;
        final int[] lcp;
        final int[] rank;
        final SparseMin rmq;

        Index(String text) {
            this.text = Objects.requireNonNull(text, "text");
            this.sa = buildSuffixArray(text);
            this.lcp = buildKasai(text, sa);

            rank = new int[text.length()];
            for (int r = 0; r < sa.length; r++) {
                rank[sa[r]] = r;
            }

            rmq = new SparseMin(lcp);
        }

        // LCP of suffixes starting at original positions i and j.
        int lcpSuffixes(int i, int j) {
            int n = text.length();

            if (i < 0 || i >= n || j < 0 || j >= n) {
                throw new IndexOutOfBoundsException(
                        "Suffix start outside 0..n-1");
            }

            if (i == j) return n - i;

            int a = rank[i];
            int b = rank[j];
            int left = Math.min(a, b) + 1;
            int right = Math.max(a, b);

            return rmq.min(left, right);
        }

        long distinctSubstrings() {
            long n = text.length();
            long answer = n * (n + 1L) / 2L;

            for (int value : lcp) {
                answer -= value;
            }

            return answer;
        }

        String longestRepeated() {
            int length = 0;
            int start = 0;

            for (int r = 1; r < lcp.length; r++) {
                if (lcp[r] > length) {
                    length = lcp[r];
                    start = sa[r];
                }
            }

            return text.substring(start, start + length);
        }
    }

    static void show(String label, Index idx) {
        System.out.println(label + " SA: "
                + Arrays.toString(idx.sa));
        System.out.println(label + " LCP: "
                + Arrays.toString(idx.lcp));
        System.out.println(label + " distinct: "
                + idx.distinctSubstrings());

        String repeated = idx.longestRepeated();
        System.out.println(label + " longest repeat: "
                + (repeated.isEmpty() ? "(none)" : repeated));
    }

    public static void main(String[] args) {
        Index banana = new Index("banana");
        show("banana", banana);

        System.out.println("banana rank: "
                + Arrays.toString(banana.rank));
        System.out.println("banana LCP(1,3): "
                + banana.lcpSuffixes(1, 3));
        System.out.println("banana LCP(2,4): "
                + banana.lcpSuffixes(2, 4));
        System.out.println("banana LCP(0,2): "
                + banana.lcpSuffixes(0, 2));
        System.out.println("banana LCP(0,0): "
                + banana.lcpSuffixes(0, 0));

        show("mississippi", new Index("mississippi"));
        show("aaaaa", new Index("aaaaa"));
        show("abracadabra", new Index("abracadabra"));
        show("single", new Index("z"));
        show("empty", new Index(""));
    }
}
~~~

Compile/run with **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 KasaiLcpDemo.java
java KasaiLcpDemo
~~~

**Exact output:**

~~~text
banana SA: [5, 3, 1, 0, 4, 2]
banana LCP: [0, 1, 3, 0, 0, 2]
banana distinct: 15
banana longest repeat: ana
banana rank: [3, 2, 5, 1, 4, 0]
banana LCP(1,3): 3
banana LCP(2,4): 2
banana LCP(0,2): 0
banana LCP(0,0): 6
mississippi SA: [10, 7, 4, 1, 0, 9, 8, 6, 3, 5, 2]
mississippi LCP: [0, 1, 1, 4, 0, 0, 1, 0, 2, 1, 3]
mississippi distinct: 53
mississippi longest repeat: issi
aaaaa SA: [4, 3, 2, 1, 0]
aaaaa LCP: [0, 1, 2, 3, 4]
aaaaa distinct: 5
aaaaa longest repeat: aaaa
abracadabra SA: [10, 7, 0, 3, 5, 8, 1, 4, 6, 9, 2]
abracadabra LCP: [0, 1, 4, 1, 1, 0, 3, 0, 0, 0, 2]
abracadabra distinct: 54
abracadabra longest repeat: abra
single SA: [0]
single LCP: [0]
single distinct: 1
single longest repeat: (none)
empty SA: []
empty LCP: []
empty distinct: 0
empty longest repeat: (none)
~~~

### Implementation Choices to Understand

**buildSuffixArray** takes a `String` and returns an SA permutation of `0..n−1`. It uses UTF-16 character ranks and pairs ranks at offset k, with virtual sentinel −1 past the end of the string.

**buildKasai** takes SA and computes `LCP[0]=0`; if `rank[i]>0`, it compares suffix i with `SA[rank[i]−1]`. Variable k decreases by at most 1 after each iteration. The complexity of **this function alone** is O(n).

**SparseMin** stores minimums over intervals of length `2ᵏ`; it uses two intervals covering `[left,right]` to answer min in O(1). Because `min` is **idempotent**, the two covering intervals may overlap without changing the answer.

**Index.lcpSuffixes** does not take rank positions; it takes **two starting positions in the original `String`**. It converts them to ranks, then invokes RMQ on the proper range.

**Index.distinctSubstrings** uses `long` to hold `n(n+1)/2` without `int` overflow.

**Index.longestRepeated** returns an empty string if no nonempty repeated segment exists. It does not return occurrence positions or require two occurrences to be non-overlapping.

### Running with Large Inputs

This code prioritizes readability over maximum optimization. `Arrays.sort(Integer[])` allocates boxed references and invokes the comparator repeatedly; for very large n, time and RAM usage can be significant. In high-performance tasks, consider radix/counting sort for doubling or a linear-time SA algorithm, using primitive arrays.

If only the LCP array is needed when **the problem already gives s and SA**, skip `buildSuffixArray`; Kasai still runs in O(n). If RMQ is needed under tight RAM constraints, use a Segment Tree instead of a Sparse Table.

## 16. Second Example: "mississippi"

For `s="mississippi"`, n=11:

~~~text
SA  = [10,7,4,1,0,9,8,6,3,5,2]
LCP = [0,1,1,4,0,0,1,0,2,1,3]
~~~

Sorted suffixes:

~~~text
i
ippi
issippi
ississippi
mississippi
pi
ppi
sippi
sissippi
ssippi
ssissippi
~~~

The segment **`"issi"`** appears in both the suffix starting at 4 and the suffix starting at 1:

- `S₄="issippi"`.
- `S₁="ississippi"`.
- Their LCP is **4**.

Thus the LCP array has value 4 at the rank of this adjacent pair; it is also the maximum LCP value, so the longest repeated substring has length 4.

Total positional substrings: **11·12/2=66**.

Sum of LCP: **13**.

Distinct substrings: **66−13=53**.

### Note on Equal LCP Values

The LCP array can contain multiple entries with the same value. That does not mean they correspond to the same substring: you must inspect the respective suffixes or prefix contents.

From **`LCP[r]=k`**, we only know two adjacent suffixes share **exactly the first k characters (and differ at the next character whenever both have characters left)**. To inspect the substring itself, take the length-k prefix of either suffix.

## 17. All-Identical-Characters Case

Given `s="aaaaa"`:

~~~text
suffixes sorted:
a
aa
aaa
aaaa
aaaaa

SA  = [4,3,2,1,0]
LCP = [0,1,2,3,4]
~~~

This is an excellent test case:

- If Kasai resets `k=0` every iteration, the number of comparisons rises sharply, exposing the time-complexity bug.
- If the sentinel rank is wrong, longer suffixes may be sorted before shorter ones.
- If bounds `i+k<n` or `j+k<n` are forgotten, out-of-bounds access occurs.
- If an index-shifted LCP convention is used, output may become `[1,2,3,4,0]` instead of `[0,1,2,3,4]`.
- Distinct substrings must be **5**, not 15.
- Longest repeated substring is **`"aaaa"`**, with overlapping occurrences at 0 and 1 allowed.

For the empty string, there are no suffixes starting at valid positions:

**`SA=[]`**, **`LCP=[]`**, **`distinct=0`**, **`longestRepeated=""`**.

For a single character, `SA=[0]`, `LCP=[0]`, `distinct=1`, and there is no nonempty repeated substring.

## 18. Unicode, Sentinels, Whitespace, and Special Characters

Java `String` is stored in **UTF-16 code units**. With non-BMP characters like emoji, one displayed character can occupy **two `char`s**.

In the demo:

- `s.length()` counts code units.
- Every `SA[r]` is a 0-based `char` index.
- `LCP[r]` is the **number of code units**, not necessarily displayed code points.
- `String.compareTo()` and the `charAt` comparator use the same code-unit ordering.

This is consistent for the program, but if a problem asks for positions in Unicode code points, you must:

1. Convert `String` to **`int[] codePoints`**.
2. Build the suffix array on that integer sequence.
3. Run Kasai on `int[]`.
4. Map indices back to UTF-16 offsets if accessing the original `String`.

### Visually Identical Strings with Different Unicode Encodings

For example, accented characters can be represented as **one precomposed code point** or **a base letter plus a combining mark**. Both look identical yet differ at the code-unit level.

To match under **normalized Unicode semantics**, apply consistent normalization (such as NFC) **before** building SA/LCP. Because normalization can change lengths and index positions, clarify what the problem expects.

### Newlines, Spaces, Null Characters

Suffix arrays do not restrict data to letters `a..z`. Doubling compares UTF-16 codes, so whitespace and control characters are also sorted validly.

Virtual sentinel rank −1 differs from an actual character code 0; thus a `String` containing NUL characters will never be mistaken for end-of-string.

## 19. Common Mistakes When Learning Kasai

1. **Thinking `LCP[r]` is the LCP of positions r and r−1 in the original string**, instead of `SA[r]` and `SA[r−1]`.
2. **Confusing `SA[r]` with the rank of suffix starting at r**, whereas `SA[r]` is the starting position of the r-th suffix.
3. **Not building inverse `rank[]`**, and instead searching for a suffix's position in SA via an O(n) scan per iteration.
4. **Iterating suffixes by SA index r**, while applying the `k--` optimization that is only valid when incrementing original position i.
5. **Picking `j=SA[rank[i]+1]`** despite using predecessor convention `SA[rank[i]−1]`.
6. **Failing to handle `rank[i]=0`**, accessing `SA[-1]`.
7. **Forgetting `k--` after saving LCP**, causing subsequent LCP values to be overstated.
8. **Decrementing `k` below zero** when `k=0`.
9. **Resetting `k=0` for every i**, losing linear time.
10. **Omitting bounds `i+k<n` and `j+k<n`**, causing out-of-bounds access.
11. **Using `LCP[0]` inconsistently**, breaking RMQ or substring-counting formulas.
12. **Omitting `+1` in RMQ `[rankLow+1,rankHigh]`**, including an irrelevant LCP outside the range.
13. **Returning the minimum LCP of the entire array for every suffix pair**, instead of the exact range between the two ranks.
14. **Not handling `i=j` in LCP queries**, producing an empty RMQ interval when the answer is `n−i`.
15. **Treating max LCP as longest non-overlapping repeated substring**, even though occurrences can overlap.
16. **Counting distinct substrings as sum of `n−SA[r]` without subtracting `LCP[r]`**, double-counting earlier prefixes.
17. **Using `int` for `n(n+1)/2`**, causing overflow on large n.
18. **Confusing Kasai's O(n) time with the entire pipeline including SA construction**.
19. **Using a character sentinel that can appear in the data**, breaking suffix order.
20. **Assigning distinct ranks to equal rank pairs in doubling**, breaking prefix comparisons.
21. **Evaluating Java's `Arrays.sort` comparator SA build as O(n log n)**, forgetting the O(log n) doubling rounds.
22. **Confusing Unicode code points with UTF-16 char positions**, shifting outputs when emoji appear.
23. **Calling `String.substring` on every suffix comparison during construction**, creating excessive allocations and overhead.
24. **Testing only `"banana"` without testing `"aaaaa"`, empty string, single character, or repeated symbols**.
25. **Comparing exact string content for `longestRepeated` when ties exist without considering tie-breaking**, rejecting an equally valid answer.
26. **Forgetting SA has n nonempty suffixes when no sentinel is appended**, mis-sizing arrays.
27. **Mixing up LCP values (character counts) with positions in SA**, leading to invalid index comparisons.
28. **Using binary search for pattern matching with a full-suffix comparator violating prefix convention**, missing suffixes where the pattern is a prefix.
29. **Keeping old SA/LCP after modifying characters in the string**, when preprocessed data is stale.
30. **Concluding every common substring can be read straight from a single pair's max LCP**, ignoring multiple occurrences or multiple strings.

## 20. Independent Testing Strategy

Both the **suffix array and Kasai's array** must be verified, because Kasai can work properly on a valid SA while the pipeline still fails if SA itself is wrongly ordered.

For short strings, write a non-optimized oracle:

1. Generate positions `0..n−1`.
2. Sort positions by comparing **full `s.substring(i)`** in lexicographic order.
3. For each adjacent suffix pair in the oracle SA, count LCP from the first character until mismatch or end of string.
4. Compare the code's **SA** and **LCP** against both oracle arrays.
5. Verify `rank[SA[r]]=r` and `SA[rank[i]]=i`.
6. Over many pairs `i,j`, compare **`lcpSuffixes(i,j)`** against directly computed LCP.
7. Count distinct substrings using a **`HashSet<String>`** of every `s.substring(i,j)` for small n, and compare with the formula.
8. Find longest repeat by brute-forcing pairs `i<j`, comparing **length** against max LCP; verify the returned string truly occurs at least twice.

### Cases to Test

| String | What it verifies |
| --- | --- |
| `""` | SA/LCP both empty, distinct=0 |
| `"a"` | SA=[0], LCP=[0], distinct=1 |
| `"banana"` | SA=[5,3,1,0,4,2], LCP=[0,1,3,0,0,2] |
| `"aaaaa"` | SA=[4,3,2,1,0], LCP=[0,1,2,3,4] |
| `"mississippi"` | LRS="issi", distinct=53 |
| `"abracadabra"` | LRS="abra", distinct=54 |
| `"abababab"` | LCP grows across suffix groups |
| `"zZ0"` | uppercase/lowercase/digit order in UTF-16 |
| `"😀a😀"` | indices and LCP measured in UTF-16 |
| `"a\u0000a"` | real code unit 0, no collision with virtual sentinel |

### Why Is the Oracle Independent?

If the oracle computed LCP using Kasai itself, both could share the same `k--` bug. Comparing suffixes via **direct `substring`** and LCP via a **character-by-character loop** uses a completely different mechanism, easily exposing off-by-one errors.

For long data, brute-force oracles are too slow; use **small n with many random configurations** to catch indexing bugs and boundary cases, then test long repeated strings to check runtime behavior.

### Property Testing

Two especially strong properties:

**SA is a permutation:** every value from 0 to n−1 appears exactly once.

**Suffixes strictly increase in lexicographic order:** for all `r>0`, `s.substring(SA[r−1]) < s.substring(SA[r])` because different starting positions yield **distinct** suffixes of a finite string (can two suffixes have equal content? Not if their lengths differ, so the order is strict).

Every `LCP[r]` must satisfy:

**`0≤LCP[r]≤min(n−SA[r−1],n−SA[r])`** for `r>0`.

Every `LCP(i,j)` query must return a result in `[0,min(n−i,n−j)]` and be symmetric in i and j.

## 21. Self-Check Questions

**Question 1.** How is the LCP array defined in this lesson?  
**Answer:** `LCP[0]=0`; `LCP[r]=LCP` of the two suffixes starting at `SA[r−1]` and `SA[r]`, for `r≥1`.

**Question 2.** What is SA of `"banana"`?  
**Answer:** `[5,3,1,0,4,2]`.

**Question 3.** What is LCP of `"banana"` under the above convention?  
**Answer:** `[0,1,3,0,0,2]`.

**Question 4.** What does `rank[i]` mean?  
**Answer:** Position of suffix `s[i..]` in SA; `rank[SA[r]]=r`.

**Question 5.** Why does Kasai iterate `i=0..n−1` instead of SA order?  
**Answer:** The `k−1` prefix reuse property applies when dropping the first character and moving from suffix i to suffix i+1.

**Question 6.** What does Kasai do when `rank[i]=0`?  
**Answer:** There is no predecessor in SA; set `k=0` and continue.

**Question 7.** Why does Kasai have O(n) complexity despite having a `while` loop inside a `for` loop?  
**Answer:** Total increments of k equal successful matches and are O(n), because k decreases by at most 1 per iteration, cannot be negative, and resets at most once at rank 0.

**Question 8.** What formula computes distinct substrings?  
**Answer:** `n(n+1)/2−ΣLCP[r]`.

**Question 9.** How many distinct substrings does `"banana"` have?  
**Answer:** 15.

**Question 10.** What is the longest repeated substring of `"banana"`?  
**Answer:** `"ana"`, length 3.

**Question 11.** For any two suffixes with ranks `a<b`, what is their LCP?  
**Answer:** `min LCP[a+1..b]`.

**Question 12.** When comparing a suffix with itself, what is the LCP?  
**Answer:** `n−i` for the suffix starting at i.

**Question 13.** When using a Sparse Table for RMQ on LCP, what is the complexity?  
**Answer:** O(n log n) preprocessing time/space and O(1) per query.

**Question 14.** What is the complexity of the comparator-based doubling SA builder in the code?  
**Answer:** O(n log²n), distinct from Kasai's O(n).

**Question 15.** Does LRS max LCP guarantee the two occurrences do not overlap?  
**Answer:** No; non-overlap requires additional handling.

**Question 16.** What does Java's `String.length()` count for emoji?  
**Answer:** UTF-16 code units, not necessarily Unicode code points.

**Question 17.** Why is the empty suffix excluded from SA in this lesson?  
**Answer:** By convention only starting positions `0..n−1` are taken; no actual sentinel is appended.

**Question 18.** If characters in the string change, can the old SA+LCP arrays still be used?  
**Answer:** No; static preprocessing no longer reflects the new string, so it must be rebuilt or replaced with a suitable dynamic structure.

## 22. Summary and Application Checklist

To solve a problem with **LCP array / Kasai**:

1. **Confirm SA and LCP conventions:** suffix count, sentinel, 0-based vs. 1-based, what `LCP[0]` is.
2. **Build SA in exact lexicographic order** under the same character encoding.
3. Build **inverse rank**: `rank[SA[r]]=r`.
4. For i increasing from 0 to n−1, compare suffix i with **`SA[rank[i]−1]`** when `rank[i]>0`.
5. **Reuse k and decrease k by at most 1 after each suffix**, making Kasai O(n).
6. To count distinct substrings, use **`n(n+1)/2−ΣLCP`** and type `long`.
7. To find the longest repeated substring, use **max LCP**, remembering overlaps are allowed.
8. To query arbitrary `LCP(i,j)`, query **min over `LCP[rankLow+1..rankHigh]`**; handle `i=j` separately.
9. Use a **Segment Tree** for O(log n) RMQ or a **Sparse Table** for O(1) queries when LCP is static.
10. Separate the complexity of **building SA** from the complexity of **Kasai**.
11. QA by comparing full suffixes and computing LCP directly on small strings; test empty strings, single characters, all-equal characters, and Unicode.
12. If a problem specifies code points instead of UTF-16 positions, change the encoding from the start.

**Summary:** SA arranges suffixes into an ordered list; LCP describes the overlap between adjacent suffixes; Kasai's algorithm exploits the relationship between suffix i and i+1 to build LCP **in O(n)**. Combining `rank` and RMQ answers the LCP of **any two suffixes** quickly, solving many string repetition and substring-counting problems.
