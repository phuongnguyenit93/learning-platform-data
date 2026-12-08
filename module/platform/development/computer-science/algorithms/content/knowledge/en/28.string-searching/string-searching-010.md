# Counting Overlapping and Non-Overlapping Occurrences

When searching for a **pattern** `P` in a **text** `T`, the question “how many times does `P` occur?” is ambiguous if one occurrence can share characters with another. The two standard semantics are **overlapping occurrences** and **non-overlapping occurrences**. Their counts can differ even when `T` and `P` stay identical.

For `T="aaaaa"`, `P="aaa"`: the pattern occurs at starting indices **0, 1, 2**. If **overlaps are allowed**, we count **3** occurrences. If **overlaps are disallowed**, these length-3 intervals intersect; at most **1** can be chosen.

For `T="abababa"`, `P="aba"`: there are three matching positions **0, 2, 4**, from which two disjoint slices can be chosen at **0 and 4**. Thus the answers are **3** and **2**, respectively.

This lesson clarifies how match intervals are defined, both update rules for advancing the search position, why the **greedy earliest-match** strategy is optimal for non-overlapping occurrences of a single fixed pattern, the **KMP** method with two post-match state updates, **streaming** text handling, **Unicode/UTF-16** considerations, distinguishing related counting problems, and a **complete Java 17+ program** with verified output.

## 1. How Is an Occurrence Represented?

Suppose text `T` has length `n` characters and pattern `P` has length `m` characters, with **`m>0`**. A starting index `i` is valid when:

\[
0\le i\le n-m
\]

and the slice of `T` from `i` to `i+m−1` equals `P`.

Using **half-open interval** notation:

\[
\boxed{T[i,i+m)=P}.
\]

A match at position `i` occupies the interval:

\[
\boxed{I_i=[i,i+m)}.
\]

A half-open interval includes `i` and **excludes `i+m`**. Because of this, `[0,3)` and `[3,6)` are **disjoint**, even though the second starts right where the first ends.

The set of all matching starting positions is:

\[
O(T,P)=\{i\mid 0\le i\le n-m,\ T[i,i+m)=P\}.
\]

### Overlapping

Every distinct starting position is counted, even when intervals intersect:

\[
\boxed{count_{\mathrm{overlap}}=|O(T,P)|}.
\]

For example:

~~~text
T   = a a a a a
idx = 0 1 2 3 4
P   = a a a

start 0: [a a a] . .
start 1: . [a a a] .
start 2: . . [a a a]

overlap starts = [0,1,2]
overlap count = 3
~~~

### Non-Overlapping

Choose a subset `A` of `O` such that no two chosen matches share any character index. For `i<j`, two intervals do not overlap iff:

\[
[i,i+m)\cap[j,j+m)=\varnothing
\iff \boxed{j\ge i+m}.
\]

When asked for the **maximum number of non-overlapping occurrences**, we seek:

\[
\boxed{count_{\mathrm{nonoverlap}}=
\max_{\substack{A\subseteq O(T,P)\\ I_i\cap I_j=\varnothing\ (i\ne j)}}|A|}.
\]

For **a single fixed-length pattern `P`**, scanning left to right and greedily taking the earliest match not intersecting the previously chosen slice achieves this exact maximum. That is the meaning of “non-overlapping” in this lesson and its Java code.

**Do not confuse** “what is the maximum number of disjoint intervals?” with “in how many ways can a disjoint subset of matches be chosen?”. The second is a different combinatorial counting problem.

## 2. Examples Clarifying the Semantics

### Example A — `"banana"` and `"ana"`

~~~text
text:   b a n a n a
index:  0 1 2 3 4 5

match at 1: . [a n a] . .
match at 3: . . . [a n a]

overlapping positions:     [1,3] => 2
non-overlapping positions: [1]   => 1
~~~

The two matches at `[1,4)` and `[3,6)` share the character at index `3`, so they **overlap**.

### Example B — `"abababa"` and `"aba"`

~~~text
index: 0 1 2 3 4 5 6
text:  a b a b a b a

match [0,3)  : a b a
match [2,5)  :     a b a
match [4,7)  :         a b a

all:             [0,2,4]
non-overlapping: [0,4]
~~~

Slices `[0,3)` and `[4,7)` are disjoint. Slice `[2,5)` intersects both, so it cannot also be selected.

### Example C — `"aaaaaa"` and `"aa"`

~~~text
text length = 6
pattern length = 2

all starts: [0,1,2,3,4] => 5
chosen:     [0,2,4]     => 3
~~~

Here both upper bounds are tight:

\[
n-m+1=5,\qquad \lfloor n/m\rfloor=3.
\]

### Example D — Adjacent Slices

For `T="abcabc"` and `P="abc"`, intervals are `[0,3)` and `[3,6)`. They are **disjoint**; both modes count **2**.

Do not write `nextStart > previousEnd`. The proper condition is **`nextStart >= previousEnd`**.

### Example E — Single-Character Pattern

For `T="aaaa"`, `P="a"`, positions `[0,1,2,3]` are independent. Both counts equal **4**. In general when `m=1`, **two matches at distinct positions can never share a character**.

## 3. Search Loop Using `String.indexOf`: Only the Jump Differs

In Java, `String.indexOf(pattern,fromIndex)` finds the first occurrence of `P` starting **no earlier than** `fromIndex`, returning `-1` if absent.

After finding a match at **`i`**, update:

\[
\boxed{
nextFrom =
\begin{cases}
i+1,&\text{overlapping allowed},\\
i+m,&\text{overlapping disallowed}.
\end{cases}
}
\]

**Be careful to use `i`, the actual matched position**, not the previous `fromIndex` before calling `indexOf`.

Here is an illustrative Java method (full standalone program in Section 9):

~~~java
static int countWithIndexOf(
    String text, String pattern, boolean allowOverlap
) {
    if (pattern.isEmpty()) {
        throw new IllegalArgumentException(
            "pattern must not be empty"
        );
    }
    int count = 0;
    int from = 0;

    while (true) {
        int index = text.indexOf(pattern, from);
        if (index == -1) {
            break;
        }
        count++;

        from = index + (allowOverlap ? 1 : pattern.length());
    }
    return count;
}
~~~

This is very readable and practical for many everyday tasks. However, if an **O(n+m) worst-case time bound** must be proven, choose an algorithm with an explicit guarantee like **KMP** rather than making assumptions about internal JVM `String.indexOf` implementations.

### Why Must `m` Be Strictly Greater Than `0`?

If `P` were empty, it could be viewed as matching at **boundaries** between characters, yet its match length is `0`, so `i+m` would not advance the cursor and could loop infinitely. This lesson adopts the contract **rejecting empty `P`**. If a specification defines an empty pattern as matching `n+1` times at `n+1` boundaries, handle it separately.

## 4. Non-Overlapping Greedy: Proof of Optimality

Assume all matches are of **the same fixed pattern `P`** of length `m`. List all matching start positions in ascending order:

\[
p_1<p_2<\cdots<p_k.
\]

Greedy algorithm:

1. Pick the **earliest** match `p1`.
2. Set `nextAllowed=p1+m`.
3. Pick the next smallest position satisfying `start>=nextAllowed`.
4. Repeat until no positions remain.

Because every match has the exact same length, choosing the **earliest start** is identical to choosing the **earliest finish** among remaining feasible intervals.

### Exchange Argument Proof

Let `A` be any optimal set of disjoint matches of maximum size `K`, and let `q` be the first match chosen in `A`. Since `p1` is the earliest match overall, `p1<=q`.

Replace `q` with `p1`. Both matches have length `m`, so:

\[
p_1+m\le q+m.
\]

Every subsequent match in `A` starts at or after `q+m`, hence also starts at or after `p1+m`; none **intersects** the new slice at `p1`. The size `K` stays unchanged and the set remains valid.

Therefore **there exists an optimal solution starting at `p1`**. After picking `p1`, the remainder is restricted to positions `≥p1+m`; applying the same argument inductively to the tail shows that greedily picking the earliest valid match **maximizes the non-overlapping count**.

### When Does This Proof Not Apply?

- **Multiple patterns of differing lengths**, where the earliest-starting match might finish very late; maximizing disjoint interval count normally selects by **earliest finish**.
- Matches have differing weights/scores and the goal is maximizing **total weight**; weighted interval scheduling needs dynamic programming or suitable algorithms.
- Asking to **count the number of valid disjoint subsets**, not the maximum size.
- Resource limits, time windows, minimum gaps between matches, or stateful selection effects.
- Regex patterns with variable match lengths, breaking constant `m`.

For **a single fixed literal pattern** under exact matching, the greedy algorithm remains both optimal and simplest.

## 5. Upper Bounds and Relation Between Both Counts

When `m>0` and text length is `n`:

\[
0\le count_{\mathrm{overlap}}
\le\max(0,n-m+1).
\]

Because no valid match can start past `n−m`.

For non-overlapping slices, the sum of chosen lengths equals the match count times `m` and cannot exceed `n`:

\[
0\le count_{\mathrm{nonoverlap}}
\le \left\lfloor\frac{n}{m}\right\rfloor.
\]

Since every chosen non-overlapping position is an **actual match position**:

\[
\boxed{count_{\mathrm{nonoverlap}}\le count_{\mathrm{overlap}}}.
\]

The two counts can be equal when:

- There are no matches.
- The pattern has length `1`.
- Occurrences are already spaced by at least `m`.
- The pattern cannot overlap with itself (see Section 8).

The two counts do not necessarily differ merely because `P` repeats characters. What decides is **which match positions actually occur in `T`**.

## 6. KMP: Finding Matches in O(n+m)

KMP (*Knuth–Morris–Pratt*) preprocesses pattern `P` to avoid retrying every starting position in `T`. It computes the **prefix function** `pi[i]`:

\[
\pi[i] =
\text{length of the longest proper prefix of }P[0..i]
\text{ that is also a suffix of }P[0..i].
\]

“Proper prefix” means strictly shorter than the entire slice, so \(\pi[0]=0\).

For `"ababaca"`:

~~~text
i       0 1 2 3 4 5 6
P[i]    a b a b a c a
pi[i]   0 0 1 2 3 0 1
~~~

At `i=4`, `"ababa"` has matching prefix and suffix `"aba"` of length `3`, so `pi[4]=3`. At `i=5`, no positive border exists.

### Computing `pi`

Maintain `j` as the current border length. For `i` from `1` to `m−1`:

~~~text
while j>0 and P[i] != P[j]:
    j = pi[j-1]

if P[i] == P[j]:
    j++

pi[i] = j
~~~

On each mismatch, KMP falls back to a **known shorter border** instead of restarting from zero. Amortized analysis shows computing `pi` takes **O(m)** time and **O(m)** space.

### Scanning the Text

Maintain `j` as the length of `P`'s prefix currently matching a suffix of the text read so far. For each `T[i]`:

~~~text
while j>0 and T[i]!=P[j]:
    j=pi[j-1]

if T[i]==P[j]:
    j++

if j==m:
    record match start i-m+1
    update j according to overlap policy
~~~

Both modes scan **every character of `T` once in increasing `i`**, never moving `i` backward. The decisive step is how **`j` is updated right after matching all `m` characters**.

## 7. One Line Decides Overlapping vs. Non-Overlapping

Once KMP detects a match ending at `i`, the start index is:

\[
start=i-m+1.
\]

At that moment `j=m`. To prepare for reading `T[i+1]`:

### Overlapping Allowed

\[
\boxed{j=\pi[m-1]}.
\]

We retain the length of the **longest suffix of the matched pattern that is also a prefix of the pattern**. The portion already used in the previous match can validly serve as the beginning of a new **overlapping** match.

### Overlapping Disallowed

\[
\boxed{j=0}.
\]

We just selected the entire slice `[start,i+1)`. Keeping any non-empty suffix lies inside the already-selected slice; any new match reusing that suffix would **intersect** the previous match. Resetting `j=0` forces any subsequent match to start at **or after `i+1`**, enforcing non-overlap.

### KMP Example for Pattern `"aaa"`

For `P="aaa"`:

~~~text
pi = [0,1,2]
T = "aaaaa"

KMP reads i=0,1,2: j=3 -> match at start=0

Overlap:
    j=pi[2]=2
    read i=3 -> j=3 -> match at start=1
    j=2
    read i=4 -> j=3 -> match at start=2
    result [0,1,2]

Non-overlap:
    j=0 after match at start=0
    only two characters T[3],T[4] remain, insufficient for "aaa"
    result [0]
~~~

### KMP Example for Pattern `"aba"`

For `P="aba"`, `pi=[0,0,1]`. After the first match at `start=0` in `T="abababa"`:

- Overlap retains `j=1`, detecting matches at `2` and `4`.
- Non-overlap resets `j=0`; the match at `2` is ineligible because it intersects `[0,3)`, leaving only position `4`.

Result:

~~~text
Overlap starts:     [0,2,4]
Non-overlap starts: [0,4]
~~~

### What If the Pattern Has No Positive Border?

When \(\pi[m-1]=0\), both KMP modes **reset `j=0` after every match**. This is no coincidence: if two occurrences of `P` overlapped, their shared portion would simultaneously be a **suffix** of the earlier match and a **prefix** of the later match, creating a **positive border of `P`**.

Hence when \(\pi[m-1]=0\), **no two occurrences of `P` can ever overlap**, and both counts are always equal. The converse is not forced: \(\pi[m-1]>0\) only means `P` has the **potential** to self-overlap, not that `T` necessarily contains overlapping matches.

## 8. Direct Counting, KMP, and Independent Verification

Three implementation options:

| Method | Principle | Time | Notes |
|---|---|---|---|
| Scan every position | Compare `T[i..i+m)` with `P` | O(nm) worst case | Great as an oracle |
| Repeated `String.indexOf` | Find next match, jump `i+1` or `i+m` | Library-implementation dependent | Short and readable code |
| **KMP** | Prefix function + single pass over `T` | **O(n+m)** | Explicit bounds and streaming support |

All three can return either the **list of match positions** or only the count.

If only the count is needed, keep a counter without storing positions. With KMP:

- Compute `pi`: **O(m)**.
- Scan `T`: **O(n)** amortized.
- **O(m)** space for `pi`, **O(1)** for the counter.
- Storing `k` positions adds **O(k)** space.

Even in non-overlapping mode, KMP still scans the text character by character; resetting `j=0` **never increases complexity**. The only difference is which match subset is accepted.

## 9. Complete Java 17+ Program

File **`SubstringOccurrenceDemo.java`** implements:

- `prefixFunction`: computes `pi[]`.
- `kmpStarts`: computes starting positions with KMP, parameterized by `allowOverlap`.
- `indexOfStarts`: shorter independent implementation verifying the same data.
- `StreamingCounter`: preserves KMP state as text arrives in multiple **chunks** without concatenating the full string.
- `main`: exercises overlapping/non-overlapping cases, pattern longer than text, empty text, Unicode strings, multi-chunk streaming, and empty-pattern rejection.

**Complete program:**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class SubstringOccurrenceDemo {
    private static void requirePattern(String pattern) {
        Objects.requireNonNull(pattern, "pattern");
        if (pattern.isEmpty()) {
            throw new IllegalArgumentException(
                "pattern must not be empty"
            );
        }
    }

    static int[] prefixFunction(String pattern) {
        requirePattern(pattern);
        int m = pattern.length();
        int[] pi = new int[m];

        for (int i = 1, j = 0; i < m; i++) {
            while (j > 0 && pattern.charAt(i) != pattern.charAt(j)) {
                j = pi[j - 1];
            }
            if (pattern.charAt(i) == pattern.charAt(j)) {
                j++;
            }
            pi[i] = j;
        }
        return pi;
    }

    static List<Integer> kmpStarts(
        String text, String pattern, boolean allowOverlap
    ) {
        Objects.requireNonNull(text, "text");
        requirePattern(pattern);

        int m = pattern.length();
        int[] pi = prefixFunction(pattern);
        List<Integer> starts = new ArrayList<>();
        int j = 0;

        for (int i = 0; i < text.length(); i++) {
            char current = text.charAt(i);

            while (j > 0 && current != pattern.charAt(j)) {
                j = pi[j - 1];
            }
            if (current == pattern.charAt(j)) {
                j++;
            }

            if (j == m) {
                starts.add(i - m + 1);
                j = allowOverlap ? pi[m - 1] : 0;
            }
        }

        return List.copyOf(starts);
    }

    // An independent formulation using String.indexOf.
    static List<Integer> indexOfStarts(
        String text, String pattern, boolean allowOverlap
    ) {
        Objects.requireNonNull(text, "text");
        requirePattern(pattern);
        List<Integer> starts = new ArrayList<>();
        int from = 0;

        while (true) {
            int i = text.indexOf(pattern, from);
            if (i < 0) {
                break;
            }

            starts.add(i);
            from = i + (allowOverlap ? 1 : pattern.length());
        }

        return List.copyOf(starts);
    }

    // KMP carries its state across consecutive chunks.
    static final class StreamingCounter {
        final String pattern;
        final int[] pi;
        final boolean allowOverlap;
        int matched = 0;
        long consumed = 0L;
        final List<Long> starts = new ArrayList<>();

        StreamingCounter(String pattern, boolean allowOverlap) {
            requirePattern(pattern);
            this.pattern = pattern;
            this.pi = prefixFunction(pattern);
            this.allowOverlap = allowOverlap;
        }

        void feed(String chunk) {
            Objects.requireNonNull(chunk, "chunk");

            for (int i = 0; i < chunk.length(); i++) {
                char current = chunk.charAt(i);

                while (matched > 0
                        && current != pattern.charAt(matched)) {
                    matched = pi[matched - 1];
                }
                if (current == pattern.charAt(matched)) {
                    matched++;
                }

                if (matched == pattern.length()) {
                    starts.add(
                        consumed - pattern.length() + 1
                    );
                    matched = allowOverlap
                        ? pi[pattern.length() - 1] : 0;
                }
                consumed++;
            }
        }

        List<Long> starts() {
            return List.copyOf(starts);
        }

        long count() {
            return starts.size();
        }
    }

    private static void show(String text, String pattern) {
        List<Integer> overlapping =
            kmpStarts(text, pattern, true);
        List<Integer> nonOverlapping =
            kmpStarts(text, pattern, false);

        if (!overlapping.equals(indexOfStarts(text, pattern, true))
                || !nonOverlapping.equals(
                    indexOfStarts(text, pattern, false)
                )) {
            throw new AssertionError("KMP / indexOf disagree");
        }

        System.out.println(
            "text=\"" + text + "\", pattern=\"" + pattern
            + "\" -> overlap=" + overlapping.size() + " " + overlapping
            + "; nonOverlap=" + nonOverlapping.size() + " "
            + nonOverlapping
        );
    }

    public static void main(String[] args) {
        System.out.println("pi(ababaca): "
            + Arrays.toString(prefixFunction("ababaca")));

        show("aaaaa", "aaa");
        show("banana", "ana");
        show("abababa", "aba");
        show("aaaaaa", "aa");
        show("abc", "d");
        show("", "a");
        show("a", "aa");
        show("a😀😀", "😀");
        show("😀😀😀", "😀😀");
        show("aaaa", "a");
        show("aaaa", "aa");

        List<String> chunks = List.of("ab", "aba", "ba");
        StreamingCounter over = new StreamingCounter("aba", true);
        StreamingCounter nonOver = new StreamingCounter("aba", false);
        for (String chunk : chunks) {
            over.feed(chunk);
            nonOver.feed(chunk);
        }
        System.out.println("Chunks: " + chunks);
        System.out.println("Stream overlap: "
            + over.count() + " " + over.starts());
        System.out.println("Stream nonOverlap: "
            + nonOver.count() + " " + nonOver.starts());

        try {
            kmpStarts("abc", "", true);
        } catch (IllegalArgumentException e) {
            System.out.println("Empty pattern rejected: "
                + e.getMessage());
        }
        System.out.println("Sample cross-check: PASS");
    }
}
~~~

Save under the exact filename and run with **JDK 17 or later** in a Unicode-capable terminal. Specify UTF-8 source encoding explicitly to avoid compiler default-encoding issues:

~~~bash
javac -encoding UTF-8 SubstringOccurrenceDemo.java
java SubstringOccurrenceDemo
~~~

**Exact stdout:**

~~~text
pi(ababaca): [0, 0, 1, 2, 3, 0, 1]
text="aaaaa", pattern="aaa" -> overlap=3 [0, 1, 2]; nonOverlap=1 [0]
text="banana", pattern="ana" -> overlap=2 [1, 3]; nonOverlap=1 [1]
text="abababa", pattern="aba" -> overlap=3 [0, 2, 4]; nonOverlap=2 [0, 4]
text="aaaaaa", pattern="aa" -> overlap=5 [0, 1, 2, 3, 4]; nonOverlap=3 [0, 2, 4]
text="abc", pattern="d" -> overlap=0 []; nonOverlap=0 []
text="", pattern="a" -> overlap=0 []; nonOverlap=0 []
text="a", pattern="aa" -> overlap=0 []; nonOverlap=0 []
text="a😀😀", pattern="😀" -> overlap=2 [1, 3]; nonOverlap=2 [1, 3]
text="😀😀😀", pattern="😀😀" -> overlap=2 [0, 2]; nonOverlap=1 [0]
text="aaaa", pattern="a" -> overlap=4 [0, 1, 2, 3]; nonOverlap=4 [0, 1, 2, 3]
text="aaaa", pattern="aa" -> overlap=3 [0, 1, 2]; nonOverlap=2 [0, 2]
Chunks: [ab, aba, ba]
Stream overlap: 3 [0, 2, 4]
Stream nonOverlap: 2 [0, 4]
Empty pattern rejected: pattern must not be empty
Sample cross-check: PASS
~~~

### Why Does the Code Work Without Missing Matches?

At the **start of each iteration** scanning `T[i]`, `j<m` holds. Whenever `j==m` after comparing, the code resets `j` **before reading the next character**, so `pattern.charAt(j)` never accesses out of bounds.

In overlap mode, `j` becomes `pi[m-1]`, always strictly less than `m`. In non-overlap mode, `j` becomes `0`. This keeps indexing safe while enforcing the interval policy.

`indexOfStarts` uses no `pi` table, making comparing it against `kmpStarts` a meaningful cross-check between two distinct mechanisms. `List.copyOf` returns an unmodifiable list protecting against accidental caller mutation.

`StreamingCounter` processes each character of a chunk without resetting `matched` between chunks. `consumed` tracks **total UTF-16 units** read across the stream so far, so the start index of a match finishing at the current character is `consumed-m+1`.

## 10. Streaming: Matching Across Chunk Boundaries

Suppose `T="abababa"` arrives in three parts:

~~~text
chunk 1 = "ab"
chunk 2 = "aba"
chunk 3 = "ba"
pattern = "aba"
~~~

Searching `"aba"` inside `"ab"` alone yields nothing. Yet those two characters `ab` matched a length-2 prefix of the pattern. Reading the first `'a'` of chunk 2 completes the pattern and emits position **0**—a match **spanning a chunk boundary**.

Continuing with the preserved state:

~~~text
overlap positions    = [0,2,4]
non-overlap positions= [0,4]
~~~

Because both modes process the **logically contiguous** character stream in order, streaming output must equal searching `String.join("",chunks)` — without ever allocating that joined string in production.

### What Goes Wrong If KMP Re-Initializes at Every Chunk?

You lose matches starting in an earlier chunk and ending in a later chunk. Attempting to stitch the tail of the previous chunk onto the next chunk requires ensuring:

- Previously emitted matches are not re-counted.
- Relative indices are translated to global stream offsets.
- In non-overlap mode, the **most recently chosen match** is tracked so intersecting matches are not accepted.
- Surrogate pairs are not sliced improperly when Unicode input is present.

Carrying `matched` across chunks is simpler and uses only **O(m)** memory for pattern/`pi`. When only the **count** is needed rather than positions, omit the `starts` list and increment a single `long` counter.

### Space When Counting Only

The demo stores all positions for illustration. If `T` is huge and a pattern occurs millions of times, storing every position uses O(k) memory. A count-only matcher needs only:

~~~text
int matched;
long count;
int[] pi;
String pattern;
~~~

It stores none of the previously read text. When `j==m`, increment `count`, update `j` per policy, and advance to the next character. Total auxiliary space is **O(m)**.

## 11. Correctness of Both KMP Modes

### Overlapping KMP Finds All Positions

KMP invariant: after reading a prefix of `T`, `j` gives the length of `P`'s prefix matching the current suffix of the read text. On mismatch, falling back via `pi[j-1]` eliminates only prefix lengths that **cannot continue**; viable prefixes are preserved by pattern borders.

When `j=m`, the last `m` text characters ending at `i` equal `P`, so `i-m+1` is recorded. Setting `j=pi[m-1]` retains the suffix of the completed match that can serve as the **prefix of the next match**, detecting all valid overlaps without re-reading text.

Every ending position is visited once, so each occurrence is counted once with none missed.

### Non-Overlapping KMP Always Picks Disjoint Intervals

Suppose KMP accepts a match starting at `start=i-m+1` and ending before `i+1`. Resetting `j=0` discards any prefix relying on characters **inside the chosen slice**. The next match must begin at **`i+1` or later**, guaranteeing disjoint intervals.

KMP still finds the earliest match in the remaining tail of `T` because it scans characters in order and misses no match inside the unused portion. By the greedy proof in Section 4, the resulting count is **maximum possible**.

### Time and Space

With `n` UTF-16 units in `T` and `m` in `P`:

- Compute `pi`: **O(m)**.
- Find matches via KMP: **O(n)** amortized.
- Total: \(\boxed{O(n+m)}\).
- Space for `pi`: **O(m)**.
- Storing `k` positions: extra **O(k)**.
- Count-only: **O(m)** total auxiliary space.

Both modes share the same worst-case bounds. Resetting `j` after a match never causes text to be re-scanned; `i` always increases.

## 12. Unicode: Java Indices Are UTF-16

Java `String` stores text as **UTF-16 code units**, so:

- `String.length()` counts **UTF-16 units**.
- `String.charAt(i)` returns one UTF-16 unit.
- `String.indexOf` returns a UTF-16 offset.
- KMP in this lesson also returns UTF-16 offsets.

For example, emoji `😀` takes **two code units**, so for `T="a😀😀"`, `P="😀"`:

~~~text
Code points:       a   😀   😀
Code-point index:  0    1    2
UTF-16 offset:     0    1    3
~~~

The KMP position list is **[1,3]**, not `[1,2]`.

For `T="😀😀😀"` and `P="😀😀"`:

~~~text
UTF-16 length of T = 6
UTF-16 length of P = 4
overlap starts = [0,2]
nonOverlap starts = [0]
~~~

If **Unicode code-point** positions are required, run KMP over `int` arrays from `String.codePoints()`, or precompute an offset mapping before output. If “visible characters” (**grapheme clusters**) are required, dedicated Unicode segmentation is necessary; even code points do not always align 1-to-1 with displayed characters.

### Case Sensitivity and Normalization

KMP here performs exact comparisons. `"A"` and `"a"` differ; precomposed `é` and `e` plus combining mark can look identical while differing in code units.

If case-insensitivity or Unicode normalization is required, **transform both `T` and `P` uniformly**. Transformations can alter lengths and offsets; if indices in original `T` are required, maintain a mapping between transformed and original text.

Never silently lowercase and slice original text using transformed indices when length changes.

## 13. Edge Cases and Conventions

| Input / Scenario | Expected Result in This Lesson |
|---|---|
| Empty `T`, non-empty `P` | 0 occurrences in both modes |
| `P` longer than `T` | 0 occurrences |
| No matches | 0 occurrences |
| `T` equals `P`, non-empty `P` | 1 occurrence |
| 1-character `P` | Overlap = non-overlap |
| `T` all same char, `P` repeats that char | Can have a large difference |
| Adjacent matches (second start = first end) | Non-overlapping |
| Empty `P` | **Rejected** with `IllegalArgumentException` |
| `null` `T` or `P` | `NullPointerException` via `Objects.requireNonNull` |
| `T`/`P` containing emoji | Positions are UTF-16 offsets |
| Streaming split mid-match | KMP must keep `matched` across chunks |
| Count only, huge match count | Use `long` and omit position list |
| Case-insensitive matching | Needs explicit normalization policy |
| Multiple patterns of varying lengths | Needs a multi-pattern non-overlap policy |

### Empty Patterns Have No Universal Default Count

Some definitions treat an empty pattern as matching at **`n+1` boundaries** of `T`. Yet zero-length intervals consume no characters, so “disallowing overlap” on empty intervals lacks the same meaning as `m>0`. Some systems count 0 or 1; others reject empty patterns.

In this lesson and the Java demo, **`m=0` is invalid input**, keeping pointer progression and interval semantics uniform. If another specification allows empty patterns, implement and test it separately rather than reusing the `m>0` loop.

## 14. Distinguishing Three Different Counting Questions

For `T="aaaa"`, `P="aa"`:

~~~text
T positions: 0 1 2 3
All matches: 0,1,2

overlap count = 3
maximum non-overlap count = 2, choose {0,2}
~~~

However, asking “how many ways can we choose a **subset** of mutually non-overlapping match positions?” (including the empty set) gives:

~~~text
{}
{0}
{1}
{2}
{0,2}
~~~

Total **5 ways**. That is neither 2 nor 3.

With fixed-length `m` matches, a counting DP can decide at each index either “skip this match” or “take this match and skip intersecting ones.” Care is still needed when defining what constitutes distinct selections to avoid double-counting.

Similarly, with **regex**, a pattern can match variable lengths, use lookahead, or match empty strings; `Matcher.find()` has its own contract. Never apply `i+m` blindly when **`m` is not fixed**.

With **multiple literal patterns**, Aho–Corasick finds all matches, yet maximizing **mutually non-overlapping occurrences across patterns** becomes interval scheduling (selecting by earliest finish time to maximize count)—a different problem from single fixed `P`.

## 15. Common Mistakes

1. **Not clarifying whether overlaps are allowed** before counting.
2. **Using `from=i+m` when all matches are requested**, missing intersecting positions.
3. **Using `from=i+1` when overlaps are forbidden**, counting shared characters.
4. **Computing the next start from old `from` instead of found `i`**.
5. **Setting `j=0` after an overlap-mode KMP match**, losing prefix continuation.
6. **Setting `j=pi[m-1]` in non-overlap mode**, accepting matches starting inside the already-used slice.
7. **Incrementing `i` by `m` inside KMP's loop that already advances `i`**, skipping characters.
8. **Confusing `[start,end)` with `[start,end]`**, treating adjacent matches as overlapping.
9. **Not checking empty `P`**, risking infinite loops or boundary confusion.
10. **Equating `String.length` with Unicode code points**, shifting emoji offsets.
11. **Normalizing `T` without normalizing `P`** under normalization-insensitive search.
12. **Losing original offsets** after normalization, then slicing original `T` with transformed indices.
13. **Processing each chunk independently**, missing cross-boundary matches.
14. **Keeping a chunk tail buffer and double-counting** a match already emitted in the prior chunk.
15. **Storing every position when only the count is requested**, wasting memory.
16. **Using `String.indexOf` and claiming O(n+m)** without verifying actual algorithmic complexity.
17. **Applying greedy earliest-start to multiple variable-length patterns**, where the optimality proof fails.
18. **Confusing “maximum non-overlapping count” with “number of disjoint subsets”**, solving the wrong problem.
19. **Skipping empty `T` or `m>n`** in tests.
20. **Omitting patterns with strong self-overlap** like `"aaa"`, `"aba"`, `"abab"`.
21. **Counting a KMP match without updating `j`**, causing `pattern.charAt(m)` out-of-bounds on the next character.
22. **Mismatched index units between KMP and the caller** (0-based vs. 1-based, UTF-16 vs. code point).
23. **Failing to assert `nonOverlap <= overlap`** during debugging.
24. **Confusing loop step count with match count**, especially when zero matches occur.
25. **Failing to test 1-character patterns**, where both modes must agree.

## 16. Verification with an Independent Oracle

For non-empty `P` and small `T`, an oracle independent of KMP **scans every starting position**:

~~~text
all = []
for i from 0 to n-m:
    if T[i,i+m) equals P:
        all.add(i)
~~~

`all` is the overlapping list. For non-overlapping, filter `all` greedily in ascending order:

~~~text
chosen = []
nextAllowed = 0
for i in all:
    if i >= nextAllowed:
        chosen.add(i)
        nextAllowed = i + m
~~~

Compare the **entire position list**, not just counts, because two buggy implementations can accidentally return the same count at wrong offsets.

### DP Oracle for Maximum Non-Overlapping Count

On small inputs, let `dp[i]` be the maximum non-overlapping matches starting at or after index `i`. Two choices:

- Skip `i`: `dp[i+1]`.
- If a match starts at `i`: take it and add `1+dp[i+m]`.

Thus:

\[
\boxed{
dp[i]=\max\left(dp[i+1],
\ 1+dp[i+m]\ \text{if match at }i\right).
}
\]

For `i>n−m`, `dp[i]=0`. Compare KMP's non-overlapping count against `dp[0]` to verify the greedy rule via an **independent** mechanism.

### Recommended Test Cases

| `T` | `P` | Overlapping Positions | Non-Overlapping Positions |
|---|---|---|---|
| `aaaaa` | `aaa` | `0,1,2` | `0` |
| `banana` | `ana` | `1,3` | `1` |
| `abababa` | `aba` | `0,2,4` | `0,4` |
| `aaaaaa` | `aa` | `0,1,2,3,4` | `0,2,4` |
| `abc` | `d` | none | none |
| `a` | `aa` | none | none |
| `aaaa` | `a` | `0,1,2,3` | `0,1,2,3` |
| `😀😀😀` | `😀😀` | UTF-16: `0,2` | UTF-16: `0` |

Randomly generate `T,P` over a small alphabet and cross-check **KMP**, **brute-force scan**, **`String.indexOf`**, and **optimal non-overlapping DP**. For streaming, split the same `T` at varying chunk boundaries and verify results match full-string processing.

## 17. Practice Exercises

**Exercise 1.** For `T="aaaaa"`, `P="aaa"`, how many occurrences exist if overlaps are allowed?

*Answer:* **3**, at positions `0,1,2`.

**Exercise 2.** On the same data without overlaps, what is the maximum count?

*Answer:* **1**.

**Exercise 3.** `T="abababa"`, `P="aba"`: what is the non-overlapping list?

*Answer:* **`[0,4]`**; the match at `2` intersects the match at `0`.

**Exercise 4.** `T="banana"`, `P="ana"`: why can't both matches be selected together?

*Answer:* Slices `[1,4)` and `[3,6)` intersect at index `3`.

**Exercise 5.** `T="aaaaaa"`, `P="aa"`: counts under both modes?

*Answer:* **5** overlapping, **3** non-overlapping.

**Exercise 6.** An `indexOf` match starts at `7`, `m=4`. Where should the next search begin?

*Answer:* **8** if overlapping is allowed; **11** if not.

**Exercise 7.** For `P="aaa"`, what is the prefix function?

*Answer:* **`[0,1,2]`**.

**Exercise 8.** How does overlapping KMP update `j` after a full match?

*Answer:* **`j=pi[m-1]`**.

**Exercise 9.** How does non-overlapping KMP update `j` after a full match?

*Answer:* **`j=0`**.

**Exercise 10.** If `m=1`, can the two counts ever differ?

*Answer:* **No**, because matches at distinct indices cannot share a single character unit.

**Exercise 11.** With `n=10,m=3`, what is the maximum possible overlap count?

*Answer:* **`n−m+1=8`**.

**Exercise 12.** With `n=10,m=3`, what is the upper bound on non-overlapping count?

*Answer:* **`floor(10/3)=3`**.

**Exercise 13.** If `pi[m−1]=0`, can `P` overlap with itself?

*Answer:* **No**; any overlap would form a positive border of the whole pattern, contradicting `pi[m−1]=0`.

**Exercise 14.** How are empty patterns handled in the program?

*Answer:* Rejected via `IllegalArgumentException`; counting empty boundaries requires a different specification.

**Exercise 15.** `T="a😀😀"`, `P="😀"`: what positions does Java return?

*Answer:* UTF-16 offsets **`[1,3]`**.

**Exercise 16.** If `T` arrives as three chunks `"ab"`, `"aba"`, `"ba"`, can each chunk be counted separately and summed?

*Answer:* **No**; matches can cross chunk boundaries, so KMP state must be retained.

**Exercise 17.** What is KMP's complexity for `T` of length `n` and `P` of length `m`?

*Answer:* **O(n+m)** time, `O(m)` space for `pi` when counting only.

**Exercise 18.** Is counting **subsets** of disjoint matches the same as the non-overlapping count?

*Answer:* **No**. Non-overlapping count is the maximum number of disjoint matches; subset counting is a combinatorial/DP counting problem.

**Exercise 19.** With multiple patterns of varying lengths, to select as many disjoint slices as possible, should we always pick the earliest start?

*Answer:* **No**. For variable-length interval scheduling, pick the interval with the **earliest finish**, not the earliest start.

**Exercise 20.** How can non-overlapping KMP results be verified independently?

*Answer:* Collect all matches via brute force, select greedily on that list, and optionally verify the count against `dp[i]`.

**Summary:** An occurrence of non-empty pattern `P` at `i` occupies **`[i,i+m)`**. For **overlapping** counting, include all matches; for **non-overlapping**, pick disjoint intervals, where for **one fixed pattern**, greedily choosing the earliest match maximizes the count. With `String.indexOf`, after matching at `i`, resume at **`i+1`** or **`i+m`**. With KMP, once `j==m`, set **`j=pi[m-1]` for overlapping** or **`j=0` for non-overlapping**. Both KMP modes run in **O(n+m)**. Always specify empty-pattern policy, UTF-16 index units, chunk-continuation rules, and distinguish **maximum occurrence count** from **subset counting**.
