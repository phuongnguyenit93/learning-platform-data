# Direct Matching and High-Comparison Scenarios

**Direct string matching (naive / brute-force string matching)** is the method of finding a pattern `P` in a text `T` by **trying every possible starting position**, then comparing the pattern's characters in order until encountering a mismatch or matching the entire pattern. This approach is concise, easy to verify, and well suited as a baseline algorithm for understanding KMP, the Z-algorithm, or Boyer–Moore's position-skipping techniques. However, if the text and pattern share **many identical prefixes before a mismatch**, it can perform **a large number of repeated comparisons**.

This lesson belongs to the **String Searching** group of Computer Science Algorithms. We will clarify the definition of a comparison and an alignment position, algorithms to find the **first** and **all** occurrences, **overlapping** matches, an exact formula counting inspected characters, inputs achieving the worst-case bound, distinguishing upper bounds from actual cost, correctness proofs, time/space analysis, Java 17 and Unicode notes, and an independent verification program covering hundreds of inputs.

## 1. Pattern-Searching Problem Specification

Given two strings:

- **Text** `T` of length `n`.
- **Pattern** `P` of length `m`.
- Indexing starts at **0**.

We want to find an index `s` such that the entire pattern matches the text segment starting there:

`T[s + j] == P[j]` for all `j = 0, 1, …, m−1`.

A valid occurrence has start index `s` satisfying:

`0 ≤ s ≤ n−m`.

For `m>0` and `m≤n`, the number of **candidate alignment positions** is:

`q = n−m+1`.

In this lesson, **one character comparison** is one check by the algorithm of whether two character units `T[s+j]` and `P[j]` are equal. Counting **actual comparisons** differs from counting positions tried, loop iterations, or wall-clock time.

### Find First or Find All?

Two closely related tasks whose costs can differ dramatically:

1. **Find first:** returns the smallest starting index of an occurrence, or `-1` if none exists. Can **stop immediately** upon finding a complete match.
2. **Find all:** returns all matching start positions, in ascending order. Must continue checking remaining positions even after finding the first match.

Example:

~~~text
T = "bananana"
P = "ana"

Matching segments start at: 1, 3, 5
Find first: 1
Find all:   [1, 3, 5]
~~~

Occurrences can **overlap** one another. When finding all occurrences, you must not jump forward by `m` positions after a match unless the specification asks for **non-overlapping occurrences only**.

### Empty-Pattern Convention

A clear contract is needed because `P=""` contains no characters to compare. In this lesson and the Java program:

- The empty pattern matches at **every boundary** of the string, i.e., positions `0,1,…,n` (`n+1` positions total).
- `findFirst(T,"") = 0`.
- The number of **character comparisons** for both variants is **0**.

For example `T="abc"`, `P=""` ⇒ `findAll=[0,1,2,3]`, 0 character comparisons. If `T=""` and `P=""`, the result set is `[0]`. This is a **documented convention**, not universally true for all search systems. In another application, an empty pattern might be considered invalid input; in that case validate and report an error immediately.

### When the Pattern Is Longer Than the Text

When `m>n`, there are not enough consecutive characters to hold the pattern. Thus `findAll=[]`, `findFirst=-1`, and **0 character comparisons** if lengths are checked before the loop.

For a non-empty pattern of the exact same length as the text (`m=n`), there is only **one** alignment `s=0`; it does not necessarily require comparing all `m` characters since it can mismatch at the very first character.

## 2. The Direct Matching Algorithm

Idea: place pattern `P` beneath text `T` at each position `s=0,1,...,n−m`; compare from left to right.

~~~text
T = a b c a b c a
P =     a b c

At s=0: compare a with a, then b with b, then c with c → match.
At s=1: compare b with a → immediate mismatch, stop checking s=1.
At s=2: compare c with a → immediate mismatch.
At s=3: compare a,b,c with a,b,c → match.
...
~~~

### Pseudocode for Finding All Positions

~~~text
DIRECT_MATCH_ALL(T, P):
    n = length(T)
    m = length(P)
    result = empty list

    IF m == 0:
        RETURN [0, 1, ..., n]
    IF m > n:
        RETURN []

    FOR shift = 0 TO n-m:
        j = 0
        WHILE j < m:
            IF T[shift+j] != P[j]:
                BREAK
            j = j+1

        IF j == m:
            APPEND shift TO result

    RETURN result
~~~

Because `shift` increments by **exactly 1** each iteration, the algorithm never misses overlapping matches. It creates no new substring copies; it only reads characters at two indices.

### Pseudocode for Finding the First Position

~~~text
DIRECT_MATCH_FIRST(T, P):
    n = length(T)
    m = length(P)

    IF m == 0: RETURN 0
    IF m > n:  RETURN -1

    FOR shift = 0 TO n-m:
        j = 0
        WHILE j < m AND T[shift+j] == P[j]:
            j = j+1
        IF j == m:
            RETURN shift

    RETURN -1
~~~

Important difference: `findFirst` returns **immediately** at the first matching position, whereas `findAll` must continue through subsequent positions.

### Pseudocode for Counting Comparisons

If statistics are needed, increment the counter immediately before each character comparison:

~~~text
comparisons = 0
FOR shift = 0 TO n-m:
    j = 0
    WHILE j < m:
        comparisons += 1
        IF T[shift+j] != P[j]:
            BREAK
        j += 1
    IF j == m:
        REPORT_MATCH(shift)
~~~

**Do not increment the comparison counter** when checking the loop condition `j<m`, incrementing `shift`, appending to the result list, or iterating the outer for loop. Those are other algorithmic operations, not `T[shift+j] == P[j]`. To measure total real-world runtime, that overhead must also be considered; tables in this lesson count **character comparisons** only.

## 3. How Many Comparisons Does One Alignment Cost?

At position `s`, consider the longest common prefix of the pattern and the text segment starting at `s`. Let `L_s` be the number of matching leading characters (at most `m`).

- If `L_s=m`, the pattern matches completely; **m** characters were compared.
- If `L_s<m`, characters `0..L_s−1` match, and the character at `L_s` **differs**; **L_s+1** comparisons are needed to detect the mismatch.

Compactly:

`C_s = min(m, L_s+1)`.

The total number of comparisons for `findAll` when `1≤m≤n` is:

`C_all = Σ_{s=0}^{n−m} C_s`.

Since `1≤C_s≤m`, we have:

`n−m+1 ≤ C_all ≤ m(n−m+1)`.

These are the **bounds on character comparisons**. For an empty pattern, the special rule in Section 1 gives `C_all=0`; do not plug `m=0` into the formula and conclude comparisons are performed.

### When Does Early Stopping Help?

If `P[0]` differs from `T[s]` at every position `s`, then **each position costs only 1** comparison. If most alignments fail at the second character, the cost is near `2q` instead of `mq`.

Conversely, if many alignments share a prefix of length `m−1` with the pattern and fail only at the last character, every position costs all **m** comparisons, even when there are **zero matches**.

## 4. Worst Case: Lots of Repeated Characters

The clearest intuitive example:

~~~text
T = "aaaaaaaa"    n=8
P = "aaab"        m=4
q = n-m+1 = 5
~~~

Trying each position:

| shift | Text slice of length 4 | Comparison 1 | 2 | 3 | 4 | Outcome |
| ---: | --- | --- | --- | --- | --- | --- |
| 0 | `aaaa` | a=a | a=a | a=a | a≠b | Mismatch at j=3 |
| 1 | `aaaa` | a=a | a=a | a=a | a≠b | Mismatch at j=3 |
| 2 | `aaaa` | a=a | a=a | a=a | a≠b | Mismatch at j=3 |
| 3 | `aaaa` | a=a | a=a | a=a | a≠b | Mismatch at j=3 |
| 4 | `aaaa` | a=a | a=a | a=a | a≠b | Mismatch at j=3 |

Total:

`C_all = 5 × 4 = 20` comparisons.

`findAll=[]` and `findFirst=-1` because the pattern ends with `b` while the text has no `b`. Both methods still must inspect **every position** and **up to the final character**.

### Generalization

Take `T = a^n` (`n` copies of `a`) and `P = a^(m−1)b` with `b≠a`, `1≤m≤n` (specifically for `m=1`, the pattern is `b`).

Every alignment has `m−1` matching `a` characters before comparing the final `a` against `b` and failing. Therefore:

`C_all = C_first = m(n−m+1)`.

**This is the exact worst case** of direct matching for given `n` and `m`, not merely an O(nm) upper bound.

A large example to feel the weight: with `n=2 000 000`, `m=2 000`, the number of alignments is `1 998 001`, which can require:

`1 998 001 × 2 000 = 3 996 002 000` character comparisons.

This number exceeds the range of a signed 32-bit `int` in Java, so counters should use **`long`**. Note that this is a **formula-based comparison count**, not actual elapsed milliseconds.

### Why Do Repeated Strings Hurt?

Nearby positions reuse most of the same text region. Direct matching **retains no knowledge** that “a prefix already matched” to exploit at the next shift. Thus, on a repeated text `aaaaaaaa...`, each shift by 1 restarts comparisons from the beginning of the pattern.

Algorithms such as **KMP** pre-analyze prefix/suffix structure to avoid re-comparing already known segments; that is the motivation for linear-time algorithms, not a reason to change the definition of direct matching.

## 5. Many Matches Can Also Reach Maximum Cost

Maximum cost **does not require failure**.

~~~text
T = "aaaaaaaa"  n=8
P = "aaaa"      m=4
~~~

There are 5 matches at `[0,1,2,3,4]`. Because all 4 characters must be confirmed at each position, `findAll` uses:

`5 × 4 = 20` comparisons.

However, `findFirst` finds a match immediately at `s=0`, needing only **4** comparisons before stopping.

This is a counterexample to the misconception that “having many occurrences makes direct matching fast.” For **`findAll`**, complete matches still require comparing the entire pattern at every matching position.

### Overlapping Matches

~~~text
T = "ababa"
P = "aba"

Match s=0: T[0..2] = "aba"
Match s=2: T[2..4] = "aba"

Find all = [0,2]
~~~

If after matching at `s=0` the algorithm jumped to `s=3`, it would **miss position 2**. For finding all occurrences, direct matching advances `shift` by 1 even after a match.

**Distinguishing the problem:** if the specification asks for **non-overlapping** occurrences, a selection policy is needed, such as “take the leftmost match and jump past `m` characters.” That is a different output requirement; do not apply it accidentally when all positions are needed.

## 6. Almost-Matching Many Times Before Succeeding Late

Consider:

~~~text
T = "aaaaaab"    n=7
P = "aaab"       m=4
~~~

There are 4 start positions `s=0..3`. At the first three positions, `a,a,a` all match and only the last character differs; at `s=3`, the entire `aaab` matches.

| s | Comparisons | Outcome |
| ---: | ---: | --- |
| 0 | 4 | Mismatch at last char |
| 1 | 4 | Mismatch at last char |
| 2 | 4 | Mismatch at last char |
| 3 | 4 | Match |

Thus:

`findAll=[3], C_all=16`.

`findFirst=3, C_first=16`.

Even when **a match eventually occurs**, `findFirst` can still spend nearly the worst-case number of comparisons if the first match lies at the end of the search range after many late prefix failures.

## 7. Pattern Structures That Cause Redundant Comparisons

It is not only `aaaa...` that consumes time.

### 7.1. Long Repeated Prefix

A pattern with a very long prefix matching many text segments, such as `"aaa...aaab"` on text `"aaa...aaaa"`, causes mismatches at the end of the pattern across a long run of shifts.

### 7.2. Short Period

Text `"abababab"` and pattern `"abab"` have matches at `[0,2,4]`. Even shifts compare all 4 characters; odd shifts typically fail immediately:

~~~text
shift 0: 4 comparisons, match
shift 1: 1 comparison, mismatch
shift 2: 4 comparisons, match
shift 3: 1 comparison, mismatch
shift 4: 4 comparisons, match
Total: 14 comparisons
~~~

Periodic patterns create many **overlapping prefixes and suffixes**, which form the basis of the border/prefix-function concept in KMP.

### 7.3. Common Prefix with No Match

If a pattern starts with a segment very common in the text but ends with a rare or absent character, the match count can be 0 while the comparison count is very large.

### 7.4. Identical Text and Pattern

When `n=m` and `T=P`, there is only one shift and it costs `m` comparisons; do not call this Θ(nm) in the sense of two independent parameters, because `q=1`. The tighter formula `m(n−m+1)` prevents ambiguous interpretations.

### 7.5. Very Short Pattern

For `m=1` and `n≥1`, every shift takes **one** comparison: `C_all=n`. Even if the character appears everywhere, **quadratic behavior cannot occur** for a length-1 pattern.

## 8. Time and Space Complexity

For `1≤m≤n`, the algorithm examines `q=n−m+1` positions. Each position takes at most `m` comparisons:

`T_all(n,m)=O(m(n−m+1))`.

Common simplified bound:

`O(nm)`.

In the worst-case input constructed in Section 4, every position uses `m` comparisons, so:

`T_all(n,m)=Θ(m(n−m+1))` in the **worst case for those `n,m`**.

### Best Case

For **`findAll`** with a non-empty pattern, `n≥m`:

- Every shift performs at least one comparison.
- If the first character mismatches at every shift (and `m≥2` or the pattern never occurs), exactly `q` comparisons are done.
- Hence the minimum character cost is `q`; scan loop time is at least Θ(q).

For **`findFirst`**, if it matches immediately at `shift 0`, it needs **m** comparisons to confirm the full pattern; but if there is no match and every shift fails at the first character, the character cost is `q`. Therefore, **there is no single standard statement “best case = O(m)” for all inputs of size `n,m`** without specifying whether best case includes non-matching inputs or requires a match. The safest analysis expresses cost in terms of **first-match position and common prefix length at each shift**.

**If `m>n`**, character comparisons equal 0 after the length check. **If `m=0`**, the convention returns `n+1` positions and needs no character comparisons.

### Space

- **Find first:** can use O(1) auxiliary space (indices `shift,j` and counter), excluding the two input strings.
- **Find all:** uses O(k) space to store `k` found positions, aside from O(1) variables; for an empty pattern or a pattern matching at every shift, `k` can be Θ(n).
- If you **stream each position directly** via a callback instead of storing a list, auxiliary space can remain O(1), depending on the output API.

### When Is the Count Θ(nm)?

When `m` is roughly a fixed fraction of `n`, e.g., `m≈n/2`, we have `m(n−m+1)=Θ(n²)` on worst-case inputs. When `m` is a small constant, maximum comparisons are only Θ(n). When `m=n`, there is only one shift and maximum cost is Θ(n). Saying **O(nm)** is true as a coarse upper bound, though it hides the dependence on the shift count.

## 9. Proving Direct Matching Is Correct

We prove correctness for the `findAll` variant with `1≤m≤n`.

### Loop Invariant at Shift `s`

Before checking index `j`, the pattern characters at positions `0..j−1` have been verified to match the corresponding text slice:

`P[k] = T[s+k]` for all `0≤k<j`.

- Initially `j=0`, which holds trivially because no characters have been checked yet.
- If character `j` matches, `j` is incremented by 1 and the invariant continues to hold.
- If character `j` differs, the slice `T[s..s+m−1]` **cannot** equal `P`; skipping this shift is safe.
- If `j=m`, all `m` characters are equal, so `s` is indeed an occurrence position.

### No Missed Matches and No False Positives

The outer loop inspects **every shift from `0` to `n−m`**, skipping none. Any valid match must start within that index range and will be fully verified by the inner loop. Conversely, a position is added to the result only when all `m` characters match.

Thus the output contains **all and only** matching positions, in ascending order, each exactly once.

For `findFirst`, the outer loop likewise checks shifts in ascending order and returns the first complete match; hence the result is the smallest matching index. When no position matches, it returns `-1`.

The `m=0` and `m>n` cases are handled outside the checking loop so they cause no out-of-bounds access and follow the published convention.

## 10. Distinguishing Algorithmic Cost from Actual Runtime

**Character comparison count** is a reproducible theoretical metric useful for identifying worst-case inputs. It is **not** equal to nanoseconds or machine instructions:

- A `char` comparison on two strings can involve memory reads and bounds checks.
- The JVM has JIT compilation, loop optimizations, GC, and internal `String` representations; timing results vary by version, machine, and OS.
- CPU caches and data locality also affect runtime.
- Java's standard `String.indexOf` has a contract to return the correct index, but **you should not assume it always uses naive or KMP**, because internal implementation details can change.

Fair benchmarking requires warm-up, controlled inputs, excluding I/O from the timed section, and a tool like JMH for rigorous measurements. In this lesson, we **do not measure time with `System.nanoTime()` and call it proof of complexity**; we count the exact comparisons performed by the algorithm.

## 11. Java 17 and Unicode: What Unit Is a “Character”?

In Java, `String.length()` is the **number of UTF-16 code units**, not necessarily the number of user-perceived characters.

- `String.charAt(i)` returns one **UTF-16 `char`** at index `i`.
- Many characters outside the Basic Multilingual Plane, such as an emoji, are represented by **two `char`s** (a surrogate pair).
- Consequently, the indices returned by a `charAt`-based algorithm match Java's `String.indexOf` indices, **not code-point or grapheme-cluster indices**.

Example:

~~~text
T = "A🙂B🙂"
P = "🙂"

T.length() = 6 UTF-16 units
T.codePointCount(0, T.length()) = 4 code points
Matches in UTF-16 indices: [1, 4]
Corresponding code-point positions: [1, 3]
~~~

The match at offset 4 is **correct under Java's String API**, even though someone counting “visible characters” might call the second emoji position 3 (0-based by code point). If an API requires code-point positions, convert indices or iterate via `codePoints()`; if it requires **grapheme clusters** (display characters with combining marks or multi-code-point emoji), a dedicated segmentation mechanism is required.

### Unicode Normalization

Two visually identical strings can have different code sequences:

- `"é"` as a single code point U+00E9.
- `"e\u0301"` as letter e plus combining acute accent U+0301.

Raw `charAt` matching **does not treat them as equal**. If a problem requires equivalence under Unicode canonical forms, consider `java.text.Normalizer` with NFC/NFD before searching. However, normalization can change **unit counts and positions**, so you cannot blindly return normalized-string indices as **original-string** indices when the API asks for original offsets.

Likewise, by default this is **case-sensitive**, exact per-UTF-16-unit matching. Locale-aware lowercasing or Unicode case folding needs its own specification; do not alter text/pattern silently inside the basic algorithm.

## 12. Standalone Java 17+ Program with Exact Comparison Counting

The program below provides:

1. `findAll`: scans all shifts, returning `List<Integer>` and a `long` comparison count.
2. `findFirst`: stops at the first occurrence, returning its index and its own comparison count.
3. `trace`: prints each shift, comparisons performed, and mismatch position or MATCH.
4. `referenceAll`: uses `String.indexOf` as an **independent match-position oracle**, incrementing `fromIndex` by **1** so overlapping matches are not missed.
5. `oracleComparisonCount` and `oracleFirstComparisons`: use `String.regionMatches` on **prefixes of increasing length** to verify character comparison counts at every shift without reusing the solver's `charAt` loop.
6. `checkCase`: compares results and counters against the oracle, and verifies the exact bound `q≤C≤qm` where applicable.
7. `randomCrossCheck`: tests **400 random ASCII string pairs** with a fixed seed, including empty text/pattern and `m>n`.
8. A fixed suite covering late-failing near-matches, all-position matches, periodic repeats, empty patterns, longer patterns, case-sensitive matching, and UTF-16 indices.

**Create file `DirectStringMatchingDemo.java`** and run on JDK 17+:

~~~java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class DirectStringMatchingDemo {
    record AllResult(List<Integer> positions, long comparisons) {}
    record FirstResult(int index, long comparisons) {}

    static AllResult findAll(String text, String pattern) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int n = text.length();
        int m = pattern.length();
        List<Integer> positions = new ArrayList<>();

        if (m == 0) {
            for (int i = 0; i <= n; i++) {
                positions.add(i);
            }
            return new AllResult(List.copyOf(positions), 0L);
        }
        if (m > n) {
            return new AllResult(List.of(), 0L);
        }

        long comparisons = 0L;
        for (int shift = 0; shift <= n - m; shift++) {
            int j = 0;
            while (j < m) {
                comparisons++;
                if (text.charAt(shift + j) != pattern.charAt(j)) {
                    break;
                }
                j++;
            }
            if (j == m) {
                positions.add(shift);
            }
        }
        return new AllResult(List.copyOf(positions), comparisons);
    }

    static FirstResult findFirst(String text, String pattern) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int n = text.length();
        int m = pattern.length();
        if (m == 0) {
            return new FirstResult(0, 0L);
        }
        if (m > n) {
            return new FirstResult(-1, 0L);
        }

        long comparisons = 0L;
        for (int shift = 0; shift <= n - m; shift++) {
            int j = 0;
            while (j < m) {
                comparisons++;
                if (text.charAt(shift + j) != pattern.charAt(j)) {
                    break;
                }
                j++;
            }
            if (j == m) {
                return new FirstResult(shift, comparisons);
            }
        }
        return new FirstResult(-1, comparisons);
    }

    static void trace(String text, String pattern) {
        if (pattern.isEmpty() || pattern.length() > text.length()) {
            throw new IllegalArgumentException(
                    "trace requires 1 <= m <= n");
        }
        int m = pattern.length();
        for (int shift = 0;
                shift <= text.length() - m; shift++) {
            int j = 0;
            long compared = 0L;
            while (j < m) {
                compared++;
                if (text.charAt(shift + j) != pattern.charAt(j)) {
                    break;
                }
                j++;
            }
            String outcome = j == m
                    ? "MATCH" : "mismatchAt=" + j;
            System.out.println("shift=" + shift
                    + " compared=" + compared + " " + outcome);
        }
    }

    // Reference for offsets: String.indexOf, with fromIndex+1
    // to retain overlapping matches.
    static List<Integer> referenceAll(
            String text, String pattern) {
        List<Integer> answer = new ArrayList<>();
        if (pattern.isEmpty()) {
            for (int i = 0; i <= text.length(); i++) {
                answer.add(i);
            }
            return answer;
        }

        int start = 0;
        while (start <= text.length() - pattern.length()) {
            int found = text.indexOf(pattern, start);
            if (found < 0) break;
            answer.add(found);
            start = found + 1;
        }
        return answer;
    }

    // Separate oracle for comparison counts:
    // regionMatches checks increasingly long prefixes.
    // This is only for small TEST inputs, not production.
    static long oracleComparisonCount(
            String text, String pattern) {
        int n = text.length(), m = pattern.length();
        if (m == 0 || m > n) return 0L;

        long count = 0L;
        for (int shift = 0; shift <= n - m; shift++) {
            for (int width = 1; width <= m; width++) {
                count++;
                if (!text.regionMatches(
                        shift, pattern, 0, width)) {
                    break;
                }
            }
        }
        return count;
    }

    static long oracleFirstComparisons(
            String text, String pattern) {
        int n = text.length(), m = pattern.length();
        if (m == 0 || m > n) return 0L;

        long count = 0L;
        for (int shift = 0; shift <= n - m; shift++) {
            for (int width = 1; width <= m; width++) {
                count++;
                if (!text.regionMatches(
                        shift, pattern, 0, width)) {
                    break;
                }
                if (width == m) {
                    return count;
                }
            }
        }
        return count;
    }

    static void checkCase(String text, String pattern) {
        AllResult all = findAll(text, pattern);
        FirstResult first = findFirst(text, pattern);
        List<Integer> expected = referenceAll(text, pattern);
        int expectedFirst = text.indexOf(pattern);

        if (!all.positions().equals(expected)
                || first.index() != expectedFirst
                || all.comparisons() !=
                        oracleComparisonCount(text, pattern)
                || first.comparisons() !=
                        oracleFirstComparisons(text, pattern)
                || first.comparisons() > all.comparisons()) {
            throw new AssertionError("Matching/oracle mismatch");
        }

        int n = text.length(), m = pattern.length();
        if (m > 0 && m <= n) {
            long shifts = (long) n - m + 1L;
            if (all.comparisons() < shifts
                    || all.comparisons() > shifts * m) {
                throw new AssertionError("Comparison bound");
            }
        } else if (all.comparisons() != 0
                || first.comparisons() != 0) {
            throw new AssertionError("Boundary comparison count");
        }
    }

    static String randomString(Random random, int length) {
        String alphabet = "abc";
        StringBuilder answer = new StringBuilder(length);
        for (int i = 0; i < length; i++) {
            answer.append(alphabet.charAt(
                    random.nextInt(alphabet.length())));
        }
        return answer.toString();
    }

    static void randomCrossCheck() {
        Random random = new Random(2026L);
        for (int test = 0; test < 400; test++) {
            int n = random.nextInt(24);
            int m = random.nextInt(10);
            String text = randomString(random, n);
            String pattern = randomString(random, m);
            checkCase(text, pattern);
        }
        System.out.println("randomCrossCheck=PASS (400 cases)");
    }

    static void show(String name, String text, String pattern) {
        checkCase(text, pattern);
        AllResult all = findAll(text, pattern);
        FirstResult first = findFirst(text, pattern);

        System.out.println(name
                + " positions=" + all.positions()
                + " comparisons=" + all.comparisons()
                + " first=" + first.index()
                + " firstComparisons=" + first.comparisons());
    }

    public static void main(String[] args) {
        show("nearMiss", "aaaaaaaa", "aaab");
        show("allOverlaps", "aaaaaaaa", "aaaa");
        show("bananana", "bananana", "ana");
        show("earlyAndLate", "aaaaaab", "aaab");
        show("alternating", "abababab", "abab");
        show("noFirstChar", "xyzxyz", "abc");
        show("longerPattern", "abc", "abcd");
        show("emptyPattern", "abc", "");
        show("emptyBoth", "", "");
        show("emptyText", "", "a");
        show("unicode", "A🙂B🙂", "🙂");
        show("caseSensitive", "AbCabc", "abc");
        show("oneChar", "aaaa", "a");

        System.out.println("trace=earlyAndLate");
        trace("aaaaaab", "aaab");

        String unicode = "A🙂B🙂";
        System.out.println("utf16Length=" + unicode.length()
                + " codePoints=" + unicode.codePointCount(
                        0, unicode.length()));

        String composed = "\u00E9";
        String decomposed = "e\u0301";
        boolean rawEqual = composed.equals(decomposed);
        boolean nfcEqual = Normalizer.normalize(
                composed, Normalizer.Form.NFC).equals(
                Normalizer.normalize(
                        decomposed, Normalizer.Form.NFC));
        System.out.println("normalization rawEqual=" + rawEqual
                + " nfcEqual=" + nfcEqual);

        if (findAll("aaaaaaaa", "aaab").comparisons() != 20
                || findAll("aaaaaaaa", "aaaa")
                        .comparisons() != 20
                || findFirst("aaaaaaaa", "aaaa")
                        .comparisons() != 4) {
            throw new AssertionError("Worst-case/count sanity");
        }

        randomCrossCheck();
    }
}
~~~

### Compile and Run

~~~bash
javac DirectStringMatchingDemo.java
java DirectStringMatchingDemo
~~~

**Exact expected output**, with lists formatted using Java's default format:

~~~text
nearMiss positions=[] comparisons=20 first=-1 firstComparisons=20
allOverlaps positions=[0, 1, 2, 3, 4] comparisons=20 first=0 firstComparisons=4
bananana positions=[1, 3, 5] comparisons=12 first=1 firstComparisons=4
earlyAndLate positions=[3] comparisons=16 first=3 firstComparisons=16
alternating positions=[0, 2, 4] comparisons=14 first=0 firstComparisons=4
noFirstChar positions=[] comparisons=4 first=-1 firstComparisons=4
longerPattern positions=[] comparisons=0 first=-1 firstComparisons=0
emptyPattern positions=[0, 1, 2, 3] comparisons=0 first=0 firstComparisons=0
emptyBoth positions=[0] comparisons=0 first=0 firstComparisons=0
emptyText positions=[] comparisons=0 first=-1 firstComparisons=0
unicode positions=[1, 4] comparisons=7 first=1 firstComparisons=3
caseSensitive positions=[3] comparisons=6 first=3 firstComparisons=6
oneChar positions=[0, 1, 2, 3] comparisons=4 first=0 firstComparisons=1
trace=earlyAndLate
shift=0 compared=4 mismatchAt=3
shift=1 compared=4 mismatchAt=3
shift=2 compared=4 mismatchAt=3
shift=3 compared=4 MATCH
utf16Length=6 codePoints=4
normalization rawEqual=false nfcEqual=true
randomCrossCheck=PASS (400 cases)
~~~

### Explaining Notable Results

**nearMiss:** pattern `aaab` repeatedly matches three `a` characters and mismatches on the last letter across all 5 shifts. No match, yet **20** comparisons.

**allOverlaps:** pattern `aaaa` matches at 5 overlapping positions. `findAll` takes 20, while `findFirst` takes only 4 by stopping after the first match.

**bananana:** positions `[1,3,5]` overlap; the program returns all of them instead of jumping past `m` characters after each match.

**earlyAndLate:** the first match is at shift 3 and all 3 prior positions mismatch late, so `findFirst` still costs 16 comparisons.

**alternating:** three even shifts match, two odd shifts fail immediately; total `4+1+4+1+4=14`.

**noFirstChar:** at every shift, `T[s]` differs from `P[0]`, taking only 4 comparisons — far cheaper than the upper bound `4×3=12`.

**longerPattern:** `m>n`, no valid shift, 0 comparisons. **emptyPattern** and **emptyBoth** illustrate empty patterns matching at boundaries, still with 0 character comparisons. **emptyText** with a non-empty pattern returns `-1`.

**unicode:** emoji occupies 2 `char`s in UTF-16, so match offsets are 1 and 4, differing from code-point counts. **normalization** shows visually identical strings need not be equal before normalization.

**randomCrossCheck:** uses **400 small random inputs** with text length 0 to 23, pattern length 0 to 9, alphabet `abc`, seed `2026`. Each case checks positions against `String.indexOf` and checks **comparison counts** against `String.regionMatches` over prefixes, independent of the main algorithm's `charAt` loop. If any check fails, the program throws `AssertionError`; the PASS line prints only when every check succeeds.

### Why Is an Independent Comparison-Count Oracle Useful?

If you only check match positions, code can return the **right** positions while reporting wrong comparison counts due to:

- Failing to count the final comparison that caused a mismatch.
- Incrementing the counter after breaking out of the loop.
- Counting loop condition checks `j<m` instead of character comparisons.
- Miscounting checks for an empty pattern.

The `regionMatches` oracle checks **prefixes of lengths 1,2,...**; the first prefix that fails to match reveals the exact number of characters that needed to be inspected at that shift. Because it uses a different API than per-character `charAt`, it detects counting bugs independently of checking `indexOf` positions.

**Limitation:** the oracle checking growing prefixes repeatedly can be very slow on long strings because it rechecks prefixes multiple times. It belongs **only in small-string demo/test code**, not as a production replacement.

## 13. Especially with Multi-Query Workloads

If you need to find **one pattern** in **one short text**, direct matching can be a sensible choice: simple to implement, minimal state, no preprocessing.

If you need to search **many patterns** in the same text, or the same pattern across **many texts**, repeated comparisons can become significant. Some options:

| Problem | Approach | Notes |
| --- | --- | --- |
| Single pattern, small data, simple logic needed | Direct matching | Can cost `m(n−m+1)` comparisons |
| Single pattern, linear guarantee wanted | KMP or Z-algorithm | Typically `O(n+m)` time in the character model |
| Practical data with convenient API | `String.indexOf` or `String.contains` | Guarantees *semantics*, do not guess internal algorithm |
| Simultaneous multi-pattern search | Aho–Corasick | Trie/automaton structure over pattern set |
| Hash-based search across many windows | Rabin–Karp | Must verify matches to avoid collisions if exactness is required |
| Pattern search able to skip many positions | Boyer–Moore and variants | Performance depends on alphabet/pattern, guarantees vary by variant |

**Do not treat the table as advice to switch algorithms in all situations.** The best algorithm depends on query count, data size, performance predictability, alphabet, and Unicode/normalization requirements.

### On What Principle Does KMP Avoid Repeated Comparisons?

KMP builds a **prefix function / LPS** for the pattern: after matching `j` characters and hitting a mismatch, it uses information about **prefixes that are also suffixes** to determine what part is already known to match. It does not need to shift to `shift+1` and restart completely from `j=0` like naive matching.

For example, on a text of many `a`s and a pattern ending in `b`, naive re-compares almost the entire pattern at every shift; KMP maintains the matching prefix length state and achieves linear time in `n+m`.

**Note:** KMP improves complexity only when preprocessing and state transitions are implemented properly; adding an LPS array while still restarting from scratch at every shift **does not automatically** make a program linear.

## 14. Common Mistakes

1. **Looping up to `s<n−m`** instead of `s≤n−m`, missing the final valid position.
2. **Not checking `m>n`** before reading `T[s+j]`, risking out-of-bounds access.
3. **Forgetting `m=0`**, leaving the loop semantics unclear or returning results violating the contract.
4. **Jumping by `m` after finding a match**, missing overlapping matches when `findAll` is required.
5. **Returning immediately on the first match** when all positions are requested.
6. **Not stopping after the first match** when only `findFirst` is needed, doing extra unnecessary comparisons.
7. **Using `i<n` for alignments** even when fewer than `m` characters remain.
8. **Counting the number of shifts as `n`** instead of `n−m+1` for non-empty patterns with `n≥m`.
9. **Counting `while` loop condition checks as character comparisons**, inflating statistics.
10. **Failing to count the final mismatching comparison**, causing `aaab` to report 3 instead of 4 per shift.
11. **Counting `m` at every shift** even when mismatches occur at the first character.
12. **Assuming “no match” means the algorithm runs fast**, refuted by late-failing near-matches.
13. **Assuming “many matches” means the algorithm runs fast**; in `findAll` every full match costs `m` comparisons.
14. **Saying O(nm) is always Θ(nm)** while ignoring `m=n` having only one shift.
15. **Using `int` for the comparison counter** when comparisons can exceed 2.1 billion.
16. **Conflating JIT/microbenchmark timings with character comparison counts**; they are different quantities.
17. **Slicing a new `substring` at every shift** to compare, inadvertently adding copy/allocation costs absent from pseudocode.
18. **Not testing data with long repeated prefixes**, missing the worst case.
19. **Assuming `String.indexOf` across all JDKs uses one specific algorithm**, which is implementation-dependent.
20. **Not distinguishing UTF-16 code units from code points**, misreading emoji offsets.
21. **Searching accented text without clarifying normalization**, risking false negatives on visually identical text.
22. **Lowercasing automatically and returning transformed offsets as original offsets**, wrong when transformations change length.
23. **Claiming O(1) space for `findAll` returning a list of `k` positions**; O(k) output space must be counted.
24. **Comparing Unicode by `char` and calling it grapheme-cluster matching**, which is incorrect.
25. **Applying `n−m+1` when `m=0`** and treating `n+1` results as `n+1` character comparisons despite zero comparisons performed.
26. **Failing to test matches at `s=0` and `s=n−m`**.
27. **Failing to test length-1 patterns**, where every shift performs exactly 1 comparison.
28. **Confusing match start position with match end position**, causing an off-by-`m−1` error.
29. **Testing only texts with distinct characters**, omitting `aaaa...` and `abab...`.
30. **Picking a linear algorithm unnecessarily for tiny data**, adding implementation complexity with no clear benefit.

## 15. Worked Exercises

**Exercise 1.** With text length `n=12` and pattern length `m=5`, how many valid shifts are there? **Answer:** `12−5+1=8`, from 0 to 7.

**Exercise 2.** Why is the last shift `n−m`? **Answer:** Because the pattern's last character sits at index `s+m−1`, which must not exceed `n−1`.

**Exercise 3.** For `T="aaaaaaaa"`, `P="aaab"`, how many matches exist? **Answer:** 0.

**Exercise 4.** On the same input, how many character comparisons does `findAll` perform? **Answer:** `5×4=20`.

**Exercise 5.** Why does Exercise 4 compare 4 characters at every shift even though there is no match? **Answer:** The first three `a` characters match every time, differing only at the final `b`.

**Exercise 6.** For `T="aaaaaaaa"`, `P="aaaa"`, what are the matching offsets? **Answer:** `[0,1,2,3,4]`.

**Exercise 7.** In Exercise 6, how many comparisons does `findAll` make? **Answer:** 20.

**Exercise 8.** In Exercise 6, how many comparisons does `findFirst` make? **Answer:** 4, because it finds a match immediately at shift 0.

**Exercise 9.** For `T="ababa"`, `P="aba"`, what matches exist? **Answer:** Offsets 0 and 2, **overlapping**.

**Exercise 10.** If after matching at `s=0` in Exercise 9 you jump straight to `s=3`, what is the bug? **Answer:** Missing the match at `s=2`.

**Exercise 11.** For `T="aaaaaab"` and `P="aaab"`, what is the first match position? **Answer:** 3.

**Exercise 12.** On the same input, how many comparisons did `findFirst` use? **Answer:** 16.

**Exercise 13.** For `T="xyzxyz"` and `P="abc"`, how many character comparisons occur? **Answer:** 4 shifts, each failing at the first character ⇒ 4 comparisons.

**Exercise 14.** If `m>n` and lengths are checked before the loop, how many character comparisons occur? **Answer:** 0.

**Exercise 15.** If `T="abc"`, `P=""` under this lesson's convention, what is `findAll`? **Answer:** `[0,1,2,3]` and 0 comparisons.

**Exercise 16.** If both strings are empty, what does `findAll` return? **Answer:** `[0]`.

**Exercise 17.** With `n=2 000 000`, `m=2 000`, what is the exact worst-case character comparison count? **Answer:** `3 996 002 000`.

**Exercise 18.** Why is `long` needed for the counter? **Answer:** The worst-case count can exceed `Integer.MAX_VALUE`.

**Exercise 19.** What is a tighter upper bound than O(nm)? **Answer:** `O(m(n−m+1))` for `1≤m≤n`.

**Exercise 20.** If the pattern has only one character and `n≥1`, how many characters does `findAll` compare? **Answer:** Exactly `n`, one comparison per shift.

**Exercise 21.** What is the cost formula at shift `s` in terms of common prefix length `L_s`? **Answer:** `C_s=min(m,L_s+1)`, for `m≥1`.

**Exercise 22.** What is the condition for a complete valid match at shift `s`? **Answer:** `T[s+j]=P[j]` for all `j` from 0 to `m−1`.

**Exercise 23.** How does incrementing `shift` by 1 help `findAll`? **Answer:** It never misses overlapping matches.

**Exercise 24.** Why is `String.length()` of `"A🙂B🙂"` equal to 6 rather than 4? **Answer:** Each emoji requires two UTF-16 code units.

**Exercise 25.** For pattern `"🙂"` in Exercise 24's text, what are the Java UTF-16 offsets? **Answer:** 1 and 4.

**Exercise 26.** Are `"é"` and `"e\u0301"` always equal under `charAt` matching? **Answer:** No; their UTF-16 code units differ; Unicode normalization can be applied if the specification requires it.

**Exercise 27.** Why shouldn't `String.indexOf` automatically be used to conclude naive runs in O(nm)? **Answer:** The API guarantees results, not a fixed internal algorithm across all JDKs.

**Exercise 28.** What does KMP improve over naive? **Answer:** It uses prefix/suffix structure to avoid re-comparing already known segments, achieving O(n+m) under the appropriate model.

**Exercise 29.** If only the first position is needed and it matches at `shift 0`, what is the minimum number of comparisons for that match? **Answer:** `m` comparisons to confirm the full non-empty pattern.

**Exercise 30.** If there are `k` results and the API returns a list, how much result memory is used? **Answer:** O(k); if emitted one by one, storing them all may not be needed.

**Exercise 31.** Why can a periodic string `ababab...` incur many comparisons at certain shifts? **Answer:** Many shifts have long matching prefixes or complete matches; each is re-checked from the start.

**Exercise 32.** Should we conclude `findFirst` is always an order of magnitude cheaper than `findAll`? **Answer:** No; when there is no match or the match is at the end, both can hit the worst-case bound.

## 16. Application Checklist

1. **Is the goal find first or find all?** Are overlapping matches required?
2. **Are indices 0-based or 1-based?** Should offsets be UTF-16, code points, or graphemes?
3. **Is an empty pattern** allowed and what does it return? The contract must be explicit.
4. **Is `m>n`** handled before the loop?
5. **Is the last shift checked** at `s=n−m`?
6. **Does checking stop immediately on mismatch** rather than comparing extra characters?
7. **For find all, does search continue at `shift+1` after a match** to capture overlaps?
8. **For find first, does it return immediately** upon finding the first occurrence?
9. **Are character comparisons counted in the right place**, including the final mismatch?
10. **Have you tested `a^n` text with `a^(m−1)b` pattern** to observe `m(n−m+1)` comparisons?
11. **Have you tested all-`a` text and pattern** to see that many matches can also hit the maximum?
12. **Have you tested `banana`/`ana`, repeated characters, and short periodic data** to check overlaps?
13. **Have you tested `m=1`, `m=n`, `m>n`, `m=0`, `n=0`**?
14. **Did you use `long` for comparison counts** when `n,m` can be large?
15. **Did you analyze in terms of shift count `q` and actual matching prefixes**, not just repeat O(nm)?
16. **Did you account for O(k) output space for find all**?
17. **Did you distinguish character cost from real benchmark timing**?
18. **If emoji/accented characters are present, did you clarify UTF-16 and normalization**?
19. **If many queries or large scale are expected, did you consider KMP/Z/Boyer–Moore**?
20. **Did you verify against an `indexOf` oracle and an independent count check on small tests**?

**Takeaway:** Direct matching **tries all alignment positions** and compares from the start of the pattern at each position until a mismatch or a full match. It is simple, correct, and can be fast when mismatches happen early, but on repeated strings or long near-matches it re-compares the same prefix across many positions, costing up to **`m(n−m+1)` character comparisons**. Distinguish **find first** from **find all**, always handle **overlapping** matches when required, and clearly specify **empty-pattern** semantics alongside **Java's UTF-16 indexing**.
