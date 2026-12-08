# Suffix Arrays and Longest Common Prefix Arrays

When searching for a pattern in text repeatedly, listing repeated substrings, or finding the longest common substring between two strings, rescanning the entire text for each query is costly. A **suffix array** sorts all suffixes of a string in lexicographical order. A **Longest Common Prefix (LCP) array** stores the common prefix length between adjacent suffixes in that sorted order. Together, the two structures form a compact string index supporting many efficient queries.

This lesson uses the term LCP array for the array storing the *Longest Common Prefix* between adjacent suffixes in the suffix array. Distinguish it from KMP's **prefix-function** or the Z-array: those structures also relate to prefixes, yet store different information and serve different algorithms. To avoid index confusion, this lesson adopts the convention: if **SA[r]** is the start position of the r-th suffix, then **LCP[r]** is the common prefix length of **SA[r−1]** and **SA[r]**; specifically **LCP[0] = 0**.

This lesson belongs to the **Tries and String Indexes** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to select appropriate structures. This lesson presents suffix sorting, suffix array construction via prefix doubling, LCP computation via Kasai's algorithm, pattern search, and exploiting both arrays for string problems.

## 1. Learning Objectives

After this lesson, you can:

1. Define suffixes of a string and explain lexicographical ordering among suffixes.
2. Construct a suffix array and its inverse rank array.
3. Distinguish suffix arrays from LCP arrays, KMP prefix-functions, and Z-arrays.
4. Clearly state the indexing convention `LCP[r] = lcp(SA[r−1], SA[r])`.
5. Describe the prefix doubling algorithm for building a suffix array.
6. Explain Kasai's algorithm for computing the entire LCP array in O(n).
7. Find all occurrences of a pattern using two binary searches on a suffix array.
8. Find the longest repeated substring and count distinct substrings.
9. Combine suffix arrays with LCP to find the longest common substring between two strings.
10. Analyze time, space, and limitations of using this index.
11. Choose among suffix arrays, tries, or KMP depending on the string query type.

## 2. Suffixes and Lexicographical Order

### 2.1. What Is a Suffix?

For a string S of length n, a suffix starting at position i is the portion of the string from i to the end:

\[
S[i..n).
\]

A string has n non-empty suffixes, corresponding to start positions 0 through n−1.

Example with the string **banana**:

| Position i | Suffix S[i..n) |
| ---: | --- |
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

Each suffix preserves character order from its starting position to the end of the string. A shorter suffix can be a prefix of a longer suffix.

### 2.2. Lexicographical Comparison

Lexicographical order compares characters from left to right:

- At the first differing position, the string with the smaller character comes first.
- If one string is a prefix of the other, the shorter string comes first.
- Two strings are equal if all characters and lengths match.

For the suffixes of **banana**, ascending order is:

~~~text
a
ana
anana
banana
na
nana
~~~

Thus, the corresponding sequence of starting positions is:

~~~text
SA = [5, 3, 1, 0, 4, 2]
~~~

### 2.3. What Does a Suffix Array Store?

A suffix array is a permutation of suffix starting positions:

\[
SA[0],SA[1],\ldots,SA[n-1].
\]

Properties:

- Each integer from 0 to n−1 appears exactly once.
- The suffix starting at **SA[0]** is the lexicographically smallest suffix.
- The suffix starting at **SA[n−1]** is the largest suffix.
- Suffixes in SA order strictly increase if starting positions differ and strings are compared under a total order.

A suffix array **does not store copies of all suffixes**. It stores only n integer indices. Whenever a suffix needs to be compared or read, that index is used to access the original string.

### 2.4. Why Not Store the List of Suffix Strings Directly?

The naive way creates n substrings and sorts them:

~~~python
suffixes = [(text[i:], i) for i in range(len(text))]
suffixes.sort()
sa = [start for suffix, start in suffixes]
~~~

This is easy to understand yet allocates many character copies. The total number of characters across all suffixes is:

\[
n+(n-1)+\cdots+1=O(n^2).
\]

String comparison cost can also depend on common prefix length. For large texts, we want to build the suffix array using indices and ranks rather than copying all suffixes.

## 3. Building a Suffix Array with Prefix Doubling

### 3.1. Idea: Ranking Segments of Doubling Length

Initially, each suffix is ranked by its first character. Afterward, we double the prefix length used for comparison:

- Round 1: examine 1 character.
- Next round: examine 2 characters.
- Next: 4 characters.
- Then 8, 16, ... until all suffixes are distinguished.

In each round with length **step**, the suffix starting at i is represented by a rank pair:

\[
(rank[i], rank[i+step]).
\]

If `i+step` goes past the end of the string, the second component uses a sentinel value smaller than all valid ranks, such as −1. This rank pair describes the order of the segment of length up to `2 × step` starting at i.

Sort positions by their rank pairs, then assign new ranks in pair order. Once all suffixes have distinct ranks, we have the suffix array.

### 3.2. Example with banana

First characters establish initial alphabetical ranks:

~~~text
Suffix   First char
banana      b
anana       a
nana        n
ana         a
na          n
a           a
~~~

In the first round, suffixes starting with `a` share the same rank; similarly for suffixes starting with `n`. When examining 2 characters, rank pairs distinguish further:

- `a` and `ana` have leading characters `a` and `an`.
- `ana` and `anana` share prefix `an`, so another round is needed to distinguish them.
- Suffixes starting with `n` are likewise ordered by subsequent characters.

Rounds continue until the ordering of every suffix is determined.

### 3.3. Python Code

~~~python
def suffix_array(text):
    n = len(text)

    if n == 0:
        return []

    sa = list(range(n))
    rank = [ord(char) for char in text]
    step = 1

    while step < n:
        def sort_key(i):
            second = rank[i + step] if i + step < n else -1
            return (rank[i], second)

        sa.sort(key=sort_key)

        new_rank = [0] * n

        for order in range(1, n):
            previous = sa[order - 1]
            current = sa[order]

            previous_key = (
                rank[previous],
                rank[previous + step]
                if previous + step < n else -1,
            )
            current_key = (
                rank[current],
                rank[current + step]
                if current + step < n else -1,
            )

            new_rank[current] = (
                new_rank[previous]
                + (previous_key != current_key)
            )

        rank = new_rank

        # Every suffix now has a distinct rank.
        if rank[sa[-1]] == n - 1:
            break

        step *= 2

    return sa
~~~

The function ranks Unicode characters according to Python's code point order. The value −1 represents passing past the end of the string and is smaller than any real rank.

### 3.4. Why Does Doubling Terminate?

In each round, the distinguished segment length doubles. Once the inspected length reaches at least n, two suffixes at different positions cannot have identical full contents because they have different lengths or terminate at different places. The algorithm can also stop early once all ranks are distinct.

Since each round sorts n indices by pair keys and there are O(log n) rounds:

- One sorting round: O(n log n) comparisons in this Python implementation.
- Number of rounds: O(log n).
- Total time: O(n log² n).
- Auxiliary space: O(n), besides the input string.

Implementations using counting sort or radix sort on rank pairs can achieve O(n log n). This lesson uses Python's `sort` to keep the code concise, readable, and easy to verify.

## 4. Inverse Rank Array

The suffix array tells which suffix sits at rank r. Many algorithms need the reverse answer: at which rank does the suffix starting at i sit?

We build the **rank** array:

\[
rank[SA[r]]=r.
\]

Example:

~~~text
SA = [5, 3, 1, 0, 4, 2]

rank[0] = 3
rank[1] = 2
rank[2] = 5
rank[3] = 1
rank[4] = 4
rank[5] = 0

rank = [3, 2, 5, 1, 4, 0]
~~~

The two arrays are inverses of each other:

- **SA[r]** returns the starting position of the suffix at rank r.
- **rank[i]** returns the rank of the suffix starting at position i.

We need `rank` in Kasai's algorithm to locate each suffix's neighbor in suffix array order.

## 5. LCP Array: Longest Common Prefix Between Adjacent Suffixes

### 5.1. Definition of LCP

LCP (Longest Common Prefix) of two strings is the length of their longest common prefix.

Example:

- LCP(banana, band) = 3, because both start with `ban`.
- LCP(ana, anana) = 3, because both start with `ana`.
- LCP(abc, xyz) = 0.

In a suffix array, we only need to compute LCP between **adjacent** suffixes in lexicographical order.

### 5.2. Indexing Convention in This Lesson

For consistency, this lesson uses:

\[
LCP[0]=0
\]

and for r > 0:

\[
LCP[r]=lcp(S[SA[r-1]..],S[SA[r]..]).
\]

In other words, **LCP[r]** compares the suffix at rank r with the suffix immediately preceding it at rank r−1.

Some texts use the opposite convention: `LCP[r]` compares `SA[r]` with `SA[r+1]` and sets the last element to 0. Both are valid; indices in formulas and code must match consistently.

### 5.3. Example banana

Suffix array:

~~~text
SA = [5, 3, 1, 0, 4, 2]
~~~

Table of adjacent suffixes:

| r | SA[r] | Current suffix | Previous suffix | LCP[r] |
| ---: | ---: | --- | --- | ---: |
| 0 | 5 | a | None | 0 |
| 1 | 3 | ana | a | 1 |
| 2 | 1 | anana | ana | 3 |
| 3 | 0 | banana | anana | 0 |
| 4 | 4 | na | banana | 0 |
| 5 | 2 | nana | na | 2 |

Result:

~~~text
LCP = [0, 1, 3, 0, 0, 2]
~~~

For instance, **LCP[2] = 3** because suffixes `anana` and `ana` both start with `ana`.

### 5.4. What Information Does LCP Store and Not Store?

The LCP array stores common prefix lengths between adjacent suffixes in the suffix array. It does not store common substrings directly; to retrieve the string, take a starting position from SA and an LCP length to slice the original text.

The LCP array is also not:

- KMP's prefix-function, which measures the longest proper prefix that is also a suffix of each string prefix.
- The Z-array, which measures the LCP between the original string and the suffix starting at each position.
- A table storing LCP for all pairs of suffixes; storing all pairs would require O(n²) values.

The strength of the LCP array is that n−1 adjacent comparisons suffice to answer many queries about repeated substrings and segments sharing prefixes.

## 6. Computing LCP with Kasai's Algorithm

### 6.1. Direct Computation Is Too Costly

We could compute LCP for each pair of adjacent suffixes by comparing characters from the start until they differ. One pair can take O(n) time; there are n−1 pairs, yielding O(n²) worst-case time.

For example, a string of all `a` characters has very long LCPs between adjacent suffixes:

~~~text
aaaaaa
aaaaa
aaaa
aaa
aa
a
~~~

Recomputing from scratch for every pair repeats many character comparisons.

### 6.2. Kasai's Idea: Reusing What Is Already Known

Kasai exploits the property:

> If the LCP between the suffix starting at i and its predecessor is h, then when moving to the suffix starting at i+1, comparison can start from at least h−1 leading characters (if a predecessor suffix still exists).

Dropping the first character from both strings reduces a common prefix of length h to at least h−1. We do not need to re-verify characters already known to match.

Algorithm:

1. Build the inverse `rank` array from the suffix array.
2. Iterate positions i in the original string.
3. Take r = rank[i].
4. If r = 0, suffix i is the smallest suffix; it has no predecessor, so set h = 0.
5. If r > 0, take j = SA[r−1].
6. Start comparing from the retained length h; increment h while characters match.
7. Record LCP[r] = h.
8. Decrement h by one before moving to the next i.

### 6.3. Python Code

~~~python
def lcp_array(text, sa):
    n = len(text)

    if len(sa) != n or set(sa) != set(range(n)):
        raise ValueError("sa must be a permutation of positions 0..n-1")

    rank = [0] * n
    for order, start in enumerate(sa):
        rank[start] = order

    lcp = [0] * n
    common = 0

    for start in range(n):
        order = rank[start]

        if order == 0:
            common = 0
            continue

        previous_start = sa[order - 1]

        while (
            start + common < n
            and previous_start + common < n
            and text[start + common] == text[previous_start + common]
        ):
            common += 1

        lcp[order] = common

        if common > 0:
            common -= 1

    return lcp
~~~

### 6.4. Quick Test

~~~python
text = "banana"

sa = suffix_array(text)
lcp = lcp_array(text, sa)

assert sa == [5, 3, 1, 0, 4, 2]
assert lcp == [0, 1, 3, 0, 0, 2]
~~~

### 6.5. Why Is Kasai O(n)?

Inside the loop, **common** is carried over instead of reset to 0 after each position. When rank is greater than 0, we decrease `common` by at most one before moving to the next position. When hitting the suffix with rank 0, there is no predecessor so we set `common` to 0; this happens at only a single starting position.

The total number of increments of **common** is bounded by O(n): each increment performs one extra character comparison; position steps decrease `common` by at most one, apart from the single reset to 0 at the smallest suffix. Since `common` never exceeds n, total character comparisons across the entire algorithm are O(n), given the suffix array and rank array.

- Time: O(n).
- Auxiliary space: O(n) for `rank` and `LCP`.

Total cost to construct both arrays using prefix doubling and Kasai in this lesson is O(n log² n), dominated by suffix array construction.

## 7. Pattern Search Using a Suffix Array

### 7.1. Why Can Binary Search Be Used?

Suffixes are already sorted lexicographically. If pattern P is a prefix of a suffix, suffixes starting with P sit contiguously in the suffix array.

Example searching for pattern **ana** in **banana**:

~~~text
SA:       [5, 3, 1, 0, 4, 2]
Suffixes: a, ana, anana, banana, na, nana

Matching group:
           [ana, anana]
Positions:   3,   1
~~~

We use two binary searches to find the index interval `[left, right)` containing all suffixes starting with the pattern:

- **left**: first position whose suffix is not less than pattern under prefix-aware comparison.
- **right**: first position whose suffix is greater than the matching region.
- Occurrence count is **right − left**.

### 7.2. Comparing a Suffix to a Pattern

When comparing suffix S[i..] to pattern P:

- If differing characters are encountered, compare those two characters.
- If all of P matches, treat the suffix as equal to P in this comparison, even if the suffix has trailing characters.
- If the suffix ends before P finishes matching, the suffix is smaller than P.

This rule of "treating equal when pattern is a prefix" groups all suffixes matching P into a single contiguous interval.

### 7.3. Python Code to Find All Positions

~~~python
def compare_suffix_to_pattern(text, start, pattern):
    for offset, char in enumerate(pattern):
        position = start + offset

        if position >= len(text):
            return -1

        if text[position] < char:
            return -1

        if text[position] > char:
            return 1

    # Full pattern matched: suffix starts with pattern.
    return 0


def find_pattern(text, sa, pattern):
    n = len(sa)

    # Explicit convention: empty string matches at every boundary.
    if pattern == "":
        return list(range(len(text) + 1))

    # Lower bound: first element with compare >= 0.
    left = 0
    right = n

    while left < right:
        mid = (left + right) // 2
        comparison = compare_suffix_to_pattern(
            text, sa[mid], pattern
        )

        if comparison < 0:
            left = mid + 1
        else:
            right = mid

    first = left

    # Upper bound: first element with compare > 0.
    left = first
    right = n

    while left < right:
        mid = (left + right) // 2
        comparison = compare_suffix_to_pattern(
            text, sa[mid], pattern
        )

        if comparison <= 0:
            left = mid + 1
        else:
            right = mid

    return sa[first:left]
~~~

The function returns positions in **suffix array order**, not ascending order of position in the text. If the caller needs positions ordered by appearance in the text, the result can be sorted additionally.

### 7.4. Example

~~~python
text = "banana"
sa = suffix_array(text)

assert find_pattern(text, sa, "ana") == [3, 1]
assert find_pattern(text, sa, "ban") == [0]
assert find_pattern(text, sa, "xyz") == []
assert find_pattern(text, sa, "") == [0, 1, 2, 3, 4, 5, 6]
~~~

### 7.5. Search Complexity

Each suffix-to-pattern comparison takes at most O(m), where m is pattern length. Binary search performs O(log n) comparisons, then returns k positions:

\[
O(m\log n+k).
\]

If the k positions must be sorted in text order, add O(k log k).

Suffix array search algorithms using LCP-aware binary search exist to avoid re-comparing prefixes, yet the basic version above is straightforward and suitable for learning how the matching interval is located.

## 8. Finding the Longest Repeated Substring

### 8.1. Observation from LCP

If two suffixes have an LCP of h, then a substring of length h occurs at at least two positions.

To find the longest repeated substring across all pairs of positions, simply take the largest LCP between adjacent suffixes in the suffix array:

\[
L=\max_{1\le r<n} LCP[r].
\]

Why: if a substring P occurs in multiple suffixes, the suffixes having prefix P form a contiguous segment in lexicographical order. Inside that segment there must be at least one adjacent pair sharing prefix P.

### 8.2. Example banana

~~~text
SA  = [5, 3, 1, 0, 4, 2]
LCP = [0, 1, 3, 0, 0, 2]
~~~

The maximum value is 3, at **LCP[2]**. The two corresponding suffixes are:

- **SA[1] = 3**: `ana`
- **SA[2] = 1**: `anana`

The longest repeated substring is **ana**, occurring at positions 1 and 3.

### 8.3. Python Code

~~~python
def longest_repeated_substring(text, sa, lcp):
    if len(text) < 2:
        return ""

    best_order = max(range(1, len(sa)), key=lambda r: lcp[r])
    best_length = lcp[best_order]

    if best_length == 0:
        return ""

    start = sa[best_order]
    return text[start:start + best_length]
~~~

### 8.4. Multiple Occurrences

If we need a substring occurring at least k times, we must examine a window of k consecutive suffixes in the suffix array. The common prefix length of the entire window equals the minimum among the LCP values lying between those suffixes.

The problem then reduces to finding the (k−1)-element window with the largest minimum in the LCP array; a monotonic deque can solve this in O(n) once SA and LCP are built.

## 9. Counting Distinct Substrings

A string of length n has a total number of non-empty substrings by position equal to:

\[
\frac{n(n+1)}{2}.
\]

Yet many substrings have identical contents. Suffix arrays and LCP help count the number of distinct contents.

### 9.1. Contribution of Each Suffix

The suffix starting at position i has length n−i, and therefore has n−i non-empty prefixes. Each prefix corresponds to a substring starting at i.

When examining suffix **SA[r]**, prefixes of length at most **LCP[r]** already appeared as prefixes of the immediately preceding suffix. They do not contribute new substrings.

Thus, the suffix at rank r contributes:

\[
(n-SA[r])-LCP[r]
\]

new substrings.

### 9.2. Total Formula

Summing contributions across all suffixes:

\[
DistinctSubstrings
=
\frac{n(n+1)}{2}
-
\sum_{r=0}^{n-1}LCP[r].
\]

Under this lesson's convention, `LCP[0] = 0`, so the entire array can be summed.

### 9.3. Example banana

With n = 6:

\[
\frac{6\cdot7}{2}=21.
\]

Sum of LCP:

\[
0+1+3+0+0+2=6.
\]

Distinct substrings count:

\[
21-6=15.
\]

### 9.4. Python Code

~~~python
def count_distinct_substrings(text, sa, lcp):
    n = len(text)
    return n * (n + 1) // 2 - sum(lcp)
~~~

Complexity once SA and LCP are available is O(n) time and O(1) auxiliary space for the summation.

## 10. Longest Common Substring Between Two Texts

### 10.1. Concatenating Two Strings with a Separator

Given two strings A and B, we want to find the longest contiguous substring occurring in both.

We can build a combined string:

\[
T=A+\#+B
\]

where `#` is a separator character appearing in neither A nor B.

Then build the suffix array and LCP of T. Each suffix starts:

- Before the separator position: belongs to A.
- After the separator: belongs to B.
- Right at the separator: belongs to neither string and is ignored.

### 10.2. Why Inspect Adjacent Suffixes from Different Sources?

In the combined string's suffix array, suffixes from A and B are sorted together. The longest common prefix between a suffix from A and a suffix from B will show up at an adjacent pair from different sources having an LCP of at least that length.

Therefore, simply scan adjacent pairs where one suffix starts in A and the other starts in B, taking the largest LCP.

### 10.3. Python Code

The function below uses the NUL character as a separator and requires that it not appear in either input.

~~~python
def longest_common_substring(a, b):
    if not a or not b:
        return ""

    separator = "\0"

    if separator in a or separator in b:
        raise ValueError("input contains the NUL separator character")

    combined = a + separator + b
    sa = suffix_array(combined)
    lcp = lcp_array(combined, sa)

    split = len(a)
    best_length = 0
    best_start_a = 0

    for order in range(1, len(sa)):
        left_start = sa[order - 1]
        right_start = sa[order]

        left_in_a = left_start < split
        right_in_a = right_start < split
        left_in_b = left_start > split
        right_in_b = right_start > split

        if left_in_a and right_in_b:
            start_a = left_start
            start_b = right_start
        elif right_in_a and left_in_b:
            start_a = right_start
            start_b = left_start
        else:
            continue

        length = min(
            lcp[order],
            split - start_a,
            len(combined) - start_b,
        )

        if length > best_length:
            best_length = length
            best_start_a = start_a

    return a[best_start_a:best_start_a + best_length]
~~~

Example:

~~~python
assert longest_common_substring("banana", "ananas") == "anana"
assert longest_common_substring("abcd", "xyz") == ""
assert longest_common_substring("", "anything") == ""
~~~

The separator character must not appear in the input; if data allows all characters, convert strings to integer sequences and pick an out-of-range sentinel, or run a generalized suffix array algorithm over the encoded alphabet.

## 11. Comparing Suffix Arrays with Tries and KMP

String index structures solve different kinds of queries.

| Structure | Stored Information | Suitable Queries | Characteristics |
| --- | --- | --- | --- |
| Trie | Common prefixes of a word set | Prefix lookup, autocomplete | Searches by character; memory depends on node count and alphabet |
| KMP prefix-function | Border length of each prefix | Single pattern search in text | Finds one pattern in O(n+m), no multi-pattern index needed |
| Suffix array | Order of all suffixes | Multi-pattern search, repeated substrings, suffix comparisons | Compact index array, typically O(n log² n) to build with doubling above |
| LCP array | LCP of adjacent suffixes in SA | Repeated substrings, distinct substrings, LCS | Companion info structure for suffix array |

### 11.1. When to Choose a Trie?

If the dataset consists of many words and queries typically ask "does any word start with prefix P?", a trie is usually more natural. Tries share common prefixes across many words.

### 11.2. When to Choose KMP?

If you only need to search for one pattern in one text once, KMP can be simpler and more memory-efficient than building a suffix array. KMP preprocesses the pattern in O(m), then scans the text in O(n).

### 11.3. When to Choose a Suffix Array?

A suffix array is suitable when:

- There are many pattern search queries on the same text.
- Suffixes need to be sorted and compared.
- Longest repeated substrings or distinct substring counts are needed.
- Common substring problems need solving with a combined index.
- A more compact representation than a suffix tree is desired in many applications.

## 12. Summary of Complexities

Let n be text length, m be pattern length, and k be the number of matching positions.

| Operation | Complexity in This Lesson's Implementation |
| --- | --- |
| Build suffix array via prefix doubling + sort | O(n log² n) |
| Build rank array from SA | O(n) |
| Build LCP via Kasai | O(n) |
| Pattern search via two binary searches | O(m log n + k) |
| Find maximum LCP | O(n) |
| Longest repeated substring after SA/LCP | O(n) to find max, O(1) to slice result |
| Count distinct substrings after SA/LCP | O(n) |
| Space for SA, rank, LCP | O(n) |
| Space for original string | O(n) |

For the prefix doubling implementation using comparison sort in Python, building the suffix array takes O(n log² n). Variants using radix/counting sort can achieve O(n log n); do not assign the O(n log n) bound to the `sort`-based code in Section 3.

If searching for many patterns on the same text, index construction is paid once; each subsequent query uses the suffix array. If searching for only a single pattern, KMP may be better suited.

## 13. Common Mistakes

**Mistake 1 — Confusing a suffix array with a list of copied suffix strings.** SA stores only start indices, avoiding O(n²) character memory.

**Mistake 2 — Comparing suffixes as strings without an end point.** When one suffix is a prefix of another, the shorter suffix comes first.

**Mistake 3 — Forgetting a sentinel smaller than all ranks at the end of the string.** In prefix doubling, the out-of-range second element of a rank pair must hold the smallest value.

**Mistake 4 — Assigning new ranks out of pair order.** Ranks must increment when the rank pair changes; otherwise the next doubling round will not reflect the true order.

**Mistake 5 — Confusing `rank` and `SA`.** SA maps rank to position; `rank` maps position to rank.

**Mistake 6 — Inconsistent LCP definition.** This lesson uses `LCP[r]` between `SA[r−1]` and `SA[r]`, setting `LCP[0]=0`. If using the right-neighbor convention, formulas and code must change together.

**Mistake 7 — Computing each LCP from scratch.** Can cost O(n²); Kasai reuses known common length to achieve O(n).

**Mistake 8 — Forgetting to reset `common` at the smallest suffix.** Under the predecessor convention, when `rank[i]=0`, reset `common=0` before continuing.

**Mistake 9 — Thinking LCP is KMP's prefix-function.** The LCP array here compares two adjacent suffixes in SA; the prefix-function compares prefixes to suffixes of each prefix.

**Mistake 10 — Using standard binary search with broken prefix handling.** Once the pattern finishes matching, the suffix must be treated as matching even if trailing characters remain.

**Mistake 11 — Finding only a single match position.** All suffixes starting with the pattern form a contiguous range; two bounds (lower/upper) are needed.

**Mistake 12 — Forgetting the empty-pattern result convention.** In this lesson's code, the empty pattern matches at n+1 string boundaries; this is an API choice that should be documented clearly.

**Mistake 13 — Using max LCP yet slicing from the wrong position.** `LCP[r]` compares `SA[r−1]` and `SA[r]`; you can slice from either of those two positions.

**Mistake 14 — Counting distinct substrings by summing suffix lengths.** You must subtract the sum of LCP to exclude already-seen prefixes.

**Mistake 15 — Concatenating two strings when the separator appears in the data.** The separator must be a character outside the input alphabet; otherwise LCP can cross the concatenation boundary.

**Mistake 16 — Assuming code point order equals natural-language dictionary order.** Unicode normalization and collation can alter comparison; the index must use the same rules as queries.

## 14. Practice Exercises with Answers

Use the string **banana** with 0-based indexing.

~~~text
SA  = [5, 3, 1, 0, 4, 2]
LCP = [0, 1, 3, 0, 0, 2]
~~~

### Exercise 1 — Suffix at Position 3

What is the suffix starting at position 3?

**Answer:** `ana`.

### Exercise 2 — Smallest Suffix

At which position does the lexicographically smallest suffix start?

**Answer:** Position 5, suffix `a`.

### Exercise 3 — Rank of Position 1

At what rank does suffix `anana` sit in SA?

**Answer:** `rank[1] = 2`.

### Exercise 4 — LCP Between Adjacent Suffixes

What is `LCP[2]` and which two suffixes does it compare?

**Answer:** 3; compares the suffix starting at `SA[1]=3` (`ana`) with `SA[2]=1` (`anana`).

### Exercise 5 — Pattern ana

Which positions does searching for `ana` return in suffix array order?

**Answer:** `[3, 1]`.

### Exercise 6 — Longest Repeated Substring

What is the longest repeated substring of `banana`?

**Answer:** `ana`, length 3.

### Exercise 7 — Distinct Substrings Count

How many distinct non-empty substrings does `banana` have?

**Answer:** 15, since 21 positional substrings minus LCP sum of 6 equals 15.

### Exercise 8 — String with No Repeated Characters

What are the LCP values between adjacent suffixes of `abc`?

**Answer:** All LCP values are 0; the number of distinct substrings is 6.

### Exercise 9 — String Repeating a Single Character

For `aaaa`, what is the suffix array in order?

**Answer:** `[3, 2, 1, 0]`, since `a` precedes `aa`, then `aaa`, `aaaa`.

### Exercise 10 — Kasai

Why does Kasai decrement `common` by one after each position?

**Answer:** Shifting both suffixes right by one character reduces the known common prefix by at least one character; subsequent comparison can resume from `common−1`.

### Exercise 11 — LCP Convention

If another text defines `LCP[r]` as the LCP between `SA[r]` and `SA[r+1]`, where should the 0 element be placed?

**Answer:** Under that convention, the last element is usually set to 0; it must be used consistently with code and formulas.

### Exercise 12 — Pattern Search

Why are two binary searches needed when searching for a pattern?

**Answer:** One finds the start of the range of suffixes starting with the pattern, and one finds the end of the range; this retrieves all occurrence positions.

### Exercise 13 — Common Substring

When concatenating two strings to find the longest common substring, why is a unique separator needed?

**Answer:** So common prefixes cannot cross the concatenation boundary and confuse the end of the first string with real data.

### Exercise 14 — Choosing an Index

If you only need to search for one pattern in one text once, is building a suffix array strictly necessary?

**Answer:** No. KMP can search in O(n+m) without building a suffix index; suffix arrays fit better when there are multiple queries or suffix/LCP problems.

## 15. Workflow for Selecting and Using a Suffix Array

When solving a string problem, determine:

1. **Data:** single text or multiple texts; are characters compared by byte, code point, or which collation?
2. **Queries:** pattern search, prefix search, repeated substring, substring counting, or common substring?
3. **Index:** are there enough queries on the same text to justify building a suffix array?
4. **Conventions:** SA stores start positions; `rank` is the inverse array; specify whether LCP compares predecessor or successor.
5. **Construction:** use prefix doubling; if higher performance is needed, consider radix/counting sort.
6. **LCP:** use Kasai to compute in O(n), avoiding pairwise comparison from scratch.
7. **Pattern search:** use lower bound and upper bound with prefix-aware comparison.
8. **Repeated substrings:** take max LCP; for at least k occurrences, find minimum LCP over a window of k suffixes.
9. **Multiple texts:** concatenate using a separator absent from data and classify suffix sources.
10. **Testing:** test empty string, single character, all identical characters, no repeated characters, pattern longer than text, and pattern at end of string.
11. **Complexity:** distinguish the bound of sort-based prefix doubling code from linear or O(n log n) SA construction algorithms.
12. **Alternatives:** trie for prefixes of multiple words; KMP for a single pattern; suffix array for multiple queries and suffix analysis.

## 16. Summary

A **suffix array** sorts all suffixes of a string by storing their starting positions. With prefix doubling, we double the ranked segment length each round and build SA in O(n log² n) using comparison sort in this lesson's Python version.

The **LCP array** stores the common prefix length between adjacent suffixes in the suffix array. This lesson uses the convention `LCP[r]` comparing `SA[r−1]` with `SA[r]`, with `LCP[0]=0`. **Kasai's** algorithm leverages the common prefix from the previous position to compute the entire LCP array in O(n).

Combining SA and LCP enables:

- Pattern search via two binary searches in O(m log n + k).
- Longest repeated substring via the maximum LCP value.
- Distinct substring counting via total suffix prefixes minus total LCP.
- Longest common substring between two texts by concatenating them with a unique separator and checking adjacent cross-source suffix pairs.

Keep the three arrays/concepts consistent: **SA maps rank to position, rank maps position to rank, and LCP measures common prefixes of adjacent suffixes**. With clear indexing conventions, string search and analysis algorithms built upon them become far easier to implement and verify.
