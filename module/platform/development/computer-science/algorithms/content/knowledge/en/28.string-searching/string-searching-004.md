# Z-Function and Pattern Matching via Concatenated Strings

The **Z-function** (*Z-array*) is a string preprocessing technique that tells us, at each position, how many leading characters of the string **match the segment starting at that position**. By maintaining a known matching segment when computing Z, we achieve **O(n)** time. An important application is finding **all occurrence positions of pattern P in text T** by computing Z on the **concatenated string P + separator + T**.

This lesson belongs to **String Searching** in Computer Science Algorithms. We go from the exact definition, maintaining the `[L,R)` window, proving why the algorithm is linear, converting indices in the concatenated string, overlapping multi-match examples, edge cases, to a **Java 17** program using Unicode code points and a test suite cross-checking against direct search.

What you need to grasp is **the meaning of Z[i]** and **why the check Z[i] ≥ pattern length** is equivalent to a match. Do not merely memorize the two loops or the index-subtraction formula.

## 1. Definition of Z[i]

Given string `S` of length `n`, indexed from 0 to n−1. Define for `i>0`:

\[
Z[i]=\max\{k\mid 0\le k\le n-i,\ S[0..k-1]=S[i..i+k-1]\}.
\]

In words: **Z[i] is the length of the longest prefix of S that matches a prefix of the suffix of S starting at i**. A substring starting at `i` is a suffix; `Z[i]` compares a prefix of that suffix with a prefix of the **whole string**.

Example with `S="aabcaabxaaaz"`:

~~~text
S index: 0 1 2 3 4 5 6 7 8 9 10 11
S char:  a a b c a a b x a a  a  z
Z:       0 1 0 0 3 1 0 0 2 2  1  0
~~~

We have:
- `Z[1]=1`: the suffix starting at 1 begins with `a`, but the next character `b` differs from `a` in the prefix.
- `Z[4]=3`: `S[4..6]="aab"` matches `S[0..2]="aab"`; the following `x` differs from `c`.
- `Z[8]=2`: `"aa"` matches the first two characters, followed by `a` differing from `b`.
- `Z[0]` is set to **0 by this lesson's convention**. Some references set `Z[0]=n`; either choice does not change `Z[i]` for `i>0`. Always know which convention a program uses.

**Bounds:** for `i>0`, `0 ≤ Z[i] ≤ n−i` always holds. Strings with repeated characters like `"aaaa"` have large Z values: under the `Z[0]=0` convention, Z is `[0,3,2,1]`.

### Z Is Not the Match Length with the Immediately Preceding Character

Consider `S="ababa"`: `Z[2]=3` because `"aba"` at position 2 matches the first three characters, even though position 1 is `b`. Z always compares against the **prefix starting at 0**, not against a prefix at `i−1`.

### Computing Z Differs from Finding One Pattern

The Z-function takes **a single string** and returns an array of the same length. To apply it to finding pattern `P` in text `T`, we transform the problem into computing Z of a **combined string**; positions in the text portion then reflect match lengths against `P`.

## 2. Basic O(n²) Z Algorithm and the Re-Comparison Problem

A correct but potentially slow way:

~~~text
for i = 1 .. n-1:
    k = 0
    while i+k < n and S[k] == S[i+k]:
        k++
    Z[i] = k
~~~

For `S="aaaaaaaa..."`, at every `i` we compare many identical characters. Total comparisons can be around `(n−1)+(n−2)+...+1 = Θ(n²)`. Searching a multi-million-character text this way is wasteful.

The linear algorithm reuses earlier match results to **avoid re-comparing segments already guaranteed equal**.

## 3. The [L,R) Window in the Linear Z Algorithm

Maintain an interval `[L,R)`, also called a *Z-box*, such that:

\[
S[L..R-1]=S[0..R-L-1].
\]

That means the current interval **matches a prefix of S**, and `R` is the **exclusive** right endpoint. While scanning left to right, we maintain the box with the **rightmost boundary** confirmed so far.

Initially `L=R=0`. For each `i` from 1 to `n−1`, consider two cases.

### Case A — `i` Lies Outside the Box: `i ≥ R`

We have no prior knowledge of a prefix match starting at `i`. Start with `Z[i]=0` and compare directly:

~~~text
while i + Z[i] < n
      and S[Z[i]] == S[i + Z[i]]:
    Z[i]++
~~~

If a new right boundary farther than `R` is reached, update:

~~~text
L = i
R = i + Z[i]
~~~

### Case B — `i` Lies Inside the Box: `i < R`

Because `[L,R)` is known to match the prefix, the portion at `i` corresponds to position `k=i−L` in the prefix. We already computed `Z[k]` earlier since `k<i`. We can initialize:

\[
\boxed{Z[i]=\min(R-i,\ Z[i-L]).}
\]

Meaning of the two terms:
- `Z[i-L]`: the known match length at the corresponding position inside the prefix.
- `R−i`: the number of characters remaining **inside the already-proven matching box**.

We must not initialize beyond `R-i`, because characters at or past `R` have no guarantee. After initializing, continue direct comparisons in case the match extends past the box, then update `L=i, R=i+Z[i]` if the right boundary advances farther.

### Standard Pseudocode with Half-Open Interval

~~~text
zFunction(S):
    n = length(S)
    Z = array[n] filled 0
    L = 0
    R = 0

    for i = 1 .. n-1:
        if i < R:
            Z[i] = min(R-i, Z[i-L])

        while i+Z[i] < n
              and S[Z[i]] == S[i+Z[i]]:
            Z[i]++

        if i+Z[i] > R:
            L = i
            R = i+Z[i]

    return Z
~~~

**Note:** this uses the `[L,R)` convention. Some texts use a **closed** interval `[L,R]`; in that case the formula appears as `R−i+1`. Do not mix the two variants.

In the Java code below, the Z loop operates on an `int[]` array (Unicode code points and sentinel), but the matching logic is identical to character strings.

## 4. Why Is the Z-Box Formula Correct?

Suppose `i` lies inside `[L,R)`. We already know:

\[
S[L+t]=S[t]\quad\text{for all }0\le t<R-L.
\]

Let `k=i−L`. For every `t` with `0≤t<R−i`, from the box equality we obtain:

\[
S[i+t]=S[k+t].
\]

Since `Z[k]` is the prefix-match length of the suffix at `k`, within the range where both remain inside the box, the number of leading characters guaranteed to match is:

\[
\min(Z[k],R-i).
\]

If `Z[k]<R−i`, we immediately know the character right after this segment mismatches **inside the box**, so `Z[i]` can stop there. If `Z[k]≥R−i`, we only know the match holds up to `R−1`, and must compare further starting at boundary `R`. The `while` loop extends exactly the unproven portion.

Thus using the box **never creates an artificially large Z value**, and extra comparisons still reach the largest possible match length at `i`.

### Why Is Total Time O(n)?

The `for` loop runs over `n−1` positions, each doing O(1) initialization via `min`. Inside the `while` loop, every **successful comparison extending beyond the box** pushes the right boundary `R` forward. Since `R` is non-decreasing and bounded by `n`, total successful extensions are at most `O(n)`. Each `i` incurs at most one failing comparison ending its extension. Hence the entire `while` loop runs in `O(n)` total time, rather than `O(n²)`.

Complexity:

\[
\boxed{\text{Z-function: }O(n)\text{ time, }O(n)\text{ space for array Z}.}
\]

Aside from array Z, the algorithm only needs O(1) index variables; if the input is already an array, no separate copy is needed to compute Z.

## 5. From Pattern Matching to Concatenated Strings

Suppose we want **all starting positions** where pattern `P` (length `m`) occurs in text `T` (length `n`). Construct:

\[
\boxed{S=P+\# +T,}
\]

where `#` is a separator symbol chosen **not to appear in `P` or `T`** in the standard presentation.

The concatenated string has length `m+1+n`. Positions:
- `[0,m)` is pattern `P`;
- `m` is the separator symbol;
- `[m+1,m+1+n)` is text `T`.

At index `i=m+1+j`, the suffix of `S` starts at **position `j` of the text**. The prefix of `S` begins with `P`. Therefore:

\[
\boxed{P\text{ matches at }T[j]\iff Z[m+1+j]\ge m.}
\]

And when an `i` in the text region satisfies `Z[i]\ge m`, converting back to the text index gives:

\[
\boxed{j=i-(m+1).}
\]

The match condition holds exactly when the text segment starting at `j` has at least `m` characters matching all of `P`.

### Why Use a Separator Absent from Both Strings?

If `#` does not occur in `P` or `T`, after matching all `m` characters of `P`, the prefix of `S` hits `#` while the continuing part of the text contains no `#`. Thus for any `i` starting inside `T`, `Z[i]≤m`, so the condition is often written `Z[i]=m`.

If the separator happens to appear in the data, Z can extend **past the pattern boundary**, which can mislead value inspection; nevertheless, **`Z[i]≥m` at positions inside `T`** still checks all `m` characters of the pattern. To keep invariants clean, typical implementations choose a symbol **absent from both strings**.

If no character can be guaranteed absent, **do not assume `'#'` is safe**. The Java program places an **integer sentinel `-1`** between two Unicode code-point arrays; Java string code points are non-negative, so `-1` is guaranteed distinct from every real element, including `#`, emoji, and Vietnamese letters.

### Pattern Longer Than Text

If `m>n`, no full match is possible; return an empty list. If `m≤n`, only `j` with `0≤j≤n−m` can match; checking `Z[m+1+j]≥m` over all `j` in `T` is still safe because values of `j` too close to the end automatically have Z smaller than `m`.

### Overlapping Occurrences

Do not advance `j` by `m` after finding a match. For example:
- `P="aa"`,
- `T="aaaa"`.

There are **three** matching positions **0,1,2**, not two. The Z algorithm checks every position in `T` and therefore preserves overlapping occurrences.

## 6. Hand-Worked Example: P="aba", T="ababaaba"

Pattern length `m=3`; text length `n=8`. Concatenate with `#` (absent from both strings):

~~~text
S = "aba#ababaaba"

i:      0 1 2 3 4 5 6 7 8 9 10 11
S[i]:   a b a # a b a b a a  b  a
Z[i]:   0 0 1 0 3 0 3 0 1 3  0  1
~~~

Pattern `P="aba"` occupies indices `0..2` of `S`. The separator is at index `3`. Text `T` begins at index `4` of `S`. We only inspect `i` from `4` to `11`.

| `i` in `S` | `j=i−4` in `T` | `Z[i]` | Matches `P` of length 3? |
| ---: | ---: | ---: | --- |
| 4 | 0 | 3 | Yes |
| 5 | 1 | 0 | No |
| 6 | 2 | 3 | Yes |
| 7 | 3 | 0 | No |
| 8 | 4 | 1 | No |
| 9 | 5 | 3 | Yes |
| 10 | 6 | 0 | No |
| 11 | 7 | 1 | No |

Conclusion:

\[
\boxed{\text{Match positions in T}=[0,2,5].}
\]

At `j=0`, `T[0..2]` is `"aba"`. At `j=2`, `T[2..4]` is also `"aba"`, overlapping the first match. At `j=5`, `T[5..7]` is `"aba"`.

**A very common indexing bug:** returning `i=4,6,9` directly is **wrong**: those are indices in the **concatenated string**. You must subtract `m+1=4`, not `m`, and do not return 1-based indices if 0-based indices are required.

### Another Example: P="ana", T="bananana"

Occurrences are at **[1,3,5]**; they overlap. This example is useful for checking that an algorithm truly returns **all** positions, not just the first.

## 7. Complexity of the Full Matching Procedure

Given pattern length `m` and text length `n`:
1. Convert/concatenate pattern, separator, and text: O(m+n).
2. Compute Z on the concatenated string of length `m+1+n`: O(m+n).
3. Scan each text position, collecting `j` with `Z` at least `m`: O(n).

Total:

\[
\boxed{O(m+n)\text{ time, }O(m+n)\text{ space}.}
\]

The output list takes an additional O(k) elements where `k` is the match count; `k≤n−m+1` when `m>0`. Because Z holds `m+1+n` integers, total space for the entire solution is O(m+n), aside from Java boxed-list object overhead.

**Do not confuse this with naive matching's** O(mn) worst case when checking `m` characters at every position. Z achieves linear time for a **single pattern**, matching KMP in overall complexity.

If many independent patterns must be tested against the same `T`, running Z separately per pattern costs the sum of concatenated lengths and repeated text scans; to handle thousands of patterns simultaneously, consider Aho–Corasick, a suffix array/automaton, or a specialized multi-pattern structure instead of invoking Z endlessly.

## 8. Unicode, Code-Point Indices, and UTF-16 in Java

Java `String` uses **UTF-16 code unit** indices, while users typically think in Unicode **code points**. A non-BMP character such as emoji `"🍎"` takes **two UTF-16 chars** yet one Unicode code point.

This lesson chooses clear semantics:
- `findCodePointPositions` returns **0-based code-point** positions.
- `toUtf16Offsets` converts each position to a **0-based Java String/UTF-16** offset.
- Comparison data is extracted via `String.codePoints().toArray()`; an `int` array representing Unicode code points in sequence.

Example:

~~~text
P = "🍎a"
T = "🍎a🍎a"

Code points of T: [🍎, a, 🍎, a]
Match positions by code point: [0, 2]
Match positions by UTF-16 char: [0, 3]
~~~

Code-point index 2 corresponds to offset 3 in the `String` because the first emoji takes 2 UTF-16 units. Never confuse the two index systems when passing results to `substring` or char-offset Java APIs.

**Semantic limitation:** a Unicode code point is not identical to a “visible character” (*grapheme cluster*). A precomposed accented letter and a base letter plus combining mark have different code-point sequences even though they look alike. This lesson finds **exact code-point sequences** without automatic normalization, accent stripping, or case-insensitive folding. If a problem requires normalization such as NFC or case folding, apply it **consistently to both `P` and `T`** and specify whether returned positions belong to the original or normalized text.

### Why Use Integer Sentinel −1?

A code-point array contains non-negative integers. Placing sentinel `-1` between pattern and text yields:

~~~text
[int code points of P] [-1] [int code points of T]
~~~

The sentinel cannot collide with any real code point. Thus there is no need to scan for a rare delimiter, and it never depends on whether the pattern/text contains `#`, `$`, or emoji.

This is still the **exact same Z algorithm on a concatenated string**, merely representing the combined string as an integer sequence to guarantee clean separation.

## 9. Standalone Java 17 Program

The code includes:
- `zValues(int[])` computing Z in linear time with half-open box `[left,right)`, `Z[0]=0`.
- `findCodePointPositions(pattern,text)` constructing `P + [-1] + T` and collecting `j` where `Z[m+1+j]≥m`.
- `toUtf16Offsets` converting code-point positions to UTF-16 offsets in a Java `String`.
- `naiveMatches`, an O(mn) reference **independent of Z**, for verification.
- `verifyZArrays` comparing linear Z against direct comparison over **3,280 short strings**.
- `verifyMatching` comparing Z-matching against naive over **32,125 pattern–text pairs**, including Unicode, empty pattern/text, and characters resembling common delimiters.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class ZFunctionMatchingDemo {
    // Convention: Z[0]=0; half-open box [left,right).
    static int[] zValues(int[] a) {
        Objects.requireNonNull(a, "sequence");
        int n = a.length;
        int[] z = new int[n];
        int left = 0, right = 0;

        for (int i = 1; i < n; i++) {
            if (i < right) {
                z[i] = Math.min(right - i, z[i - left]);
            }
            while (i + z[i] < n
                    && a[z[i]] == a[i + z[i]]) {
                z[i]++;
            }
            if (i + z[i] > right) {
                left = i;
                right = i + z[i];
            }
        }
        return z;
    }

    // Result: 0-based UNICODE CODE POINT offsets.
    static List<Integer> findCodePointPositions(
            String pattern, String text) {
        Objects.requireNonNull(pattern, "pattern");
        Objects.requireNonNull(text, "text");
        int[] p = pattern.codePoints().toArray();
        int[] t = text.codePoints().toArray();
        int m = p.length, n = t.length;
        List<Integer> matches = new ArrayList<>();

        // Convention: empty pattern matches at n+1 boundaries.
        if (m == 0) {
            for (int j = 0; j <= n; j++) {
                matches.add(j);
            }
            return matches;
        }
        if (m > n) return matches;

        // -1 cannot match any Java Unicode code point.
        int[] joined = new int[m + 1 + n];
        System.arraycopy(p, 0, joined, 0, m);
        joined[m] = -1;
        System.arraycopy(t, 0, joined, m + 1, n);

        int[] z = zValues(joined);
        for (int j = 0; j < n; j++) {
            int indexInJoined = m + 1 + j;
            if (z[indexInJoined] >= m) {
                matches.add(j);
            }
        }
        return matches;
    }

    // Convert code-point offsets to Java String UTF-16 offsets.
    static List<Integer> toUtf16Offsets(
            String text, List<Integer> codePointPositions) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(
                codePointPositions, "codePointPositions");
        int[] cps = text.codePoints().toArray();
        int[] offsets = new int[cps.length + 1];
        for (int i = 0; i < cps.length; i++) {
            offsets[i + 1] = offsets[i]
                    + Character.charCount(cps[i]);
        }

        List<Integer> result = new ArrayList<>();
        for (int position : codePointPositions) {
            if (position < 0 || position > cps.length) {
                throw new IllegalArgumentException(
                        "Invalid code point offset");
            }
            result.add(offsets[position]);
        }
        return result;
    }

    // NAIVE matching oracle, without Z.
    static List<Integer> naiveMatches(
            String pattern, String text) {
        int[] p = pattern.codePoints().toArray();
        int[] t = text.codePoints().toArray();
        List<Integer> answer = new ArrayList<>();

        for (int start = 0;
                start + p.length <= t.length;
                start++) {
            boolean equal = true;
            for (int i = 0; i < p.length; i++) {
                if (p[i] != t[start + i]) {
                    equal = false;
                    break;
                }
            }
            if (equal) answer.add(start);
        }
        return answer;
    }

    // O(n^2) Z[i] oracle using direct comparison.
    static int[] slowZ(int[] a) {
        int[] z = new int[a.length];
        for (int i = 1; i < a.length; i++) {
            while (i + z[i] < a.length
                    && a[z[i]] == a[i + z[i]]) {
                z[i]++;
            }
        }
        return z;
    }

    static List<String> allWords(
            char[] alphabet, int maxLength) {
        List<String> all = new ArrayList<>();
        List<String> layer = new ArrayList<>();
        all.add("");
        layer.add("");

        for (int length = 1;
                length <= maxLength;
                length++) {
            List<String> next = new ArrayList<>();
            for (String prefix : layer) {
                for (char ch : alphabet) {
                    next.add(prefix + ch);
                }
            }
            all.addAll(next);
            layer = next;
        }
        return all;
    }

    static void assertMatches(String p, String t) {
        List<Integer> actual = findCodePointPositions(p, t);
        List<Integer> oracle = naiveMatches(p, t);
        if (!actual.equals(oracle)) {
            throw new AssertionError(
                    "Mismatch pattern=" + p + " text=" + t
                    + " actual=" + actual
                    + " oracle=" + oracle);
        }

        // Verify UTF-16 offsets for Java String API.
        List<Integer> charOffsets = toUtf16Offsets(t, actual);
        for (int offset : charOffsets) {
            if (!t.startsWith(p, offset)) {
                throw new AssertionError(
                        "Bad UTF-16 offset=" + offset);
            }
        }
    }

    static int verifyZArrays() {
        int checked = 0;
        for (String word : allWords(
                new char[]{'a', 'b', 'c'}, 7)) {
            int[] a = word.codePoints().toArray();
            if (!Arrays.equals(zValues(a), slowZ(a))) {
                throw new AssertionError(
                        "Bad Z array for " + word);
            }
            checked++;
        }
        // 1+3+9+27+81+243+729+2187 = 3280.
        return checked;
    }

    static int randomState = 3692026;

    // Deterministic 32-bit PRNG using unsigned value.
    static int randomInt(int bound) {
        randomState = randomState * 1664525
                + 1013904223;
        return (int) (Integer.toUnsignedLong(randomState)
                % bound);
    }

    static int verifyMatching() {
        int checked = 0;

        List<String> patterns2 =
                allWords(new char[]{'a', 'b'}, 5);
        List<String> texts2 =
                allWords(new char[]{'a', 'b'}, 7);
        for (String p : patterns2) {
            for (String t : texts2) {
                assertMatches(p, t);
                checked++;
            }
        }

        List<String> patterns3 =
                allWords(new char[]{'a', 'b', 'c'}, 3);
        List<String> texts3 =
                allWords(new char[]{'a', 'b', 'c'}, 5);
        for (String p : patterns3) {
            for (String t : texts3) {
                assertMatches(p, t);
                checked++;
            }
        }

        String[] alphabet = {
            "a", "b", "#", "🙂", "🍎", "é", "ắ", "𝄞", "🧠"
        };
        for (int test = 0; test < 1500; test++) {
            int m = randomInt(7);
            int n = randomInt(15);
            StringBuilder p = new StringBuilder();
            StringBuilder t = new StringBuilder();

            for (int i = 0; i < m; i++) {
                p.append(alphabet[randomInt(alphabet.length)]);
            }
            for (int i = 0; i < n; i++) {
                t.append(alphabet[randomInt(alphabet.length)]);
            }
            assertMatches(p.toString(), t.toString());
            checked++;
        }

        // (63*255) + (40*364) + 1500 = 32125.
        return checked;
    }

    public static void main(String[] args) {
        System.out.println("Z(aabcaabxaaaz)="
                + Arrays.toString(zValues(
                    "aabcaabxaaaz".codePoints().toArray())));

        String joinedDemo = "aba#ababaaba";
        System.out.println("joined=" + joinedDemo);
        System.out.println("Z(joined)="
                + Arrays.toString(zValues(
                    joinedDemo.codePoints().toArray())));

        System.out.println("aba=" +
                findCodePointPositions("aba", "ababaaba"));
        System.out.println("ana=" +
                findCodePointPositions("ana", "bananana"));
        System.out.println("overlap=" +
                findCodePointPositions("aa", "aaaa"));
        System.out.println("middle=" +
                findCodePointPositions("abc", "zzabcab"));
        System.out.println("missing=" +
                findCodePointPositions("xy", "abc"));
        System.out.println("emptyPattern=" +
                findCodePointPositions("", "abc"));
        System.out.println("emptyText=" +
                findCodePointPositions("x", ""));
        System.out.println("bothEmpty=" +
                findCodePointPositions("", ""));

        String text = "🍎a🍎a";
        List<Integer> unicode =
                findCodePointPositions("🍎a", text);
        System.out.println("unicodeCodePoints=" + unicode);
        System.out.println("unicodeUtf16="
                + toUtf16Offsets(text, unicode));

        System.out.println("hashPattern=" +
                findCodePointPositions("#", "#a#"));

        System.out.println(
                "verifiedZStrings=" + verifyZArrays());
        System.out.println(
                "verifiedPatternTextPairs=" + verifyMatching());
    }
}
~~~

Save into **ZFunctionMatchingDemo.java**, and run with JDK 17 or later:

~~~bash
javac ZFunctionMatchingDemo.java
java ZFunctionMatchingDemo
~~~

**Expected output, with 0-based position lists:**

~~~text
Z(aabcaabxaaaz)=[0, 1, 0, 0, 3, 1, 0, 0, 2, 2, 1, 0]
joined=aba#ababaaba
Z(joined)=[0, 0, 1, 0, 3, 0, 3, 0, 1, 3, 0, 1]
aba=[0, 2, 5]
ana=[1, 3, 5]
overlap=[0, 1, 2]
middle=[2]
missing=[]
emptyPattern=[0, 1, 2, 3]
emptyText=[]
bothEmpty=[0]
unicodeCodePoints=[0, 2]
unicodeUtf16=[0, 3]
hashPattern=[0, 2]
verifiedZStrings=3280
verifiedPatternTextPairs=32125
~~~

### Reading the Program

`zValues` uses the **[left,right)** window. For each `i`:
- If `i<right`, use `min(right-i,z[i-left])` to reuse the guaranteed matching portion.
- The `while` loop performs extra comparisons only when needed.
- If `i+z[i]>right`, set the new box from `i` to `i+z[i]`.

`findCodePointPositions` converts `P` and `T` into `int[]` Unicode code points, inserts sentinel `-1`, and inspects **only the text region**: for `j` in `T`, check `z[m+1+j]≥m`. It returns **`j`**, not `m+1+j`.

**Empty patterns** are handled separately: for `T` with `n` code points, an empty pattern matches at **`n+1` boundaries** `[0,1,...,n]`. This is an explicit convention chosen for the program; some exams specify differently, so follow the problem statement. When both `P` and `T` are empty, the result is `[0]`. When `P` is non-empty and `T` is empty, the result is `[]`.

**Do not use `String.length()` as the code-point count.** When `T` contains emoji, Java `String.length()` counts UTF-16 char code units. The program returns code-point positions first and converts to Java offsets when needed.

### A Note on Large Data

The `int[] joined` array requires `m+1+n` elements and the `Z` array has the same size. In practice, ensure the combined length fits in memory and does not overflow `int` length addition. The demo function assumes inputs fit in Java arrays and does not handle strings exceeding array limits.

The test suite is separate from the algorithm: `verifyZArrays` and `verifyMatching` only run when invoked in `main` for learning/verification, not during normal pattern lookup in production code.

## 10. Independent Testing Instead of Relying Only on Examples

To test the **core Z-function**, `verifyZArrays` generates every string over alphabet `{a,b,c}` of lengths `0..7`. Total strings:

\[
1+3+3^2+...+3^7=\boxed{3280}.
\]

For each string, the linear Z array is compared with an O(n²) Z array computed by **direct character comparison**. This catches `Z[i]` initialization bugs, box boundary errors, and `right` update errors.

To test **matching via concatenation**, `verifyMatching` uses another oracle: at every start position `j` of `T`, directly compare every code point of `P` and `T` to build the match list.

| Group | Patterns `P` | Texts `T` | Pairs Checked |
| --- | ---: | ---: | ---: |
| Alphabet `{a,b}`, `P` len 0..5, `T` len 0..7 | 63 | 255 | 16,065 |
| Alphabet `{a,b,c}`, `P` len 0..3, `T` len 0..5 | 40 | 364 | 14,560 |
| Deterministically generated Unicode pairs, incl. `#` and emoji | — | — | 1,500 |
| **Total** | | | **32,125** |

The additional Unicode group includes ASCII characters, `#`, accented letters like `é, ắ`, emoji, and non-BMP characters. Across all pairs, Z's output list must **exactly equal** the oracle's list, including order and overlapping match count. Every code-point position is converted to a UTF-16 offset and checked with `text.startsWith(pattern, offset)`.

Test sets cover **empty `P`, empty `T`, `P` longer than `T`, overlapping patterns, single-character repeats, multi-unit UTF-16 Unicode, and delimiter-like symbols**. Exhaustive finite testing is not a substitute for general correctness, which rests on the Z-box proof and the `Z[m+1+j]≥m` condition.

## 11. Common Mistakes

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Confusing `Z[i]` with prefix function `pi[i]` | Z compares prefix with suffix starting at `i`; `pi` measures border of prefix ending at `i` | Keep each array's definition straight |
| Using `Z[0]=n` where `0` is expected | Different convention, easy mismatch when printing/testing | Decide `Z[0]=0` or `n` upfront |
| Confusing `[L,R)` with `[L,R]` | Wrong `R−i` length and off-by-one boundary | Use half-open consistently |
| Assigning `Z[i]=Z[i-L]` without `min` | Can exceed the proven box boundary | Use `min(R-i,Z[i-L])` |
| Not extending when `i` is near `R` | Misses matches extending past the box | Run the extending `while` loop |
| Not updating `R` when extending farther | Loses linear-time guarantee | Update `L,R` whenever `i+Z[i]>R` |
| Using a delimiter present in data while assuming `Z≤m` | Z can cross past the pattern boundary | Choose a unique sentinel like `-1` |
| Checking Z inside the `P` region | Counts internal pattern prefixes as results in `T` | Inspect only `i≥m+1` |
| Returning `i` instead of `i−m−1` | Offsets shifted by concatenated prefix | Convert back to text index `j` |
| Checking `Z[i]>m` | Misses matches of exact length `m` | Check `Z[i]≥m` |
| Stopping after the first match | Misses other and overlapping matches | Check all valid `j` |
| Using `String.length()` as code-point count | Emoji occupy two `char`s | Choose and document the index system |
| Leaving empty pattern undefined | Behavior varies by convention | This lesson returns all boundaries |
| Doing case-insensitive matching while code does exact matching | Two different semantics | Normalize upfront if required |
| Thinking each `i` takes O(1) individually because `Z[i]` can be long | Ignores total `while` cost | Use the O(n) right-boundary `R` argument |
| Arbitrarily shifting results to 1-based | Violates output contract | Lesson returns 0-based; add 1 only if required |

### Quick Comparison with KMP and Prefix–Suffix

**KMP** uses a *prefix function* or failure table to avoid re-comparing known segments; it can process a text stream character by character without storing `P + sep + T` as array-based Z does.

**Z** directly measures prefix match length at **every position**, well suited for explaining prefix matches, finding occurrences, detecting periods, or concatenated-string problems. Both techniques solve single-pattern search in O(m+n) time, yet **their array definitions and update mechanics differ**.

If a problem needs all occurrences of many patterns simultaneously in a text, running KMP/Z separately per pattern may not be optimal overall; consider Aho–Corasick or multi-pattern structures.

## 12. Self-Practice Exercises with Answers

**Exercise 1 — Definition.** For `S="aaaa"` and convention `Z[0]=0`, what is the Z array?

*Answer:* `[0,3,2,1]`. From `i=1` three `a` characters match, from `i=2` two, from `i=3` one.

**Exercise 2 — Z at a position.** For `S="ababa"`, what is `Z[2]`?

*Answer:* 3, because the segment starting at position 2 is `"aba"`, matching the first three characters of `S`.

**Exercise 3 — Window.** If `[L,R)=[3,9)` and `i=6`, how many characters are guaranteed inside the box?

*Answer:* `R−i=3`. Initialize `Z[6]=min(3,Z[6−3])=min(3,Z[3])` and then try extending.

**Exercise 4 — Half-open interval.** Why does the formula use `R−i` rather than `R−i+1`?

*Answer:* Because `R` is the index **immediately after** the last character of the box; the number of elements from `i` to `R−1` is `R−i`.

**Exercise 5 — Concatenated string.** If `P` has length 4, at what index of `P + # + T` does `T` begin?

*Answer:* 5 (`=m+1`).

**Exercise 6 — Index conversion.** `P` has length 4, and `Z[12]≥4` at a position in the text portion. What is the position in `T`?

*Answer:* `12−(4+1)=7`.

**Exercise 7 — Multiple matches.** For `P="aba"`, `T="ababaaba"`, what are the matching positions?

*Answer:* `[0,2,5]`, including one overlapping match.

**Exercise 8 — Overlapping matches.** For `P="aa"`, `T="aaaa"`, how many occurrences and where?

*Answer:* Three times: `[0,1,2]`.

**Exercise 9 — Longer pattern.** What do `P="abcdef"`, `T="abc"` return?

*Answer:* An empty list because the pattern is longer than the text.

**Exercise 10 — Empty pattern.** What do `P=""` and `T="abc"` return under this lesson's convention?

*Answer:* `[0,1,2,3]`, the four boundaries of three code points.

**Exercise 11 — Both empty.** What do `P=""` and `T=""` return?

*Answer:* `[0]`, the single boundary position.

**Exercise 12 — Unicode.** `P="🍎a"`, `T="🍎a🍎a"`, what are the offsets in code points and UTF-16?

*Answer:* Code points `[0,2]`, UTF-16 `[0,3]`.

**Exercise 13 — Separator.** Why is an `int` code-point array with sentinel `-1` stronger than using a fixed `'#'` character?

*Answer:* `-1` can never equal any real code point; `'#'` might appear in the data, causing Z interpretations to cross the pattern boundary.

**Exercise 14 — Complexity.** `P` has length `m`, `T` has length `n`. What is the complexity of finding all occurrences once using Z?

*Answer:* O(m+n) time for concatenation, computing Z, and scanning results. O(m+n) space.

**Exercise 15 — Explaining the optimization.** Why doesn't the `while` loop in the Z algorithm make the runtime O(n²)?

*Answer:* Successful extensions past the box advance right boundary `R`; `R` increases at most `n` times, plus at most one failing comparison per `i`. Total comparisons are O(n).

**Exercise 16 — Comparing conventions.** A library sets `Z[0]=n` while our program sets `Z[0]=0`. Does this change match positions when scanning `T`?

*Answer:* No, provided `Z[i]` for `i>0` is computed consistently; the two programs differ only at `Z[0]`, which does not affect checking positions in the text portion of the concatenated string.

## 13. Implementation Checklist

1. Identify which string is **pattern P**, which is **text T**, and whether indices are 0-based or 1-based.
2. Understand `Z[i]` as the matching prefix length starting at `i`; document `Z[0]`.
3. Use window `[L,R)` consistently with `min(R-i,Z[i-L])`, extending only past the known region.
4. Concatenated string must be **P + sentinel + T**, without swapping `P` and `T`.
5. Choose a separator guaranteed distinct from data; for Unicode code points `int -1` works.
6. Inspect Z only in the **T region** and return `j=i−m−1`.
7. Check `Z[i]≥m`, not strictly greater than `m`.
8. Check every position to capture **overlapping** matches.
9. Handle empty `P`, empty `T`, `P` longer than `T`, repeated characters, and Unicode data.
10. Do not confuse Java UTF-16 offsets with code-point offsets; document the output convention.
11. Check size `m+n+1` before allocating large arrays.
12. Cross-check Z and pattern positions against a naive algorithm on small strings and arbitrary inputs.

## Summary

The **Z-function** turns the question “how far does the string's prefix match at position `i`?” into an array computable in **O(n)** via the `[L,R)` box. For pattern matching, build the concatenated string **P + separator + T**. With `m=|P|`, every `j` satisfying `Z[m+1+j]≥m` is an occurrence of `P` in `T`.

The algorithm finds all positions, including **overlapping matches**, in **O(m+n)** time and space. The Java 17 implementation using **Unicode code points and sentinel `-1`** ensures unambiguous separation while avoiding UTF-16 index confusion. For empty patterns, this lesson adopts the convention returning all code-point boundaries. Independent cross-checking across **3,280 Z arrays** and **32,125 pattern–text pairs** catches boundary bugs, delimiter collisions, and index-conversion errors.
