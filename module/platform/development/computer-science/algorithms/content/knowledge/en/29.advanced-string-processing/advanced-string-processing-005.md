# Common Segment Queries with LCP and Range Minimum Query

In **advanced string processing**, many problems ask how many leading characters two slices of the same string share, or how long the **longest common prefix** (*LCP*) is between two suffixes starting at arbitrary positions. Comparing characters from scratch for every query can take O(n) time per question; across tens of thousands of queries, the total cost becomes huge.

A foundational approach is to build the **suffix array** (*SA*), compute the **LCP of adjacent suffixes in lexicographic order**, and then solve a **Range Minimum Query (RMQ)** problem. The key formula is:

~~~text
Given two distinct starting positions i, j:
ri = rank[i], rj = rank[j].
a = min(ri, rj), b = max(ri, rj).

LCE(i, j) = min LCP[k] for k = a+1 .. b.
~~~

Here LCE (*Longest Common Extension*) is the length of the common prefix of any two suffixes. Using a **sparse table** for RMQ, each query can be answered in **O(1)** after preprocessing. This is the direct Knowledge lesson **“Common Segment Queries with LCP and Range Minimum Query”** under **Advanced String Processing** in Computer Science Algorithms.

This lesson explains the formula and its proof, commonly confused indexing conventions, SA construction via **doubling**, adjacent LCP calculation via **Kasai**, sparse table RMQ construction, applications to two finite segments, substring comparisons, distinct substring counts, and longest repeated substrings. The **Java 17+** code runs standalone and cross-checks against naive oracles on **9,841 exhaustive strings and 800 seeded strings**, plus a 5,000-unit repeated string and UTF-16 Unicode cases.

## 1. Two Frequently Encountered Query Types

Suppose S has length n, 0-indexed.

**Type A – two suffixes:** given i,j in `[0,n)`, ask how many leading characters `S[i..n)` and `S[j..n)` share.

~~~text
LCE(i,j) = max k such that
S[i..i+k) == S[j..j+k).

0 <= k <= min(n-i, n-j).
~~~

**Type B – two finite segments:** given `[a,a+lenA)` and `[b,b+lenB)`, ask how many leading characters they share. We must not compare past the end of either segment:

~~~text
CommonPrefixSegments =
    min(LCE(a,b), lenA, lenB).
~~~

**Equality query:** two segments of the same length `len` have identical content if and only if `LCE(a,b)≥len`, after validating that both segments lie inside S.

For example, `S="banana"`: the two suffixes starting at 1 and 3 are `"anana"` and `"ana"`, sharing common prefix `"ana"` of length 3. However, if we ask about two finite segments `[1,3)="an"` and `[3,6)="ana"`, the common prefix of **the two finite segments** is only length 2.

## 2. Suffixes, Prefixes, and Lexicographic Order

A **suffix** at position i is the slice `S[i..n)`. For `n>0`, there are exactly n **nonempty** suffixes, starting at `0..n−1`. One could consider the empty suffix `S[n..n)`, yet this lesson explicitly stipulates **excluding the empty suffix from the suffix array**.

For `S="banana"`:

~~~text
i=0: banana
i=1: anana
i=2: nana
i=3: ana
i=4: na
i=5: a
~~~

**Lexicographic order** compares at the first differing character; if one string is a prefix of the other, the shorter string comes first. Under Java's UTF-16 `char` lexicographic order, the suffixes of `"banana"` sort as:

~~~text
a
ana
anana
banana
na
nana
~~~

The correctness of the RMQ formula relies directly on the fact that **all strings sharing a fixed prefix form a contiguous interval** when sorted lexicographically.

## 3. What Does the Suffix Array Store?

The **suffix array SA** is a permutation of positions `0..n−1`, where `SA[r]` is the **starting position of the r-th suffix** in lexicographic order.

For `"banana"`:

| Rank r | SA[r] | Suffix S[SA[r]..n) |
| ---: | ---: | --- |
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

Thus:

~~~text
SA = [5,3,1,0,4,2].
~~~

The **Rank array** is the inverse permutation of SA:

~~~text
rank[SA[r]] = r.
rank[i] = position of suffix S[i..n) in SA.

For banana:
rank = [3,2,5,1,4,0].
~~~

When querying two original positions i,j, we look up `rank[i],rank[j]` in **O(1)** to locate them in the sorted suffix list.

## 4. Building SA with the Doubling Algorithm

The Java code uses the easily verifiable **doubling** method. Initially, we know suffix order by the first character (groups sharing a character receive the same temporary class/rank). For step lengths `d=1,2,4,8,...`, compare two positions i,j using **class pairs**:

~~~text
(class[i], class[i+d] if i+d<n, else -1)
compared with
(class[j], class[j+d] if j+d<n, else -1).
~~~

This pair represents the order of two substrings of length up to **2d**. After sorting, compress into new classes `0,1,2...`; each round **doubles** the distinguished length. Once every suffix has its own class (n classes), stop early.

Why use **−1** for positions past the end of the string? Because a shorter suffix must come first if the preceding part matches. All real UTF-16 character codes are nonnegative, so sentinel −1 sorts before every real character.

This illustrative code uses `Integer[]` and `Arrays.sort` with a class-pair comparator, taking O(n log n) per round across O(log n) rounds. Hence the total SA build time of **this specific implementation** is O(n log² n), not O(n log n). Implementations using counting/radix sort on integer classes can build SA in O(n log n); deeper algorithms achieve O(n) in suitable models.

## 5. Adjacent LCP Array: Crucial Convention

After building SA, define:

~~~text
LCP[0] = 0.

For r = 1..n-1:
LCP[r] = LCP of suffixes SA[r-1] and SA[r].
~~~

That means **`LCP[r]` sits between the suffixes at rank r−1 and rank r**. Do not use `LCP[r]` for ranks r and r+1 under this lesson's convention.

For `"banana"`:

| r | Previous suffix | Current suffix | LCP[r] |
| ---: | --- | --- | ---: |
| 0 | None | a | 0 |
| 1 | a | ana | 1 |
| 2 | ana | anana | 3 |
| 3 | anana | banana | 0 |
| 4 | banana | na | 0 |
| 5 | na | nana | 2 |

~~~text
LCP = [0,1,3,0,0,2].
~~~

Some references use a different array where `LCP[r]` compares `SA[r]` and `SA[r+1]`. **Both conventions are valid**, but the RMQ interval formula must adjust accordingly. In this program, always use **`LCP[0]=0, LCP[r]=lcp(SA[r−1],SA[r])`**.

## 6. Kasai Computes the LCP Array in O(n)

A naive method compares each adjacent pair of suffixes from scratch, taking up to O(n²) if the string has many identical characters. **Kasai's algorithm** exploits matches already found across consecutive starting positions.

Idea:

~~~text
h = 0

for i = 0..n-1:
    r = rank[i]

    if r == 0:
        h = 0
        continue

    j = SA[r-1]
    while i+h < n && j+h < n && S[i+h] == S[j+h]:
        h++

    LCP[r] = h

    if h > 0: h--
~~~

Each iteration starts from text position i rather than stepping sequentially through SA ranks. The `rank` array immediately locates the suffix preceding `S[i..n)` in lexicographic order.

**Explaining `h--`:** upon dropping the first character of the two suffixes starting at i and j, if they previously matched h characters, the suffixes starting at i+1 and j+1 still match at least h−1 characters. The lexicographic predecessor of suffix i+1 (if any) provides a lower bound no worse than this in Kasai's argument; thus we need not re-compare all h−1 characters at every step.

## 7. Proof of Kasai's Linearity

There are n positions i in the outer loop. Variable h increases only when a comparison inside `while` succeeds, and decreases by at most 1 at the end of each iteration. Because h is always nonnegative and never exceeds n, the total number of increments of h across all n iterations is O(n): intuitively, each increment is either “paid for” by a decrement in a later iteration or remains as part of the final value at most n.

Each failed `while` check causes at most one extra comparison per i. Outside `while`, there are only O(1) array accesses. Hence **total Kasai time is O(n)**, with O(n) extra space for `rank` and `LCP`.

The key point is not that every single adjacent suffix pair takes O(1) comparisons **individually**. One specific suffix may still compare many characters, yet total extra comparisons after reusing h across the whole run are linear.

If `rank[i]=0`, the suffix at i comes first in order and has no preceding neighbor; by convention `LCP[0]=0` and we set `h=0`. Do not access `SA[−1]` or carry over the old h in that case.

## 8. Bridge Theorem: Arbitrary LCE as RMQ on LCP

Suppose the two suffixes to compare start at distinct positions i and j. Set:

~~~text
a = min(rank[i], rank[j]).
b = max(rank[i], rank[j]).
a < b.
~~~

Theorem:

~~~text
LCE(i,j) = min(LCP[a+1], LCP[a+2], ..., LCP[b]).
~~~

The notation **min over `[a+1,b]` is inclusive on both ends**, whereas Java substring slices are usually **half-open `[start,end)`**. State the convention explicitly to avoid off-by-one errors.

If `i=j`, both suffixes are identical, so:

~~~text
LCE(i,i) = n-i.
~~~

This case **must not invoke RMQ over an empty interval**. Since SA is a permutation, two positions have equal rank only when `i=j`. You must check this separately; otherwise computing `log2(0)` or reading the sparse table will fail.

## 9. Why Take the Minimum of Multiple Adjacent LCPs?

Let k be the common prefix length of the **two endpoint suffixes** `SA[a]` and `SA[b]`. In lexicographic order, every suffix lying between them must share those same k leading characters: if an intermediate suffix differed before position k, it would have to lie **outside** the sorted interval between the two endpoints, a contradiction.

Thus every adjacent suffix pair from rank a to b shares **at least k characters**; hence:

~~~text
min LCP[a+1..b] >= k.
~~~

Conversely, let q be the minimum value among those adjacent LCPs. Since **each** consecutive suffix pair in ranks `a,a+1,...,b` shares **at least q leading characters**, transitivity of “sharing q leading characters” implies all suffixes in the range share a common prefix of length q. In particular, the two endpoint suffixes match at least q characters:

~~~text
k >= min LCP[a+1..b].
~~~

Combining both inequalities, k equals the exact **minimum LCP in the rank interval**. This is why **Range Minimum Query**, not maximum or sum of LCPs, yields LCE.

## 10. Tracing the Formula on "banana"

We have:

~~~text
SA  = [5,3,1,0,4,2].
LCP = [0,1,3,0,0,2].

rank[1] = 2 ("anana").
rank[3] = 1 ("ana").
~~~

The LCP range to query is:

~~~text
a=1, b=2.
LCP[a+1..b] = LCP[2..2] = [3].
LCE(1,3) = 3 ("ana").
~~~

Try two other suffixes:

~~~text
i=1 ("anana"), rank=2.
j=5 ("a"),     rank=0.

a=0,b=2.
LCP[1..2] = [1,3].
min = 1.
LCE(1,5) = 1 ("a").
~~~

Try `"nana"` and `"na"`:

~~~text
i=2, rank=5.
j=4, rank=4.

LCP[5] = 2.
LCE(2,4)=2 ("na").
~~~

**Looking up ranks and taking the minimum** instead of comparing characters across two suffixes is the central transformation of this lesson.

## 11. What Is RMQ and Which Structure Should You Choose?

**RMQ (Range Minimum Query)** takes a fixed array A and returns:

~~~text
RMQ(l,r) = min(A[l], A[l+1], ..., A[r]), l<=r.
~~~

Common structures:

| Structure | Preprocessing | Min query | When appropriate |
| --- | --- | --- | --- |
| Direct scan | O(1) | O(r−l+1) | Few queries, small problems |
| Standard prefix min | O(n) | Insufficient for arbitrary ranges | Prefix min cannot “subtract” to get a range min |
| Segment tree | O(n) | O(log n) | Value updates needed |
| Sparse table | O(n log n) | **O(1)** | Static array, idempotent `min` |
| Cartesian tree + specialized RMQ | Possible O(n) | Possible O(1) | Advanced implementations optimizing space/time |

In this lesson S is static, so SA and LCP are static with no character updates required. Therefore, a **sparse table** is a simple solution achieving O(1) across many queries. If characters in S change, both SA and LCP values can shift globally, so **merely updating a segment tree over the old LCP is insufficient** to keep the index valid.

## 12. Building the Minimum Sparse Table

Define:

~~~text
st[k][i] =
    min of LCP[i..i+2^k-1].
~~~

Store only cells whose length-`2^k` block **fits entirely inside `[0,n)`**.

Initialization:

~~~text
st[0][i] = LCP[i].
~~~

Transition:

~~~text
st[k][i] =
    min(st[k-1][i],
        st[k-1][i+2^(k-1)]).
~~~

Each block of length `2^k` is the union of **two consecutive halves** of length `2^(k−1)`, so the recurrence holds. For k=1, we get the min of two elements; for k=2, the min of four; and so on.

The number of levels is roughly `floor(log2(n))+1` for `n>0`; each level has O(n) entries, so preprocessing takes **O(n log n)** time and **O(n log n)** space.

The Java code precomputes `log2[len]` via:

~~~text
log2[1] = 0.
log2[len] = log2[len/2]+1 for len>=2.
~~~

This yields `floor(log2(len))` without floating-point logarithm calls, avoiding precision issues when `len` is a power of 2.

## 13. Answering RMQ in O(1) Using Two Overlapping Blocks

Given an **inclusive** range `[l,r]`, `len=r−l+1>0`. Set `k=floor(log2(len))`, `block=2^k`.

Two blocks:

~~~text
Block 1: [l, l+block-1].
Block 2: [r-block+1, r].
~~~

Each block has length `block`, and **their union covers all of `[l,r]`**. The two blocks may **overlap**, yet `min` is idempotent: `min(x,x)=x`, so considering an element twice does not alter the answer.

Formula:

~~~text
RMQ(l,r) =
    min(st[k][l], st[k][r-block+1]).
~~~

Never apply the two-overlapping-blocks trick directly to **range sums**: adding two blocks double-counts elements in the overlapping region, whereas `min` has no such issue.

`LCE(i,j)` with `i≠j` calls `RMQ(lowRank+1, highRank)`, so after building SA, LCP, and the sparse table, **each LCE query takes O(1)**.

## 14. Half-Open vs. Inclusive Indexing Conventions

In Java `String` and substring descriptions, we use:

~~~text
S[start..end) has positions start, ..., end-1.
Length = end-start.
~~~

In the program's internal RMQ, we use:

~~~text
rangeMinimum(left,right)
inclusive of left and right.
Length = right-left+1.
~~~

Because `LCP[r]` is the LCP between `SA[r−1]` and `SA[r]`, for `low<high`:

~~~text
LCE = min LCP[low+1 .. high], inclusive.
Number of elements = high-low.
~~~

A very common error is calling `RMQ(low,high−1)` out of habit from references where `LCP[r]` compares `SA[r]` with `SA[r+1]`. That formula is **wrong for this lesson's array**. Test `"banana"` immediately with `rank(1)=2, rank(3)=1, LCP[2]=3` to spot an off-by-one error.

Specifically, the suffix at position n is the **empty suffix** and is supported by the `lce` API for boundary convenience, even though it **does not appear in SA/rank**. If `i=n` or `j=n`, the common prefix is 0; if `i=j=n`, the result is also 0.

## 15. Step-by-Step LCE(i,j) Query

After one-time preprocessing:

~~~text
function LCE(i,j):
    require 0<=i,j<=n.

    if i == j:
        return n-i.

    if i==n or j==n:
        return 0.

    ri = rank[i]; rj=rank[j].
    low = min(ri,rj).
    high = max(ri,rj).

    return RMQ(low+1,high).
~~~

This algorithm performs **no direct character comparisons** per query. Execution consists solely of two rank lookups, one min/max, one `log2` lookup, and two sparse table reads.

For an API accepting only **nonempty** suffixes, `i,j` can be restricted to `[0,n−1]` and the two n-branches removed. The demo program chooses a sensible extension to the empty suffix because finite-segment queries commonly reach `[n,n)`.

**Handling `i=j`:** `LCE(i,i)=n−i`. Forgetting this case and calling `RMQ(low+1,high)` when `low=high` passes an empty interval, causing `log2(0)` errors, invalid indexing, or garbage output.

## 16. How Long Is the Common Prefix of Two Finite Segments?

Suppose two segments are given by **start position and length**:

~~~text
A = S[a .. a+lenA).
B = S[b .. b+lenB).
~~~

Even if the suffixes `S[a..)` and `S[b..)` match much further, we **must not cross the end of either finite segment**. Therefore:

~~~text
CommonPrefixSegments(a,lenA,b,lenB)
    = min(LCE(a,b), lenA, lenB).
~~~

Example `S="banana"`:

~~~text
A = S[1..5) = "anan", lenA=4.
B = S[3..6) = "ana",  lenB=3.

LCE(1,3)=3.
CommonPrefixSegments=min(3,4,3)=3.
~~~

If A changes to `[1,3)="an"`, the result becomes `min(3,2,3)=2`.

The code validates **a,lenA,b,lenB** via `position∈[0,n]`, `length≥0`, and `length≤n−position`. Subtracting `n−position` before comparing prevents integer overflow on `position+length` with untrusted integer arguments.

## 17. Segment Equality Queries

Two segments of equal length d, starting at a and b, are equal precisely when:

~~~text
S[a..a+d) == S[b..b+d)
⇔ LCE(a,b) >= d.
~~~

A prerequisite is that **both segments are valid**, i.e., `a+d≤n` and `b+d≤n`.

Example:

~~~text
S = "banana".
a=1, b=3, d=3.

S[1..4)="ana".
S[3..6)="ana".
LCE(1,3)=3>=3.
=> true.
~~~

If `d=4` for `b=3`, segment `[3,7)` exceeds length n=6, so it is **invalid input**, not a `false` mismatch result.

When `d=0`, both segments are empty and thus equal as long as positions are valid. In the API, `d=0` is allowed even at `a=n` or `b=n`. This query type is especially useful in problems comparing two substrings repeatedly while demanding **exact results** free from rolling-hash collision probability.

## 18. Application: Longest Repeated Substring

A substring occurs **at least twice** when two suffixes share a prefix equal to that substring. Because any pair of suffixes sharing a length-k prefix implies an adjacent suffix pair in the corresponding rank interval with `LCP≥k`, the longest repeated substring length equals:

~~~text
max(LCP[r]) for r=1..n-1.
~~~

If `n<2` or all LCPs are 0, no nonempty substring repeats; the demo function returns the empty string.

For `"banana"`:

~~~text
LCP = [0,1,3,0,0,2].
max=3.
Longest repeated substring = "ana".
It appears at positions 1 and 3.
~~~

Two occurrences **are allowed to overlap**. For example, `"aaaaa"` has substring `"aaaa"` at positions 0 and 1; those are two valid occurrences under this definition even though they share characters.

If a problem requires two **non-overlapping** occurrences, taking max LCP is **insufficient**; you must also constrain the distance between the two positions, typically using another approach such as binary search on length paired with checking suffix positions. Do not apply the formula above outside its scope.

## 19. Application: Counting Distinct Substrings

A string of length n has `n(n+1)/2` **nonempty** substrings when counting duplicate contents separately: n of length 1, n−1 of length 2, ..., 1 of length n.

Once suffixes are sorted, suffix `SA[r]` has length `n−SA[r]`, generating that many prefixes (substrings starting at `SA[r]`). However, its **first `LCP[r]` prefixes** already appeared as prefixes of earlier suffixes in lexicographic order.

Hence the number of **new** substrings contributed by suffix `SA[r]` is:

~~~text
(n - SA[r]) - LCP[r].
~~~

Summing over all suffixes:

~~~text
DistinctNonemptySubstrings
    = n(n+1)/2 - Σ LCP[r], r=0..n-1.
~~~

For `"banana"`: n=6, total positional substrings is `6·7/2=21`. Sum of LCP is `0+1+3+0+0+2=6`, so the number of **distinct substrings by content** equals `21−6=15`.

Use type **`long`** for `n(n+1)/2` because the result can exceed `int` when n is large. The code casts `(long)n` before multiplying.

## 20. Proof That the Counting Formula Never Double-Counts

At rank r, examine prefixes of suffix `SA[r]` in increasing lengths `1,2,...,n−SA[r]`. Substrings of length `≤LCP[r]` match prefixes of the immediately preceding suffix; since suffixes are sorted lexicographically, any substring appearing in earlier suffixes at rank `<r` that is a prefix of the current suffix must appear in the **immediately preceding suffix** at least up to that length.

If some suffix at rank `q<r` shares a common prefix of length k with suffix r, the RMQ theorem gives:

~~~text
LCE(SA[q],SA[r])
    = min(LCP[q+1..r])
    <= LCP[r].
~~~

Thus no earlier suffix can share **more leading characters than `LCP[r]`** with the current suffix. Every prefix longer than `LCP[r]` is new content, while every prefix shorter than or equal to that length has already been counted.

Hence the new contribution is strictly `(n−SA[r])−LCP[r]`, not merely a heuristic subtraction. The proof follows directly from **arbitrary-pair LCE being the minimum over the LCP interval**, connecting the lesson's two key applications.

## 21. Complexity of the Entire Pipeline

Let n be the number of **UTF-16 units** in the fixed text and Q be the number of queries.

| Component | Time | Extra memory |
| --- | --- | --- |
| SA doubling + `Arrays.sort` comparator | O(n log² n) | O(n) for classes, indices, and sort |
| Inverse rank | O(n) | O(n) |
| Kasai adjacent LCP | O(n) | O(n) |
| Sparse table RMQ | O(n log n) | O(n log n) |
| Single `LCE(i,j)` | **O(1)** | O(1) beyond stored data |
| Single common-prefix of two finite segments | **O(1)** | O(1) |
| Equality of two equal-length segments | **O(1)** | O(1) |
| Count distinct substrings | O(n) scanning LCP | O(1) |
| Find longest repeated substring | O(n) scanning LCP, plus String creation | O(1) beyond result |

Thus total preprocessing of **this textbook program** is O(n log² n) time and O(n log n) space, while Q LCE queries take **O(Q)** after preprocessing. Do not claim the entire pipeline is O(n log n) when the SA part still runs an O(n log n) comparator sort **each round**.

If Q is very small, building an O(n log n) sparse table may not pay off; a segment tree with O(n) build and O(log n) query, or even direct comparison for tiny cases, can save real time and memory.

When both n and Q are large, SA/LCP/RMQ becomes a useful index. Still, O(n log n) **integers** for a sparse table can take considerable RAM; under tighter memory constraints, consider linear RMQ or specialized structures.

## 22. Java Details and Unicode Conventions

Java `String` stores text as sequences of **UTF-16 units**; `String.length` and `charAt` operate at the **`char`** level. Consequently, SA and rank are also indexed by UTF-16 offsets. A displayed character such as emoji 😊 typically uses **two** `char`s (a surrogate pair), so a suffix can begin at the **second half** of a surrogate pair. That is valid under the code's `char`-sequence model, though not an “each element is a Unicode code point” model in natural language processing.

Example:

~~~text
S = "A😊B😊".
UTF-16 offsets: 
A at 0; first emoji starts at 1 (occupies 1,2);
B at 3; second emoji starts at 4 (occupies 4,5).

LCE(1,4)=2 UTF-16 units.
~~~

If code-point or grapheme indices are needed, convert text into an array of Unicode code points, use comparisons for that element type, and maintain an offset map back to the original `String` if necessary. Do not take a UTF-16 LCE result and call it the number of **user-perceived characters**.

Visually identical strings with different **Unicode normalization** (e.g., precomposed `é` vs. `e` + combining mark) need not share UTF-16 units. If normalized matching is desired, **normalize before building the index**, document how normalized offsets are interpreted, and rebuild the index whenever the text changes.

## 23. Java 17+: Complete Program

Save the code below into **`SuffixLcpRmq.java`** and run with **JDK 17+**. The program implements:

1. **buildSuffixArray:** doubling and `Arrays.sort` by two rank classes of length-d blocks.
2. **buildKasaiLcp:** builds `LCP[r]` between `SA[r−1]` and `SA[r]` in O(n).
3. **Sparse table min:** RMQ preprocessing on the static LCP array; no updates.
4. **lce(i,j):** looks up ranks, takes RMQ of LCP from `low+1` to `high`, handling `i=j` and the empty suffix.
5. **commonPrefixOfSegments:** returns `min(LCE,lenA,lenB)` after validating both segments lie within the string.
6. **equalSegments:** checks `LCE≥len` for two equal-length segments, including empty segments.
7. **countDistinctNonemptySubstrings:** formula `n(n+1)/2−ΣLCP` using `long`.
8. **longestRepeatedSubstring:** picks an adjacent suffix pair with maximum LCP and extracts the corresponding substring.
9. **QA suite:** compares against independent oracles: sorting suffixes with `String.substring().compareTo()`, character-by-character LCP, counting distinct substrings via `HashSet`, and finding max repeat length by trying all position pairs.

**Input contract:** constructor accepts only non-null `String`; query positions `i,j` in **`[0,n]`**, where position n represents the empty suffix and is excluded from SA; segment lengths nonnegative and at most `n−position`. Modifying S after construction is unsupported. SA and LCP getters return copies so callers cannot accidentally mutate index state.

**Repetition model:** `longestRepeatedSubstring` allows overlapping occurrences. If no nonempty repeated content exists, it returns `""`; for empty text, SA/LCP are empty and `lce(0,0)=0`. The code executes strictly on **UTF-16 units**, including strings with emoji and combining marks.

~~~java
import java.util.*;

public final class SuffixLcpRmq {
    private final String text;
    private final int n;
    private final int[] suffixArray;
    private final int[] rank;
    private final int[] lcp;
    private final int[] log2;
    private final int[][] sparseMin;

    public SuffixLcpRmq(String text) {
        if (text == null) throw new IllegalArgumentException("null text");
        this.text = text;
        this.n = text.length();
        suffixArray = buildSuffixArray();
        rank = new int[n];
        for (int r = 0; r < n; r++) rank[suffixArray[r]] = r;
        lcp = buildKasaiLcp();
        log2 = new int[n + 1];
        for (int i = 2; i <= n; i++) log2[i] = log2[i / 2] + 1;
        int levels = n == 0 ? 0 : log2[n] + 1;
        sparseMin = new int[levels][];
        if (n > 0) {
            sparseMin[0] = lcp.clone();
            for (int k = 1; k < levels; k++) {
                int length = 1 << k;
                sparseMin[k] = new int[n - length + 1];
                for (int i = 0; i + length <= n; i++) {
                    sparseMin[k][i] = Math.min(
                        sparseMin[k - 1][i],
                        sparseMin[k - 1][i + (length >> 1)]);
                }
            }
        }
    }

    private static int comparePair(int a, int b,
                                   int[] rank, int gap, int n) {
        int first = Integer.compare(rank[a], rank[b]);
        if (first != 0) return first;
        int nextA = a + gap < n ? rank[a + gap] : -1;
        int nextB = b + gap < n ? rank[b + gap] : -1;
        return Integer.compare(nextA, nextB);
    }

    private int[] buildSuffixArray() {
        if (n == 0) return new int[0];
        Integer[] order = new Integer[n];
        int[] classes = new int[n];
        for (int i = 0; i < n; i++) {
            order[i] = i;
            classes[i] = text.charAt(i);
        }
        for (int gap = 1; gap < n; gap <<= 1) {
            final int d = gap;
            final int[] current = classes;
            Arrays.sort(order,
                (a, b) -> comparePair(a, b, current, d, n));
            int[] next = new int[n];
            next[order[0]] = 0;
            for (int i = 1; i < n; i++) {
                next[order[i]] = next[order[i - 1]] +
                    (comparePair(order[i - 1], order[i],
                                 current, d, n) == 0 ? 0 : 1);
            }
            classes = next;
            if (classes[order[n - 1]] == n - 1) break;
        }
        int[] result = new int[n];
        for (int i = 0; i < n; i++) result[i] = order[i];
        return result;
    }

    private int[] buildKasaiLcp() {
        int[] adjacent = new int[n];
        int matched = 0;
        for (int position = 0; position < n; position++) {
            int r = rank[position];
            if (r == 0) {
                matched = 0;
                continue;
            }
            int previous = suffixArray[r - 1];
            while (position + matched < n && previous + matched < n
                   && text.charAt(position + matched)
                   == text.charAt(previous + matched)) {
                matched++;
            }
            adjacent[r] = matched;
            if (matched > 0) matched--;
        }
        return adjacent;
    }

    public int[] suffixArray() { return suffixArray.clone(); }
    public int[] adjacentLcp() { return lcp.clone(); }

    private void checkPosition(int position) {
        if (position < 0 || position > n) {
            throw new IllegalArgumentException("position outside [0,n]");
        }
    }

    private void checkSegment(int position, int length) {
        checkPosition(position);
        if (length < 0 || length > n - position) {
            throw new IllegalArgumentException("invalid segment");
        }
    }

    private int rangeMinimum(int left, int right) {
        int width = right - left + 1;
        int k = log2[width];
        int block = 1 << k;
        return Math.min(sparseMin[k][left],
                        sparseMin[k][right - block + 1]);
    }

    public int lce(int positionA, int positionB) {
        checkPosition(positionA);
        checkPosition(positionB);
        if (positionA == positionB) return n - positionA;
        if (positionA == n || positionB == n) return 0;
        int a = rank[positionA], b = rank[positionB];
        int low = Math.min(a, b);
        int high = Math.max(a, b);
        return rangeMinimum(low + 1, high);
    }

    public int commonPrefixOfSegments(int a, int lengthA,
                                      int b, int lengthB) {
        checkSegment(a, lengthA);
        checkSegment(b, lengthB);
        return Math.min(lce(a, b), Math.min(lengthA, lengthB));
    }

    public boolean equalSegments(int a, int b, int length) {
        checkSegment(a, length);
        checkSegment(b, length);
        return lce(a, b) >= length;
    }

    public long countDistinctNonemptySubstrings() {
        long count = (long) n * (n + 1) / 2;
        for (int value : lcp) count -= value;
        return count;
    }

    public String longestRepeatedSubstring() {
        int bestLength = 0, bestStart = 0;
        for (int r = 1; r < n; r++) {
            if (lcp[r] > bestLength) {
                bestLength = lcp[r];
                bestStart = suffixArray[r];
            }
        }
        return text.substring(bestStart, bestStart + bestLength);
    }

    private static int naiveLcp(String text, int a, int b) {
        int common = 0;
        while (a + common < text.length()
                && b + common < text.length()
                && text.charAt(a + common) == text.charAt(b + common)) {
            common++;
        }
        return common;
    }

    private static int[] naiveSuffixArray(String text) {
        Integer[] positions = new Integer[text.length()];
        for (int i = 0; i < positions.length; i++) positions[i] = i;
        Arrays.sort(positions, (a, b) ->
            text.substring(a).compareTo(text.substring(b)));
        int[] result = new int[positions.length];
        for (int i = 0; i < result.length; i++) result[i] = positions[i];
        return result;
    }

    private static long naiveDistinctCount(String text) {
        Set<String> pieces = new HashSet<>();
        for (int i = 0; i < text.length(); i++) {
            for (int j = i + 1; j <= text.length(); j++) {
                pieces.add(text.substring(i, j));
            }
        }
        return pieces.size();
    }

    private static int naiveMaxRepeatLength(String text) {
        int best = 0;
        for (int i = 0; i < text.length(); i++) {
            for (int j = i + 1; j < text.length(); j++) {
                best = Math.max(best, naiveLcp(text, i, j));
            }
        }
        return best;
    }

    private static void check(String text) {
        SuffixLcpRmq index = new SuffixLcpRmq(text);
        int n = text.length();
        int[] sa = index.suffixArray();
        int[] adjacent = index.adjacentLcp();
        if (!Arrays.equals(sa, naiveSuffixArray(text))) {
            throw new AssertionError("suffix array order incorrect");
        }
        if (n > 0 && adjacent[0] != 0) {
            throw new AssertionError("lcp[0] must be zero");
        }
        for (int r = 1; r < n; r++) {
            if (adjacent[r] != naiveLcp(text, sa[r - 1], sa[r])) {
                throw new AssertionError("adjacent LCP incorrect");
            }
        }
        for (int a = 0; a <= n; a++) {
            for (int b = 0; b <= n; b++) {
                int correct = naiveLcp(text, a, b);
                if (index.lce(a, b) != correct ||
                    index.commonPrefixOfSegments(a, n-a, b, n-b)
                        != correct) {
                    throw new AssertionError("RMQ LCE incorrect");
                }
                int testLength = Math.min(2, Math.min(n-a, n-b));
                if (index.equalSegments(a, b, testLength)
                    != (correct >= testLength)) {
                    throw new AssertionError("segment equality incorrect");
                }
            }
        }
        if (index.countDistinctNonemptySubstrings()
                    != naiveDistinctCount(text)) {
            throw new AssertionError("distinct substring count incorrect");
        }
        String repeated = index.longestRepeatedSubstring();
        if (repeated.length() != naiveMaxRepeatLength(text)) {
            throw new AssertionError("longest repeated length incorrect");
        }
        if (!repeated.isEmpty()) {
            int first = text.indexOf(repeated);
            int second = text.indexOf(repeated, first + 1);
            if (first < 0 || second < 0) {
                throw new AssertionError("repeated witness incorrect");
            }
        }
        if (n > 0) {
            int original = sa[0];
            sa[0] = -100;
            if (index.suffixArray()[0] != original) {
                throw new AssertionError("suffix array leaked internal state");
            }
        }
    }

    private static String ternaryWord(int mask, int n) {
        char[] result = new char[n];
        for (int i = 0; i < n; i++) {
            result[i] = (char) ('a' + mask % 3);
            mask /= 3;
        }
        return new String(result);
    }

    private static void expectInvalid(Runnable call) {
        try {
            call.run();
        } catch (IllegalArgumentException correct) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    private static void verify() {
        int exhaustive = 0;
        for (int n = 0; n <= 8; n++) {
            int count = 1;
            for (int i = 0; i < n; i++) count *= 3;
            for (int mask = 0; mask < count; mask++) {
                check(ternaryWord(mask, n));
                exhaustive++;
            }
        }

        Random rng = new Random(3832026L);
        char[] alphabet = {'a','b','X','é','0'};
        int seeded = 0;
        for (int trial = 0; trial < 800; trial++) {
            int n = rng.nextInt(36);
            StringBuilder s = new StringBuilder(n);
            for (int k = 0; k < n; k++) {
                s.append(alphabet[rng.nextInt(alphabet.length)]);
            }
            check(s.toString());
            seeded++;
        }

        check("banana");
        check("mississippi");
        check("aaaaa");
        check("A\uD83D\uDE0AB\uD83D\uDE0A");
        check("e\u0301e\u0301");
        check("\uD83D\uDE0A\uD83D\uDE0A");

        SuffixLcpRmq repeated = new SuffixLcpRmq("a".repeat(5000));
        if (repeated.lce(0, 1) != 4999 ||
            repeated.countDistinctNonemptySubstrings() != 5000 ||
            repeated.longestRepeatedSubstring().length() != 4999) {
            throw new AssertionError("long repeated stress failed");
        }

        expectInvalid(() -> new SuffixLcpRmq(null));
        SuffixLcpRmq one = new SuffixLcpRmq("abc");
        expectInvalid(() -> one.lce(-1, 0));
        expectInvalid(() -> one.lce(0, 4));
        expectInvalid(() -> one.commonPrefixOfSegments(1, 3, 0, 0));
        expectInvalid(() -> one.commonPrefixOfSegments(0, -1, 0, 1));
        expectInvalid(() -> one.equalSegments(0, 2, 2));
        expectInvalid(() -> one.equalSegments(0, 3, -1));

        System.out.println("Exhaustive ternary strings: " +
                           exhaustive + " PASS");
        System.out.println("Seeded UTF-16 strings: " + seeded + " PASS");
        System.out.println("Long repeated string n=5000: PASS");
        System.out.println("Unicode and invalid-index checks: PASS");
    }

    public static void main(String[] args) {
        SuffixLcpRmq banana = new SuffixLcpRmq("banana");
        System.out.println("banana SA: " +
                           Arrays.toString(banana.suffixArray()));
        System.out.println("banana LCP: " +
                           Arrays.toString(banana.adjacentLcp()));
        System.out.println("banana LCE(1,3): " + banana.lce(1, 3));
        System.out.println("banana common[1,5),[3,6): " +
                           banana.commonPrefixOfSegments(1, 4, 3, 3));
        System.out.println("banana equal[1,4),[3,6): " +
                           banana.equalSegments(1, 3, 3));
        System.out.println("banana distinct substrings: " +
                           banana.countDistinctNonemptySubstrings());
        System.out.println("banana longest repeat: " +
                           banana.longestRepeatedSubstring());
        SuffixLcpRmq repeated = new SuffixLcpRmq("aaaaa");
        System.out.println("aaaaa LCE(0,1): " + repeated.lce(0, 1));
        System.out.println("aaaaa distinct: " +
                           repeated.countDistinctNonemptySubstrings());
        System.out.println("empty LCE(0,0): " +
                           new SuffixLcpRmq("").lce(0, 0));
        SuffixLcpRmq emoji = new SuffixLcpRmq(
                "A\uD83D\uDE0AB\uD83D\uDE0A");
        System.out.println("emoji UTF-16 LCE(1,4): " + emoji.lce(1, 4));
        verify();
    }
}
~~~

Compile and run:

~~~bash
javac SuffixLcpRmq.java
java SuffixLcpRmq
~~~

**Exact stdout observed from the Java program:**

~~~text
banana SA: [5, 3, 1, 0, 4, 2]
banana LCP: [0, 1, 3, 0, 0, 2]
banana LCE(1,3): 3
banana common[1,5),[3,6): 3
banana equal[1,4),[3,6): true
banana distinct substrings: 15
banana longest repeat: ana
aaaaa LCE(0,1): 4
aaaaa distinct: 5
empty LCE(0,0): 0
emoji UTF-16 LCE(1,4): 2
Exhaustive ternary strings: 9841 PASS
Seeded UTF-16 strings: 800 PASS
Long repeated string n=5000: PASS
Unicode and invalid-index checks: PASS
~~~

Note the SA/LCP lines for `"banana"` along with the LCE, finite-segment common-prefix, equality, distinct count, and longest repeat queries. The final `PASS` lines reflect comparisons against oracles across thousands of strings, not merely printing a single sample value.

## 24. Independent and Exhaustive Test Suite

To catch indexing, Kasai, and sparse table bugs, the program does **not** compare against another RMQ implementation over the same table and declare victory. It compares against **brute-force functions operating directly on the original string**:

- **SA oracle:** sorts positions using `String.substring(i).compareTo(String.substring(j))`.
- **LCP oracle:** compares two suffixes one `char` unit at a time until mismatch or end of string.
- **Distinct oracle:** iterates over all nonempty substrings, inserts them into a `HashSet`, and counts distinct entries.
- **Longest repeat oracle:** compares all pairs `i<j` and takes max naive LCP.
- **Path/segment:** for all valid pairs `i,j`, checks `lce` and `commonPrefixOfSegments` for segments reaching the end of the string; checks equality for a small valid length.
- **Bounds:** verifies SA copies cannot be mutated externally; negative positions, positions exceeding n, segments running past the end, and negative lengths must be rejected.

Generate all strings over `{a,b,c}` with lengths `n=0..8`:

~~~text
String count = Σ 3^n for n from 0 to 8
             = (3^9-1)/(3-1)
             = (19683-1)/2
             = 9841.
~~~

Each string is tested across every position pair `[0,n]×[0,n]`, covering `i=j`, one position equal to n, adjacent ranks, distant ranks, and the empty string. The exhaustive set includes single-character-repeated strings, alternating strings, strings with no repeated characters, and multi-level repetition structures.

## 25. Seeded Suite and Boundary Data

The program uses **`Random(3832026L)`** to generate 800 strings of length `0..35` over the character set `{'a','b','X','é','0'}`. For each string, it repeats the full oracle comparison above, never relying on a single run of the index itself as reference ground truth.

Additional cases:

- `"banana"`: SA, LCP, LCE, repeated substrings, and distinct substring count.
- `"mississippi"`: many suffixes sharing prefixes.
- `"aaaaa"`: `LCE(0,1)=4`, distinct count = 5, longest repeated substring allows overlap.
- `"A😊B😊"`: two suffixes at UTF-16 offsets 1 and 4 match for 2 units.
- `"e"` with combining Unicode accent: verifies `char`-level convention without automatic normalization.
- Repeated emoji string.
- **`"a"` repeated 5,000 times:** `LCE(0,1)=4,999`, distinct substrings = 5,000, longest repeated substring length = 4,999.
- Null constructor, positions outside `[0,n]`, out-of-bounds segments, and negative lengths are all rejected.

Test results are printed verbatim to stdout. While testing 9,841 + 800 strings catches subtle bugs in SA/Kasai/RMQ, general correctness still rests on the **proofs** of suffix ordering, Kasai, and range minimums, not solely on the count of passing test cases.

## 26. Common Pitfalls and How to Prevent Them

1. **Confusing the suffix array with a text-order position array:** SA sorts suffixes by content, not by ascending index.
2. **Not building inverse rank:** you must look up `rank[i]` and `rank[j]` before finding the interval on LCP.
3. **Using an LCP array with the wrong convention:** here `LCP[r]` links `SA[r−1]` with `SA[r]`, and `LCP[0]=0`.
4. **Querying RMQ on `[low,high−1]`** instead of `[low+1,high]` under the stated convention.
5. **Taking maximum LCP in the rank interval** instead of minimum; the core formula uses **minimum**.
6. **Failing to handle `i=j`:** `lce(i,i)=n−i`; never query RMQ on an empty range.
7. **Computing the common prefix of two finite segments directly as LCE:** you must also cap by `lenA` and `lenB`.
8. **Not checking that segments lie within the string** before returning `equalSegments`, causing out-of-bounds reads past n.
9. **Using prefix minimums and subtracting endpoints** like prefix sums; `min` has no inverse subtraction.
10. **Using two overlapping sparse table blocks for `sum`** without adjusting for overlap, double-counting the intersection.
11. **Not using a sentinel smaller than all real characters** in doubling, misplacing short suffixes.
12. **Comparator reading `rank[]` while it is mutated during sort:** capture a stable `currentRank` per round.
13. **Forgetting to compress classes after each doubling round**, leaving old classes unreflective of 2d-length order.
14. **Forgetting to set `h=0` when `rank[i]=0`** in Kasai.
15. **Not decrementing `h` by at most 1 at the end of each Kasai iteration**, corrupting LCP and breaking linearity.
16. **Using `int` for `n(n+1)/2`** in distinct count when the product overflows.
17. **Computing longest repeat via max LCP while claiming two occurrences cannot overlap**; this lesson's definition permits overlap.
18. **Not supporting empty string / empty suffix per contract**; accessing `sparse[0]` when n=0.
19. **Confusing UTF-16 offsets with code points or graphemes**, especially with emoji and combining marks.
20. **Assuming Unicode normalization does not affect positions**, whereas normalization can alter `char` length.
21. **Mutating S while keeping old SA/LCP/RMQ**, making subsequent queries unreliable.
22. **Calling `String.substring` to compare directly on every query** despite having built the index, throwing away the O(1) benefit.
23. **Reporting O(n log n) for SA built with an `Arrays.sort` comparator each round**, dropping a `log n` factor.
24. **Not testing all-identical-character strings**, where adjacent LCPs are long and off-by-one bugs surface easily.
25. **Testing only SA without checking all LCE pairs against an oracle**; RMQ bugs can hide even when SA is right.
26. **Assuming a returned longest repeated substring is unique**; multiple distinct strings can share the optimal length.

## 27. Self-Practice Exercises

**Exercise 1:** For `S="banana"`, manually sort the six suffixes and write SA and rank. Verify `SA=[5,3,1,0,4,2]`.

**Exercise 2:** Compute `LCP[r]` for each adjacent suffix pair using `LCP[0]=0`. Verify `[0,1,3,0,0,2]`.

**Exercise 3:** Using rank and RMQ, compute `LCE(1,3)`, `LCE(1,5)`, `LCE(2,4)`, `LCE(0,0)`. Explain why the last query bypasses RMQ.

**Exercise 4:** For two segments `[1,5)` and `[3,6)` of `"banana"`, compute their longest common prefix. Shorten the first segment to `[1,3)` to see `min(LCE,lenA,lenB)` in action.

**Exercise 5:** Check whether `S[1..4)` and `S[3..6)` are equal using `LCE≥3`. State the input check if the requested length runs past the end of the text.

**Exercise 6:** Build the sparse table for `"banana"`'s LCP at levels `k=0,1,2`. Evaluate `RMQ(1,2)` using two length-2 blocks; evaluate `RMQ(1,3)` using two overlapping length-2 blocks.

**Exercise 7:** Re-prove the theorem `LCE(SA[a],SA[b])=min LCP[a+1..b]` using the contiguous-interval property of strings sharing a prefix in lexicographic order.

**Exercise 8:** For `"aaaaa"`, compute SA, LCP, `LCE(0,1)`, distinct substring count, and longest repeated substring. Explain overlapping occurrences.

**Exercise 9:** Using `n(n+1)/2−ΣLCP`, compute `"banana"`'s distinct substring count as 15. Prove why `LCP[r]` equals the number of prefixes duplicated in earlier suffixes.

**Exercise 10:** Swap the sparse table for a segment tree RMQ. Compare O(n) build / O(log n) query against sparse table O(n log n) build / O(1) query for small vs. very large query counts Q.

**Exercise 11:** Write a `naiveLcp` oracle comparing char-by-char, generate all strings over `{a,b,c}` with `n≤8`, and test every pair of positions against `SA+Kasai+RMQ`.

**Exercise 12:** Explain UTF-16 indices for `"A😊B😊"`, comparing suffixes at offsets 1 and 4. If an application requires code-point positions, describe what changes when constructing the index.

**Exercise 13:** Build SA via doubling using two-key counting sort on rank classes to improve from O(n log² n) to O(n log n). Keep Kasai and the sparse table unchanged and verify all previous answers match.

**Exercise 14:** Design a system handling many substring comparison queries; specify whether the string is mutable, whether characters are measured in UTF-16 or code points, and the memory budget for the sparse table before selecting the architecture.

**Conclusion:** To answer **the longest common prefix of any two suffixes**, we do not need to compare character-by-character on every query. Sort suffixes via **SA**, build **rank**, compute **adjacent suffix LCPs** via Kasai, and apply the theorem **`LCE(i,j)=RMQ-min` of LCP between the two ranks**. With a sparse table, each query takes O(1). For finite segments, bound the result by both lengths; to test segment equality, check `LCE≥len`. On the same foundation, you can compute the longest repeated substring and distinct substring count. **Inclusive/half-open** conventions, the empty suffix, and **UTF-16 offsets** must be documented clearly to prevent off-by-one or encoding bugs even when the core formula is right.
