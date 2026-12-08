# Lexicographically Minimal Cyclic Rotation and Booth's Algorithm

## 1. The Problem: Finding the Minimal Rotation of a String

Given a string S of n symbols, a **cyclic rotation** at position i is the string formed by taking the slice from i to the end and appending the slice from the start up to `i−1`:

~~~text
rotation(S, i) = S[i..n-1] + S[0..i-1]
0 <= i < n
~~~

For example, with `S = "baca"`:

| i (0-based) | `rotation(S,i)` |
| ---: | --- |
| 0 | baca |
| 1 | acab |
| 2 | caba |
| 3 | abac |

Comparing lexicographically, **"abac"** is smallest, so the minimal rotation starts at **i=3**.

The **minimum lexicographic rotation** problem asks for:

~~~text
argmin_i rotation(S,i), 0 <= i < n
~~~

Here `argmin` is the **starting index**, not solely the string value. When multiple indices i yield the same minimal string, this lesson adopts the convention of **returning the smallest index**. If the string is needed, construct it from that index.

**A rotation is not a string reversal** and not an arbitrary permutation: the cyclic order of symbols is preserved. Each rotation simply chooses a starting point around the circle.

### Inputs and Outputs

- Input: sequence S of n totally ordered symbols, which may be characters, numbers, or tokens.
- Primary output: smallest index i such that `rotation(S,i)` is lexicographically smallest.
- Optional output: the rotated string itself.
- For `n=0`, the unique convention is index 0, empty result string.
- For `n=1`, index 0 and result equals input.
- For periodic strings, multiple indices may yield the same minimal rotation.

This lesson focuses on **Booth's O(n) algorithm** and the conditions required to apply it properly, without sorting all n rotations.

## 2. Lexicographic Order and Symbol Conventions

Two strings of equal length are compared from left to right: at the **first differing position**, the string with the smaller symbol under the chosen order comes first.

~~~text
"abac" < "acab"  because at index 1: b < c
"abac" < "baca"  because at index 0: a < b
"abab" = "abab"  if every corresponding symbol is equal
~~~

Because all rotations of S have length n, we do not need a rule for when one string is a proper prefix of another. Every comparison inspects at most n symbols.

**You must decide the exact symbol unit.** For plain ASCII alphabets, Java `char` and Unicode code points produce the same result. For general Unicode, that is not always true:

- `String.compareTo` in Java compares by **UTF-16 code units (`char`)**.
- **Unicode code point** order compares scalar/integer values of each code point.
- **Locale-specific linguistic order (collation)** is a different contract; do not call it default Unicode order.
- A **grapheme cluster** (user-perceived character) can span multiple code points: rotating by code point can split a combining mark from its base letter.

The Java code below provides **two separate APIs**: rotation by UTF-16 code units compatible with `String.compareTo`'s natural order, and rotation by Unicode code points. The indices of the two APIs are **in different units**.

### Example Where UTF-16 and Code Points Differ

Consider a string consisting of U+1F600 (emoji) followed by U+E000 (Private Use Area symbol). By code points:

~~~text
U+E000  <  U+1F600
~~~

Thus the minimal rotation by code points starts at **code-point index 1**.

However, the emoji encodes as UTF-16 surrogate pair `D83D DE00`, whereas U+E000 is a single unit `E000`. Since `D83D < E000`, the minimal rotation by **UTF-16 code units** starts at **UTF-16 index 0**.

This is not a bug in Booth: the symbol ordering in the two problems differs. If input can contain unpaired surrogates, establish a clear data policy before claiming exact Unicode handling.

## 3. Simple Approach: Trying All Rotations

The most straightforward method is:

1. Initialize `best=0`.
2. For each i from 1 to `n−1`, compare `rotation(S,i)` against `rotation(S,best)` left to right.
3. If `rotation(S,i)` is smaller, update `best=i`; on a tie, keep the old `best` to prefer the smaller index.
4. Return `best`.

Two rotations can be compared **without allocating new Strings**:

~~~text
compareRotations(S,i,j):
    for offset = 0..n-1:
        a = S[(i+offset) mod n]
        b = S[(j+offset) mod n]
        if a < b: return -1
        if a > b: return +1
    return 0
~~~

Each comparison may inspect n symbols across n rotations, yielding **O(n²)** worst-case time. On strings with many identical symbols, comparisons often scan far before finding a difference, so this is a real worst case.

Extra space is only O(1) when indexing via modulo; constructing `s+s` takes O(n) extra space. Materializing and keeping all n rotations uses O(n²) space. Sorting all n rotations also incurs many comparisons and is undesirable for large n.

### Example Showing Why Brute Force Looks Plausible

For `S="baca"`, we compare:

~~~text
best=0: baca
i=1:  acab < baca -> best=1
i=2:  caba > acab -> best=1
i=3:  abac < acab -> best=3
~~~

Result `best=3`. Yet for strings of a million symbols, O(n²) is unacceptable. Booth solves the exact same problem in **O(n)** by eliminating whole ranges of candidates after a single mismatch.

## 4. Booth's Idea: Two Candidates and Matched Prefix Length

A common variant of **Booth's algorithm** maintains three indices:

~~~text
i : starting position of first rotation candidate
j : starting position of second rotation candidate
k : number of consecutive equal symbols compared so far
~~~

Initialization:

~~~text
i=0, j=1, k=0
~~~

At each step, compare two symbols:

~~~text
a = S[(i+k) mod n]
b = S[(j+k) mod n]
~~~

If `a==b`, increment k and continue to the next symbol. On a mismatch:

- **`a>b`:** the rotation starting at i is worse than the rotation starting at j. Positions from i through `i+k` are also eliminated by a **range-elimination argument**, so jump i to `i+k+1`; if i reaches or passes j, set i to `j+1` to keep the two candidates distinct.
- **`a<b`:** symmetrically for j: jump j to `j+k+1`; if j reaches/passes i, set j to `i+1`.
- After every mismatch, reset `k=0`.

Stop when i or j leaves `[0,n−1]`, or when `k=n`, meaning the two rotations are completely equal. Return **`min(i,j)`**. For `n=0`, return 0 immediately without computing modulo n.

### Standard Pseudocode

~~~text
booth(S):
    n = length(S)
    if n == 0:
        return 0

    i = 0
    j = 1
    k = 0

    while i < n and j < n and k < n:
        x = S[(i+k) mod n]
        y = S[(j+k) mod n]

        if x == y:
            k = k+1
            continue

        if x > y:
            i = i+k+1
            if i <= j:
                i = j+1
        else:
            j = j+k+1
            if j <= i:
                j = i+1

        k = 0

    return min(i,j)
~~~

This is the **two-candidate variant** of Booth, distinct from the version using a KMP failure-function array in some texts. Both find the lexicographically minimal rotation in linear time; this lesson details the three-index variant because its candidate-elimination mechanism is transparent.

### Why Check `k < n`?

If all symbols of both rotations match across all n positions, we have confirmed **the two rotations are identical**. Continuing past n would loop indefinitely around the cyclic structure. Thus `k=n` is an explicit stopping condition; ties resolve to the smaller index.

### Why Keep i Distinct from j?

If one index catches up to the other, the algorithm would compare **a rotation with itself**, losing its elimination invariant. The adjustments `i<=j` and `j<=i` prevent candidate collision. Once either index reaches n, the loop terminates and the remaining candidate is the answer.

## 5. Tracing Booth on "baca"

`S="baca"`, n=4, indexed:

~~~text
Index:   0 1 2 3
Symbol:  b a c a

R0 = baca
R1 = acab
R2 = caba
R3 = abac
~~~

Trace variables `i,j,k` **before each symbol comparison**:

| Turn | i | j | k | `S[(i+k)%4]` | `S[(j+k)%4]` | Action |
| ---: | ---: | ---: | ---: | --- | --- | --- |
| 1 | 0 | 1 | 0 | b | a | `b>a` → `i=2` |
| 2 | 2 | 1 | 0 | c | a | `c>a` → `i=3` |
| 3 | 3 | 1 | 0 | a | a | `k=1` |
| 4 | 3 | 1 | 1 | b | c | `b<c` → `j=4` |

Since `j=n=4`, stop and return **`min(3,4)=3`**, minimal rotation **"abac"**.

On turn 3, both rotations start with `'a'`. The algorithm does not stop at the first symbol: it increments k to locate the **first differing position**. Seeing `'b'<'c'`, Booth knows it can discard a **whole range of candidates** on j's side.

### Another Trace: "banana"

For `S="banana"` (n=6), the minimal rotation is:

~~~text
i=5 -> abanan
~~~

Rotations starting at positions 1 and 3 also begin with `'a'`, giving `"ananab"` and `"anaban"` respectively. Deeper comparison past the first character distinguishes them:

~~~text
abanan < anaban < ananab
~~~

Booth returns index **5** without constructing or storing all six rotated strings.

## 6. Why Can We Discard the Entire Range i..i+k?

This is the core correctness argument of Booth's algorithm.

Suppose at some step we have:

~~~text
S[i+t] == S[j+t] for all t=0..k-1
S[i+k] >  S[j+k]
~~~

Indices are taken modulo n. That means the rotations at i and j share their first k symbols, while at offset k the rotation at i is larger.

Consider any shift `t` with `0≤t≤k`. Compare the rotation starting at **`i+t`** with the rotation starting at **`j+t`**:

- They still match in their **first `k−t` symbols**, due to the initial matched prefix.
- Their next symbols are `S[i+k]` and `S[j+k]`.
- Because `S[i+k]>S[j+k]`, the rotation at `i+t` is **strictly greater** than the rotation at `j+t`.

Hence every candidate starting at `i,i+1,...,i+k` has a strictly smaller rotation; **none of them can be minimal**. We may safely skip the entire range and advance i to `i+k+1`. The case `S[i+k]<S[j+k]` is symmetric: discard `j..j+k`.

The key is **skipping `k+1` candidates after scanning just up to a mismatch at offset k**, rather than testing each rotation from scratch. Adjustments keeping i and j distinct retain a valid surviving candidate and never resurrect an eliminated one.

### When Rotations Are Identical

If `k=n`, the two rotations match across all n symbols. Both achieve the exact same string value; the `argmin` rule prefers the **smaller index**. Returning `min(i,j)` matches this tie-breaking rule. On periodic strings, Booth still returns the earliest index among minimal rotations, which can be verified exhaustively on small cases.

### Correctness Under Any Alphabet

The proof uses only **total ordering comparisons between symbols** and cyclic indexing. It does not depend on whether symbols are Latin letters, integers, or code points. The essential requirement is a consistent comparator that never changes while the algorithm runs.

## 7. O(n) Time Analysis via Potential Function

Looking at the `while` loop, one might worry that resetting `k` to 0 repeatedly could cause O(n²). However, both i and j **only increase**, and every mismatch advances at least one candidate past the entire matched segment.

Define the potential:

~~~text
Phi = i + j + k
~~~

- If two symbols match, k increases by 1, so `Phi` increases by 1.
- If they differ, suppose i updates: i increases by **at least `k+1`**, and k resets to 0. The net increase in `Phi` is at least `(k+1)−k=1`. Updating j is symmetric.
- Adjusting `i=j+1` or `j=i+1` can only increase the candidate further, never decreasing `Phi`.

While the loop runs, `i,j≤n` and `k≤n`, so `Phi` is bounded by O(n). Every iteration increases `Phi` by at least 1, so there are **O(n)** iterations. Each iteration performs O(1) reads, comparisons, additions, and modulo operations, giving **O(n)** total time.

### Auxiliary Space

Given O(1) indexed access to input symbols:

- The two-pointer algorithm uses only `i,j,k` and a few temporaries: **O(1) auxiliary space**.
- Constructing `S+S` is unnecessary when using modulo.
- If `S+S` is built for convenience, building takes O(n) time and auxiliary space grows to O(n).
- If converting a Java `String` to an `int[]` of Unicode code points, conversion takes **O(n) space**; Booth's loop itself uses O(1) beyond the array.
- If returning the rotated string of length n, the output itself requires O(n) symbols; the full task cannot be called O(1) total space when including output.

### Note on Large Indices

In Java, `i,j,k` are `int`. The sum `i+k` could overflow `int` if n is close to `Integer.MAX_VALUE`. The code uses `long` addition before modulo and caps candidate indices at n to avoid `int` overflow. That is an implementation safeguard and does not change the algorithm or complexity.

## 8. Periodic Strings and Multiple Minimal Rotations

A string can have multiple starting positions producing **the same minimal rotation**. For example:

| S | Minimal positions | Minimal rotation |
| --- | --- | --- |
| `aaaa` | `0,1,2,3` | `aaaa` |
| `abab` | `0,2` | `abab` |
| `baba` | `1,3` | `abab` |
| `abcabc` | `0,3` | `abcabc` |
| `caba` | `1` | `abac` |
| `banana` | `5` | `abanan` |

Returning one position suffices to build the **minimal rotation value**. However, if a problem asks for **all indices** achieving the minimum, periodicity must be handled.

### Primitive Period p

Let p be the **shortest period dividing n** such that S consists of `n/p` repetitions of a block of length p. If S is not a repetition of a shorter block, `p=n`.

Rotations starting at i and `i+p (mod n)` are identical. If r is Booth's index, the set of all positions producing the **same minimal rotation** is:

~~~text
{(r + t*p) mod n | t=0..n/p-1}
~~~

Sort this set if ascending indices are required.

For example, `"baba"`: `p=2`, `r=1`, set `{1,3}`. `"aaaa"`: `p=1`, `r=0`, set `{0,1,2,3}`.

You can find p using KMP's prefix function:

~~~text
q = n - pi[n-1]
if n mod q == 0:
    p=q
else:
    p=n
~~~

When `n=0`, do not evaluate `pi[n-1]`; handle separately. This is an add-on when **all positions** or period detection are needed, not required by Booth when only one index is needed.

### Minimal Value Differs from Minimal Index

Two strings `"abab"` and `"baba"` share the same **minimal rotation value** `"abab"`, yet their **returned indices** are 0 and 1, respectively. Never compare two strings by their Booth index as a canonical identifier: the index depends on the original string's starting alignment.

## 9. Choosing Index Units: UTF-16 or Unicode Code Points?

In Java, `String.length()` returns the number of **UTF-16 code units**, not necessarily user-perceived characters. A non-BMP code point usually takes two `char`s.

### UTF-16 Order Matching String.compareTo

If a problem defines order as Java's `String.compareTo`, you can use:

~~~java
int n = s.length();
int value = s.charAt(index);
~~~

Run Booth over these `char` values. The resulting index is a **UTF-16 offset**, usable directly with `substring(index)`.

A code-unit rotation can start **in the middle of a surrogate pair** if the string contains emoji; the resulting string might not be well-formed Unicode, even though UTF-16 code-unit comparison is well-defined. Never silently call that rotating by Unicode code points.

### Unicode Code Point Order

If the problem unit is Unicode code points, use:

~~~java
int[] cp = s.codePoints().toArray();
~~~

Run Booth on this `int` array and build the output via `StringBuilder.appendCodePoint`. The returned index is a **position in the code-point array**, not a UTF-16 offset. `codePoints()` groups valid surrogate pairs into single code points; for malformed Unicode inputs with unpaired surrogates, define an explicit preprocessing policy.

### Locale and Grapheme Clusters

If a problem requires Vietnamese accented dictionary order, linguistic alphabetization can differ from Unicode scalar order. You must **define the comparator/token semantics** before running the algorithm. Similarly, to keep grapheme clusters intact (base letter + combining marks), segment into grapheme tokens per Unicode segmentation rules and compare tokens under the chosen order; rotating code points directly can split a cluster.

Booth operates on **any totally ordered sequence of tokens**; it does not automatically perform NFC/NFD normalization or locale collation.

## 10. Java 17: Standalone Booth Implementation

The program illustrates both comparison modes:

- `smallestUtf16Start(s)`: returns UTF-16 offset of minimal rotation in `char` order; allocates no symbol array.
- `minimalUtf16Rotation(s)`: builds the rotated string from that offset.
- `smallestCodePointStart(s)`: returns index in Unicode code points.
- `minimalCodePointRotation(s)`: builds string via `appendCodePoint`, never splitting valid surrogate pairs.
- `bruteIndex(a)`: independent O(n²) oracle for integer arrays.
- `exhaustiveCheck()`: compares Booth against brute force across **88,573 strings** of length 0–10 over a three-symbol alphabet.

Requires no external libraries beyond JDK 17. The core routine takes an `IntUnaryOperator` accessor, working for both UTF-16 `charAt` and code-point arrays without duplicating Booth's logic.

**Save the entire code to `MinimalRotationBoothDemo.java`:**

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.IntUnaryOperator;

public class MinimalRotationBoothDemo {

    // Return the smallest start index among the least rotations.
    // The symbol accessor must be stable and offer random access.
    private static int boothBy(int n, IntUnaryOperator symbolAt) {
        if (n < 0) {
            throw new IllegalArgumentException("negative length");
        }
        Objects.requireNonNull(symbolAt, "symbolAt");
        if (n == 0) {
            return 0;
        }

        int i = 0;
        int j = 1;
        int k = 0;

        while (i < n && j < n && k < n) {
            // Long arithmetic avoids int overflow in i+k or j+k.
            int ai = (int) (((long) i + k) % n);
            int bj = (int) (((long) j + k) % n);
            int a = symbolAt.applyAsInt(ai);
            int b = symbolAt.applyAsInt(bj);

            if (a == b) {
                k++;
                continue;
            }

            if (a > b) {
                // Drop candidates i through i+k.
                i = (int) Math.min((long) n, (long) i + k + 1);
                if (i <= j) {
                    i = j + 1;
                }
            } else {
                // Drop candidates j through j+k.
                j = (int) Math.min((long) n, (long) j + k + 1);
                if (j <= i) {
                    j = i + 1;
                }
            }
            k = 0;
        }

        return Math.min(i, j);
    }

    // Java String.compareTo uses UTF-16 code unit order.
    public static int smallestUtf16Start(String s) {
        Objects.requireNonNull(s, "s");
        return boothBy(s.length(), s::charAt);
    }

    public static String minimalUtf16Rotation(String s) {
        Objects.requireNonNull(s, "s");
        int i = smallestUtf16Start(s);
        return s.substring(i) + s.substring(0, i);
    }

    // The index here counts Unicode code points, not UTF-16 chars.
    public static int smallestCodePointStart(String s) {
        Objects.requireNonNull(s, "s");
        int[] cp = s.codePoints().toArray();
        return boothBy(cp.length, index -> cp[index]);
    }

    public static String minimalCodePointRotation(String s) {
        Objects.requireNonNull(s, "s");
        int[] cp = s.codePoints().toArray();
        int n = cp.length;
        if (n == 0) {
            return "";
        }
        int start = boothBy(n, index -> cp[index]);
        StringBuilder result = new StringBuilder(s.length());
        for (int t = 0; t < n; t++) {
            int at = (int) (((long) start + t) % n);
            result.appendCodePoint(cp[at]);
        }
        return result.toString();
    }

    // Deliberately independent O(n^2) reference implementation.
    private static int bruteIndex(int[] a) {
        int n = a.length;
        int best = 0;
        for (int start = 1; start < n; start++) {
            for (int offset = 0; offset < n; offset++) {
                int x = a[(start + offset) % n];
                int y = a[(best + offset) % n];
                if (x < y) {
                    best = start;
                    break;
                }
                if (x > y) {
                    break;
                }
            }
        }
        return best;
    }

    // All arrays of length 0..10 over alphabet {0,1,2}.
    private static long exhaustiveCheck() {
        long tested = 0;
        for (int n = 0; n <= 10; n++) {
            int possibilities = 1;
            for (int t = 0; t < n; t++) {
                possibilities *= 3;
            }

            for (int encoding = 0;
                    encoding < possibilities; encoding++) {
                int[] a = new int[n];
                int value = encoding;
                for (int p = 0; p < n; p++) {
                    a[p] = value % 3;
                    value /= 3;
                }

                int booth = boothBy(n, index -> a[index]);
                int brute = bruteIndex(a);
                if (booth != brute) {
                    throw new AssertionError(
                            "Mismatch n=" + n
                            + " encoding=" + encoding
                            + " Booth=" + booth
                            + " brute=" + brute);
                }
                tested++;
            }
        }
        return tested;
    }

    public static void main(String[] args) {
        List<String> cases = List.of(
                "", "a", "baca", "banana", "baba",
                "aaaa", "bbaaccaadd", "abcab");

        for (String s : cases) {
            System.out.println("[" + s + "] -> index "
                    + smallestUtf16Start(s)
                    + ", rotation ["
                    + minimalUtf16Rotation(s) + "]");
        }

        String mixed = "\uD83D\uDE00\uE000";
        System.out.println("mixed UTF-16 index = "
                + smallestUtf16Start(mixed));
        System.out.println("mixed code-point index = "
                + smallestCodePointStart(mixed));
        System.out.println("mixed code-point count = "
                + mixed.codePointCount(0, mixed.length()));

        System.out.println(
                "exhaustive test cases = " + exhaustiveCheck());
    }
}
~~~

**Compile and run:**

~~~bash
javac MinimalRotationBoothDemo.java
java MinimalRotationBoothDemo
~~~

**Exact expected stdout:**

~~~text
[] -> index 0, rotation []
[a] -> index 0, rotation [a]
[baca] -> index 3, rotation [abac]
[banana] -> index 5, rotation [abanan]
[baba] -> index 1, rotation [abab]
[aaaa] -> index 0, rotation [aaaa]
[bbaaccaadd] -> index 2, rotation [aaccaaddbb]
[abcab] -> index 3, rotation [ababc]
mixed UTF-16 index = 0
mixed code-point index = 1
mixed code-point count = 2
exhaustive test cases = 88573
~~~

### Explanation of Code Independence and Complexity

`smallestUtf16Start` uses `s::charAt`, without creating `S+S` or a symbol array, so **finding the index** alone takes O(n) time and O(1) auxiliary space relative to the input `String`.

`smallestCodePointStart` allocates `int[] cp` of m elements, where m is the code point count: O(m) time/space to prepare the data, then Booth in O(m) time and O(1) extra beyond the array. `minimalCodePointRotation` builds a `StringBuilder` and output of m code points.

The code avoids `int` overflow in `i+k` on huge strings: `(long)i+k` is reduced modulo n before casting to `int`, and advancing candidate indices uses `Math.min(n, ...)` to stay within `int` range. The linear nature of the algorithm stays unchanged.

**Never equate the two index types:** `smallestUtf16Start` and `smallestCodePointStart` can differ even on the exact same `String`. When calling `substring`, pass only UTF-16 offsets; if you hold a code-point index, convert via `s.offsetByCodePoints(0,index)` or build from the code-point array.

### Independent Brute-Force Verification

The brute function compares each rotation via modulo without using Booth's `i,j,k` logic, serving as a valid oracle on small strings. There are `3^n` strings over a three-symbol alphabet of length n; summing `n=0..10` gives:

~~~text
1 + 3 + 9 + ... + 3^10
= (3^11 - 1)/2
= 88573
~~~

The program compares Booth's **index** (not just rotation value) against brute force, thereby testing tie-breaking on periodic strings like `"aaaa"` and `"baba"` too. On mismatch, it throws `AssertionError` with `n/encoding` and both indices; otherwise it prints the count of verified cases.

## 11. Proof of Algorithm Correctness

The proof rests on three points: (1) every candidate-range elimination is safe, (2) pointers advance until only one valid candidate remains, (3) total comparisons are linear.

**Step 1 – Safe candidate elimination.** Given rotations at i and j sharing k leading symbols, if the next symbol at i is larger, every rotation from i through `i+k` is strictly greater than a corresponding rotation starting at `j+t`. None of those candidates can be **minimal**. Symmetrically, the other branch eliminates `j..j+k`.

**Step 2 – Never losing the optimal candidate.** Every advance of i or j discards only a range proven worse than another rotation. Adjustments preventing pointer collision keep two distinct candidate positions without reviving eliminated positions. Once a pointer reaches n, only the other side's candidate remains optimal; when `k=n`, the two compared rotations are equal so the smaller index is selected. Every update strictly progresses forward.

**Step 3 – Linear cost.** Potential `i+j+k` grows by at least 1 each iteration and is bounded by O(n), giving O(n) comparisons. Since each comparison and update is O(1), total time is O(n).

**Conclusion:** for `n>0` and a consistent symbol order, Booth returns the smallest index of the lexicographically minimal rotation in O(n) time and O(1) extra variables. For `n=0`, returning 0 by convention is handled directly.

### Why Is Exhaustive Testing Still Valuable?

The proof provides mathematical certainty. Exhaustive testing verifies whether the **concrete implementation** has bugs in indexing, tie-breaking, resetting k, or modulo arithmetic. Both complement each other: testing 88,573 small cases is not a general proof, yet it is highly effective at catching off-by-one bugs.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Comparing only the first symbol instead of full rotation | Fails on strings with many equal leading symbols | Compare until mismatch via k |
| Incrementing i/j by only 1 after a mismatch | Degrades to O(n²) | Skip all `k+1` candidates |
| Forgetting to reset `k=0` after mismatch | Compares wrong prefix on next pair | Reset immediately on every jump |
| Omitting `k<n` check | Can loop forever when rotations are equal | Stop when `k=n` |
| Allowing i and j to become equal | Compares a rotation with itself | Adjust `i<=j` or `j<=i` |
| Not handling `n=0` | Modulo by 0 or out-of-bounds access | Return 0 before loop |
| Returning 1-based index when 0-based is required | Wrong output | Specify 0-based indexing |
| Not defining tie-breaking | Unstable results on periodic strings | Pick smallest index |
| Calling `s.substring(i)` with a code-point index | Slices wrongly / splits surrogate | Use `offsetByCodePoints` or `appendCodePoint` |
| Treating `String.length()` as Unicode character count | Breaks on emoji | Use `codePoints` if needed |
| Comparing UTF-16 while claiming Unicode code points | Wrong ordering semantics | Choose symbol unit upfront |
| Forgetting NFC/NFD normalization | Visually identical forms differ in symbols | Normalize if contract requires |
| Using an inconsistent locale comparator | Unstable comparisons | Fix a total ordering |
| Generating all n rotations then sorting | High O(n²) memory/time | Use Booth |
| Starting at `k=1` | Skips differing first symbols | Start at `k=0` |
| Computing `int` `i+k` near `Integer.MAX_VALUE` | Potential index overflow | Use `long` arithmetic |
| Concatenating `s+s` for massive n | Wastes memory and risks array limits | Index via modulo |
| Running Booth on a string mutated mid-run | Comparisons lose consistency | Immutable input |
| Confusing rotation with string reversal | Different problem | Concatenate suffix + prefix only |
| Using Booth index as a canonical class key | Two inputs in the same rotation class have different indices | Use the minimal rotation string value |

## 13. Edge Cases to Check

### Empty String and Single Symbol

~~~text
S=""      -> index 0, rotation ""
S="a"     -> index 0, rotation "a"
~~~

The empty case has no valid position in the usual `0..n−1` sense, yet many APIs conventionally return 0 for consistency. Document the convention explicitly if an actual problem specifies otherwise.

### All Symbols Identical

~~~text
S="aaaa" -> index 0, rotation "aaaa"
~~~

Every position is optimal; return the smallest position. k grows up to n. Omitting `k<n` causes an infinite comparison loop.

### Periodic Strings

~~~text
S="abab"   -> index 0, rotation "abab"
S="baba"   -> index 1, rotation "abab"
S="abcabc" -> index 0, rotation "abcabc"
~~~

Multiple positions yield the same rotation, yet the earliest index is returned.

### Non-Periodic Strings

~~~text
S="baca"       -> index 3, rotation "abac"
S="banana"     -> index 5, rotation "abanan"
S="bbaaccaadd" -> index 2, rotation "aaccaaddbb"
S="abcab"      -> index 3, rotation "ababc"
~~~

Especially in `"banana"`, multiple positions start with `'a'`. The algorithm must compare deeply instead of mechanically picking the first `'a'`.

### Unusual Symbols and Unicode

- Uppercase and lowercase: by ASCII/Unicode values, `'A'<'a'`; do not lowercase unless required.
- Whitespace and punctuation are valid symbols if present in input.
- NUL or symbol 0 in numeric sequences is not a string terminator when explicit length n is used.
- Unicode emoji can take two UTF-16 `char`s; pick the right API.
- Strings with different Unicode normalizations can look alike yet have different code-point sequences; clarify before comparing.
- Grapheme clusters may combine a base symbol with combining marks; code-point rotation can split clusters.

## 14. Testing with Oracles and Properties

### O(n²) Oracle

On small strings, iterate over each position i and compare `rotation(S,i)` with `rotation(S,best)` symbol by symbol using modulo. If the candidate is **strictly smaller**, update `best`; on equality, keep the older position. After checking all positions, `best` is the smallest index among minimal rotations.

### Properties Worth Checking

1. If `n=0`, return 0; if `n>0`, result lies in `[0,n−1]`.
2. Returned rotation has length n and the same symbol multiset as S.
3. For every i, `rotation(S,best)≤rotation(S,i)`.
4. If multiple i achieve the minimum, `best` is the **smallest i**.
5. Booth matches the oracle across all generated small strings.
6. If S has period p, rotations at `best+tp mod n` produce the same value.
7. Rotating the input by one step leaves the **minimal value** unchanged, though `best` index shifts.
8. Running Booth on the minimal rotation string itself yields `best` index 0.
9. UTF-16 code-unit order matches `String.compareTo` across code-unit rotations.
10. Unicode code-point order matches a comparator over code-point arrays.
11. The API never mutates input; the result can be reconstructed accurately from the returned index.
12. Long all-identical strings finish in linear time without degrading to O(n²).

### Generating Random Cases

Generate strings of length `0..100` over alphabets of size 2, 3, 5, including long repeated blocks, alternating patterns, and minimal symbols near the end. For `n≤100`, verify against the O(n²) oracle. For large n, verify invariants and runtime behavior, though never treat benchmarks as a substitute for complexity proofs.

Test non-BMP Unicode code points, combining marks, and unpaired surrogates per your data policy separately. Never directly compare a code-point index against a UTF-16 index, as they have different units.

## 15. Applications in Advanced String Algorithms

### Canonicalizing Cyclic Strings

When two strings are considered equivalent if one is a **rotation** of the other, compute each string's minimal rotation and compare their canonical **values**.

~~~text
S1="abab"
S2="baba"

minRotation(S1)="abab"
minRotation(S2)="abab"

=> S1 and S2 are rotation-equivalent
~~~

This builds a **canonical representation** for cyclic sequences, such as circular buffers, idealized circular DNA models, or periodic patterns. When applying it, symbols, lengths, and comparison criteria must match.

### Equivalence-Class Grouping

Given many strings of the same length, compute each string's minimal rotation value and group by result. Strings in the same rotation class share the exact same representative regardless of starting point.

Cost per length-n string is O(n) to find the index and O(n) to build the canonical string. If hashing groups, resolve collisions semantically by string comparison when required; Booth itself is not a hash function.

### Rotation vs. Reversal

If a problem treats two strings as equivalent under both **rotation and reversal**, that is bracelet/dihedral equivalence, distinct from pure cyclic rotation. You can compare `minimalRotation(S)` against `minimalRotation(reverse(S))` and pick the smaller value **in the exact symbol unit**.

Never add reversal unless the problem specifies it, as that alters the equivalence class.

### Connections to Other Algorithms

- **KMP / prefix function:** useful for finding the primitive period p and listing all positions yielding the same rotation.
- **Duval / Lyndon factorization:** another family of techniques tied to lexicographic order and periodic strings; has linear-time minimal rotation variants.
- **Suffix array:** supports richer multi-suffix/substring queries, yet building a suffix array solely for one minimal rotation is overkill.
- **String matching:** to test whether `S2` is a rotation of `S1`, search for `S2` as a length-n substring inside `S1+S1`; when a consistent canonical value is needed, Booth is a natural choice.

## 16. Practice Exercises

1. List all rotations of `"baca"` and find the minimal index by hand.
2. List all rotations of `"banana"`; verify index 5.
3. Trace Booth's `i,j,k` table on `"baca"`.
4. Trace `i,j,k` on `"bbaaccaadd"`; verify index 2.
5. Prove that on a mismatch after k matching symbols, all `k+1` candidates can be discarded.
6. Rewrite the O(n) proof using potential `i+j+k`.
7. Implement O(n²) brute force without materializing all rotations.
8. Generate all strings of length `0..8` over `{0,1,2}`; compare Booth and brute-force indices.
9. Distinguish comparing by rotation value vs. smallest-index tie-breaking.
10. Find all optimal indices for `"aaaa"`, `"baba"`, and `"abcabc"`.
11. Use KMP prefix function to find the primitive period of `"abcabc"` and `"abab"`.
12. Given period p, prove positions separated by p yield identical rotations.
13. Implement an API returning all minimal rotation indices from p and Booth's index.
14. Write a Booth variant on `int[]` containing negative and positive integers in ascending order.
15. Implement the UTF-16 `charAt` API and verify consistency with `String.compareTo`.
16. Implement the Unicode code-point API and build output with `StringBuilder.appendCodePoint`.
17. Find an input whose code-point index differs from its UTF-16 index; explain via surrogates.
18. Test accented characters under NFC/NFD and explain why a normalization contract is required.
19. Implement string canonicalization modulo rotation and group 100 strings by equivalence class.
20. Extend equivalence to allow reversal, noting why it is no longer pure Booth.
21. Process a string of one million symbols without concatenating `S+S`; measure auxiliary memory.
22. Test large all-equal strings to confirm no infinite loop when k reaches n.
23. Introduce an experimental bug omitting `k=0` reset and find a counterexample.
24. Introduce an experimental bug allowing `i=j` and find a failing test case.
25. Explain why indices of two strings in the same rotation class need not match.
26. State the requirements on a comparator for candidate elimination to stay valid.

## 17. Checklist and Summary

Before using Booth's algorithm, check:

- Does the problem want the minimal rotation **value** or **starting index**?
- Are indices 0-based or 1-based; which index breaks ties?
- Are symbols bytes, UTF-16 `char`s, Unicode code points, or tokens?
- Is the comparator consistent and aligned with the problem's lexicographic order?
- Are `n=0`, `n=1`, all-equal strings, and periodic strings handled?
- Do candidates `i,j` always remain distinct, and is `k` bounded below n?
- On mismatch, are all `k+1` positions skipped and is `k` properly reset?
- Is `i+k` overflow avoided for huge n, and is unnecessary string doubling avoided?
- When constructing the result string, does the index unit match the string-building API?
- Has it been verified against an O(n²) oracle on small strings and special Unicode cases?

**Conclusion:** Booth's algorithm finds the **lexicographically minimal cyclic rotation** of a sequence in **O(n) time** and **O(1) auxiliary space** when O(1) symbol access is available. Its strength lies in comparing two rotations until their first differing symbol and **discarding an entire range of non-optimal starting points**, instead of testing every rotation from scratch. In Java, carefully align **UTF-16 code units** vs. **Unicode code points**, handle empty strings, manage periodic ties, and verify against brute force on small cases.
