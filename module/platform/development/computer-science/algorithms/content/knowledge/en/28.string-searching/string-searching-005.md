# Rolling Hash and the Rabin–Karp Algorithm

## Learning Objectives

**Rolling hash** is a technique for updating the hash code of a string window when the window shifts one position to the right without re-reading the entire window. **Rabin–Karp** applies this technique to find the occurrences of a **pattern** in a **text**. This material belongs to the **String Searching** group.

This lesson focuses on: polynomial hashing, the O(1) rolling formula, choosing bases/moduli, **hash collisions**, exact match verification, edge cases, correctness proofs, time analysis, **Java 17+** code, and exercises. Key point to remember: **equal hashes do not guarantee that two text segments are equal**. Actual character comparison eliminates false positives, though it increases the worst-case time bound.

After this lesson, you will be able to:

1. Formulate the problem of finding all match positions, including overlapping matches.
2. Compute a polynomial hash iteratively and apply modulo arithmetic properly.
3. Derive the formula for removing the outgoing character, multiplying by the base, and adding the incoming character.
4. Distinguish **O(n+m) hash scanning** time from **O(Cm) candidate verification** time.
5. Implement two moduli and exact comparison to guarantee accurate results.
6. Handle empty patterns, patterns longer than the text, UTF-16 emoji, and case sensitivity.
7. Recognize when KMP, Z-function, or prefix hashing is more suitable.
8. Validate code using independent test suites.

---

## 1. Problem Statement

Given `text` of length `n` and `pattern` of length `m`. We need to find all starting indices `i` such that:

\[
0\le i\le n-m,
\]

and:

\[
text[i+j]=pattern[j]\quad \text{for all }0\le j<m.
\]

Indices in this lesson are **0-based**. The slice `text[i..i+m)` contains the `m` characters at positions `i` through `i+m−1`.

Example:

```text
text = "abracadabra"
pattern = "abra"
Result: [0, 7]
```

Positions 0 and 7 both begin a slice of length 4 equal to `"abra"`.

### Overlapping Matches

```text
text = "aaaaa"
pattern = "aa"

Position 0: aa
Position 1: aa
Position 2: aa
Position 3: aa

Result: [0, 1, 2, 3]
```

A match at `i` must not skip position `i+1`. Jumping forward by `m` after seeing a match misses **overlapping** occurrences. In this lesson we always find **all** matches.

### Empty Pattern and Pattern Longer Than Text

Program conventions:

- If `m=0`, the empty string matches at **every code-unit boundary**, namely positions `0,1,...,n`. For `text="abc"`, the result is `[0,1,2,3]`.
- If both `text` and `pattern` are empty, the result is `[0]`.
- If `m>n`, no window is long enough, so return `[]`.

Other platforms may define empty-pattern behavior differently. When solving a problem, always follow the given specification; this is the convention chosen for our examples.

---

## 2. The Naive Approach and Motivation for Rolling Hash

The direct approach tries every position `i` and compares up to `m` characters:

```text
for i = 0..n-m:
    match = true
    for j = 0..m-1:
        if text[i+j] != pattern[j]:
            match = false
            break
    if match:
        output i
```

In the worst case, this performs `(n-m+1)m` comparisons, which is **O(nm)**.

For example, a text consisting of many `'a'` characters and a pattern of `m−1` `'a'` characters followed by `'b'`: most windows match long prefixes before failing at the final character.

**Rabin–Karp idea:** compute a short integer fingerprint of the pattern and of each window of length `m`. If the hashes differ, the two strings certainly differ and no character comparison is needed. Only when the hashes match do we inspect characters to rule out a **collision**.

The bottleneck is that computing each window's hash from scratch takes O(m). **Rolling hash** solves this by computing the new hash from the previous hash in **O(1)**.

---

## 3. Polynomial Hash

Choose a base `B`, a modulus `M`, and map each character `c` to an integer `value(c)`.

For string `s_0s_1...s_{m-1}`:

\[
H(s)=\left(\sum_{i=0}^{m-1}
value(s_i)B^{m-1-i}\right)\bmod M.
\]

We can compute it iteratively:

```text
h = 0
for each character c from left to right:
    h = (h * B + value(c)) % M
```

This keeps the hash inside `[0,M)` without computing huge integers `B^m`.

### Hand-Worked Example

For illustration only, set `a=1`, `b=2`, `B=31`, `M=101`.

```text
String "aba"
H = (1*31^2 + 2*31 + 1) mod 101
  = 1024 mod 101
  = 14
```

For `"bab"`:

```text
H = (2*31^2 + 1*31 + 2) mod 101
  = 1955 mod 101
  = 36
```

If hashes differ, the two segments cannot be equal. If hashes are equal, they **can still** be unequal because the hash space is finite.

### A Hash Is Not a Unique Identifier

Take `B=2`, `M=5` and `a=1,b=2,c=3`:

\[
H("bc")=(2\cdot2+3)\bmod5=2,
\]

\[
H("ca")=(3\cdot2+1)\bmod5=2.
\]

Two **different** strings `"bc"` and `"ca"` produce the exact same hash. This is a **hash collision**.

By the pigeonhole principle, if there are only `M` hash values and more than `M` strings are considered, collisions must exist. Using two moduli still yields only finitely many hash pairs; it lowers collision risk in many scenarios, but never turns hashing into exact equality.

---

## 4. The O(1) Rolling Hash Formula

Suppose the current window has `m` characters:

```text
old: [a0, a1, a2, ..., a(m-1)]
new: [a1, a2, ..., a(m-1), x]
```

Old hash:

\[
h=\left(value(a_0)B^{m-1}
+value(a_1)B^{m-2}
+\cdots+value(a_{m-1})\right)\bmod M.
\]

Set:

\[
P=B^{m-1}\bmod M.
\]

Remove the contribution of the first character:

\[
removed=(h-value(a_0)\cdot P)\bmod M.
\]

Then shift the remaining coefficients by multiplying by `B` and add the new character `x`:

\[
\boxed{h_{\text{new}}=(removed\cdot B+value(x))\bmod M.}
\]

That is the **O(1) rolling hash** given `h` and `P`.

### Safe Modular Subtraction

Java's `%` operator can produce a negative remainder for negative operands. If `h` and the subtracted term are already normalized to `[0,M)`, compute:

```java
long remove = value(outgoing) * highPower % mod;
long rest = (oldHash - remove + mod) % mod;
long next = (rest * BASE + value(incoming)) % mod;
```

Since `oldHash-remove` is strictly greater than `−M` and less than `M`, adding `M` once before `% mod` guarantees a non-negative result.

### Why `B^(m-1)` and Not `B^m`?

In a window hash of length `m`, the first character precedes `m−1` characters and carries coefficient `B^{m-1}`. Subtracting `B^m` by mistake corrupts every hash after the first window.

Specifically when `m=1`, `P=B^0=1`. The rolling formula drops the sole character and inserts the new one, just as expected.

### Stepping Through Window `"ababa"`

Still using `B=31`, `M=101`, `a=1,b=2`, `m=3`:

\[
P=31^2\bmod101=52.
\]

First window `"aba"` has `h=14`.

Slide to `"bab"`: outgoing `'a'=1`, incoming `'b'=2`:

\[
removed=(14-1\cdot52)\bmod101
=(-38)\bmod101=63.
\]

\[
h_{\text{new}}=(63\cdot31+2)\bmod101
=1955\bmod101=36.
\]

Slide to next `"aba"`: outgoing `'b'=2`, incoming `'a'=1`:

\[
removed=(36-2\cdot52)\bmod101
=(-68)\bmod101=33,
\]

\[
h_{\text{new}}=(33\cdot31+1)\bmod101
=1024\bmod101=14.
\]

| Start | Window | Hash |
| ---: | --- | ---: |
| 0 | aba | 14 |
| 1 | bab | 36 |
| 2 | aba | 14 |

For `pattern="aba"`, the two windows whose hash equals the pattern's hash are at **0 and 2**; character verification confirms two true matches.

---

## 5. Standard Rabin–Karp Algorithm

For `m>0` and `m≤n`:

1. Compute the pattern hash in O(m).
2. Compute the first window hash of length `m` in O(m).
3. Compute `P=B^{m-1}\bmod M`.
4. For each `start=0..n-m`, compare the window hash with the pattern hash.
5. Different hashes → skip the window.
6. Equal hashes → **verify actual characters**; append `start` only if it truly matches.
7. If `start` is not the last window, use the rolling formula to advance to `start+1`.

Pseudocode:

```text
RABIN_KARP(text, pattern):
    n = length(text)
    m = length(pattern)
    result = []

    if m == 0:
        return [0, 1, ..., n]

    if m > n:
        return []

    patternHash = HASH(pattern)
    windowHash = HASH(text[0..m))
    power = B^(m-1) mod M

    for start = 0..n-m:
        if windowHash == patternHash:
            if text[start..start+m) == pattern:
                result.add(start)

        if start < n-m:
            windowHash = ROLL(
                windowHash,
                text[start],
                text[start+m],
                power)

    return result
```

### Window Invariant

Before the comparison at `start=i`:

\[
windowHash=H(text[i..i+m)).
\]

Base case: at `i=0`, the value is computed directly from the first `m` characters. Inductive step: the rolling formula subtracts the exact outgoing first character, multiplies by `B`, and adds the incoming character, producing the exact hash for window `i+1`.

Consequently, any **true match** always has the same hash as the pattern and enters the verification step. There are no **false negatives** from the hash filter when the arithmetic is consistent.

### Why Is Exact Character Verification Necessary?

Reversing the implication to “equal hashes ⇒ equal strings” is false because of collisions. Hence the Java implementation calls `text.regionMatches(start, pattern, 0, m)` whenever hashes match. This compares `m` code units directly and rejects any mismatched slice.

Combining the hash invariant and exact verification:

- **No missed true matches:** every position is visited, and every true match has a matching hash.
- **No false matches accepted:** a position is recorded only when `regionMatches` confirms exact equality.

### Overlapping Matches

The loop increments `start` by 1, even after a match. That is why `"aa"` in `"aaaaa"` returns `[0,1,2,3]` instead of only `[0,2]`.

### The Last Window

The final window has `start=n-m`. Rolling past it would try to read `text.charAt(n)` — an invalid index. Therefore, roll **only when `start<n-m`**.

---

## 6. Double Hashing and Arithmetic Choices in Java

A single hash modulo `M` can collide. We can compute two hashes simultaneously using distinct prime moduli:

\[
M_1=1\,000\,000\,007,\quad
M_2=1\,000\,000\,009.
\]

A string's hash is the pair:

\[
(H_{M_1}(s),H_{M_2}(s)).
\]

Only when **both components** match do we perform character verification. Using two moduli reduces the chance of a single collision passing the filter on typical inputs.

**Warning:** double hashing **does not eliminate collisions mathematically**. With fixed bases/moduli and adversarial input, you cannot claim a tiny collision probability without a randomization model. For absolute correctness, keep `regionMatches`.

### Example Constants

```java
BASE = 911_382_323L;
MOD1 = 1_000_000_007L;
MOD2 = 1_000_000_009L;
```

The base is smaller than both moduli. The program computes character values as `(long)ch+1`, where `ch` is a **UTF-16 code unit** of type Java `char` (0..65535).

Hashes, moduli, powers, and multiplications all use **`long`**. With these constants, the largest product is near `9.11\cdot10^{17}`, comfortably below `Long.MAX_VALUE≈9.22\cdot10^{18}`. If you change `BASE`/`MOD` to larger numbers, **re-evaluate overflow risk**; putting `%` after multiplication cannot rescue an overflowing product.

---

## 7. Runnable Java 17+ — Double-Modulus Rabin–Karp

File **`RabinKarpRollingHashDemo.java`** implements rolling hashing with **O(1) hash state**, allocating no substring per window. It returns all UTF-16 positions, uses two moduli, and verifies exact matches.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class RabinKarpRollingHashDemo {

    private static final long BASE = 911_382_323L;
    private static final long MOD1 = 1_000_000_007L;
    private static final long MOD2 = 1_000_000_009L;

    // One Java char is one UTF-16 code unit.
    private static long value(char ch) {
        return (long) ch + 1L;
    }

    private static long appendHash(
            long current, char ch, long mod) {

        return (current * BASE + value(ch)) % mod;
    }

    private static long rollHash(
            long oldHash,
            char outgoing,
            char incoming,
            long highPower,
            long mod) {

        long removed =
                value(outgoing) * highPower % mod;

        long withoutFirst =
                (oldHash - removed + mod) % mod;

        return (withoutFirst * BASE + value(incoming)) % mod;
    }

    public static List<Integer> findAll(
            String text, String pattern) {

        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int n = text.length();
        int m = pattern.length();

        List<Integer> positions = new ArrayList<>();

        if (m == 0) {
            for (int i = 0; i <= n; i++) {
                positions.add(i);
            }
            return positions;
        }

        if (m > n) {
            return positions;
        }

        long power1 = 1;
        long power2 = 1;

        for (int i = 1; i < m; i++) {
            power1 = power1 * BASE % MOD1;
            power2 = power2 * BASE % MOD2;
        }

        long pattern1 = 0;
        long pattern2 = 0;
        long window1 = 0;
        long window2 = 0;

        for (int i = 0; i < m; i++) {
            pattern1 = appendHash(
                    pattern1, pattern.charAt(i), MOD1);
            pattern2 = appendHash(
                    pattern2, pattern.charAt(i), MOD2);

            window1 = appendHash(
                    window1, text.charAt(i), MOD1);
            window2 = appendHash(
                    window2, text.charAt(i), MOD2);
        }

        for (int start = 0; start <= n - m; start++) {
            if (window1 == pattern1
                    && window2 == pattern2
                    && text.regionMatches(
                            start, pattern, 0, m)) {

                positions.add(start);
            }

            if (start < n - m) {
                char outgoing = text.charAt(start);
                char incoming = text.charAt(start + m);

                window1 = rollHash(
                        window1, outgoing, incoming,
                        power1, MOD1);

                window2 = rollHash(
                        window2, outgoing, incoming,
                        power2, MOD2);
            }
        }

        return positions;
    }

    // Tiny hash to demonstrate an actual collision.
    private static int toyHash(String text) {
        int hash = 0;

        for (int i = 0; i < text.length(); i++) {
            int digit = text.charAt(i) - 'a' + 1;
            hash = (hash * 2 + digit) % 5;
        }

        return hash;
    }

    public static void main(String[] args) {
        System.out.println(
                "Abracadabra abra: "
                        + findAll("abracadabra", "abra"));

        System.out.println(
                "Overlapping aa: "
                        + findAll("aaaaa", "aa"));

        System.out.println(
                "Overlapping aaa: "
                        + findAll("aaaaa", "aaa"));

        System.out.println(
                "Mississippi issi: "
                        + findAll("mississippi", "issi"));

        System.out.println(
                "Case sensitive: "
                        + findAll("ABCabc", "abc"));

        System.out.println(
                "Empty pattern: "
                        + findAll("abc", ""));

        System.out.println(
                "Both empty: "
                        + findAll("", ""));

        System.out.println(
                "Longer pattern: "
                        + findAll("abc", "abcd"));

        System.out.println(
                "Unicode UTF-16 positions: "
                        + findAll("a😀a😀", "😀"));

        System.out.println(
                "Toy hash bc: " + toyHash("bc"));

        System.out.println(
                "Toy hash ca: " + toyHash("ca"));

        System.out.println(
                "Toy collision: "
                        + (toyHash("bc") == toyHash("ca")));

        boolean nullRejected = false;

        try {
            findAll(null, "a");
        } catch (NullPointerException ex) {
            nullRejected = true;
        }

        System.out.println(
                "Null rejected: " + nullRejected);
    }
}
```

Compile and run on **JDK 17 or later**:

```bash
javac RabinKarpRollingHashDemo.java
java RabinKarpRollingHashDemo
```

**Exact output:**

```text
Abracadabra abra: [0, 7]
Overlapping aa: [0, 1, 2, 3]
Overlapping aaa: [0, 1, 2]
Mississippi issi: [1, 4]
Case sensitive: [3]
Empty pattern: [0, 1, 2, 3]
Both empty: [0]
Longer pattern: []
Unicode UTF-16 positions: [1, 4]
Toy hash bc: 2
Toy hash ca: 2
Toy collision: true
Null rejected: true
```

### Explaining the Methods

**value(char):** maps a UTF-16 code unit to a number from 1 to 65536. Text and pattern characters are hashed with the exact same rule.

**appendHash:** multiplies the previous hash by `BASE`, adds the new character value, and takes modulo. Repeating `m` times builds the initial hash in O(m).

**rollHash:** recomputes the hash after the window slides by one character. `removed` subtracts the outgoing character's contribution, `withoutFirst` normalizes the remainder, and then multiplies by `BASE` and adds the incoming character.

**findAll:** handles `m=0` and `m>n` upfront; computes the two pattern and window hashes, then iterates over valid `start` positions. Only when both hashes match is `regionMatches` called; thus results are exact matches, never fooled by collisions.

**toyHash:** intentionally uses a tiny hash `B=2,M=5`; `"bc"` and `"ca"` both hash to 2 despite being distinct strings. This illustrates why verification is needed.

### Why Not Allocate a Substring at Every Position?

In modern Java, calling `text.substring(start,start+m)` repeatedly can allocate and copy new string data. `regionMatches` compares the text slice directly against `pattern` without creating a window `String`, and is called only for candidates whose two hashes match.

### Empty-Pattern Output

For text of length `n`, there are `n+1` valid boundaries for the empty string. The `m=0` check runs **before** computing `BASE^{m-1}` because the exponent would be negative and rolling makes no sense for a zero-length window.

### Java UTF-16 Indices

`String.length()` and `String.charAt(i)` operate on **UTF-16 code units**, not code points or grapheme clusters.

In `"a😀a😀"`, each emoji `😀` occupies **two** code units. The two occurrences start at code-unit indices 1 and 4, returning `[1,4]`. If code-point indices are required, convert representations and map indices rather than treating `charAt` offsets as code-point indices.

The code is case-sensitive: `"abc"` matches only at index 3 of `"ABCabc"`. If Unicode normalization or case-insensitive matching is required, apply the transformation consistently to **both text and pattern** and specify how results map back to the original string.

---

## 8. Proof of Correctness

### 8.1. Rolling Hash Invariant

Before each check at position `i`, `window1` and `window2` are the exact hashes of `text[i..i+m)` under the two moduli.

- **Base case:** the initial window is computed directly from the first `m` characters `text[0..m)`.
- **Inductive step:** the rolling formula subtracts the outgoing first character weighted by `BASE^{m-1}`, multiplies by `BASE`, and adds the incoming character, yielding the exact hash of the next window.

The invariant holds for every valid `i`.

### 8.2. No Missed True Matches

If `text[i..i+m)` equals `pattern`, all corresponding code units are equal. Hashes under the same formula and moduli are also equal. Position `i` passes both hash checks, then `regionMatches` returns `true`, so `i` is added to the result. Because the loop visits **every position `i` from `0` to `n-m`**, no true match is missed.

### 8.3. No False Matches Accepted

The code appends `i` only after `regionMatches` confirms the text slice equals `pattern`. If hashes collide on different characters, verification returns `false`, so `i` is rejected.

Therefore the algorithm returns **exactly all match positions in UTF-16**.

### 8.4. Termination

For `m>0` and `m≤n`, there are exactly `n−m+1` window checks. Each roll uses finitely many arithmetic operations; character verification takes at most `m` steps. Cases `m>n` and `m=0` exit early. Thus every finite input terminates.

---

## 9. Exact Complexity

Notation:

- `n`: length of `text`.
- `m`: length of `pattern`.
- `C`: number of windows where **both hashes equal the pattern's hashes**, including true matches and collisions.
- `k`: number of true matches returned (`k≤C`).

**Preprocessing:** computing two hashes of length `m` and two powers `BASE^{m-1}` takes **O(m)**.

**Hash scan:** `n−m+1` windows, each roll taking O(1) operations; **O(n)**.

**Verification:** at most `C` candidates, each comparing up to `m` code units; **O(Cm)**.

Total time for the **verified exact-result version**:

\[
\boxed{O(n+m+Cm).}
\]

Since `C` can equal `n−m+1`, the worst-case bound is:

\[
\boxed{O(nm).}
\]

For instance, when both text and pattern consist of repeated `'a'` characters: many windows **truly match**, so every `regionMatches` can inspect all `m` characters even with **zero hash collisions**.

Without verification, the algorithm performs O(n+m) hash operations but can accept false positives; exactness is no longer guaranteed.

### Space

The rolling hash in the code keeps only a few hash, modulus, power, and index variables: **O(1) auxiliary space**, excluding inputs and output.

The list of `k` positions uses **O(k)**. For an empty pattern, `k=n+1` by convention, so output takes O(n).

To hash many arbitrary segments, **prefix hashing** uses O(n) auxiliary arrays to return any segment hash in O(1).

---

## 10. Prefix Hashing: Extending Rolling Hash

Rather than tracking just one window hash, for many `text[l..r)` queries we can precompute:

\[
pref[0]=0,
\]

\[
pref[i+1]=(pref[i]\cdot B+value(text[i]))\bmod M.
\]

Together with:

\[
pow[0]=1,\quad
pow[i+1]=(pow[i]\cdot B)\bmod M.
\]

Hash of slice `[l,r)`:

\[
\boxed{
H(l,r)=
(pref[r]-pref[l]\cdot pow[r-l])\bmod M.
}
\]

After subtraction, normalize modulo `M` to a non-negative integer.

### Why Is the Formula Correct?

The hash of the prefix of length `r` contains the prefix of length `l`, multiplied further by `B^{r-l}`, plus the slice from `l` to `r−1`. Subtracting the shifted prefix cancels the leading part, leaving the exact hash of `[l,r)`.

### When to Use Each?

- **Fixed-window rolling:** one pattern and consecutive windows; O(1) auxiliary space.
- **Prefix hashing:** many arbitrary-range queries; O(n) preprocessing and O(n) space, then O(1) per segment hash.
- **Comparing two slices:** if lengths differ, check lengths first; equal hashes can still collide.

---

## 11. Comparing String-Searching Algorithms

| Algorithm | Core Idea | Worst-Case Time | Exact Result? |
| --- | --- | --- | --- |
| Naive | Compare characters at every window | `O(nm)` | Yes |
| Hash-only Rabin–Karp | Use rolling hash as final decision | `O(n+m)` hash steps | Not guaranteed due to collisions |
| **Verified Rabin–Karp** | Hash filters candidates, then verify characters | `O(nm)`; specifically `O(n+m+Cm)` | **Yes** |
| KMP | Prefix function avoids re-comparing | `O(n+m)` | Yes |
| Z-function | Computes matching prefix lengths | `O(n+m)` | Yes |

### When to Use Rabin–Karp

Rabin–Karp has a clean rolling formula, easily adapted to comparing many windows or extended to substring hashing. On typical data with few candidates, performance can be good.

### When to Use KMP

If a task requires **strict exactness and O(n+m) worst-case time**, KMP or the Z-function is better suited, because neither has collisions nor needs to re-check `m` characters at every match.

### Multiple Patterns

With multiple patterns of the **same length**, hash all patterns, group them by hash, and scan the text once for that length; on hash matches, verify all matching candidates. When patterns have **different lengths**, group by length or use another structure like a trie / Aho–Corasick.

### Hashing Is Not a Security Tool

Polynomial hashing is not a cryptographic hash; never use it as a signature or tamper-proof digest. Adversarial inputs can deliberately craft collisions.

---

## 12. Common Mistakes

1. **Forgetting to handle `m=0`**, causing negative exponents `m−1` or invalid accesses.
2. **Not checking `m>n`** before reading the first `m` characters of `text`.
3. **Multiplying numbers near `10^9` using `int`**, overflowing before modulo.
4. **Using `BASE^m` instead of `BASE^{m-1}`** when removing the outgoing character.
5. **Forgetting to normalize negative subtraction** in Java.
6. **Multiplying by `BASE` before removing the outgoing character** while keeping the old subtraction formula.
7. **Failing to apply modulo when updating both hashes**.
8. **Using one or two hashes to declare guaranteed string equality**, forgetting collisions.
9. **Skipping actual character verification** when exact results are required.
10. **Forgetting to update the second hash** as the window slides.
11. **Advancing by `m` after a match**, losing overlapping matches.
12. **Rolling past the last window**, reading `charAt(n)` out of bounds.
13. **Returning 1-based indices when 0-based are expected**.
14. **Confusing UTF-16 code units with Unicode characters**, especially emoji.
15. **Normalizing `text` without normalizing `pattern`**, breaking semantics.
16. **Not distinguishing first occurrence from all occurrences**, stopping early when all are needed.
17. **Claiming O(n+m) always even with per-candidate verification**.
18. **Allocating a new `substring` for every window**, increasing allocations and overhead.
19. **Changing `BASE` or `MOD` without checking `long` overflow risk**.
20. **Treating double hashing as proof of zero collisions**, which is mathematically false.
21. **Failing to test performance on highly repetitive text/pattern**, causing heavy verification work.
22. **Omitting tests where pattern length equals `n`**, where only one window exists.
23. **Omitting `null` input checks**, yielding confusing errors elsewhere.
24. **Using rolling hash for security hashing**, failing adversarial resistance.

---

## 13. Testing and Independent Oracle

### Simple Oracle

Write a reference function scanning every position and comparing character by character without hashing:

```text
NAIVE(text,pattern):
    n = length(text)
    m = length(pattern)

    if m==0:
        return [0..n]

    results = []
    for i=0..n-m:
        equal=true
        for j=0..m-1:
            if text[i+j] != pattern[j]:
                equal=false
                break
        if equal:
            results.add(i)
    return results
```

Compare Rabin–Karp's output list against this oracle on short random strings; this catches rolling bugs, off-by-one indices, missing overlaps, and edge-case errors.

### Recommended Test Cases

| Text | Pattern | Result |
| --- | --- | --- |
| `abracadabra` | `abra` | `[0,7]` |
| `aaaaa` | `aa` | `[0,1,2,3]` |
| `aaaaa` | `aaa` | `[0,1,2]` |
| `ababa` | `aba` | `[0,2]` |
| `mississippi` | `issi` | `[1,4]` |
| `ABCabc` | `abc` | `[3]` |
| `abc` | `""` | `[0,1,2,3]` |
| `""` | `""` | `[0]` |
| `abc` | `abcd` | `[]` |
| `abc` | `c` | `[2]` |
| `a😀a😀` | `😀` | `[1,4]` (UTF-16) |
| `abcabcabc` | `abc` | `[0,3,6]` |

### Testing the Rolling Formula Directly

On a random string and each length `m` from `1` to `n`:

1. Compute the first window's hash directly.
2. Slide one position at a time with the roll formula.
3. Recompute the hash directly from the `m` characters of the new window.
4. Compare both values under the same `B,M`.

Any discrepancy typically indicates a power error, negative modulo bug, or outgoing/incoming index bug.

### Adversarial Collision Testing

With toy hash `B=2,M=5`, `"bc"` and `"ca"` both hash to `2` while differing. Character comparison must reject the false match. This tests **collision-handling logic**, not collision probabilities of the main program's large moduli.

### Properties That Must Hold

- All returned positions are valid and strictly increasing.
- Every returned position actually matches the pattern.
- No true match position is omitted.
- With `n` identical characters and `m` identical copies (`1≤m≤n`), there are exactly `n−m+1` matches.
- With an empty pattern, there are `n+1` positions by convention.
- The rolled hash at every window equals the directly computed hash of that window.

---

## 14. Self-Check Exercises

1. What does Rabin–Karp search for? What is the valid start-index condition?
2. Why can the naive method take O(nm)?
3. Write the polynomial hash formula for length `m`.
4. Compute the hash of `"aba"` with `a=1,b=2,B=31,M=101`.
5. Why can `"bc"` and `"ca"` collide when `B=2,M=5`?
6. Write the rolling hash formula when the window shifts right by one position.
7. Why is the power `B^{m-1}`?
8. Why normalize negative numbers in Java before taking `% M`?
9. For text `"aaaaa"` and pattern `"aa"`, list all matching positions.
10. For an empty pattern and text `"abc"`, what does the program output?
11. If `m>n`, at which step must it be handled?
12. Are equal hashes sufficient to report a match? Why?
13. Why are two moduli helpful yet still require verification?
14. When must rolling updates stop to avoid reading past the text?
15. Give the time bound for `C` hash-matching candidates and pattern length `m`.
16. Why can many **true matches** make the verified version take O(nm)?
17. What is the auxiliary space for pure rolling hash in the code?
18. For `"a😀a😀"` and pattern `"😀"`, what are the Java UTF-16 positions?
19. Why might case-insensitive search require upfront normalization?
20. Compare the worst-case guarantees of KMP and verified Rabin–Karp.
21. Write the slice hash formula for `text[l..r)` using prefix hashes.
22. Given multiple patterns of the same length, how can rolling hash help?
23. State two invariants/conditions ensuring no false negatives and no false positives.
24. Design a hash-free oracle to test the code.

### Suggested Answers

1. Find all `i` such that `text[i..i+m)==pattern`; for `m>0`, `0≤i≤n-m`.
2. Each of `n−m+1` windows can compare up to `m` characters.
3. `H(s)=sum(value(s_i)B^(m-1-i)) mod M`.
4. `1024 mod 101 = 14`.
5. Both strings yield `7 mod 5 = 2` despite different characters.
6. Subtract `value(outgoing)B^(m-1)`, normalize modulo, multiply by `B`, add `value(incoming)`, take modulo again.
7. The leading character in a degree-`m-1` polynomial of length `m` has coefficient `B^{m-1}`.
8. Java `%` can return negative values; `(old-removed+M)%M` guarantees a non-negative remainder when both terms lie in `[0,M)`.
9. `[0,1,2,3]`.
10. `[0,1,2,3]`.
11. Before hashing the first window; return `[]`.
12. No; collisions exist, so exact character verification is needed for exactness.
13. Two moduli filter out more false candidates but do not mathematically eliminate collisions.
14. Only roll while `start<n-m`.
15. `O(n+m+Cm)`, worst case `O(nm)`.
16. Every true match also compares `m` characters inside `regionMatches`.
17. O(1), plus O(k) to store the result list.
18. `[1,4]`.
19. Case folding / Unicode normalization must be applied consistently to both strings; positions may require mapping.
20. KMP is exact O(n+m) worst-case; verified Rabin–Karp can be O(nm).
21. `(pref[r]-pref[l]*pow[r-l]) mod M`, normalized non-negative.
22. Hash all patterns into groups, slide one window of that length, look up candidates by hash, and verify characters.
23. Window hash is computed accurately and every true match hashes equal to the pattern; positions are added only after `regionMatches` returns `true`.
24. Scan every `i` and compare characters directly, including the empty-pattern convention.

---

## Takeaway

**Rabin–Karp = pattern hash + window rolling hash + candidate verification.** For a window of length `m`, the formula:

\[
h_{\mathrm{next}}
=\left(
\bigl(h_{\mathrm{old}}-value(outgoing)B^{m-1}\bigr)B
+value(incoming)
\right)\bmod M
\]

requires **normalizing modular subtraction** before the next multiplication.

Hashing every window takes **O(n+m)** time and **O(1)** auxiliary space for the rolling state. **Matching hashes only produce candidates; they never prove string equality.** The Java code uses two moduli and `String.regionMatches` to guarantee exact correctness; because verification checks up to `m` characters across `C` candidates, the total bound is `O(n+m+Cm)`, worst case `O(nm)`. When O(n+m) worst-case exactness is required, use KMP or Z-function. Always state your conventions for empty patterns, overlapping matches, and Java UTF-16 indices.
