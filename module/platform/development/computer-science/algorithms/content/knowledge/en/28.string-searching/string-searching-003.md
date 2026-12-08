# Prefix Function and the KMP Algorithm

## 1. The String-Searching Problem and Core Idea

Given a **text string** `T` of length `n` and a **pattern string** `P` of length `m`, we need to find every position `s` such that:

\[
T[s..s+m-1]=P[0..m-1].
\]

Example:

```text
T = "bananana"
P = "ana"

Occurrence positions (0-based): 1, 3, 5.
```

Occurrences **can overlap** one another. In the example above, the two occurrences of `ana` at `1` and `3` share characters of the text.

The direct approach of trying every start position and comparing character by character takes **`O(nm)` time in the worst case**. Especially when the text and pattern contain many identical characters, comparisons can repeat many times right after nearly matching the entire pattern.

**KMP (Knuth–Morris–Pratt)** improves this using an important piece of knowledge about the **pattern itself**: which beginning part of the pattern is also the ending part of the segment already matched. That knowledge is stored in the **prefix function `pi[]`**.

Thanks to the prefix function, when a comparison fails, KMP **never moves the text index backward**. It only changes the length of the currently matched pattern prefix, retaining information guaranteed to still hold. Result:

\[
\boxed{\text{Pattern preprocessing }O(m),\quad
\text{searching }O(n),\quad
\text{total }O(n+m).}
\]

This lesson explains the definition of borders and the prefix function, the `pi[j-1]` formula, the linear-time proof, how KMP finds all occurrences including overlaps, empty-pattern and Unicode cases, multi-chunk **streaming** search, a **standalone Java 17+ program**, common mistakes, and testing via independent oracles.

## 2. Prefixes, Suffixes, and Borders

For a string `S` of length `L`:

- A **prefix** of length `k` is `S[0..k-1]`.
- A **suffix** of length `k` is `S[L-k..L-1]`.
- A **proper prefix** has length **strictly less than `L`**; that is, not the whole string.
- A **proper suffix** is defined analogously; it cannot be the whole string.
- A **border** is a string that is both a **proper prefix** and a **proper suffix** of `S`.

A border can have length `0` (the empty string), but **cannot** be as long as the whole string `S`.

### 2.1. Border Example

```text
S = "ababa"

Prefix of length 1: "a"
Prefix of length 2: "ab"
Prefix of length 3: "aba"
Prefix of length 4: "abab"

Suffix of length 1: "a"
Suffix of length 2: "ba"
Suffix of length 3: "aba"
Suffix of length 4: "baba"

Non-empty borders: "a", "aba".
Longest border: "aba", length 3.
```

Hence, considering the whole `ababa`, the longest border has length `3`, not `5`.

### 2.2. Why Does a Border Help When a Comparison Fails?

Suppose during search we have matched the first `j` characters of `P` with the just-read suffix of the text:

\[
T[i-j..i-1]=P[0..j-1].
\]

When the next character `T[i]` does not equal `P[j]`, the matched segment of length `j` cannot be extended. However, a **suffix** of the just-matched segment can simultaneously be a **shorter prefix** of `P`.

If `k` is the length of the longest border of `P[0..j-1]`, we have:

\[
P[0..k-1]=P[j-k..j-1].
\]

Because the segment of length `j` matched the text, its suffix of length `k` also matches the pattern's prefix of length `k`. Thus we can set:

\[
j\gets k
\]

without re-reading already scanned text characters.

The prefix function gives this exact value `k` as:

\[
\boxed{k=pi[j-1].}
\]

**Remember:** `j` is the **number of matched pattern characters**, not the index of the last character. Therefore we must access `pi[j-1]`, not `pi[j]`.

## 3. Definition of the Prefix Function `pi[]`

Given pattern `P` of length `m`. For each position `i`, `pi[i]` is the **length of the longest border** of the prefix:

\[
P[0..i].
\]

Formally:

\[
\boxed{
pi[i]=\max\bigl\{
k:0\le k<i+1,\;
P[0..k-1]=P[i-k+1..i]
\bigr\}.
}
\]

If no non-empty border exists, `pi[i]=0`.

Basic properties:

1. `pi[0]=0`: a length-`1` segment has no non-empty border.
2. `0\le pi[i]\le i`: a border is always **strictly shorter** than the segment of length `i+1`.
3. `pi[i]` depends only on characters `P[0..i]`.
4. All positive-length borders of `P[0..i]` can be traversed via a chain of **failure links**:
   `pi[i]`, `pi[pi[i]-1]`, ... down to `0`.

### 3.1. Classic Example: P = "ababaca"

Pattern indices start at `0`:

| `i` | `P[i]` | `P[0..i]` | Longest border | `pi[i]` |
|---:|:---:|---|---|---:|
| 0 | a | a | empty | 0 |
| 1 | b | ab | empty | 0 |
| 2 | a | aba | a | 1 |
| 3 | b | abab | ab | 2 |
| 4 | a | ababa | aba | 3 |
| 5 | c | ababac | empty | 0 |
| 6 | a | ababaca | a | 1 |

Result:

```text
P  = a b a b a c a
i  = 0 1 2 3 4 5 6
pi = 0 0 1 2 3 0 1
```

Or in array form:

\[
\boxed{pi=[0,0,1,2,3,0,1].}
\]

### 3.2. Repeated-Character Example

```text
P = "aaaa"

i  = 0 1 2 3
pi = 0 1 2 3
```

For `aaaa`, the longest prefix and suffix are both `aaa`, so `pi[3]=3`.

Repeated-character patterns are important because they produce long borders and are among the inputs that make direct search repeat many comparisons.

### 3.3. Multi-Fallback Example

```text
P  = "aabaaab"
pi = [0, 1, 0, 1, 2, 2, 3]
```

The leading `aa` has border `a`. At some positions, the longest border fails to extend while a shorter border still can; thus **you must not jump `j` straight to `0` on a single mismatch**.

## 4. Computing `pi[]` in Linear Time

Idea: given `pi[0..i-1]`, we want to compute `pi[i]`.

Set:

\[
j=pi[i-1].
\]

`j` is the longest border length of the segment ending at `i-1`. Try extending that border with the new character `P[i]`.

If:

\[
P[i]=P[j],
\]

the border grows by one character:

\[
j\gets j+1.
\]

If they are unequal, the border of length `j` cannot be extended. Try the next shorter valid border:

\[
j\gets pi[j-1],
\]

and repeat until extension succeeds or `j=0`.

Pseudocode:

```text
pi[0] = 0

for i = 1 .. m-1:
    j = pi[i-1]

    while j > 0 and P[i] != P[j]:
        j = pi[j-1]

    if P[i] == P[j]:
        j = j + 1

    pi[i] = j
```

For an empty pattern `m=0`, the prefix function returns an empty array and the loop does not run; the sample code handles this case naturally.

### 4.1. Why Start from `pi[i-1]`?

Suppose `P[0..i-1]` has longest border `j`. For the new segment `P[0..i]` to have a border of length `k>0`, the two length-`k-1` parts before the last character must form a border of the previous segment.

Therefore, candidate lengths `k` can only come from borders of the previous segment **extended by one character**. The previous longest border length `pi[i-1]` is the largest valid candidate to try first.

### 4.2. Why Fall Back to `pi[j-1]` on Failure?

We are testing the border of length `j` of the previous segment. If the new character cannot extend this border, a shorter border `k<j` might still extend.

Because the length-`j` segment itself is a **prefix of the pattern**, any shorter border matching the previous segment must lie in the border chain of `P[0..j-1]`. The longest border strictly shorter than `j` is:

\[
pi[j-1].
\]

That is the **largest shorter option not yet ruled out**. If it also fails, continue:

\[
j\gets pi[j-1]
\]

on the new value of `j`.

We do not need to check every length `j-1,j-2,\ldots` from scratch: most lengths were never borders and cannot possibly be candidates.

### 4.3. Tracing Position `i=5` of `"ababaca"`

Before reading character `c` at `i=5`:

\[
j=pi[4]=3.
\]

Try:

```text
P[5] = 'c'
P[3] = 'b'     mismatch
j = pi[2] = 1

P[5] = 'c'
P[1] = 'b'     mismatch
j = pi[0] = 0

P[5] = 'c'
P[0] = 'a'     mismatch

pi[5] = 0
```

At `i=6`, `P[6]='a'` and `P[0]='a'`, so `pi[6]=1`.

### 4.4. Two Particularly Dangerous Indexing Bugs

Wrong:

```java
j = pi[j];     // wrong: j is a length, not the last index
```

Right:

```java
j = pi[j - 1]; // only when j > 0
```

Another bug:

```java
while (P.charAt(i) != P.charAt(j)) {
    j = pi[j - 1]; // can access pi[-1] if j==0
}
```

Correct: the `while` loop must include `j>0`. After exiting, compare `P[i]` with `P[j]` so `j` can increment to `1` if the pattern's first character matches.

## 5. Correctness Proof for `pi[]` and `O(m)` Complexity

### 5.1. Correctness

Assume `pi[0..i-1]` are already correct. We need the longest border of `P[0..i]`.

Any positive border of length `k` of the new segment must satisfy:

\[
P[0..k-2]=P[i-k+1..i-1],
\]

and:

\[
P[k-1]=P[i].
\]

The first condition means `k-1` is a border of the previous segment `P[0..i-1]`. We inspect the borders of the previous segment in descending order, starting at `j=pi[i-1]` and stepping along failure links `j=pi[j-1]`.

The first candidate with `P[i]=P[j]` yields a new border of length `j+1`, and because we search from largest to smallest, it is the **longest** border. If no candidate can be extended, the answer is `0`.

This proves the `pi[i]` computation is correct by induction.

### 5.2. Why Is `while` Nested Inside `for` Still `O(m)`?

Looking at a `for` loop with a nested `while`, one might mistake it for `O(m^2)`. However, variable `j` changes in only two ways:

- On a successful extension, `j` **increases by exactly 1**.
- On a failure, `j` is assigned `pi[j-1]<j`, so it **decreases by at least 1**.

Over the entire run, unit increments happen at most `m-1` times. Since `j` is non-negative, the total decrease cannot exceed the total increase plus a constant. Each `while` iteration decreases `j` by at least `1`; hence the total number of `while` iterations summed over **all `i`** is `O(m)`.

The remaining operations per `for` iteration are constant time. Therefore:

\[
\boxed{\text{Computing prefix function: }O(m)\text{ time and }O(m)\text{ space}.}
\]

This is **amortized analysis**. A single `pi[i]` computation may step back through multiple borders, but across the entire sequence it cannot step back too many times.

## 6. KMP: Using `pi[]` to Find All Occurrences

Once `pi[]` is built for pattern `P`, scan text `T` from left to right in **a single pass**.

Let `j` be the number of leading pattern characters currently matching a **suffix of the scanned portion of the text**. For the new character `c=T[i]`:

1. While `j>0` and `c\ne P[j]`, set `j=pi[j-1]`.
2. If `c=P[j]`, increment `j` by `1`.
3. If `j=m`, an occurrence of the pattern ending at `i` has been found. Start position:

\[
\boxed{start=i-m+1.}
\]

4. After reporting a match, **do not blindly reset `j` to 0**. Set:

\[
\boxed{j=pi[m-1]}
\]

to continue detecting **overlapping** occurrences.

Pseudocode for `m>0`:

```text
pi = prefixFunction(P)
j = 0

for i = 0 .. n-1:
    while j > 0 and T[i] != P[j]:
        j = pi[j-1]

    if T[i] == P[j]:
        j = j + 1

    if j == m:
        answer.add(i-m+1)
        j = pi[m-1]
```

**Why is there no out-of-bounds access when `j==m`?** Because after detecting all `m` characters, the code sets `j=pi[m-1]` **immediately inside the same iteration**, before reading the next text character. Thus entering `i+1`, `0\le j<m` always holds.

### 6.1. Example `T="ababa"`, `P="aba"`

`P="aba"` has:

\[
pi=[0,0,1].
\]

Scan:

| `i` | `T[i]` | `j` after step | Event |
|---:|:---:|---:|---|
| 0 | a | 1 | Matched `a` |
| 1 | b | 2 | Matched `ab` |
| 2 | a | 3 ⇒ 1 | Found at `0`, fall back to `pi[2]=1` |
| 3 | b | 2 | Extended suffix `ab` |
| 4 | a | 3 ⇒ 1 | Found at `2` |

Answer:

```text
T = a b a b a
P = a b a
    a b a      (starts at 2)

Positions: [0, 2]
```

If after matching at `0` we set `j=0`, we would miss the match at `2` because the two occurrences **overlap by one character**.

### 6.2. Repeated-Pattern Example

```text
T = "aaaaa"
P = "aaa"
pi = [0,1,2]

Matches at: [0,1,2].
```

Each time all `m=3` characters match, KMP sets `j=pi[2]=2`, retaining two `aa` characters as the prefix of the next occurrence. Thus it finds all three consecutive positions.

### 6.3. Multi-Occurrence Example

```text
T = "bananana"
P = "ana"

Positions: [1,3,5].
```

Do not use `indexOf` advancing by `m` after a match when **all** positions are required, because that can skip overlapping matches.

### 6.4. Example Causing Heavy Repetition in Direct Search

```text
T = "aaaaaaaaab"   (9 'a's then 'b')
P = "aaaaab"       (5 'a's then 'b')

Match at position: [4].
```

At several start positions before `4`, direct search matches runs of `a`s and then fails on the pattern's `b`. KMP uses failure links to retain the valid prefix length, never re-reading earlier `a`s in the text.

## 7. Proof of KMP Correctness and `O(n+m)` Runtime

### 7.1. Invariant While Scanning `T`

Before processing `T[i]` (with `m>0`), `j` represents the length of the **longest prefix of `P`** that is also a **suffix of `T[0..i-1]`**, after any completed matches have been recorded.

When `T[i]\ne P[j]`, the prefix of length `j+1` cannot continue. We step through shorter borders of the matched pattern prefix via `j=pi[j-1]`. Each fallback keeps a text suffix matching a pattern prefix, skipping no candidate that could produce a longer match.

When `T[i]=P[j]`, incrementing `j` by `1` forms a new prefix one character longer matching the text suffix.

When `j=m`, the last `m` characters just scanned match the whole pattern, so the start position is `i-m+1`. Assigning `j=pi[m-1]` preserves the longest border, missing no future matches whose beginning lies inside the just-found match.

Because every viable border choice is checked in descending order and no valid candidate is skipped, the algorithm finds **every occurrence** and reports no false positions.

### 7.2. Why Doesn't the Text Index Move Backward?

KMP does not restart at `i-j+1` on a mismatch. Instead of moving `i` back, it shifts `j` to a known border of the pattern; the already-read text characters are fully summarized by the currently matched prefix length.

Therefore, the outer loop increments `i` from `0` to `n-1` exactly once.

### 7.3. Bounding the `while` Loop Fallbacks

During text scanning:

- Each new character can increase `j` by at most `1`.
- Each `while` iteration decreases `j` by at least `1`.
- After a full match, assigning `j=pi[m-1]<m` is also a **decrease**, never an increase.

Since `j\ge0` throughout, total decreases in `while` and after full matches cannot exceed total increases plus a constant. Total increases are at most `n`, so total fallback steps are `O(n)`.

Combined with `pi[]` preprocessing in `O(m)`:

\[
\boxed{\text{Total KMP time: }O(m+n).}
\]

An additional `O(m)` space stores `pi[]`, and `O(occ)` stores the `occ` found positions when returning all results. If only checking **existence** or finding the **first occurrence**, it can stop early without storing a full position list.

## 8. Empty Strings, Indexing, Unicode, and API Conventions

### 8.1. Where Does an Empty Pattern Match?

An empty pattern has length `m=0`. Running the standard KMP loop and reading `P.charAt(j)` would access out of bounds. **It must be handled separately**.

This lesson adopts an explicit convention:

> **An empty pattern occurs at every character boundary of the text, including before the first character and after the last character.**

Thus for a text of length `n` (measured in the API's index units), the result is:

\[
\boxed{[0,1,\ldots,n].}
\]

Examples:

```text
findAll("abc", "") -> [0,1,2,3]
findAll("", "")    -> [0]
findAll("", "a")   -> []
```

`firstIndex` returns `0` for an empty pattern. The demo's streaming API **rejects empty patterns** to avoid defining boundaries across chunk splits and repeated empty-chunk boundary reports; use `findAll` when that case is needed.

Empty-pattern conventions vary across exams and libraries. **Always read the problem specification** before applying one.

### 8.2. 0-Based Indexing

In Java, `charAt(i)` and `substring(start,end)` use **0-based** indices; `end` is **exclusive**. For a match ending at `i` with pattern length `m`:

\[
start=i-m+1.
\]

Do not use `i-m` (off by 1) or `i` (the end position).

### 8.3. Java `String` Uses UTF-16 Code Units

In Java:

- `String.length()` is the number of **UTF-16 code units**, not necessarily visible Unicode characters.
- `charAt(i)` returns a UTF-16 `char`.
- An emoji like `🙂` typically occupies **two UTF-16 code units** (a surrogate pair).

Example:

```text
Text    = "🙂🙂"
Pattern = "🙂"

Match indices in String/UTF-16: [0,2].
```

The two emoji are at **code-point positions `0` and `1`**, yet in Java `String` indices the second emoji starts at `2`. The KMP implementation here uses `charAt`, so it returns **UTF-16 offsets**, compatible with `String.substring` and Java's UTF-16-based searches.

If a problem requires positions in **Unicode code points** or **grapheme clusters**, convert data to code-point sequences or extended character segments and manage index mapping explicitly. Do not assume `String.length()` equals the count of emoji or visible letters.

### 8.4. Case Sensitivity and Unicode Normalization

Basic KMP compares using **exact equality** between `char`s:

```text
"Hello" != "hello"
```

A single-code-point `é` and a sequence of `e` plus combining mark can look identical while having different code units. If normalization-insensitive search is needed, **normalize both text and pattern under the same policy**.

Keep in mind that normalization or case transformations can alter length, so indices in the transformed string are **not by default** positions in the original input. If original positions are required, a separate offset mapping must be maintained.

## 9. Streaming KMP: Searching Patterns Across Multiple Text Chunks

KMP is especially useful when the text is not available as one large `String`. For example, reading data from a file or network in chunks:

```text
Received chunks:
"ab"
"ab"
"aba"

Logical concatenation: "abababa"
Pattern:               "aba"

Occurrence positions: [0,2,4].
```

If you searched each chunk separately:

```text
"ab"  -> no "aba"
"ab"  -> no "aba"
"aba" -> "aba" at local offset 0
```

you would miss two occurrences **spanning chunk boundaries**.

### 9.1. Carrying KMP State Across Chunks

We only need to retain:

- Pattern `P` and array `pi[]`.
- `j`: number of pattern characters matched after the previous chunk.
- `processed`: total number of text character units read so far.

When a new chunk arrives, process its characters sequentially just like normal KMP, **without resetting `j`**. When a full match occurs:

\[
start=processed-m.
\]

Here `processed` is incremented upon consuming the character that completes the match.

### 9.2. Streaming Complexity

If total data across all chunks has `N` UTF-16 units:

- Compute `pi[]` once: `O(m)`.
- Process `N` characters total: `O(N)`.
- KMP state stores `O(m)` memory, excluding returned match lists.
- A single match can span multiple chunks and still be detected accurately.

Calling `feed("")` with an empty chunk leaves state unchanged and produces no results. This matters when inputs include zero-length chunk deliveries.

### 9.3. Warning on UTF-16 Boundaries

The Java streaming example accepts `String` chunks in UTF-16 units. If a surrogate pair is split across two chunks, the code still matches code unit by code unit across the boundary, matching the **UTF-16 literal matching** contract.

If the goal is interpreting/normalizing Unicode at the code-point or grapheme level, input segmentation and surrogate reassembly must be performed properly before pattern matching; do not treat every Java `char` as a complete code point.

## 10. Complete Java 17+: Prefix Function, KMP, and Streaming

The standalone program below provides:

1. `prefixFunction(String p)` computes the full `pi[]` array.
2. `findAll(String text,String pattern)` returns **all matching positions**, including overlaps; convention matches empty patterns at all boundaries.
3. `firstIndex(String text,String pattern)` returns the first position, or `-1` if absent; returns `0` for an empty pattern.
4. `StreamMatcher.feed(String chunk)` accepts consecutive text chunks, keeps state `j`, and returns **absolute** positions as `long`; streaming patterns must be non-empty.
5. `brutePrefix` and `bruteFindAll` are two **independent testing oracles** using per-position comparison without KMP's recurrence.
6. Seeded tests over **3,000 random string pairs**, cross-checking prefix arrays, position lists, first matches, and streaming results across randomly sliced chunks.

**Contract:** methods reject `null` with `NullPointerException`; they are **case-sensitive** and return **UTF-16** indices, matching `String.charAt`. The code performs no normalization, does not mutate inputs, and requires no libraries beyond Java 17.

Create **`KmpPrefixFunctionDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public final class KmpPrefixFunctionDemo {
    private KmpPrefixFunctionDemo() {
    }

    // pi[i] = length of the longest border of p[0..i].
    public static int[] prefixFunction(String p) {
        Objects.requireNonNull(p, "pattern");

        int m = p.length();
        int[] pi = new int[m];

        for (int i = 1; i < m; i++) {
            int j = pi[i - 1];

            while (j > 0 && p.charAt(i) != p.charAt(j)) {
                j = pi[j - 1];
            }
            if (p.charAt(i) == p.charAt(j)) {
                j++;
            }
            pi[i] = j;
        }
        return pi;
    }

    // All occurrences, including overlapping ones.
    // Empty pattern matches at n+1 boundaries: 0..n.
    public static List<Integer> findAll(
            String text, String pattern) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int n = text.length();
        int m = pattern.length();
        List<Integer> hits = new ArrayList<>();

        if (m == 0) {
            for (int i = 0; i <= n; i++) {
                hits.add(i);
            }
            return hits;
        }

        int[] pi = prefixFunction(pattern);
        int j = 0;

        for (int i = 0; i < n; i++) {
            char c = text.charAt(i);

            while (j > 0 && c != pattern.charAt(j)) {
                j = pi[j - 1];
            }
            if (c == pattern.charAt(j)) {
                j++;
            }

            if (j == m) {
                hits.add(i - m + 1);
                j = pi[m - 1];
            }
        }
        return hits;
    }

    // First occurrence only; no need to collect all results.
    public static int firstIndex(
            String text, String pattern) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int n = text.length();
        int m = pattern.length();
        if (m == 0) {
            return 0;
        }

        int[] pi = prefixFunction(pattern);
        int j = 0;

        for (int i = 0; i < n; i++) {
            char c = text.charAt(i);
            while (j > 0 && c != pattern.charAt(j)) {
                j = pi[j - 1];
            }
            if (c == pattern.charAt(j)) {
                j++;
            }
            if (j == m) {
                return i - m + 1;
            }
        }
        return -1;
    }

    // Call feed repeatedly on consecutive chunks
    // of the SAME text stream. Accepts non-empty patterns only.
    public static final class StreamMatcher {
        private final String pattern;
        private final int[] pi;

        private int matched;
        private long processed;

        public StreamMatcher(String pattern) {
            this.pattern = Objects.requireNonNull(
                pattern, "pattern"
            );
            if (pattern.isEmpty()) {
                throw new IllegalArgumentException(
                    "stream pattern must be nonempty"
                );
            }

            this.pi = prefixFunction(pattern);
            this.matched = 0;
            this.processed = 0L;
        }

        // Returned positions are UTF-16 offsets from the start of the stream.
        public List<Long> feed(String chunk) {
            Objects.requireNonNull(chunk, "chunk");
            List<Long> hits = new ArrayList<>();
            int m = pattern.length();

            for (int i = 0; i < chunk.length(); i++) {
                char c = chunk.charAt(i);

                while (matched > 0
                        && c != pattern.charAt(matched)) {
                    matched = pi[matched - 1];
                }
                if (c == pattern.charAt(matched)) {
                    matched++;
                }

                processed = Math.addExact(processed, 1L);
                if (matched == m) {
                    hits.add(processed - m);
                    matched = pi[m - 1];
                }
            }
            return hits;
        }

        public long processedUnits() {
            return processed;
        }
    }

    // Oracle WITHOUT KMP: checks every proper border.
    private static int[] brutePrefix(String p) {
        int m = p.length();
        int[] result = new int[m];

        for (int i = 0; i < m; i++) {
            // Prefix p[0..i] has length i+1.
            // Proper border has length at most i.
            for (int k = i; k >= 1; k--) {
                boolean same = true;

                for (int x = 0; x < k; x++) {
                    if (p.charAt(x)
                            != p.charAt(i - k + 1 + x)) {
                        same = false;
                        break;
                    }
                }
                if (same) {
                    result[i] = k;
                    break;
                }
            }
        }
        return result;
    }

    // Oracle WITHOUT KMP: compares every position.
    private static List<Integer> bruteFindAll(
            String text, String p) {
        List<Integer> hits = new ArrayList<>();

        for (int start = 0;
                start <= text.length() - p.length();
                start++) {
            if (text.regionMatches(
                    start, p, 0, p.length())) {
                hits.add(start);
            }
        }
        return hits;
    }

    private static String randomWord(
            Random random, int length) {
        String alphabet = "aabccà";
        StringBuilder result = new StringBuilder(length);

        for (int i = 0; i < length; i++) {
            result.append(
                alphabet.charAt(
                    random.nextInt(alphabet.length()))
            );
        }
        return result.toString();
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        System.out.println(
            "pi(ababaca): "
            + Arrays.toString(prefixFunction("ababaca"))
        );
        System.out.println(
            "pi(aaaa): "
            + Arrays.toString(prefixFunction("aaaa"))
        );
        System.out.println(
            "pi(aabaaab): "
            + Arrays.toString(prefixFunction("aabaaab"))
        );

        System.out.println(
            "bananana / ana: "
            + findAll("bananana", "ana")
        );
        System.out.println(
            "ababa / aba: "
            + findAll("ababa", "aba")
        );
        System.out.println(
            "aaaaa / aaa: "
            + findAll("aaaaa", "aaa")
        );
        System.out.println(
            "abababababa / ababa: "
            + findAll("abababababa", "ababa")
        );
        System.out.println(
            "xyxy / xyz: "
            + findAll("xyxy", "xyz")
        );
        System.out.println(
            "abc / empty: " + findAll("abc", "")
        );
        System.out.println(
            "empty / empty: " + findAll("", "")
        );
        System.out.println(
            "first(bananana,ana): "
            + firstIndex("bananana", "ana")
        );
        System.out.println(
            "Unicode UTF-16 offsets: "
            + findAll("🙂🙂", "🙂")
        );

        StreamMatcher stream = new StreamMatcher("aba");
        List<Long> h1 = stream.feed("ab");
        List<Long> h2 = stream.feed("ab");
        List<Long> h3 = stream.feed("aba");

        System.out.println(
            "Stream hits: " + h1 + " | "
            + h2 + " | " + h3
        );
        System.out.println(
            "Stream processed units: "
            + stream.processedUnits()
        );

        boolean emptyStreamingRejected = false;
        try {
            new StreamMatcher("");
        } catch (IllegalArgumentException expected) {
            emptyStreamingRejected = true;
        }
        System.out.println(
            "Empty streaming pattern rejected: "
            + emptyStreamingRejected
        );

        Random random = new Random(368L);
        int ordinaryChecks = 0;
        int streamingChecks = 0;

        for (int trial = 0; trial < 3_000; trial++) {
            int textLength = random.nextInt(40);
            int patternLength = random.nextInt(16);
            String text = randomWord(random, textLength);
            String pattern = randomWord(random, patternLength);

            int[] actualPi = prefixFunction(pattern);
            int[] expectedPi = brutePrefix(pattern);
            require(Arrays.equals(actualPi, expectedPi),
                "prefix-function mismatch trial=" + trial
            );

            List<Integer> actual =
                findAll(text, pattern);
            List<Integer> expected =
                bruteFindAll(text, pattern);
            require(actual.equals(expected),
                "KMP matches mismatch trial=" + trial
            );

            int expectedFirst = expected.isEmpty()
                ? -1 : expected.get(0);
            require(firstIndex(text, pattern) == expectedFirst,
                "first-index mismatch trial=" + trial
            );
            ordinaryChecks++;

            // Streaming requires a non-empty pattern.
            String streamPattern = pattern.isEmpty()
                ? "a" : pattern;
            StreamMatcher matcher =
                new StreamMatcher(streamPattern);

            List<Long> streamHits = new ArrayList<>();
            int at = 0;

            while (at < text.length()) {
                int remaining = text.length() - at;
                int take = 1 + random.nextInt(
                    Math.min(remaining, 7)
                );

                streamHits.addAll(
                    matcher.feed(text.substring(at, at + take))
                );
                at += take;

                if (at % 4 == 0) {
                    streamHits.addAll(matcher.feed(""));
                }
            }
            streamHits.addAll(matcher.feed(""));

            List<Long> expectedStream = new ArrayList<>();
            for (int hit : bruteFindAll(text, streamPattern)) {
                expectedStream.add((long) hit);
            }
            require(streamHits.equals(expectedStream),
                "streaming mismatch trial=" + trial
            );
            require(matcher.processedUnits() == text.length(),
                "stream offset mismatch trial=" + trial
            );
            streamingChecks++;
        }

        System.out.println(
            "Random prefix/search checks: "
            + ordinaryChecks
        );
        System.out.println(
            "Random streaming checks: "
            + streamingChecks
        );
    }
}
```

Compile and run on **JDK 17 or later**:

```bash
javac -encoding UTF-8 KmpPrefixFunctionDemo.java
java KmpPrefixFunctionDemo
```

**Expected stdout:**

```text
pi(ababaca): [0, 0, 1, 2, 3, 0, 1]
pi(aaaa): [0, 1, 2, 3]
pi(aabaaab): [0, 1, 0, 1, 2, 2, 3]
bananana / ana: [1, 3, 5]
ababa / aba: [0, 2]
aaaaa / aaa: [0, 1, 2]
abababababa / ababa: [0, 2, 4, 6]
xyxy / xyz: []
abc / empty: [0, 1, 2, 3]
empty / empty: [0]
first(bananana,ana): 1
Unicode UTF-16 offsets: [0, 2]
Stream hits: [] | [0] | [2, 4]
Stream processed units: 7
Empty streaming pattern rejected: true
Random prefix/search checks: 3000
Random streaming checks: 3000
```

### 10.1. Why Is Java `charAt` Safe Inside the `while` Loop?

In `prefixFunction`, before comparing `p.charAt(j)`, we have `j=pi[i-1]\le i-1<m`. On fallback, `j` only gets smaller. On a successful match incrementing `j`, the maximum value in iteration `i` is `i<m`.

In `findAll` and `firstIndex`, the `m=0` case is handled separately. For `m>0`, once `j` reaches `m`, the code immediately reports the match and lowers `j=pi[m-1]<m` before moving to the next text character.

In `StreamMatcher`, the constructor rejects empty patterns and `feed` likewise resets `matched` immediately upon a full match. `pattern.charAt(m)` is never accessed.

### 10.2. Why Does Streaming Find Two Cross-Boundary Matches?

`StreamMatcher` retains `matched` across chunks. For the three chunks `"ab"`, `"ab"`, `"aba"`:

- Chunk 1: two characters `"ab"` matched, not yet a full pattern ⇒ `[]`.
- Chunk 2: reading the leading `a` completes the pattern starting at `0` ⇒ `[0]`; border state remains `1` to continue.
- Chunk 3: sequentially completes two matches starting at `2` and `4` ⇒ `[2,4]`.

A total of `7` code units were read and positions `[0,2,4]` were found, identical to searching `"abababa"` in one pass.

### 10.3. Distinguishing the Oracle from KMP

`brutePrefix` checks every proper border by character-by-character comparison. `bruteFindAll` tests every start position via `String.regionMatches`. **Neither uses KMP's failure-link table**.

If KMP computes `pi[]` incorrectly or mishandles a fallback and skips an overlapping position, results are very likely to disagree with the oracle on random inputs. Testing this way is far more meaningful than running **two identical KMP copies** against each other.

### 10.4. Java Source and Console Encoding

The Java code uses Unicode literals in test data, including `à` and emoji. Running `javac -encoding UTF-8` ensures the compiler reads the source file in UTF-8.

The program outputs mostly numbers and ASCII symbols; how Vietnamese accents display when printed depends on terminal settings. **The returned indices remain UTF-16 offsets**, unaffected by terminal display settings.

## 11. Complexity and Practical Cost

Let `n=|T|`, `m=|P|`, and `occ` be the number of occurrences of the pattern.

| Task | Time | Auxiliary Space |
|---|---|---|
| Compute `pi[]` | `O(m)` | `O(m)` |
| Find first with KMP | `O(m+n)` worst-case | `O(m)` |
| Find all with KMP | `O(m+n+occ)` including output recording | `O(m+occ)` |
| Streaming over `N` total characters | `O(m+N+occ)` | `O(m)` state, plus per-chunk outputs |
| Brute-force matching at every position | `O(nm)` worst-case | `O(1)` if only boolean existence |
| Brute-force prefix oracle | `O(m^3)` worst-case | `O(m)` |
| KMP with empty pattern under this contract | `O(n)` to list `n+1` positions | `O(n)` for result |

For an empty pattern, there are `n+1` matching positions, so if an API must **return the full list**, merely allocating that list costs `O(n)` space and time. To check **whether an empty pattern exists**, you can immediately return `true`.

### 11.1. Why Isn't KMP Always Fastest on Real-World Text?

The `O(n+m)` complexity is a strong **worst-case** guarantee. In practice, there are also:

- Overhead of building `pi[]`, allocating the array and the position list.
- Memory optimizations, vectorization, and internal heuristics inside `String.indexOf`.
- Very short patterns, small texts, or one-off searches.

Therefore, in ordinary Java application code simply locating a substring, `String.indexOf` is often simpler and worth considering. KMP shines when you need **linear worst-case understanding**, streaming data, searching many texts with one pattern, or solving algorithmic problems with explicit complexity bounds.

Never claim KMP outperforms every library implementation on all inputs.

### 11.2. One Pattern, Multiple Texts

Given one pattern `P` and multiple texts `T_1,\ldots,T_q`, you can compute `pi[]` **once**, then search each text in turn:

\[
O\left(m+\sum_{i=1}^{q}|T_i|+
\text{total occurrences}\right).
\]

`findAll` above recomputes `pi[]` on each call for standalone clarity. To optimize searching many texts sharing a pattern, encapsulate `P` and `pi[]` in an immutable matcher object, and allocate a fresh `j` variable per search/stream.

**Never share a single mutable `j` across two independent texts** unless you intend the second text to be treated as a continuation of the first.

## 12. Prefix Function Beyond Searching: Borders, Periods, and String Structure

The `pi[]` function solves several other string problems beyond KMP.

### 12.1. Listing All Borders of the Whole String

If `m>0`, the longest positive border of the entire string is:

\[
k=pi[m-1].
\]

To list all remaining borders, iterate:

```text
while k > 0:
    record k
    k = pi[k-1]
```

Example for `S="ababa"`:

```text
pi = [0,0,1,2,3]

k=3 -> border "aba"
k=1 -> border "a"
k=0 -> stop

Positive border lengths: [3,1].
```

The failure-link chain lists the actual borders of the whole string, not every length from `1` to `m-1`.

### 12.2. Periods and String Repetition

For string `S` of length `m>0`, set:

\[
p=m-pi[m-1].
\]

This is a **candidate period length**. If:

\[
m\bmod p=0
\]

and `p<m`, then string `S` is formed by repeating a block of length `p` at least twice.

Example:

```text
S="ababab"
m=6
pi[m-1]=4
p=6-4=2

6 % 2 == 0, S="ab" repeated 3 times.
```

For `S="ababa"`, `p=5-3=2` but `5\bmod2\ne0`, so the whole string cannot be written as an **exact integer repetition** of a block of length `2`. Still, `2` is a period in the sense that characters match wherever both indices exist. Distinguish **having a period** from **being an integer power of a substring**.

### 12.3. Counting Prefix Occurrences as Suffixes of Prefixes

In advanced problems, `pi[]` can count how many times each prefix length appears as a suffix of segments `S[0..i]`. One can tally occurrences of `pi[i]` and propagate counts backward along failure links, then add one for the prefix itself.

Distinguish **counting occurrences of every prefix** from **listing borders of the whole string**; they are related but not identical.

## 13. What Does KMP Not Do?

KMP solves one exact problem: **finding a fixed pattern in a text under character equality**, in linear time.

It does not by itself solve:

- **Finding any of many patterns** with preprocessing optimal in total pattern length: consider **Aho–Corasick**.
- **Approximate matching** allowing substitutions, deletions, or insertions: needs edit distance or approximate matching algorithms.
- **Full wildcard/regex matching** like `a.*b`: needs a different model.
- **Longest common substring** between two strings in the general sense.
- **Case-insensitive search or Unicode normalization** without an explicitly defined preprocessing step.

**Do not treat KMP as a black box for every problem mentioning “strings”.** Determine whether the problem requires single-pattern literal matching, multi-pattern matching, approximate matching, period counting, or another structural property.

## 14. Testing: Comparing Against Direct Methods Across Diverse Inputs

A strong test suite for KMP should verify both the **`pi` table** and **match positions**; checking final positions alone is insufficient because a buggy `pi` table can still pass easy patterns by luck.

### 14.1. Independent `pi[]` Testing

For a small pattern `P`, the oracle does:

1. At each `i`, test lengths `k=i,i-1,\ldots,1`.
2. Directly compare `P[0..k-1]` with the length-`k` suffix of `P[0..i]`.
3. Stop at the first matching `k`, or return `0`.

This is slow, yet uses **no failure links**, making it ideal for validating the linear `pi[]` algorithm.

### 14.2. Independent Match-Position Testing

For every start position `s=0..n-m`, directly compare `T[s..s+m-1]` with `P`. If equal, add `s` to the list.

For an empty pattern, the loop inspects `s=0..n`, matching the all-boundaries policy.

Then compare the **entire ordered list** against KMP's output, not just the count. That catches missed overlaps or off-by-one shifts.

### 14.3. Testing Streaming by Random Chunk Splitting

For each text, generate multiple partitions into consecutive chunks of varying sizes, possibly including empty chunks. Call `feed` sequentially, concatenate the **result lists**, and compare against direct search on the whole text.

This verifies two invariants:

- `matched` is preserved accurately across chunk boundaries.
- `processed` tracks total units read accurately; reported positions must be **global offsets**, not chunk-local offsets.

### 14.4. Essential Edge Cases

```text
Empty pattern:
  text="abc", p="" -> [0,1,2,3]
  text="",    p="" -> [0]

Empty text, non-empty pattern:
  text="", p="a" -> []

Pattern longer than text:
  text="ab", p="aba" -> []

Pattern equal in length to text:
  text="abc", p="abc" -> [0]

No occurrence:
  text="xyxy", p="xyz" -> []

Multiple overlaps:
  text="ababa", p="aba" -> [0,2]
  text="aaaaa", p="aaa" -> [0,1,2]

Repeated characters:
  p="aaaa" -> pi=[0,1,2,3]

Multi-level borders:
  p="ababaca" -> pi=[0,0,1,2,3,0,1]

Mismatch after almost the entire pattern:
  text="aaaaaaaaab", p="aaaaab" -> [4]

Unicode UTF-16 indices:
  text="🙂🙂", p="🙂" -> [0,2]

Streaming across boundaries:
  chunks="ab","ab","aba", p="aba" -> [0,2,4]

Streaming empty chunk:
  feed("") leaves processed and matched unchanged

Empty streaming pattern:
  rejected with IllegalArgumentException
```

For random data, use a small alphabet like `a,b,c` to generate **frequent repeats and deep borders**, rather than large random character sets that rarely match. Adding a Vietnamese accented letter like `à` helps check handling of basic UTF-16 character units.

### 14.5. Sample Java Test Results

The program generates 3,000 text/pattern pairs using `Random(368L)`. For each pair:

- `prefixFunction` is compared with `brutePrefix`.
- `findAll` is compared with `bruteFindAll`.
- `firstIndex` is compared with the oracle's first position.
- A non-empty pattern is fed to `StreamMatcher`; the text is sliced into random chunks with occasional empty chunks, and absolute positions are compared with the oracle.

Hence the final lines print:

```text
Random prefix/search checks: 3000
Random streaming checks: 3000
```

Cross-checks uncover implementation bugs, though they **do not replace mathematical proofs** of the recurrence and linear runtime.

## 15. Common KMP Bugs and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Defining `pi[i]` as a border equal to the whole slice | Wrong `pi[i]=i+1`, can cause non-decreasing failure loops | Consider **proper borders** only |
| Confusing `pi[i]` as a character index instead of a border length | Wrong fallback steps | Remember `pi[i]` is a **length** |
| Writing `j=pi[j]` on mismatch | Off-by-one index, may fail to decrease or go out of bounds | Use **`j=pi[j-1]`** |
| Reading `pi[j-1]` when `j=0` | Negative array index | Guard with `while(j>0 && ...)` |
| Resetting `j=0` on every mismatch | Skips shorter valid borders | Traverse the failure-link chain |
| Stepping text index `i` backward on mismatch | Loses linear time, error-prone | Only update `j`; `i` advances once |
| Forgetting to increment `j` when characters match | Never reaches a full match | Compare `P[j]` and increment on match |
| Not resetting `j` after a full match | Next step reads `P[m]` out of bounds | Set `j=pi[m-1]` immediately |
| Setting `j=0` after a full match | Misses overlapping occurrences | Retain border `pi[m-1]` |
| Recording start position as `i-m` | Off by one | Use **`i-m+1`** |
| Not handling empty patterns | `charAt(0)` crash or wrong semantics | Define and handle separately |
| Looping `i<=n` when scanning text | Out-of-bounds read past the end | For characters: `0<=i<n` |
| Counting Java `String` chars as code points | Wrong offsets for emoji/surrogate pairs | Specify UTF-16 index or convert |
| Normalizing strings and returning original offsets unchanged | May report wrong positions | Maintain an offset map |
| Streaming resets `matched=0` per chunk | Misses matches spanning boundaries | Preserve KMP state |
| Streaming uses chunk-local indices as global positions | Later matches have wrong offsets | Track cumulative `processed` |
| Testing only one non-overlapping example | Misses full-match fallback bugs | Test `ababa/aba` and `aaaaa/aaa` |
| Testing KMP against an identical KMP copy | Both copies can share the same bug | Use a position-by-position oracle |
| Using KMP for approximate or regex matching | Solves the wrong problem | Pick an algorithm for the right model |
| Ignoring the cost of building a full match list | Uses `O(n)` space when matches are dense | Return an iterator/callback if streaming |
| Claiming always faster than `String.indexOf` | No guarantee on constant factors | Distinguish worst-case from practical speed |

## 16. Practice Exercises with Answers

**Exercise 1.** What is a border? Does the entire string count as a border of itself?

*Answer:* A border is a string that is both a proper prefix and a proper suffix. **No**, the entire string does not count; a border must be strictly shorter than the string.

**Exercise 2.** Compute `pi[]` for `P="aaaa"`.

*Answer:* `[0,1,2,3]`.

**Exercise 3.** Compute `pi[]` for `P="ababaca"`.

*Answer:* `[0,0,1,2,3,0,1]`.

**Exercise 4.** Why does `j` drop from `3` to `1` and then `0` at `i=5` of `ababaca`?

*Answer:* `P[5]='c'` mismatches `P[3]='b'`, so `j=pi[2]=1`; still mismatches `P[1]='b'`, so `j=pi[0]=0`. `c` does not equal `P[0]='a'`, giving `pi[5]=0`.

**Exercise 5.** When `j=5` leading pattern characters have matched and the next text character mismatches, which entry of `pi` is read first?

*Answer:* `pi[4]`, i.e., `pi[j-1]`.

**Exercise 6.** `T="ababa"`, `P="aba"`. How many matches and where?

*Answer:* 2 matches at `[0,2]`; they overlap.

**Exercise 7.** `T="aaaaa"`, `P="aaa"`. Match positions?

*Answer:* `[0,1,2]`.

**Exercise 8.** When KMP finds a complete match at `i=12` for a pattern of length `m=5`, what is the start position?

*Answer:* `12-5+1=8`.

**Exercise 9.** Why shouldn't `j=0` be set after a full match?

*Answer:* It can miss overlapping matches; the pattern's longest border can continue matching the text. Set `j=pi[m-1]`.

**Exercise 10.** Pattern `P="aba"` has `pi=[0,0,1]`. After a full match, what does `j` become?

*Answer:* `pi[2]=1`.

**Exercise 11.** Why is building `pi[]` with `while` inside `for` still `O(m)`?

*Answer:* Total increments of `j` are at most `m-1`; each `while` step decreases `j` by at least `1`, and `j` stays non-negative. Thus total decreases across all iterations are `O(m)`.

**Exercise 12.** What is KMP's complexity for searching a text of length `n` and pattern of length `m`?

*Answer:* `O(n+m)` processing time, plus `O(occ)` to record all results when returning all matches; auxiliary space `O(m+occ)` for the `pi` array and position list.

**Exercise 13.** What is `findAll("abc","")` under this lesson's contract?

*Answer:* `[0,1,2,3]`.

**Exercise 14.** What is `findAll("","")`?

*Answer:* `[0]`.

**Exercise 15.** The string `🙂🙂` has two emoji. Why does searching `🙂` with `charAt` return `[0,2]` instead of `[0,1]`?

*Answer:* Java `String` indices count **UTF-16 units**; each of these emoji consists of two code units.

**Exercise 16.** Why must `StreamMatcher` preserve `matched` across `feed` calls?

*Answer:* An occurrence of the pattern can start at the end of a previous chunk and finish in a later chunk. Resetting would drop cross-boundary matches.

**Exercise 17.** Given chunks `"ab","ab","aba"` and pattern `"aba"`, what are the absolute match positions?

*Answer:* `[0,2,4]`.

**Exercise 18.** What positive borders does `P="ababa"` have?

*Answer:* `"aba"` (length 3) and `"a"` (length 1). Follow `pi[4]=3` then `pi[2]=1`.

**Exercise 19.** Can `S="ababab"` be written as an integer repetition of a substring?

*Answer:* Yes; `m=6`, `pi[5]=4`, `p=m-pi[5]=2`, `6\bmod2=0`, so `"ab"` repeated 3 times.

**Exercise 20.** Why is `"ababa"` not considered an integer repetition of `"ab"`, even though it has period `2`?

*Answer:* Length `5` is not divisible by `2`. It has periodicity at comparable positions, but is not an integer number of full `"ab"` blocks.

**Exercise 21.** With an empty pattern and text of length `n`, why does returning all results take `O(n)` space?

*Answer:* Under this lesson's convention there are `n+1` matching positions; the output list itself holds `n+1` elements.

**Exercise 22.** To find **many patterns** in one large text, should you run KMP separately for each pattern or consider another structure?

*Answer:* Running KMP per pattern is always valid for each pattern individually, but when the pattern count is large consider **Aho–Corasick** to share work; base the choice on specific constraints.

## 17. Checklist When Solving KMP Problems

1. Does the problem ask for one literal pattern, or multiple patterns / regex / approximate matching?
2. Are lengths `n,m` understood properly, with 0-based indexing?
3. Are **proper prefix/suffix** and border distinguished without taking the whole string?
4. Is `pi[i]` understood as the **length of the longest border** of `P[0..i]`?
5. Do `pi[0]=0` and `0\le pi[i]\le i` hold?
6. Computing `pi`: start at `j=pi[i-1]`, fallback `j=pi[j-1]` while `j>0`?
7. When characters match, does `j` increment by exactly `1`?
8. During search, does text index `i` move linearly forward without stepping back on mismatch?
9. When `j=m`, is `i-m+1` added to results?
10. After a full match, is `j=pi[m-1]` restored to detect **overlaps**?
11. Is the empty-pattern case handled per the exact contract?
12. Have you tested empty text, pattern longer than text, no matches, and match at position `0`?
13. Have you tested self-repeating patterns like `aaaa` and multi-level borders like `ababaca`?
14. If streaming, are `matched` and `processed` preserved across chunk boundaries?
15. In Java, are returned positions **UTF-16 code-unit offsets**, not confused with Unicode code points?
16. If case-insensitivity/normalization is needed, are the transformation policy and offset mapping defined?
17. Are `O(n+m)` processing and `O(occ)` output storage/reporting distinguished?
18. Have you verified against a brute-force oracle checking every border and position on small strings?
19. Can you trace a failure-link chain on a mismatch rather than merely copying code?
20. Are match positions kept in ascending order without dropping overlapping results?

## Takeaway

Prefix function:

\[
\boxed{
pi[i]=\text{length of the longest proper border of }P[0..i].
}
\]

When trying to extend a border and characters mismatch, **do not restart from scratch**:

\[
\boxed{j\gets pi[j-1]\quad\text{(only when }j>0\text{)}.}
\]

During search, advance text index `i` from left to right and update `j` via failure links. Upon matching all `m` pattern characters ending at position `i`:

\[
\boxed{start=i-m+1,\qquad j\gets pi[m-1].}
\]

Resetting to `pi[m-1]` captures all **overlapping** occurrences.

\[
\boxed{
\text{KMP: time }O(n+m),\
\text{preprocessing space }O(m).
}
\]

For Java `String`, remember indices are **UTF-16 offsets**, handle empty patterns separately, and state the policy clearly. **KMP is fast not because it skips checking characters, but because it exploits known borders to avoid redundant comparisons.**
