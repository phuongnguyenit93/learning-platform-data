# Building a Suffix Array via Prefix Doubling

**Topic:** Computer Science Algorithms · Advanced String Processing

## 1. The Problem and Suffix Array Definition

Given a text T of n symbols, the **suffix starting at i** is the slice `T[i..n)`, from position i to the end of the text. The **suffix array (SA)** is a permutation of positions `0,1,...,n−1` such that the corresponding suffixes are sorted in **lexicographic order**:

\[
T[SA[0]..n)<T[SA[1]..n)<\cdots<T[SA[n-1]..n).
\]

For `T="banana"`:

| i | Suffix |
|---:|---|
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

Sorted lexicographically:

| Rank r | SA[r] | Suffix |
|---:|---:|---|
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

Thus:

~~~text
Text: banana
Suffix array: [5, 3, 1, 0, 4, 2]
~~~

**SA[r] is the starting index of the r-th suffix in lexicographic order.** It is neither a character nor a suffix length. The inverse array `inverse[SA[r]]=r` represents the rank of a suffix by its starting index.

A suffix array is useful for searching multiple patterns in the same text, building the LCP array, finding the longest repeated substring, counting distinct substrings, comparing slices, and constructing other string indices.

This lesson presents **prefix doubling** combined with **two-key stable counting sort** to build SA in **O(n log n)**, instead of sorting suffixes via full character-by-character comparisons. The Java 17 implementation uses Unicode code points as symbol units and demonstrates pattern search alongside LCP/Kasai.

## 2. Lexicographic Comparison Rules and Short Suffixes

When comparing two sequences A and B:
1. Compare symbols from left to right.
2. The smaller symbol at the first differing position decides the order.
3. If the shorter sequence is a prefix of the longer sequence, **the shorter sequence comes first**.

Therefore:

~~~text
"a" < "ana" < "anana"
"na" < "nana"
"banana" < "na"
~~~

Lesson convention: SA contains the **n nonempty suffixes**, corresponding to positions `0..n−1`. **Do not include the empty suffix at n in SA.** Some references use a sentinel and include the empty suffix, which shifts the result by one element.

Small cases:
- `T=""` has n=0, so `SA=[]`.
- `T="a"` has `SA=[0]`.
- `T="aaaa"` has `SA=[3,2,1,0]`, corresponding to `"a"`, `"aa"`, `"aaa"`, `"aaaa"`.

### Sentinel Rank Beyond the End of the String

During doubling, when the second half extends past the end, we use a **sentinel rank −1**, smaller than every valid rank `0,1,2,...`

For example, the pair `(0,−1)` representing `"a"` is smaller than `"an"` with pair `(0,2)`, so it is sorted before `"an"`.

**Critical mistake:** using rank 0 for a non-existent second half, because 0 is also a real rank. That would treat a short suffix as having an extra real symbol, producing a wrong ordering.

## 3. Why Not Sort Each Suffix Directly?

A naive attempt creates every `T.substring(i)` and sorts them:
- There are n suffixes with total length `n(n+1)/2`, potentially taking O(n²) memory if copied.
- Two suffixes sharing a long prefix can require O(n) comparison steps.
- Sorting n items with a comparator performs O(n log n) comparisons, yielding an O(n² log n) worst-case bound if each comparison restarts from the beginning of the suffix.

An improvement sorts **positions** by pairs of known prefix ranks. Using `Arrays.sort` with a two-rank comparator each round typically yields O(n log² n): O(log n) rounds, each sorting in O(n log n). To achieve **O(n log n)**, this lesson uses **two-key stable radix sort**, running in O(n) per round.

## 4. The Doubling Method

Suppose we already know the order of all segments of length at most k starting at each position i. Let `rank_k[i]` be the **equivalence class** rank of that segment:
- Two segments identical up to k symbols receive the same rank.
- If segment A is lexicographically smaller than segment B, `rank(A) < rank(B)`.
- Ranks are compressed into `0..classes−1`.

To compare segments of length up to 2k at i, split into two halves:

~~~text
T[i ... i+2k)
  first half k symbols   second half k symbols
  T[i ... i+k)           T[i+k ... i+2k)
      rank_k[i]              rank_k[i+k]
~~~

The new key is:

\[
\boxed{(rank_k[i],rank_k[i+k])}
\]

with `rank_k[i+k]=−1` when `i+k≥n`.

Lexicographic comparison on this pair corresponds to comparing the 2k-length segments: the first half decides first, and ties are broken by the second half. After sorting, **compress new ranks**:
- The first pair gets rank 0.
- A pair equal to the previous pair keeps the same rank.
- A differing pair increments the rank by one.

Repeat `k=1,2,4,8,...` until sufficient length is covered or **classes==n**. If every position has a distinct rank, suffix order is completely determined and we can stop early.

### Step 1 on "banana"

With `a<b<n`, so `a=0, b=1, n=2`:

~~~text
Position: 0 1 2 3 4 5
Text:     b a n a n a
rank_1:   1 0 2 0 2 0
~~~

At k=1, rank pairs of the first symbol and the next symbol:

| i | Suffix | Key pair |
|---:|---|---|
| 0 | banana | (1,0) |
| 1 | anana | (0,2) |
| 2 | nana | (2,0) |
| 3 | ana | (0,2) |
| 4 | na | (2,0) |
| 5 | a | (0,−1) |

Group order:
- `(0,−1)`: position 5, rank 0.
- `(0,2)`: positions 1 and 3, rank 1.
- `(1,0)`: position 0, rank 2.
- `(2,0)`: positions 2 and 4, rank 3.

New ranks at original positions:

~~~text
rank_2: [2, 1, 3, 1, 3, 0]
~~~

Suffixes `"anana"` and `"ana"` stay in the same group because their first two symbols match; similarly for `"nana"` and `"na"`.

### Step 2 on "banana"

At k=2, key `(rank_2[i],rank_2[i+2])`:

| i | Key pair |
|---:|---|
| 0 | (2,3) |
| 1 | (1,1) |
| 2 | (3,3) |
| 3 | (1,0) |
| 4 | (3,−1) |
| 5 | (0,−1) |

Sorting the pairs:

~~~text
(0,-1) -> 5
(1, 0) -> 3
(1, 1) -> 1
(2, 3) -> 0
(3,-1) -> 4
(3, 3) -> 2

SA = [5, 3, 1, 0, 4, 2]
~~~

All pairs are distinct, meaning the number of classes reaches n=6. Step k=4 is unnecessary.

**Note:** doubling here differs from sorting cyclic shifts. When `i+k≥n`, use rank −1, **not modulo n** wrapping around to the start of the text. Using modulo without a proper sentinel model produces cyclic shift order rather than suffix order.

## 5. Sorting Rank Pairs in O(n) per Round

At each step, the key for position i is the pair:
- `first=rank[i]`.
- `second=rank[i+k]` if within the text; otherwise `−1`.

Use **two-pass radix sort**:
1. Stable counting sort by **second**.
2. Stable counting sort by **first**.

The second pass preserves the relative order by `second` among entries with equal `first`. Hence the result is properly lexicographically sorted by `(first,second)`.

**Stable** means elements with equal keys preserve their prior relative order; if the sort is unstable, the two passes no longer guarantee pair ordering.

### Mapping Negative Ranks to Nonnegative Bucket Keys

Counting arrays require nonnegative indices. Map:

\[
key=\begin{cases}
0 & \text{if out of bounds, rank=-1},\\
rank+1 & \text{if valid position}.
\end{cases}
\]

Valid ranks lie in `0..classes−1`, so `key` lies in `0..classes`; the count array needs only **classes+1** slots.

A stable counting sort:
- Count `count[key]` for each position.
- Compute prefix sums so `count` holds each bucket's starting index.
- Scan input from **left to right**, writing `output[count[key]++] = position`.

Because `classes≤n`, each pass takes `O(n+classes)=O(n)`; two passes plus rank compression remain `O(n)`.

### Initial Alphabet Compression

For Unicode code points, values span a large, sparse range. You can copy the symbol array, sort ascending, deduplicate into a `unique` array, and binary search each symbol's rank in `unique`. This initial step costs O(n log n), which does not affect the overall bound.

Do not allocate a frequency table sized for all of Unicode when the text contains only n symbols.

## 6. Proof of Correctness

**Invariant:** After processing length k, `rank[i]` represents the order of the segment of length at most k starting at i. Identical segments receive equal ranks, and distinct segments receive ranks in exact lexicographic order.

**Base case k=1:** sort individual symbol codes and compress; the invariant holds.

**Inductive step:** assume `rank_k` is correct. A segment of length 2k is the concatenation of two segments of length k; an absent second half uses the smallest sentinel. Comparing the rank pair of the two halves matches lexicographic comparison of the concatenated segments. Two stable counting sorts order pairs correctly, and rank compression preserves equivalence classes. Thus `rank_2k` is correct.

**Termination:** once the considered length covers all suffixes, the rank order equals the suffix order. If `classes==n` earlier, all positions already lie in distinct classes, so the full order is determined. Length k doubles each round, yielding O(log n) rounds.

**SA construction complexity:** alphabet compression O(n log n); each doubling round O(n); total **O(n log n)** time and **O(n)** space for rank/SA/buffer/count arrays. For n=0,1 return directly.

## 7. The LCP Array and Kasai's Algorithm

**LCP (Longest Common Prefix)** stores the common prefix length of two adjacent suffixes in **SA order**. Convention:

\[
LCP[0]=0,\qquad
LCP[r]=lcp(T[SA[r-1]..n),T[SA[r]..n)),\ r\ge1.
\]

For `"banana"`:

~~~text
SA:  [5, 3, 1, 0, 4, 2]
LCP: [0, 1, 3, 0, 0, 2]
~~~

`"a"`/`"ana"` share 1, `"ana"`/`"anana"` share 3, `"na"`/`"nana"` share 2. **LCP does not measure two suffixes starting at text positions r and r+1**.

### Kasai in O(n)

Build `inverse[SA[r]]=r`. Iterate `start` from 0 to n−1. If `inverse[start]==0`, set `common=0`. Otherwise, compare suffix `start` against the suffix immediately preceding it in SA, starting from the reusable length `common`. After recording `LCP[inverse[start]]`, decrement `common` by 1 if positive.

Property: if two suffixes share h leading symbols, dropping their first symbol leaves at least h−1 shared symbols. By reusing h, total increments/decrements of `common` are O(n), so Kasai takes O(n) time and O(n) space.

### Application 1: Longest Repeated Substring

A substring occurring at least twice is a common prefix of two suffixes. Suffixes sharing a prefix form a contiguous range in SA; therefore:

\[
\text{longest repeat length}=\max_r LCP[r].
\]

For `"banana"`, max LCP=3, giving longest repeated substring **"ana"** at positions 1 and 3. For `"aaaa"`, `SA=[3,2,1,0]`, `LCP=[0,1,2,3]`, and the longest repeated substring is **"aaa"**. Repeats **are allowed to overlap**; if a problem forbids overlap, an additional condition is required.

### Application 2: Counting Distinct Substrings

The total number of nonempty positional substrings is `n(n+1)/2`. `LCP[r]` counts prefixes of the r-th suffix that already appeared in the preceding suffix, so:

\[
\boxed{\text{distinct substrings}=
\frac{n(n+1)}2-\sum_r LCP[r]}.
\]

`"banana"` has `21−6=15` distinct substrings. `"aaaa"` has `10−6=4`.

## 8. Pattern Search with Two Binary Searches on SA

Suffixes sharing a prefix P lie in **one contiguous interval** of SA.

Example `P="ana"` in `"banana"`:
- Suffix `"a"` precedes P.
- Suffixes `"ana"` and `"anana"` both start with P.
- Suffix `"banana"` follows P.

The matched range is `SA[1..3)=[3,1]` in suffix order. To get ascending positions in the text, sort to **[1,3]**.

The comparison `compareSuffixWithPattern`:
- If a first differing symbol exists, return negative/positive by order.
- If the suffix ends before matching all of P, return negative.
- If **all of P matches**, return 0 even if the suffix is longer.

Two binary searches:
- **Lower bound:** first element with `compare≥0`.
- **Upper bound:** first element with `compare>0`.

All `SA[lower..upper)` are occurrence positions of P.

**Empty pattern:** this lesson specifies matching all boundaries `0..n`, giving n+1 results. Since SA only contains the n nonempty suffixes, the code returns the empty-pattern result separately, including position n.

**Query time:** for P of length m, each comparison takes at most O(m); finding both bounds takes O(m log(n+1)). With k matches, sorting them by text position adds O(k log(k+1)). Do not claim basic binary search achieves O(m+log n) when each step re-compares the prefix from the start.

## 9. Unicode Code Points vs. UTF-16

In Java `String`, `length()` returns the number of **UTF-16 code units**. A non-BMP emoji usually uses two code units but one code point.

For `"A😀B😀"`:
- n=4 code points.
- Java `String.length()=6`.
- Emoji have code-point starts `[1,3]`.
- The same positions in UTF-16 starts are `[1,4]`.

Suffix array by code points:

~~~text
SA:  [0, 2, 3, 1]
LCP: [0, 0, 0, 1]
~~~

The code builds a map from code point boundaries to UTF-16 offsets:

~~~text
cpToUtf16 = [0, 1, 3, 4, 6]
~~~

Thus converting `[1,3]` code-point starts to UTF-16 yields `[1,4]`. Never multiply indices by two or four.

**Code point order can differ from `String.compareTo`.** For example, U+E000 is smaller than 😀 U+1F600 by code point; however, the UTF-16 high surrogate of 😀 has a smaller code unit than U+E000, so comparing `String` directly reverses their order. Therefore, SA construction, queries, and oracles all compare **int code points**.

A Java `String` may contain unpaired surrogates; the code rejects them so they are not treated as valid Unicode scalar values. If a problem requires comparing **grapheme clusters** (user-perceived characters that may span multiple code points), you must segment into grapheme tokens before building SA. If comparing after **NFC/NFD**, normalize both text and pattern beforehand, and remember that normalized offsets are not automatically original text offsets.

## 10. Complete Java 17 Implementation

Save the file as **`SuffixArrayDoublingDemo.java`**. The code uses:
- Code point integer arrays.
- Alphabet compression via sort + binary search.
- Prefix doubling with two stable counting sorts per round.
- Kasai to build LCP.
- Two binary searches to locate every pattern, returning ascending text positions.
- Conversion of code point results to UTF-16 offsets.
- Longest repeated substring and distinct substring count.

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class SuffixArrayDoublingDemo {
    private SuffixArrayDoublingDemo() {
    }

    private static void requireWellFormed(String s) {
        Objects.requireNonNull(s, "string");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (Character.isHighSurrogate(c)) {
                if (i + 1 >= s.length()
                        || !Character.isLowSurrogate(s.charAt(i + 1))) {
                    throw new IllegalArgumentException(
                            "Unpaired high surrogate");
                }
                i++;
            } else if (Character.isLowSurrogate(c)) {
                throw new IllegalArgumentException(
                        "Unpaired low surrogate");
            }
        }
    }

    // key=0 for out-of-bounds rank; key=rank+1 if valid.
    private static int key(int i, int offset, int[] rank) {
        return i < rank.length - offset
                ? rank[i + offset] + 1 : 0;
    }

    // Single-key stable counting sort.
    private static void stableCountingSort(
            int[] input, int[] output, int[] rank,
            int offset, int classes) {
        int[] count = new int[classes + 1];

        for (int index : input) {
            count[key(index, offset, rank)]++;
        }

        int pos = 0;
        for (int k = 0; k < count.length; k++) {
            int frequency = count[k];
            count[k] = pos;
            pos += frequency;
        }

        for (int index : input) {
            int k = key(index, offset, rank);
            output[count[k]++] = index;
        }
    }

    private static int[] buildSuffixArray(int[] symbols) {
        int n = symbols.length;
        int[] sa = new int[n];

        for (int i = 0; i < n; i++) {
            sa[i] = i;
        }
        if (n <= 1) {
            return sa;
        }

        int[] alphabet = symbols.clone();
        Arrays.sort(alphabet);
        int[] unique = new int[n];
        int classes = 0;

        for (int x : alphabet) {
            if (classes == 0 || x != unique[classes - 1]) {
                unique[classes++] = x;
            }
        }

        int[] rank = new int[n];
        for (int i = 0; i < n; i++) {
            rank[i] = Arrays.binarySearch(
                    unique, 0, classes, symbols[i]);
        }

        int[] nextRank = new int[n];
        int[] bySecond = new int[n];
        int[] sortedPair = new int[n];

        for (long width = 1; width < n; width *= 2) {
            int step = (int) width;

            stableCountingSort(
                    sa, bySecond, rank, step, classes);
            stableCountingSort(
                    bySecond, sortedPair, rank, 0, classes);

            nextRank[sortedPair[0]] = 0;
            int newClasses = 1;

            for (int j = 1; j < n; j++) {
                int a = sortedPair[j - 1];
                int b = sortedPair[j];
                int a2 = a < n - step
                        ? rank[a + step] : -1;
                int b2 = b < n - step
                        ? rank[b + step] : -1;

                if (rank[a] != rank[b] || a2 != b2) {
                    newClasses++;
                }
                nextRank[b] = newClasses - 1;
            }

            System.arraycopy(sortedPair, 0, sa, 0, n);
            int[] old = rank;
            rank = nextRank;
            nextRank = old;
            classes = newClasses;

            if (classes == n) {
                break;
            }
        }
        return sa;
    }

    // Kasai: lcp[r] between sa[r-1] and sa[r].
    private static int[] buildLcp(int[] symbols, int[] sa) {
        int n = symbols.length;
        int[] lcp = new int[n];
        int[] inverse = new int[n];

        for (int r = 0; r < n; r++) {
            inverse[sa[r]] = r;
        }

        int common = 0;
        for (int i = 0; i < n; i++) {
            int r = inverse[i];
            if (r == 0) {
                common = 0;
                continue;
            }

            int j = sa[r - 1];
            while (i + common < n
                    && j + common < n
                    && symbols[i + common]
                            == symbols[j + common]) {
                common++;
            }

            lcp[r] = common;
            if (common > 0) {
                common--;
            }
        }
        return lcp;
    }

    private static int[] mapCpToUtf16(String text) {
        int count = text.codePointCount(0, text.length());
        int[] result = new int[count + 1];
        int utf16 = 0;

        for (int i = 0; i < count; i++) {
            result[i] = utf16;
            utf16 += Character.charCount(
                    text.codePointAt(utf16));
        }
        result[count] = utf16;
        return result;
    }

    public static final class Index {
        private final int[] symbols;
        private final int[] sa;
        private final int[] lcp;
        private final int[] cpToUtf16;

        public Index(String text) {
            requireWellFormed(text);
            symbols = text.codePoints().toArray();
            sa = buildSuffixArray(symbols);
            lcp = buildLcp(symbols, sa);
            cpToUtf16 = mapCpToUtf16(text);
        }

        public int[] suffixArray() {
            return sa.clone();
        }

        public int[] lcpArray() {
            return lcp.clone();
        }

        public int length() {
            return symbols.length;
        }

        // Returns 0 when pattern is a prefix of suffix.
        private int compare(int start, int[] pattern) {
            int size = Math.min(
                    symbols.length - start, pattern.length);

            for (int i = 0; i < size; i++) {
                int a = symbols[start + i];
                int b = pattern[i];

                if (a != b) {
                    return Integer.compare(a, b);
                }
            }
            return size < pattern.length ? -1 : 0;
        }

        private int bound(int[] p, boolean upper) {
            int low = 0;
            int high = sa.length;

            while (low < high) {
                int mid = low + (high - low) / 2;
                int cmp = compare(sa[mid], p);

                if (cmp < 0 || (upper && cmp == 0)) {
                    low = mid + 1;
                } else {
                    high = mid;
                }
            }
            return low;
        }

        // All code-point starts, sorted by text position.
        public int[] search(String pattern) {
            requireWellFormed(pattern);
            int[] p = pattern.codePoints().toArray();
            int n = symbols.length;

            if (p.length == 0) {
                int[] positions = new int[n + 1];
                for (int i = 0; i <= n; i++) {
                    positions[i] = i;
                }
                return positions;
            }

            int left = bound(p, false);
            int right = bound(p, true);
            int[] positions = Arrays.copyOfRange(
                    sa, left, right);
            Arrays.sort(positions);
            return positions;
        }

        public int[] searchUtf16(String pattern) {
            int[] cp = search(pattern);
            int[] answer = new int[cp.length];

            for (int i = 0; i < cp.length; i++) {
                answer[i] = cpToUtf16[cp[i]];
            }
            return answer;
        }

        public String longestRepeated() {
            int bestLength = 0;
            int bestStart = -1;

            for (int i = 1; i < lcp.length; i++) {
                if (lcp[i] > bestLength) {
                    bestLength = lcp[i];
                    bestStart = sa[i];
                }
            }

            return bestStart == -1 ? ""
                    : new String(symbols, bestStart, bestLength);
        }

        public long distinctSubstrings() {
            long n = symbols.length;
            long total = n * (n + 1) / 2;

            for (int x : lcp) {
                total -= x;
            }
            return total;
        }
    }

    public static void main(String[] args) {
        Index banana = new Index("banana");
        System.out.println("Banana SA: "
                + Arrays.toString(banana.suffixArray()));
        System.out.println("Banana LCP: "
                + Arrays.toString(banana.lcpArray()));
        System.out.println("Banana distinct: "
                + banana.distinctSubstrings());
        System.out.println("Banana longest: "
                + banana.longestRepeated());
        System.out.println("Banana ana: "
                + Arrays.toString(banana.search("ana")));
        System.out.println("Banana na: "
                + Arrays.toString(banana.search("na")));
        System.out.println("Banana xyz: "
                + Arrays.toString(banana.search("xyz")));
        System.out.println("Banana empty pattern: "
                + Arrays.toString(banana.search("")));

        Index repeat = new Index("aaaa");
        System.out.println("Aaaa SA: "
                + Arrays.toString(repeat.suffixArray()));
        System.out.println("Aaaa LCP: "
                + Arrays.toString(repeat.lcpArray()));
        System.out.println("Aaaa longest: "
                + repeat.longestRepeated());
        System.out.println("Aaaa aa: "
                + Arrays.toString(repeat.search("aa")));

        String emoji = new String(Character.toChars(0x1F600));
        Index unicode = new Index("A" + emoji + "B" + emoji);
        System.out.println("Unicode CP count: "
                + unicode.length());
        System.out.println("Unicode SA: "
                + Arrays.toString(unicode.suffixArray()));
        System.out.println("Unicode LCP: "
                + Arrays.toString(unicode.lcpArray()));
        System.out.println("Unicode emoji CP: "
                + Arrays.toString(unicode.search(emoji)));
        System.out.println("Unicode emoji UTF16: "
                + Arrays.toString(unicode.searchUtf16(emoji)));
        System.out.println("Unicode distinct: "
                + unicode.distinctSubstrings());

        Index empty = new Index("");
        System.out.println("Empty SA: "
                + Arrays.toString(empty.suffixArray()));
        System.out.println("Empty/empty: "
                + Arrays.toString(empty.search("")));
        System.out.println("Empty/a: "
                + Arrays.toString(empty.search("a")));

        Index one = new Index("a");
        System.out.println("Single SA: "
                + Arrays.toString(one.suffixArray()));
        System.out.println("Single LCP: "
                + Arrays.toString(one.lcpArray()));
        System.out.println("Single/aa: "
                + Arrays.toString(one.search("aa")));

        Index order = new Index("\uE000" + emoji);
        System.out.println("Code-point order: "
                + Arrays.toString(order.suffixArray()));

        try {
            new Index(String.valueOf('\uD800'));
            System.out.println("Invalid surrogate: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Invalid surrogate: true");
        }
    }
}
~~~

### 10.1. Compile and Run

Use **JDK 17 or newer**, saving the file under the public class's exact name:

~~~bash
javac -encoding UTF-8 SuffixArrayDoublingDemo.java
java SuffixArrayDoublingDemo
~~~

**Stdout output:**

~~~text
Banana SA: [5, 3, 1, 0, 4, 2]
Banana LCP: [0, 1, 3, 0, 0, 2]
Banana distinct: 15
Banana longest: ana
Banana ana: [1, 3]
Banana na: [2, 4]
Banana xyz: []
Banana empty pattern: [0, 1, 2, 3, 4, 5, 6]
Aaaa SA: [3, 2, 1, 0]
Aaaa LCP: [0, 1, 2, 3]
Aaaa longest: aaa
Aaaa aa: [0, 1, 2]
Unicode CP count: 4
Unicode SA: [0, 2, 3, 1]
Unicode LCP: [0, 0, 0, 1]
Unicode emoji CP: [1, 3]
Unicode emoji UTF16: [1, 4]
Unicode distinct: 9
Empty SA: []
Empty/empty: [0]
Empty/a: []
Single SA: [0]
Single LCP: [0]
Single/aa: []
Code-point order: [0, 1]
Invalid surrogate: true
~~~

### 10.2. Code Explanation

**requireWellFormed:** checks surrogate pairs against the UTF-16 standard and rejects unpaired surrogates. This preserves code-point index semantics without mixing in malformed Unicode data.

**buildSuffixArray:** returns immediately for n≤1. For n≥2, compresses Unicode codes into ranks, then in each doubling round applies `stableCountingSort` twice—by `second` first and `first` second; compresses new ranks and stops if n classes are reached.

**key:** returns 0 for an out-of-bounds second half; valid rank r returns `r+1`. Checking `i < length−offset` also prevents `int` addition overflow before bounds checking.

**buildLcp:** Kasai uses the inverse SA and a reused `common` variable, running in O(n) time.

**compare/bound:** compares pattern as a code-point prefix; finds both bounds of the suffix block sharing that prefix. Avoiding `String.compareTo` ensures the order remains consistent with SA construction.

**search:** empty pattern returns n+1 boundaries; nonempty patterns slice SA and sort by text position. All overlapping matches are retained.

**searchUtf16:** converts code-point indices using the UTF-16 boundary map; these offsets are suitable for Java's `String.substring`.

**longestRepeated:** picks an adjacent suffix pair with maximum LCP and returns the corresponding substring. Returns an empty string if no nonempty repeat exists.

**distinctSubstrings:** uses `long` for n from the outset to compute `n(n+1)/2−sumLCP`; avoids multiplying two `int`s before casting to `long`.

Getters return array clones so callers cannot mutate internal SA/LCP state.

## 11. Complexity and Algorithm Selection

For n code points:
- Alphabet compression O(n log n).
- Each doubling round O(n), across O(log n) rounds.
- **SA construction O(n log n), space O(n)**.
- Kasai LCP O(n), space O(n).
- One query for a pattern of length m with k positions: **O(m log(n+1)+k log(k+1))** if ascending text positions are required.
- Finding max LCP / counting distinct substrings takes O(n) after preprocessing.

If you only need to search **a single pattern**, KMP runs in O(n+m) without SA preprocessing. SA shines when the text is nearly static and you need to search many patterns or answer repetition/prefix queries.

For very large n, multiple `int` arrays and converting `String` to code points consume substantial memory; practical JVM limits should be evaluated. Linear-time SA construction algorithms exist, yet prefix doubling is generally easier to explain, prove, and implement.

## 12. Independent Testing

To verify on small n:
1. Generate `0..n−1` and sort using a comparator that **directly compares code points** of two suffixes; shorter sequence precedes when it is a prefix.
2. Compare that array with SA built via prefix doubling.
3. For each adjacent pair in SA, count LCP directly and compare with Kasai.
4. For each pattern, scan every text position with naive matching and compare the full list against binary search on SA.
5. Verify SA is a valid permutation and every LCP does not exceed the shorter suffix's length.

Data to test:
- Empty string, single symbol, identical symbols (`"aaaa"`), empty pattern.
- Periodic strings like `"ababab"` and overlapping patterns.
- Suffixes sharing long prefixes, such as `"banana"`.
- Patterns longer than the text and completely absent patterns.
- Sequences with BMP Unicode symbols, non-BMP emoji, combining marks, and U+E000.
- Many short random texts over small alphabets to increase prefix collisions among suffixes.

**Oracles must be independent:** do not use the doubling routine itself as the oracle. Especially avoid using Java's `String.compareTo` as if it compares code points, because non-BMP Unicode can invert the order.

### Invariant-Based Testing

In every doubling round:
- SA contains all positions without duplicates.
- Ranks are valid within `0..classes−1`.
- Equal rank pairs are compressed together.
- Distinct pairs increment rank.
- Number of classes is nondecreasing and does not exceed n.

In LCP:
- `LCP[0]=0`.
- `LCP[r]` equals the actual number of shared symbols between `SA[r−1]` and `SA[r]`.
- `LCP[r]≤min(n−SA[r−1],n−SA[r])`.

In queries:
- Every returned position is a true match.
- No valid match is missed, including overlaps.
- Output is sorted in text-position order.
- Empty pattern returns n+1 boundaries.

## 13. Common Mistakes

1. Confusing `SA[r]` with the rank of the suffix starting at r.
2. Accidentally placing the empty suffix n into an SA defined for only n suffixes.
3. Using 0 as the sentinel, colliding with valid ranks.
4. Using modulo when `i+k` goes out of bounds, turning suffixes into cyclic shifts.
5. Failing to compress ranks after each round.
6. Assigning distinct ranks to identical pairs or equal ranks to differing pairs.
7. Sorting two keys in the wrong order or using an unstable counting sort.
8. Treating per-round comparator sorting as O(n log n) for the whole algorithm.
9. Comparing full suffixes character-by-character inside the comparator and allocating extra substrings.
10. Multiplying `int width` by two without checking overflow.
11. Failing to handle n=0, n=1 and indexing `sortedPair[0]` when empty.
12. Not building the inverse SA in Kasai, comparing wrong suffixes.
13. Not decrementing `common` when Kasai advances position, losing the O(n) bound.
14. Confusing LCP in text order with LCP in SA order.
15. Counting distinct substrings without subtracting the sum of LCP.
16. Finding the longest repeated substring via suffix length instead of max LCP.
17. When searching a pattern, comparing suffix to the entire pattern as equal-length strings.
18. Doing only one binary search, losing duplicate matches.
19. Returning an SA slice as ascending text positions even though SA is lexicographically sorted.
20. Not handling the empty pattern, returning n positions instead of n+1.
21. Using `String.compareTo` to search on a code-point SA, breaking monotonicity.
22. Using code-point indices as Java `String` UTF-16 offsets.
23. Treating Unicode code points as grapheme clusters.
24. Normalizing text and still using offsets as if from the original text.
25. Skipping unpaired-surrogate checks while claiming to accept valid Unicode scalars.
26. Testing only non-repeating ASCII, omitting emoji, periodic strings, and overlaps.
27. Evaluating query time without adding index build cost when there is only one pattern.

## 14. Self-Check Exercises

**Question 1.** SA of `"banana"`?

**Answer:** `[5,3,1,0,4,2]`.

**Question 2.** Why does suffix `"a"` precede `"ana"`?

**Answer:** `"a"` is a prefix of `"ana"` and shorter.

**Question 3.** Rank pair at doubling step k?

**Answer:** `(rank[i],rank[i+k])`, using `−1` if the second half goes past the end.

**Question 4.** Initial ranks of `"banana"` when `a<b<n`?

**Answer:** `[1,0,2,0,2,0]`.

**Question 5.** Ranks by position after `k=1`?

**Answer:** `[2,1,3,1,3,0]`.

**Question 6.** Why must pair radix sort sort by `second` before `first`?

**Answer:** The stable pass by `first` preserves the `second` order among items whose `first` keys are equal.

**Question 7.** Why is `key=rank+1` needed?

**Answer:** Maps sentinel `−1` to 0 and real ranks to positive buckets.

**Question 8.** Complexity of prefix doubling with counting sort?

**Answer:** O(n log n) time, O(n) space.

**Question 9.** LCP of `"banana"`?

**Answer:** `[0,1,3,0,0,2]`.

**Question 10.** How long does Kasai take to build LCP?

**Answer:** O(n) due to reusing the common prefix length.

**Question 11.** Longest repeated substring of `"banana"`?

**Answer:** `"ana"`, length 3; overlaps are allowed.

**Question 12.** Number of distinct substrings of `"banana"`?

**Answer:** 15, equal to `21−6`.

**Question 13.** What does searching `"ana"` in `"banana"` via SA produce?

**Answer:** Binary search finds the slice `[3,1]` in SA, which is then sorted by text position to `[1,3]`.

**Question 14.** Empty pattern in `"banana"`?

**Answer:** `[0,1,2,3,4,5,6]` by the all-boundaries convention.

**Question 15.** Where do the two emoji in `"A😀B😀"` start?

**Answer:** `[1,3]` by code point or `[1,4]` by UTF-16.

**Question 16.** If there is only one pattern and no LCP is needed, is building SA mandatory?

**Answer:** No. KMP searches directly in O(n+m) and is usually simpler.

**Summary:** Prefix doubling builds length-2k ranks from length-k rank pairs; sentinel `−1` represents an empty second half. Two stable counting sorts and rank compression yield **O(n log n)** SA construction. Then **Kasai** builds LCP in O(n), and two binary searches on SA find all suffixes starting with the pattern. **Symbol units and index coordinate systems** must remain consistent throughout the entire process.
