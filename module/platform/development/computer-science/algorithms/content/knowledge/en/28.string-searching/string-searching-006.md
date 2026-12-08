# Hash Collisions, Multiple Moduli, and Result Verification

In **string matching**, string hashing allows fast comparison of text-segment fingerprints. Instead of scanning every character of every length-`m` slice, we can compute a **slice hash** in O(1) time after precomputing prefix hashes and powers. That is the idea behind **Rabin–Karp**, rolling-hash substring comparison, and many other string algorithms.

However, a hash code **is not the original string itself**. Two distinct strings can still produce the same hash: that is a **hash collision**. Therefore we must distinguish three levels of guarantee:

1. **Single modulus:** compares one hash; fast, but carries collision risk.
2. **Multiple moduli:** compares multiple hashes; generally reduces risk under suitable statistical assumptions, yet **does not prove two strings are equal**.
3. **Original-character verification:** when hashes match, inspect the actual characters. This turns a probabilistic filter into a **string-matching algorithm with absolute exactness**.

This lesson belongs to **String Searching**, focusing on polynomial rolling hashes, prefix/substring formulas, choosing bases and moduli, double hashing, match verification, limitations of probabilistic models, and **standalone Java 17+** code.

A striking example: the two distinct strings **"Aa"** and **"BB"** have the **exact same polynomial hash with base 31**, even when evaluated under **two different prime moduli**. Thus multiple moduli **do not replace** character verification when exact results are required.

## 1. Distinguishing Strings, Hashes, and Search Results

The basic problem: given **text** of length `n` and **pattern** of length `m`, find all positions `i` such that:

**text[i .. i+m−1] = pattern**.

In this Java lesson, positions are measured in **UTF-16 code units**, matching **String.length()**, **String.charAt()**, **String.substring()**, and **String.regionMatches()**. Positions are 0-based.

Example:

~~~text
text    = abracadabra
pattern = abra
match positions (0-based) = [0, 7]
~~~

Define three concepts:

- **Exact match:** every character of the text slice and pattern are equal.
- **Hash candidate:** the text slice's hash equals the pattern's hash; indicates only that the slice **might** match.
- **False positive / collision mismatch:** hashes are equal while actual contents differ.

A safe algorithm can use hashes to **filter candidates quickly**, and then string comparison to **decide officially**.

### Key Property

If two strings have the same length and are **truly identical**, the same hash formula and parameters always produce equal hashes.

The converse **is false**:

**hash(A)=hash(B) does not imply A=B.**

This is the fundamental asymmetry. Unequal hashes prove two strings differ; matching hashes require further evidence.

## 2. Collisions Cannot Be Eliminated by Any Finite Modulus

Suppose a hash takes values in **{0,1,...,p−1}**, giving only `p` possible outputs.

Meanwhile, the number of strings over a multi-character alphabet of growing length is infinite. By the **pigeonhole principle**, distinct strings producing the same hash must exist.

Even restricting to strings of a fixed length `L`, whenever the number of possible strings exceeds `p`, collisions are inevitable.

With two moduli `p₁,p₂`, a hash pair has at most **`p₁p₂` possibilities**. If the string space exceeds that count, collisions still must exist.

**Conclusion:** enlarging the hash range can make collisions rarer under random models, but **cannot make a finite hash a one-to-one mapping over all strings**.

### Accidental Collisions vs. Adversarial Collisions

- **Typical inputs:** strings are unlikely to be structured against the hash function; good moduli and bases lower false-positive probability.
- **Adversarial inputs:** an adversary can know the algorithm/base and deliberately craft colliding strings. Claims like “probability is only 1 in 10¹⁸” do not automatically hold when inputs are chosen after knowing the parameters.

In algorithm grading systems, many test cases are specifically crafted to catch solutions that **treat equal hashes as equal strings**.

## 3. Concrete Collision Example: "Aa" and "BB"

Using a two-character polynomial hash with **base=31**, character code equal to UTF-16 Unicode value plus 1:

**H(s₀s₁) = (code(s₀)+1)·31 + (code(s₁)+1).**

For **"Aa"**:

~~~text
'A' = 65, 'a' = 97
H("Aa") = 66*31 + 98 = 2144
~~~

For **"BB"**:

~~~text
'B' = 66
H("BB") = 67*31 + 67 = 2144
~~~

Two **distinct** strings have the exact same integer hash **2144**, even **before taking any modulus**.

Now choose **two distinct primes**:

- p₁=101 → 2144 mod 101 = **23**.
- p₂=103 → 2144 mod 103 = **84**.

The hash pair for both strings is identical:

**(23,84)**.

If `text="BB"`, `pattern="Aa"` and the solver trusts only the two hashes, it falsely reports a match at position 0.

When checking characters:

**"BB" ≠ "Aa"**, so the true result is **no matches**.

This concrete example demonstrates:

> **Two moduli with the same base can still collide simultaneously, even when both moduli are prime.**

Using two different bases avoids this specific integer-polynomial identity at base=31, but provides no absolute guarantee across all strings.

### Connection to Java's `String.hashCode()`

Java `String.hashCode()` also uses a polynomial scheme with multiplier 31 in 32-bit integer arithmetic. `"Aa"` and `"BB"` are a classic `hashCode` collision pair.

Crucially: **`String.equals()` does not compare only `hashCode()`**. Two Strings with the same `hashCode` and different contents are still distinguished by `equals()`.

Never use `hashCode()` as a **unique identifier** of a string.

## 4. Polynomial Rolling Hash: Standard Formula

Given string `s` of length `n`, encode each character as an integer `aᵢ`. Choose **base `B`** and **positive modulus `p`**.

Use the left-to-right hash formula:

**H(s) = (a₀·B^(n−1) + a₁·B^(n−2) + ... + aₙ₋₁) mod p.**

To keep character codes non-zero, the program uses:

**aᵢ = s.charAt(i) + 1**.

This is an encoding choice; the mandatory condition is that encoding be **consistent** between text and pattern. Adding 1 on one side without the other breaks correctness.

### Incremental Computation

We can compute the hash from left to right:

~~~text
h = 0
for each character ch:
    h = (h * B + code(ch)) mod p
~~~

Each step builds on the previous prefix's result. This property is what makes “rolling” hashes straightforward to maintain.

Example with `base=31`, `char+1` encoding, and `"Aa"`:

~~~text
h0 = 0
h1 = (0*31 + 66) = 66
h2 = (66*31 + 98) = 2144
~~~

After taking modulo, values stay within `[0,p−1]`.

### Characteristics of UTF-16 Encoding

Java `String.charAt()` returns **one UTF-16 code unit**. For characters outside the Basic Multilingual Plane such as emoji, Java uses **two code units (a surrogate pair)**.

If positions are required in **Unicode code points**, convert both text and pattern to code-point sequences and redefine indices accordingly. The code here keeps **String indexing semantics**, which is standard for Java String-processing problems.

## 5. Prefix Hash and Powers for O(1) Substring Hashing

To compare many substrings, maintain two arrays:

- **prefix[i]**: hash of `s[0..i−1]`, of length `i`.
- **power[k]**: `B^k mod p`.

Initialization:

**prefix[0]=0**, **power[0]=1**.

Recurrence:

**prefix[i+1] = (prefix[i]·B + aᵢ) mod p**.

**power[i+1] = (power[i]·B) mod p**.

For segment **[l,r)** (`l` inclusive, `r` exclusive):

**hash(l,r) = (prefix[r] − prefix[l]·power[r−l]) mod p**.

### Why Is the Formula Correct?

The hash of the prefix of length `r` consists of:

- The hash of `s[0..l−1]` multiplied further by `B^(r−l)`.
- Plus the hash of `s[l..r−1]`.

Hence:

**prefix[r] = prefix[l]·B^(r−l) + hash(l,r) (mod p)**.

Rearranging yields the formula above.

### Normalizing Results to `[0,p−1]`

In Java, `%` on a negative operand can yield a negative result. Hence write:

~~~java
long removed = prefix[l] * power[r - l] % mod;
long result = (prefix[r] - removed + mod) % mod;
~~~

Since `prefix[r]` and `removed` both lie in `[0,mod−1]`, their difference lies in `[−(mod−1),mod−1]`. Adding `mod` once suffices to keep it non-negative before `%`.

### Using the Formula for Both Text and Pattern

Compute the pattern's hash with the same base/modulus; then iterate `i` from `0` to `n−m` comparing:

**hashText(i,i+m) == hashPattern(0,m).**

Thanks to the normalized formula, two equal-length slices can be compared directly regardless of where they appear in the source string.

## 6. Single Modulus: Fast, Not an Equality Test

Suppose `p=1_000_000_007` and `B` is valid. Every substring maps to an integer in `0..p−1`.

On random-like data under a roughly uniform hash distribution model, two distinct strings might collide with expected rate `1/p`. That is a **probabilistic heuristic**, not a theorem for **all string pairs under a fixed base**.

Across `T` similar independent comparisons, the risk of at least one collision accumulates. If a problem compares millions of substrings or faces adversarial inputs, relying on a single hash is risky.

### Never Conflate Probability with Correctness

- **“Usually right”:** results rely purely on hashes, accepting a failure probability under an appropriate model.
- **“Always right”:** results are verified against actual content or produced by a deterministic matching algorithm.

When exact answers are required, prefer **hash candidate filtering + verification** or KMP/Z rather than claiming “the modulus is big enough so collisions cannot happen.”

## 7. Two Moduli: How Does Reliability Improve?

Use simultaneously:

- First hash: **(B₁,p₁)**.
- Second hash: **(B₂,p₂)**.

Each slice receives a **hash pair `(h₁,h₂)`**. It becomes a candidate only when **both components match**.

Example stronger configuration in code:

~~~text
p1 = 1,000,000,007
B1 = 911,382,323

p2 = 1,000,000,009
B2 = 972,663,749
~~~

Both `p` values are large primes, and the bases lie within `1<B<p` and are distinct.

If both hashes behave roughly uniformly and independently, a simple heuristic for collision probability on a pair of distinct strings is about **`1/(p₁·p₂)`**.

**Yet this is not a universal guarantee.** Two hashes can correlate; notably, using the same base preserves integer-polynomial collisions across **every modulus**, as seen with `"Aa"` and `"BB"`.

### Required Assumptions When Using Probabilistic Estimates

Any meaningful probabilistic analysis must state:

- Are the base parameters chosen randomly?
- Are the inputs fixed **before or after** the bases are known?
- Are the two base/modulus choices independent?
- How long are the strings?
- Can character codes collide modulo `p`?
- How many comparisons are performed?

Claiming double hashing “cannot collide” without stating these assumptions is invalid.

### Bound with Random Bases

For a prime `p` larger than character codes and two distinct strings of equal length `L`, the difference of their hash polynomials is a **non-zero** polynomial of degree at most `L−1` over the field mod `p`.

If the base is chosen **uniformly at random** from non-zero field elements, the probability that the difference polynomial evaluates to `0` is bounded by:

**min(1, (L−1)/(p−1))**.

This follows because a non-zero polynomial of degree `d` has at most `d` roots in a field. If two bases are chosen independently over two suitable primes, the bounds multiply **when true independence holds**.

This bound does not apply unchanged when bases are hardcoded publicly in advance and an adversary picks strings afterward.

## 8. Should Two Moduli Share the Same Base?

Sharing one base with two distinct primes often appears in competitive programming solutions; it reduces collisions induced solely by a single modulus, yet **does nothing against collisions already present in the integer polynomial**.

For instance `"Aa"` and `"BB"` with base 31 both evaluate to integer 2144, so both:

**2144 mod 101 = 23** and **2144 mod 103 = 84**

match identically.

Using **two distinct bases** can separate that specific pair. That removes one simple form of correlation, though in a large enough string space pairs colliding on both parameter sets still exist.

### Practical Rules

- Choose bases satisfying `1 < base < mod`.
- Use two independent primes and preferably two distinct bases.
- Whenever **zero false positives** are required, still perform **final character verification**.
- For sensitive/adversarial data, never treat fixed polynomial hash pairs as a security mechanism.

## 9. Result Verification: The Decisive Line of Defense

When two hashes match, run an exact comparison:

- Java: **`text.regionMatches(i,pattern,0,m)`**.
- Or character-by-character comparison via **`charAt`**.
- Or creating a substring and calling `equals` (though this can allocate extra memory).

With `regionMatches`, content is compared directly without allocating a new `String` substring.

Pseudocode:

~~~text
patternHash = doubleHash(pattern)
for i from 0 to n-m:
    if doubleHash(text[i..i+m)) != patternHash:
        continue

    // Only a candidate until exact characters are checked.
    candidates++

    if text.regionMatches(i, pattern, 0, m):
        report i as an actual match
    else:
        rejectedCollisions++
~~~

### Why Are No Valid Matches Missed?

If `text[i..i+m)` truly equals `pattern`, both hashes using the **same parameters and encoding** produce the same hash pair. Thus every true match **passes the filter**.

### Why Are No False Matches Accepted?

A position is added to the output list only if **`regionMatches` returns `true`**. Even when a hash pair collides, content verification rejects the false candidate.

Hence the algorithm produces **completely exact results under the chosen string definition**, even with weak hash parameters or deliberately crafted collisions.

## 10. Rabin–Karp with Rolling/Prefix Hashing and Verification

Rabin–Karp finds pattern occurrences using hashes of length-`m` windows.

There are two common implementations:

1. **Sliding window:** tracks the current window's hash directly; as the window slides one character, subtract the outgoing first character and add the incoming last character.
2. **Prefix hash:** precomputes text prefix hashes and powers; retrieves any `[i,i+m)` window hash in O(1).

The Java code uses **prefix hashing** because it maps directly to the substring formula and extends easily to arbitrary segment comparisons.

For each `i`:

- Retrieve both hashes of `text[i,i+m)`.
- Compare against both hashes of the whole pattern.
- If either differs, skip.
- If both match, record a **candidate**.
- **Verify characters** to classify it as a true match or a collision.

### Finding Overlapping Occurrences

If `text="aaaaa"` and `pattern="aa"`, match positions are:

**[0,1,2,3]**.

Do not advance window index by `m` after finding a match when **all occurrences** are required. Each step advances `i` by 1.

If `text="ababa"`, `pattern="aba"`, the result is **[0,2]**, two matches overlapping by one character.

## 11. Edge Cases: Empty Pattern and Pattern Longer Than Text

Program conventions:

- **Empty pattern:** matches at every **UTF-16 boundary** in `text`, from `0` to `n`, totaling **`n+1` positions**.
- **`m>n`:** no slice is long enough, return an empty list.
- **`n=m`:** checks exactly one window candidate.
- **`n=0,m=0`:** one match at `0`.
- **Empty text, non-empty pattern:** no match.

Example:

~~~text
text = abc
pattern = (empty)
matches = [0, 1, 2, 3]
~~~

If a different convention applies (e.g., empty pattern disallowed), adjust the API contract and tests accordingly. Never ignore this case, as it affects the `i≤n−m` loop and result counts.

### Unicode Characters

Java `String` indexing uses UTF-16 code units. For a text with an emoji, an `'x'`, and another emoji:

~~~text
text = 😀x😀
pattern = 😀
UTF-16 start positions = [0, 3]
~~~

Each emoji here takes **two code units**, so the second position is `3`, not `2`.

If **code-point indices** or **visible grapheme-cluster positions** are required, add a separate index-conversion layer. Never compare 0-based UTF-16 results against code-point positions and conclude the algorithm is buggy.

## 12. Choosing Hash Parameters and Preventing Overflow

The Java code uses two primes:

**p₁=1_000_000_007**, **p₂=1_000_000_009**.

Bases:

**B₁=911_382_323**, **B₂=972_663_749**.

Since every remainder is smaller than about `10⁹+9`, multiplying two values smaller than the modulus stays under roughly `10¹⁸`, **safely inside signed 64-bit `long`** (`Long.MAX_VALUE` ≈ `9.22×10¹⁸`).

In the code, the `HashParameters` constructor enforces `mod≤1_000_000_009` and `1<base<mod`. This permits:

~~~java
long productMod = (x * base) % mod;
~~~

without `long` overflow inside the declared parameter range.

**Do not apply this formula unchanged to moduli near `2⁶³`.** When `x` and `base` are both large, `long` multiplication can overflow before `%` runs. In that case use safe modular multiplication via splitting/division or `BigInteger` as required.

### Why Not `Math.pow`?

`Math.pow` returns `double`. Large powers lose integer precision and overflow floating-point representation. Instead precompute:

**power[i+1]=power[i]·base mod p**,

using integer arithmetic at every step.

### Why Add `mod` Once Before `%`?

In the substring formula, `prefix[r]−removed` can be negative. Adding `mod` before `%` brings it into `[0,mod−1]` and prevents false negatives when two slices truly match but negative remainder normalization fails.

### Why `+1` on Characters?

The formula uses **`charAt(i)+1L`**: mapping UTF-16 codes `0..65535` to `1..65536`. This is not collision prevention by itself; it is simply a consistent encoding that avoids leading zero coefficients in some cases.

## 13. Java 17+ Program: Double Hashing and Verification

The program below implements:

- `HashParameters` with two moduli and two bases.
- `HashIndex` computing two prefix arrays and two power arrays.
- `HashPair` representing a double-hash signature.
- `SearchResult` storing **hash candidates** and **exact matches** separately.
- `search` adding a position to **matches** only after **`String.regionMatches`** confirms it.
- Empty pattern, pattern longer than text, and Unicode cases.
- Intentional **WEAK** demo with base 31, `p=101` and `103` showing `"Aa"` and `"BB"` colliding on both hashes simultaneously.
- **STRONG** demo with two large moduli and two distinct bases; still verifying results rather than relying on probabilistic promises.

**Filename:** `DoubleHashVerifiedSearchDemo.java`

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class DoubleHashVerifiedSearchDemo {

    record HashParameters(long mod1, long mod2,
                          long base1, long base2) {
        HashParameters {
            if (mod1 <= 2 || mod2 <= 2
                    || mod1 > 1_000_000_009L
                    || mod2 > 1_000_000_009L
                    || base1 <= 1 || base2 <= 1
                    || base1 >= mod1 || base2 >= mod2) {
                throw new IllegalArgumentException(
                        "Require 1 < base < mod <= 1000000009");
            }
        }
    }

    record HashPair(long h1, long h2) {}

    record SearchResult(List<Integer> candidates,
                        List<Integer> matches) {
        String describe() {
            int rejected = candidates.size() - matches.size();
            return "matches=" + matches
                    + ", candidates=" + candidates.size()
                    + ", rejected=" + rejected;
        }
    }

    static final HashParameters STRONG =
            new HashParameters(
                    1_000_000_007L,
                    1_000_000_009L,
                    911_382_323L,
                    972_663_749L);

    // Educational weak configuration: deliberate collision.
    static final HashParameters WEAK =
            new HashParameters(101L, 103L, 31L, 31L);

    static final class HashIndex {
        final HashParameters config;
        final int n;
        final long[] prefix1, prefix2;
        final long[] power1, power2;

        HashIndex(String s, HashParameters config) {
            Objects.requireNonNull(s, "string");
            this.config = Objects.requireNonNull(config, "config");
            this.n = s.length();

            prefix1 = new long[n + 1];
            prefix2 = new long[n + 1];
            power1 = new long[n + 1];
            power2 = new long[n + 1];

            power1[0] = 1;
            power2[0] = 1;

            for (int i = 0; i < n; i++) {
                long value = s.charAt(i) + 1L;

                prefix1[i + 1] = (
                        prefix1[i] * config.base1() + value
                ) % config.mod1();

                prefix2[i + 1] = (
                        prefix2[i] * config.base2() + value
                ) % config.mod2();

                power1[i + 1] = (
                        power1[i] * config.base1()
                ) % config.mod1();

                power2[i + 1] = (
                        power2[i] * config.base2()
                ) % config.mod2();
            }
        }

        HashPair segment(int left, int right) {
            if (left < 0 || right < left || right > n) {
                throw new IndexOutOfBoundsException();
            }

            int len = right - left;

            long rem1 = (
                    prefix1[left] * power1[len]
            ) % config.mod1();

            long rem2 = (
                    prefix2[left] * power2[len]
            ) % config.mod2();

            long h1 = (
                    prefix1[right] - rem1 + config.mod1()
            ) % config.mod1();

            long h2 = (
                    prefix2[right] - rem2 + config.mod2()
            ) % config.mod2();

            return new HashPair(h1, h2);
        }
    }

    static HashPair digest(String s, HashParameters config) {
        HashIndex index = new HashIndex(s, config);
        return index.segment(0, s.length());
    }

    static SearchResult search(
            String text, String pattern,
            HashParameters config) {

        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");
        Objects.requireNonNull(config, "config");

        int n = text.length();
        int m = pattern.length();

        List<Integer> candidates = new ArrayList<>();
        List<Integer> matches = new ArrayList<>();

        if (m == 0) {
            for (int i = 0; i <= n; i++) {
                candidates.add(i);
                matches.add(i);
            }
            return new SearchResult(
                    List.copyOf(candidates),
                    List.copyOf(matches));
        }

        if (m > n) {
            return new SearchResult(List.of(), List.of());
        }

        HashIndex textHash = new HashIndex(text, config);
        HashPair target = digest(pattern, config);

        for (int i = 0; i <= n - m; i++) {
            HashPair window = textHash.segment(i, i + m);

            if (!window.equals(target)) {
                continue;
            }

            // A hash match is a CANDIDATE only.
            candidates.add(i);

            // Exact verification eliminates all false positives.
            if (text.regionMatches(i, pattern, 0, m)) {
                matches.add(i);
            }
        }

        return new SearchResult(
                List.copyOf(candidates),
                List.copyOf(matches));
    }

    static void show(String label,
                     String text, String pattern,
                     HashParameters config) {

        System.out.println(label + ": "
                + search(text, pattern, config).describe());
    }

    public static void main(String[] args) {
        System.out.println(
                "Weak Aa: " + digest("Aa", WEAK));
        System.out.println(
                "Weak BB: " + digest("BB", WEAK));

        SearchResult collision =
                search("BB", "Aa", WEAK);

        System.out.println(
                "Weak hash-only candidates (unsafe): "
                + collision.candidates());
        System.out.println(
                "Weak verified: " + collision.describe());

        show("Strong abracadabra",
                "abracadabra", "abra", STRONG);
        show("Strong repeats",
                "aaaaa", "aa", STRONG);
        show("Strong overlap",
                "ababa", "aba", STRONG);
        show("Strong case",
                "Hello, hello!", "hello", STRONG);
        show("Strong Unicode",
                "😀x😀", "😀", STRONG);
        show("Strong empty pattern",
                "abc", "", STRONG);
        show("Strong longer pattern",
                "abc", "abcd", STRONG);
        show("Strong no match",
                "abracadabra", "xyz", STRONG);
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 DoubleHashVerifiedSearchDemo.java
java DoubleHashVerifiedSearchDemo
~~~

**Exact output:**

~~~text
Weak Aa: HashPair[h1=23, h2=84]
Weak BB: HashPair[h1=23, h2=84]
Weak hash-only candidates (unsafe): [0]
Weak verified: matches=[], candidates=1, rejected=1
Strong abracadabra: matches=[0, 7], candidates=2, rejected=0
Strong repeats: matches=[0, 1, 2, 3], candidates=4, rejected=0
Strong overlap: matches=[0, 2], candidates=2, rejected=0
Strong case: matches=[7], candidates=1, rejected=0
Strong Unicode: matches=[0, 3], candidates=2, rejected=0
Strong empty pattern: matches=[0, 1, 2, 3], candidates=4, rejected=0
Strong longer pattern: matches=[], candidates=0, rejected=0
Strong no match: matches=[], candidates=0, rejected=0
~~~

### Explaining the Result Fields

- **candidates:** positions where both hashes of the window equal the pattern's hashes. These are only candidates.
- **matches:** candidates that passed `regionMatches` character verification.
- **rejected:** hash candidates rejected due to differing content.

In the `"BB"` / `"Aa"` collision example: hash-only candidates are `[0]`, yet `matches` is empty and `rejected=1`. The program avoids a wrong answer thanks to verification.

### Why Two Power Arrays?

Each modulus pairs with its own base, so each `(B,p)` pair needs its own `prefix` and `power` arrays. Accidentally using **`power1`** in the prefix-removal formula of the second hash can produce wrong hashes on matching substrings and cause false negatives.

### Why Is `String.regionMatches` Good Here?

It compares actual content starting at index `i` without allocating a new `String`. Results rely directly on Java's UTF-16 code units rather than hash probability.

## 14. Complexity With and Without Verification

Let:

- `n` = length of `text`.
- `m` = length of `pattern`.
- `C` = number of windows where **both hashes match** and become candidates.
- `K` = number of true matches, `K≤C`.

The program performs:

1. Compute text prefix and power arrays: **O(n)**.
2. Compute pattern hash: **O(m)**.
3. Inspect `n−m+1` windows; each compares the hash pair in O(1): **O(n)**.
4. For `C` candidates, verify each slice via `regionMatches`, taking up to **O(m)** per candidate.

Hence total time:

**O(n + m + C·m)**.

Space:

- Two prefix and two power arrays for text: **O(n)**.
- Pattern `HashIndex`: **O(m)**, as `digest` allocates this intermediate index.
- Two position lists `candidates`/`matches`: **O(C+K)**, or O(C).
- Total **O(n+m+C)**, excluding input Strings.

### Why Can Verification Slow Down to O(nm)?

For `text="aaaa...a"` and `pattern="aaaa...a"` slightly shorter than `text`, many windows **truly match**. `C` can approach `n`, each verifying `m` characters:

**O(nm)** in the worst case.

This happens **even when zero hash collisions occur**, because all candidates are true matches.

If a **worst-case O(n+m) time guarantee** is needed, consider **KMP or the Z-algorithm** instead of hashing + per-window verification.

### When Is Hashing + Verify Still Fast?

When the pattern is reasonably long and candidate count `C` is very small, most windows are rejected in O(1) and verification runs rarely. When comparing many arbitrary substrings, prefix hashing also filters effectively.

However, benchmarks must account for array-building and verification costs, not just hash comparisons.

## 15. Single Hash, Double Hash, and Direct Comparison: Decision Table

| Check Method | Risk of Wrong Result | Cost to Compare Two Equal-Length Slices After Preprocessing | When to Use |
| --- | --- | --- | --- |
| Direct character-by-character | None | O(L) worst case | Need exactness, moderate comparison count |
| Single polynomial hash | Collisions | O(1) | Quick filter or probabilistic tolerance |
| Double polynomial hash | Still has collisions | O(1) | Lower false positives under suitable model |
| Double hash + direct compare | Zero false positives | O(1) typical; O(L) on candidates | Need exact results with fast pre-filtering |
| KMP / Z | No collisions | O(n+m) for pattern search | Single pattern in text, worst-case guarantee required |
| Suffix array / tree / automaton | Not collision-based in standard form | Depends on structure/query | Many substring queries, deterministic guarantee |

Double hashing is not always the best choice. For finding a single pattern with a simple, guaranteed O(n+m) algorithm, **KMP** may be more appropriate.

When answering thousands of “are these two slices equal?” queries, rolling hashes make a very fast **filter**, provided equality is verified on matches whenever certainty is required.

## 16. Comparison with KMP and Z-Algorithm

**KMP (Knuth–Morris–Pratt)** builds a prefix function for the pattern, then scans the text once. Complexity is **O(n+m)**, requiring no hashing, with zero false positives and exact match positions.

The **Z-algorithm** also exploits prefix/matching-segment structure. Concatenate pattern + safe separator + text and find Z-values reaching `m` to locate matches. This also achieves **O(n+m)**.

### When Is Rabin–Karp Still Worth Learning?

- Understanding polynomial hashing, prefix powers, and range queries.
- Comparing many slices at different positions after a single preprocessing pass.
- Rolling-window algorithms or combining search with hash structures.
- Implementing practical filters paired with final verification.

KMP/Z are not always convenient when a problem compares **many arbitrary substring pairs**, whereas prefix hashing provides O(1) filtering for equal-length slice pairs.

### Aho–Corasick for Many Patterns

When many patterns must be found simultaneously in the same text, **Aho–Corasick** handles multi-pattern search via an automaton, achieving near-linear bounds in text length, total pattern length, and match count. Running Rabin–Karp separately per pattern is generally suboptimal.

Choose data structures based on **query shape and correctness guarantees**, not merely algorithm familiarity.

## 17. Comparing Any Two Slices and the LCP Problem

Once `HashIndex` is built for string `s`, `hash(s[l..r))` takes O(1) per `(base,mod)` pair.

To compare two slices of equal length `L`:

1. Compare hashes under both moduli.
2. If they differ, conclude **not equal**.
3. If they match, **verify characters** if an exact conclusion is required.

### Longest Common Prefix (LCP)

You can binary search on length `L`, asking “do two suffixes share a prefix of length at least `L`?” via hashes.

Using hash-only checks, a false positive at an intermediate length can send binary search down the wrong branch and return an **LCP longer than the true answer**.

**Verifying only the final answer** cannot fix a binary search that already branched wrong at earlier levels. For **deterministic exactness**, every decision inside the binary search must be exact, or a deterministic LCP algorithm should be used instead.

### Longest Common Substring

When binary searching on length and storing hashes of many substrings, a single hash key can represent multiple different strings.

A hash map should store **starting indices or candidate slices**, not just a boolean “this hash exists.” On hash matches, check whether the two substrings truly match.

If a collision happens during a length-`L` check and is treated as equal, binary search can skew. Decision points about **the existence of a common substring** must be verified according to exact equality.

## 18. Hashing and Security: Do Not Misuse

Polynomial rolling hashing is optimized for **speed** in string algorithms, not **cryptographic security**.

It is not a cryptographic hash because:

- Collisions and algebraic relations can be constructed easily.
- There is no preimage or second-preimage resistance as required for cryptographic hashes.
- Once base/mod are known, an attacker can exploit the linear structure.
- Finite output ranges and linearity make many attacks trivial compared to standard cryptographic hashes.

**Never use rolling hashing for password verification, digital signatures, tamper-resistant integrity, or MACs.** Security tasks require proper primitives, such as dedicated password-hashing schemes for passwords and HMAC/AEAD/signatures for authentication as appropriate.

Even a cryptographic hash is not “mathematical proof that two files are guaranteed identical” from a finite digest alone; however, its design goals and attack resistance are fundamentally different from rolling hashing.

### `HashMap` and `equals()`

Java `HashMap` uses `hashCode` to pick a bucket, while **`equals`** determines key equality when needed. Thus `HashMap` still distinguishes `"Aa"` and `"BB"` despite identical `hashCode`s.

If you build a `Map<Long,Boolean>` keyed by a polynomial hash and treat that key as a unique substring identifier, you have **dropped the `equals` check** that standard `HashMap` relies on.

## 19. Random Bases and Adversarial Inputs

To prevent an adversary from predicting a hardcoded base, a random base can be selected at program startup.

Keep in mind:

- The base must be picked in a valid range, usually **`1<base<p`**.
- Never pick `base=0` or `1`: those yield trivial, weak hashes.
- Recompute **all prefix/power arrays** using the chosen base.
- For two hashes to behave nearly independently, select two appropriate bases independently under the probabilistic model.
- Use a suitable random source if the adversary can adapt.
- Never treat randomized hashing as **absolute proof** for every case.

A program using **two large primes and random bases** can be highly reliable when a tiny error probability is acceptable. Still, if the specification forbids **ever printing a wrong match**, character verification remains the final safeguard.

### Risk Across Many Comparisons

Comparing one distinct pair once is very different from comparing tens of millions of pairs. If each comparison has a small collision probability bound `p`, bound the **union probability of failure** across all queries. The union bound sums individual bounds without assuming independence across queries.

Without a valid probabilistic model, do not multiply or divide probabilities and present a “practically impossible” number as absolute truth.

## 20. Common Implementation Mistakes

1. **Treating equal hashes as equal strings**, ignoring collisions.
2. **Using two moduli and claiming zero collisions**.
3. **Failing to realize the same base can collide before modulo**, e.g., `"Aa"` and `"BB"`.
4. **Picking a very weak base such as `0` or `1`**.
5. **Changing base/mod mid-way** without rebuilding prefix/power arrays.
6. **Encoding characters differently for text and pattern**.
7. **Confusing `prefix[i]` as including character `i`**, causing off-by-one bugs.
8. **Using `power[r]` instead of `power[r−l]`** in the substring formula.
9. **Comparing two slices of different lengths by hash alone**, leading to wrong conclusions.
10. **Forgetting to add `mod` before `%` in Java**, producing negative slice hashes.
11. **Using `double` `Math.pow`** to compute `B^k`, losing integer precision.
12. **Multiplying large `long` values without overflow checks**.
13. **Sharing one `power` array across two different bases**, corrupting the second hash.
14. **Forgetting verification via `regionMatches`/`equals`** when exactness is required.
15. **Verifying only a few leading/trailing characters**, failing to eliminate collisions.
16. **Calling `substring` to allocate a new `String` per window**, increasing allocation cost.
17. **Jumping `i+=m` after finding a match**, missing overlapping matches.
18. **Failing to handle empty patterns**, returning wrong position counts.
19. **Failing to handle `m>n`**, accessing out of bounds.
20. **Confusing UTF-16 indices with Unicode code-point indices** when emoji are present.
21. **Ignoring Unicode normalization**: composed and decomposed accented characters look identical yet fail `String.equals`.
22. **Assuming candidate verification stays O(n+m) worst-case**, even though `C·m` can be large.
23. **Treating `HashMap` `hashCode` as a unique ID**, skipping `equals`.
24. **Using rolling hash for password/signature verification**, confusing it with cryptographic hashing.
25. **Testing only random examples without intentional collisions**, missing hash-only bugs.
26. **Confusing `candidates` with `matches`**, over-reporting positions.
27. **Verifying only the final LCP binary-search answer**, even though earlier steps could branch wrong.
28. **Not checking `candidates` vs. `rejected` counts**, making collision bugs harder to spot in tests.
29. **Claiming `1/(p₁p₂)` probability despite fixed bases and adversarial inputs**, violating independence assumptions.
30. **Confusing Java `%` with mathematical modulo on negatives**, failing to normalize completely.

## 21. Independent Oracle Testing and Property-Based Tests

To QA a verified rolling-hash algorithm, the best check is **comparing against direct character search** without hashing in the oracle.

Simple oracle:

~~~text
BRUTE_FORCE(text, pattern):
    n = text.length
    m = pattern.length

    if m == 0:
        return positions [0, 1, ..., n]
    if m > n:
        return []

    result = []
    for i in 0 .. n-m:
        equal = true
        for j in 0 .. m-1:
            if text.charAt(i+j) != pattern.charAt(j):
                equal = false
                break
        if equal:
            result.add(i)

    return result
~~~

### Properties to Check

- **Every true match position appears in `candidates`**.
- **`matches` is a subset of `candidates`**.
- **`matches` equals the oracle output exactly**.
- **Hashes of truly equal slices** match on both moduli.
- **The prefix-segment formula** equals direct polynomial hashing of the slice for both bases.
- **`rejected = candidates − matches`**.
- Returned positions are strictly increasing within `[0,n−m]`, or `[0,n]` for an empty pattern.

### Suggested Test Suite

| Text | Pattern | Exact Matches (0-based) |
| --- | --- | --- |
| abracadabra | abra | [0,7] |
| aaaaa | aa | [0,1,2,3] |
| ababa | aba | [0,2] |
| Hello, hello! | hello | [7] |
| 😀x😀 | 😀 | [0,3] in UTF-16 |
| abc | empty string | [0,1,2,3] |
| abc | abcd | [] |
| BB | Aa | [] despite identical weak hash pair |
| Aa | Aa | [0] |
| empty string | empty string | [0] |

**Deliberate testing** on `"BB"` and `"Aa"` is critical: it proves the algorithm genuinely verifies characters rather than trusting both hashes blindly.

### Random Testing

Generate hundreds or thousands of text/pattern pairs over a small alphabet, including:

- Repeated characters (`"aaa..."`).
- Alternating patterns (`"abab..."`).
- Absent patterns.
- Patterns longer than text.
- Empty patterns.
- Non-ASCII characters and surrogate pairs.
- Small hash configurations to raise test collision rates.

Compare every verified result against the direct oracle. Small hash configurations produce many false candidates; that is **not a bug** as long as verification rejects them.

### Arithmetic QA

Beyond search results, test arbitrary slices `[l,r)`:

1. Compute prefix-based `hash(l,r)`.
2. Compute the polynomial hash directly by looping over code units `s[l..r)`.
3. Both results must match on **both moduli**.

This catches subtle bugs often hidden in full-string search tests, especially **power index**, modular sign, and character-encoding errors.

## 22. Self-Check Questions

**Question 1.** What is a hash collision?  
**Answer:** Two distinct strings producing the same hash value.

**Question 2.** Can unequal hashes correspond to two equal strings under the same parameters and encoding?  
**Answer:** No; equal strings always produce equal hashes.

**Question 3.** Do equal hashes guarantee two strings are equal?  
**Answer:** No. Double hashing can also collide.

**Question 4.** Why do `"Aa"` and `"BB"` collide with base 31?  
**Answer:** Their `char+1` codes both yield the integer polynomial value 2144.

**Question 5.** What is the hash pair of `"Aa"` and `"BB"` under mod 101, mod 103, base 31?  
**Answer:** Both equal `(23,84)`.

**Question 6.** What is the substring hash formula for `[l,r)`?  
**Answer:** `(prefix[r]−prefix[l]·power[r−l]) mod p`.

**Question 7.** Why add `mod` before `%` in Java?  
**Answer:** To eliminate negative remainders from subtraction, normalizing the hash into `[0,p−1]`.

**Question 8.** Why must text and pattern use the same base/mod and encoding?  
**Answer:** Under different parameters, hashes of equal strings need not match.

**Question 9.** Once two hashes match, what must be done for certainty?  
**Answer:** Exact character comparison, such as `regionMatches`.

**Question 10.** With double hashing + `regionMatches`, can false positives still occur?  
**Answer:** No, under the API's String/UTF-16 definition.

**Question 11.** Why can worst-case time after verification be O(nm)?  
**Answer:** There can be O(n) candidates, each verifying up to `m` characters.

**Question 12.** Which algorithms guarantee O(n+m) for a single pattern without hashing?  
**Answer:** KMP or the Z-algorithm.

**Question 13.** Where does pattern `"aa"` appear in text `"aaaaa"`?  
**Answer:** `[0,1,2,3]`, including overlapping occurrences.

**Question 14.** For an empty pattern and text of length `n`, how many positions does the code return?  
**Answer:** `n+1`, from `0` to `n`.

**Question 15.** In Java, how many `char` positions does an emoji typically occupy?  
**Answer:** Non-BMP characters typically take 2 UTF-16 code units.

**Question 16.** If two probabilistic checks share the same base, can collision risks simply be multiplied as independent?  
**Answer:** Do not assume so; integer-polynomial collisions persist across both primes.

**Question 17.** Is rolling hashing suitable for verifying passwords?  
**Answer:** No; it is not a secure password-hashing primitive.

**Question 18.** Why is it insufficient to verify only the final answer of binary-search LCP?  
**Answer:** A false positive at an intermediate step can steer binary search down the wrong branch.

## 23. Summary and Decision Rules

For **rolling-hash string searching**, a reliable workflow is:

1. Define **indexing and equality semantics** (UTF-16, code points, case sensitivity, Unicode normalization).
2. Choose one or two valid `(base,mod)` pairs consistently for text and pattern.
3. Build prefix hashes and powers for O(1) window hashing.
4. Scan every window of length `m`, without skipping overlapping matches.
5. Use **double hashing** to reduce candidates requiring verification under suitable models.
6. **Verify actual characters on hash matches** when exactness is required.
7. Guard against `long` overflow and normalize modular subtraction.
8. Handle empty patterns, `m>n`, and UTF-16 vs. Unicode code-point differences.
9. Analyze time as **O(n+m+C·m)** when verifying every candidate.
10. If O(n+m) worst-case guarantees are needed, consider KMP/Z.
11. For adversarial inputs, never treat fixed polynomial hash pairs as security mechanisms or unique IDs.
12. QA with a character-comparing oracle and deliberately test the `"Aa"`/`"BB"` collision.

**Conclusion:** one hash **filters**, multiple moduli typically **filter more reliably**, and **character verification** provides **absolute correctness**. These three steps are three distinct levels of assurance and cannot substitute for one another.
