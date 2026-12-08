# Substring Comparison with Indexing and Fingerprinting

**Substring comparison** determines whether two contiguous slices of a string are **identical**, which slice is **lexicographically smaller**, or how long their **longest common prefix** (longest common extension / LCE) is. For a single query, scanning character by character works well. However, when handling tens of thousands to millions of queries on **the same immutable string**, comparing from scratch on every query is prohibitively expensive. In that scenario, **preprocessing into an index** or **fingerprint (hash)** pays off.

This lesson belongs to **Advanced String Processing** in Computer Science Algorithms. We cover slice representation with two indices, direct comparison, **polynomial rolling hash** and O(1) slice hashing, **double hashing** and collision bounds, lexicographic comparison via binary-searched **LCP**, and an exact **suffix array + LCP (Kasai) + RMQ** index supporting O(1) comparisons after preprocessing. The lesson includes correctness proofs, complexity tables, common pitfalls, and a standalone **Java 17+** program verified against direct oracles and thousands of random queries.

## 1. Exact Specification: Endpoint Indices and Three Query Types

Given a string `S` of length `n`, use the **half-open interval** convention:

`S[l,r) = S[l] S[l+1] … S[r−1]`.

Every query must satisfy:

`0 ≤ l ≤ r ≤ n`.

The slice length is `len=r−l`; when `l=r`, the slice is **empty**, and `S[n,n)` is also valid. The `[l,r)` convention makes concatenating adjacent slices natural, since `S[a,c)=S[a,b)+S[b,c)` whenever `a≤b≤c`.

Given two slices `A=S[a,b)` and `B=S[c,d)`, three problems arise regularly:

1. **Equality:** do both slices have the same length and identical characters at every position?
2. **Lexicographic comparison:** is A less than, equal to, or greater than B?
3. **Longest common prefix (LCP of substrings):** how many leading characters match before one slice ends or a mismatch occurs?

Examples with `S="banana"`:

| First slice | Second slice | Result |
| --- | --- | --- |
| `S[1,4)="ana"` | `S[3,6)="ana"` | Equal |
| `S[0,3)="ban"` | `S[2,5)="nan"` | `"ban"` is smaller than `"nan"` |
| `S[1,6)="anana"` | `S[3,6)="ana"` | LCP length 3; `"ana"` is smaller than `"anana"` |
| `S[2,2)=""` | `S[6,6)=""` | Two empty slices are equal |

**Never compare hashes while forgetting length.** Even if two strings produce identical fingerprints, equality can only be considered when their lengths also match.

### Which Unit Defines Lexicographic Order?

This lesson and the Java 17 code use **UTF-16 code units**, matching `String.compareTo` and `String.substring` indexing. A non-BMP emoji occupies two `char` units; the program can even compare slices split inside a surrogate pair if the caller passes such indices. These are **Java code-sequence semantics**, not Unicode grapheme clusters or linguistic Vietnamese dictionary order.

If you need comparison by **code points, grapheme clusters, case-insensitivity, or Unicode NFC equivalence**, define and preprocess into that unit/equivalence beforehand; you cannot arbitrarily relabel UTF-16 results as grapheme results.

## 2. Simple Approach: Direct Comparison from Two Positions

To check **equality** of slices A and B, compare lengths first; if they differ, return `false`. Otherwise compare sequentially:

~~~text
DIRECT_EQUAL(S, a, b, c, d):
    require 0 <= a <= b <= n and 0 <= c <= d <= n
    if b-a != d-c: return false
    for k = 0 to (b-a)-1:
        if S[a+k] != S[c+k]:
            return false
    return true
~~~

For lexicographic comparison:

~~~text
DIRECT_COMPARE(S, a, b, c, d):
    m = min(b-a, d-c)
    for k = 0 to m-1:
        if S[a+k] < S[c+k]: return -1
        if S[a+k] > S[c+k]: return +1
    return sign((b-a) - (d-c))
~~~

Rule: at the **first differing position**, the slice with the smaller character comes first. If every character of the shorter slice matches, **the shorter slice is a prefix** and precedes the longer slice. Two empty slices are equal; an empty slice precedes any nonempty slice.

**Cost:** at most `O(min(|A|,|B|))` character comparisons for lexicographic comparison; for equality of equal length k, at most O(k). Mismatching early at the first character is cheap, yet many queries across long matching slices incur heavy repeated work.

### When Is Direct Comparison a Good Choice?

- Only a few queries, or very short slices.
- Requiring **absolute exactness** without an index structure.
- String mutates between queries, making preprocessing unworthwhile.
- Serving as an independent **oracle** to verify optimized algorithms.

Not every string task warrants rolling hashes or suffix arrays. An index introduces build cost and memory overhead to weigh carefully.

## 3. Slice Indices [l,r) Are the Simplest “Index”

To represent a substring, you usually **do not need to allocate a new `String`**. Instead, store a triple:

`(S, l, r)`.

Many queries can reference the same underlying string while changing only the index pair. Benefits:

- Obtain length in O(1): `r-l`.
- Avoid allocating or copying slice contents per query.
- Eliminate confusion over whether right endpoint r is inclusive.
- Works seamlessly with prefix hashes, suffix indices, and overlapping slices.

**Example:** `S="aaaaa"`, `S[0,3)="aaa"`, `S[1,4)="aaa"`, and `S[2,5)="aaa"` are equal even though they **overlap**. Never forbid comparisons merely because intervals share characters; overlapping slices within the same source are completely valid.

**Note on the term “index”:** in string algorithms, *index* also refers to a **lookup structure** such as a suffix array, suffix tree, or suffix automaton. Later sections build a suffix array for fast LCE; that differs from merely storing two positions `[l,r)`.

## 4. Polynomial Rolling Hash

To compare many slices rapidly, encode a substring into a **hash value**.

Pick a base `B` and prime modulus `M`. Map each code unit `x_i` to a number `v_i`, here:

`v_i = (int)S.charAt(i) + 1`.

Adding 1 prevents code unit 0 from acting as a zero coefficient; this is an encoding convention, not Unicode normalization.

The hash of slice `S[l,r)` of length k is:

`H(l,r) = (v_l·B^(k−1) + v_(l+1)·B^(k−2) + ... + v_(r−1)) mod M`.

For an empty slice `k=0`, the hash is 0. Precompute two arrays:

- `pow[t]=B^t mod M`.
- `prefix[i]` is the hash of `S[0,i)`.

Initialize:

`pow[0]=1` and `prefix[0]=0`.

Update left to right:

`pow[i+1] = pow[i]·B mod M`.

`prefix[i+1] = (prefix[i]·B + v_i) mod M`.

### Formula to Extract Any Slice in O(1)

From polynomial hash properties:

`prefix[r] = prefix[l]·B^(r−l) + H(l,r) (mod M)`.

Therefore:

`H(l,r) = (prefix[r] − prefix[l]·pow[r−l]) mod M`.

In Java, subtraction can yield a negative number. Because both terms after modulo lie in `[0,M−1]`, compute safely as:

~~~java
long product = prefix[l] * power[r - l] % MOD;
long sliceHash = (prefix[r] - product + MOD) % MOD;
~~~

This is a **code snippet**; variables `prefix`, `power`, `MOD`, `l`, and `r` must be initialized. The complete program in Section 13 runs this separately for two moduli.

**Common error:** writing `prefix[r]−prefix[l]` without multiplying by `B^(r−l)`. That fails to cancel the prefix's positional contribution properly.

### Small Numerical Example

For illustration only, take `B=3`, `M=101`, string `"ab"` with `v('a')=98`, `v('b')=99`:

`H("ab")=(98·3+99) mod 101=393 mod 101=90`.

The hash of `"b"` is `99 mod 101=99`. Knowing `prefix[2]` and `prefix[1]`, slice `[1,2)` evaluates to:

`(prefix[2]−prefix[1]·pow[1]) mod 101`

giving 99 after modular normalization. This illustrates prefix-removal algebra; **never use `M=101` in production** since collisions occur effortlessly.

## 5. Why Do We Need Double Hashing?

A hash maps a huge set of possible strings into M values. By the **pigeonhole principle**, when possible strings outnumber hash values, distinct strings must collide on the same hash: a **collision**.

- If two strings are truly identical under the same B and M, their hashes **must match**.
- If two distinct strings produce equal hashes, that is a **collision**.
- Thus matching hashes are **not mathematical proof** that two strings are equal.

### Double Hash

Compute two fingerprints under independent moduli:

`F(l,r)=(H_1(l,r),H_2(l,r),r−l)`,

for example:

- `M1=1 000 000 007`.
- `M2=1 000 000 009`.
- `B=911 382 323` (smaller than both moduli).

Comparing two fingerprints requires **both hashes and the length to match**. Using two distinct moduli reduces accidental collision risk in many settings, yet **never completely eliminates collisions**; probability depends on the data/base model, and an adversary can deliberately craft collisions.

The base is fixed in the demo for reproducible outputs and tests. In adversarial settings, consider an appropriate **randomized base/seed** (shared across compared entities) or an **exact** index/comparison; never promise double hashing resists all attacks.

### Tiny Collision Example

With single-character hash `v=(char+1) mod 5`:

- `hash("a")=98 mod 5=3`.
- `hash("f")=103 mod 5=3`.

Two **distinct** strings share the same hash! The program prints `toyCollision=true exactEqual=false`. This is a toy mod-5 hash to demonstrate collisions visibly, **not a collision demonstrated against production double hashing**.

### What If Absolute Exactness Is Required?

Three strategies exist:

1. **Hash as a filter:** differing fingerprints guarantee inequality; matching fingerprints trigger `regionMatches`/direct comparison to **verify**. Verification can cost O(k) on matching queries while guaranteeing 100% exactness.
2. **Suffix array + LCP + RMQ:** heavier preprocessing answering LCE and equality **with zero hash risk**.
3. **Other exact structures** per requirements: suffix tree, deterministic LCE index, or storing normalized strings directly.

**Never use non-cryptographic fingerprints as sole keys for security/safety checks** where a collision causes harm; string rolling hashes are not cryptographic hash functions.

## 6. Comparing via Fingerprints: Equality and Lexicographic Order

### 6.1. Equality Check

Given two slices `A=S[a,b)` and `B=S[c,d)`:

~~~text
HASH_EQUAL(A, B):
    if b-a != d-c: return false
    return doubleHash(a,b) == doubleHash(c,d)
~~~

After O(n) preprocessing, fingerprint retrieval takes O(1); an equality query runs in **O(1)** hashing time (in exchange for a **probabilistic** result if trusting hashes without verifying contents).

For exact equality:

~~~text
VERIFIED_EQUAL(A, B):
    if b-a != d-c: return false
    if doubleHash(a,b) != doubleHash(c,d): return false
    return DIRECT_EQUAL(A, B)
~~~

Differing hashes never reject truly equal strings because equal strings always yield equal hashes. On matching hashes, direct verification eliminates all collisions.

### 6.2. Lexicographic Comparison Cannot Compare Hash Numbers Directly

**Numeric hash values have no lexicographic ordering relationship.** Never write `hash(A)<hash(B) ⇒ A<B`. Hashes only support **prefix equality tests**.

To compare lexicographically:

1. Set `limit=min(|A|,|B|)`.
2. Find the longest common prefix length `k∈[0,limit]` via **binary search**: do length-x prefixes of A and B have matching fingerprints?
3. If `k=limit`, the shorter slice comes first; if lengths match, the two slices are equal.
4. If `k<limit`, compare `S[a+k]` and `S[c+k]` — the **first differing character** — to decide order.

The assumption “two prefixes with equal fingerprints are truly equal” is **probabilistic** due to possible collisions. Hence both the LCP length and lexicographic outcome of this hash method **lack an absolute guarantee**. If absolute exactness is required, verify using a suffix-index LCE or direct comparison.

### Why Can Binary Search Find LCP?

The predicate “prefixes of length x are equal” is **true for all `x≤k`** and **false for all `x>k`** when equality testing is **exact**. With hashing, we rely on the assumption of no collisions among the probed prefixes. Binary search finds k in `O(log limit)` probes, each checking hashes in O(1).

If the first characters already differ, `k=0`; if the shorter slice is a prefix of the longer one, k equals the shorter slice's length. When `limit=0`, LCP is 0 and lengths decide order.

## 7. Suffix Array Index: Exact Comparison via Suffixes

The **suffix** at position i is `S[i,n)`. The **Suffix Array (SA)** lists suffix starting positions sorted in lexicographic order of the suffixes.

For `S="banana"`:

~~~text
Suffix at 0: banana
Suffix at 1: anana
Suffix at 2: nana
Suffix at 3: ana
Suffix at 4: na
Suffix at 5: a

Lexicographic sort:
SA[0] = 5 -> a
SA[1] = 3 -> ana
SA[2] = 1 -> anana
SA[3] = 0 -> banana
SA[4] = 4 -> na
SA[5] = 2 -> nana

SA = [5, 3, 1, 0, 4, 2]
~~~

Build `rank[pos]` as the position of suffix `pos` in SA. This yields suffix ordering in O(1). However, **suffix rank alone is insufficient for comparing bounded-length substrings**, because one slice can be a **prefix** of another even though the full suffixes continue past the slices.

For instance, `S[1,4)="ana"` and `S[3,6)="ana"` are equal, even though suffix 1 is `"anana"` and suffix 3 is `"ana"`, which have different ranks. We also need **LCP/LCE**.

## 8. Adjacent LCP Array and Range Minimum Query (RMQ)

Given sorted SA, define:

`adjLCP[k] = LCP(S[SA[k],n),S[SA[k+1],n))`.

For `"banana"`:

~~~text
SA       = [5, 3, 1, 0, 4, 2]
adjLCP   = [1, 3, 0, 0, 2]

"a"     vs "ana"     -> 1
"ana"   vs "anana"   -> 3
"anana" vs "banana"  -> 0
"banana"vs "na"      -> 0
"na"    vs "nana"    -> 2
~~~

**Fundamental property:** if two suffixes at positions i and j have SA ranks `p<q`, then:

`LCE(i,j) = min(adjLCP[p],adjLCP[p+1],...,adjLCP[q−1])`.

When `i=j`, LCE is `n−i`. If a suffix starts at n, it is empty and LCE is 0 (including when both start at n).

### Why Is the Minimum LCP Between Two Ranks Exact?

Adjacent suffixes in lexicographic order share prefixes recorded in `adjLCP`. If every adjacent pair from rank p to q shares at least k characters, then **all suffixes in the interval** share that length-k prefix, so both endpoints share at least k. Conversely, if both endpoint suffixes share k characters, every suffix lying **between them lexicographically** must also start with that length-k prefix; otherwise it would fall outside the lexicographic interval. Thus the endpoints' common prefix equals the **minimum adjacent LCP across the rank interval**.

### Kasai Computes adjLCP in O(n)

Once SA and rank exist, **Kasai's algorithm** scans suffix starting positions in original text order:

1. For the suffix at i, get the next suffix in SA: `j=SA[rank[i]+1]`.
2. Compare starting from current common prefix length h.
3. Record `adjLCP[rank[i]]=h`.
4. When advancing from suffix i to `i+1`, start from `max(0,h−1)` rather than 0, because if two suffixes share h leading characters, dropping their first characters leaves at least `h−1` matching characters.

Since h increases at most n times across the entire pass and decreases cleanly, Kasai runs in **O(n)** time and O(n) space after SA.

### Sparse Table for O(1) RMQ

Build a **sparse table** on `adjLCP` to answer range minimums:

`min(adjLCP[L..R))`.

Store `st[k][i]` as the minimum over the length-`2^k` slice starting at i. Recurrence:

`st[0][i]=adjLCP[i]`.

`st[k][i]=min(st[k−1][i],st[k−1][i+2^(k−1)])`.

For any interval of length `t>0`, set `k=floor(log2(t))` and take the minimum of two length-`2^k` blocks covering both ends (possibly overlapping). Because `min` is **idempotent**, overlapping does not affect the result.

- RMQ preprocessing: O(n log n) time, O(n log n) space.
- Any LCE between two suffixes: **O(1)** via one RMQ.
- LCP of two substrings: `min(|A|,|B|,LCE(a,c))`.
- Equality of two substrings: equal lengths and slice LCP equals length.
- Lexicographic order: if slice LCP equals shorter length, compare lengths; otherwise compare the two code units at the first differing position.

**Results are exact, with zero hash collisions.**

## 9. Building the Suffix Array in Java via Prefix Doubling

Several SA construction algorithms exist with varying complexities. To prioritize readable code, the demo uses **prefix doubling**:

1. Initialize the rank of suffix i to code unit `S[i]`.
2. For step lengths `k=1,2,4,8,...`, sort positions i by key pair:

   `(rank[i], rank[i+k])`

   where the second component is `−1` if out of bounds (a sentinel smaller than every valid rank).

3. Assign ascending new ranks to distinct pairs; stop early if n distinct ranks exist.
4. Once the considered prefix length distinguishes all suffixes, SA holds the exact order.

**Why is sentinel −1 needed?** In suffix ordering, a shorter suffix that is a prefix of a longer suffix must come first. Value `−1` being smaller than all valid ranks produces that exact order.

The sample code uses `Arrays.sort(Integer[], comparator)` per doubling round. Each round sorts in O(n log n) across O(log n) rounds, giving:

`O(n log² n)` SA build time under O(1) rank-pair comparison.

Kasai adds O(n), and the sparse table adds O(n log n). Total preprocessing in **the demo** is **O(n log² n)** time and **O(n log n)** space due to RMQ. Faster SA builders exist, yet one must not misattribute O(n log n) to an implementation running `Arrays.sort` every round.

## 10. Practical Comparison of the Three Approaches

| Method | Preprocessing (one length-n string) | Slice equality | Slice lex comparison | Accuracy |
| --- | --- | --- | --- | --- |
| Direct comparison | O(1) | O(k) for equal length k | O(min length) | Exact |
| Double rolling hash | O(n) | O(1) by fingerprint | O(log(min length)) via binary LCP | Probabilistic unless verified |
| Suffix array + Kasai + RMQ | O(n log² n) in demo | O(1) | O(1) | Exact |

**Extra memory**: direct O(1) beyond input/output, double hash O(n) for prefix/power arrays, SA+LCP+sparse table O(n log n).

When queries are few, direct comparison is simple and cheap. With many equality queries on trusted inputs, double hashing is very efficient. When massive query volume requires **absolute exactness**, suffix indexing shines provided preprocessing cost and memory fit your budget.

### Why Can't Fingerprints Be Used Directly to Sort?

Sorting by numeric hash value sorts by modular arithmetic, **not lexicographic order**. You can use hashing to **locate the first differing prefix** and compare characters there, yet even that retains collision risk. SA+LCP yields true code-unit lexicographic order without hashing.

## 11. Edge Cases to Define Upfront

### Empty Slices

If `a=b` and `c=d`, two empty slices are equal regardless of starting position. Their **slice** LCP is 0 and lexicographic comparison returns 0. Empty-slice hashes must also match consistently `(0,0,length 0)`.

If one slice is empty and the other is nonempty, equality is `false` and the empty slice is **smaller** than the nonempty slice.

### Overlapping Slices

For `S="aaaaa"`, `[0,3)`, `[1,4)`, and `[2,5)` all equal `"aaa"`. Prefix hashing and LCP work normally even when intervals overlap; there is no need to clone data or isolate strings.

### Slices at the End of the String

`S[n,n)=""` is valid. Standard SA holds **n nonempty suffixes** starting at `0..n−1`; when computing `LCE(i,j)`, handle `i=n` or `j=n` explicitly. Never read `rank[n]`, since `rank` has only n valid entries.

### Full String Slice

`S[0,n)` must work cleanly; index and rolling hash must allow `r=n` without reading `S[n]`. When `n=0`, the only valid query range is `[0,0)`.

### Invalid Indices

Ranges like `[−1,2)`, `[2,1)`, `[0,n+1)` are invalid. Instead of silently clamping bounds or returning `false` as if normal, the demo code **throws `IllegalArgumentException`** so callers immediately see invalid inputs.

### Unicode and Surrogate Pairs

`"A🙂B🙂"` has length **6 UTF-16 code units**; the two emoji at `[1,3)` and `[4,6)` compare equal with LCP length 2 **in code units**. Slices `[1,2)` and `[4,5)` also compare equal if inspecting only high-surrogate code units—even though they are **not complete displayed emoji**. If your API requires Unicode code points or graphemes, operate on those element boundaries instead.

### Normalization Changes Positions

`"é"` differs in code units from `"e\u0301"` despite looking equivalent. The demo **does not normalize** and deliberately operates on code-unit sequences. If Unicode equivalence is desired, normalize **before creating the index/hash** and document that indices refer to the **normalized string**; if original offsets are needed, keep a reliable source-to-target mapping. Never use post-NFC offsets directly as original offsets when string length changes.

## 12. From Model to Code: Choosing Clear APIs

To make results easy to verify, the Java program separates three components:

- `RollingHash`: stores two prefix and power arrays for two moduli; provides `fingerprint(l,r)`, `same(l1,r1,l2,l2)`, and `compare(l1,r1,l2,r2)`.
- `SuffixIndex`: builds SA via prefix doubling, Kasai adjacent LCP, and sparse RMQ; provides exact `lce(i,j)`, `lcpSlices`, `same`, and `compare`.
- `Direct`: `directSame` and `directCompare` act as exact code-unit oracles; tests also cross-check against `String.substring(...).compareTo(...)`.

**For double hash:** comparing fingerprints is fast; `verifiedSame` checks directly whenever fingerprints match. Note that `hash.compare` does **not** magically become exact because binary-searched LCP also relies on hashes. When even negligible collision risk is unacceptable, use `SuffixIndex.compare` or `directCompare`.

**For the index:** one `SuffixIndex` instance compares slices of **the single fixed string** it indexed. If the string changes, rebuild; to compare across two texts, use a combined model (e.g., concatenating with a safe separator) or a suitable cross-string algorithm.

## 13. Complete Java 17+: Double Fingerprint and Exact Suffix Index

Save **`SubstringIndexFingerprintDemo.java`** as UTF-8:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

public class SubstringIndexFingerprintDemo {
    private static void requireRange(
            String s, int l, int r) {
        if (l < 0 || r < l || r > s.length()) {
            throw new IllegalArgumentException(
                    "Invalid half-open range [" + l + "," + r + ")");
        }
    }

    static boolean directSame(String s,
            int a, int b, int c, int d) {
        requireRange(s, a, b);
        requireRange(s, c, d);
        int len = b - a;
        return len == d - c && s.regionMatches(a, s, c, len);
    }

    // Return exactly -1, 0, +1 in UTF-16 String order.
    static int directCompare(String s,
            int a, int b, int c, int d) {
        requireRange(s, a, b);
        requireRange(s, c, d);
        int lenA = b - a, lenB = d - c;
        int limit = Math.min(lenA, lenB);
        for (int k = 0; k < limit; k++) {
            char x = s.charAt(a + k);
            char y = s.charAt(c + k);
            if (x != y) return Character.compare(x, y) < 0 ? -1 : 1;
        }
        return Integer.compare(lenA, lenB);
    }

    record Fingerprint(long h1, long h2, int length) {}

    static final class RollingHash {
        // BASE*(MOD2-1) is less than Long.MAX_VALUE.
        private static final long BASE = 911_382_323L;
        private static final long MOD1 = 1_000_000_007L;
        private static final long MOD2 = 1_000_000_009L;
        private final String s;
        private final long[][] prefix;
        private final long[][] power;

        RollingHash(String s) {
            this.s = s;
            int n = s.length();
            prefix = new long[2][n + 1];
            power = new long[2][n + 1];
            power[0][0] = power[1][0] = 1L;
            for (int i = 0; i < n; i++) {
                long code = (long) s.charAt(i) + 1L;
                power[0][i + 1] = power[0][i] * BASE % MOD1;
                power[1][i + 1] = power[1][i] * BASE % MOD2;
                prefix[0][i + 1] =
                        (prefix[0][i] * BASE + code) % MOD1;
                prefix[1][i + 1] =
                        (prefix[1][i] * BASE + code) % MOD2;
            }
        }

        private long subHash(int mod, int l, int r) {
            long modulus = mod == 0 ? MOD1 : MOD2;
            long remove = prefix[mod][l] *
                    power[mod][r - l] % modulus;
            return (prefix[mod][r] - remove + modulus) % modulus;
        }

        Fingerprint fingerprint(int l, int r) {
            requireRange(s, l, r);
            return new Fingerprint(
                    subHash(0, l, r),
                    subHash(1, l, r),
                    r - l);
        }

        boolean same(int a, int b, int c, int d) {
            return fingerprint(a, b).equals(fingerprint(c, d));
        }

        boolean verifiedSame(int a, int b, int c, int d) {
            if (!same(a, b, c, d)) return false;
            // Exact verification rejects all hash collisions.
            return directSame(s, a, b, c, d);
        }

        int lcpSlices(int a, int b, int c, int d) {
            requireRange(s, a, b);
            requireRange(s, c, d);
            int lo = 0, hi = Math.min(b - a, d - c);
            while (lo < hi) {
                int mid = lo + (hi - lo + 1) / 2;
                boolean equalPrefix = fingerprint(
                        a, a + mid).equals(
                        fingerprint(c, c + mid));
                if (equalPrefix) lo = mid;
                else hi = mid - 1;
            }
            return lo;
        }

        int compare(int a, int b, int c, int d) {
            int lenA = b - a, lenB = d - c;
            int k = lcpSlices(a, b, c, d);
            int limit = Math.min(lenA, lenB);
            if (k == limit) return Integer.compare(lenA, lenB);
            return Character.compare(
                    s.charAt(a + k), s.charAt(c + k)) < 0
                    ? -1 : 1;
        }
    }

    static final class SuffixIndex {
        private final String s;
        private final int[] sa;
        private final int[] rank;
        private final int[] adjacentLcp;
        private final int[] logarithm;
        private final int[][] minimum;

        SuffixIndex(String s) {
            this.s = s;
            int n = s.length();
            sa = buildSuffixArray(s);
            rank = new int[n];
            for (int order = 0; order < n; order++)
                rank[sa[order]] = order;

            // Kasai: LCP of adjacent suffixes in SA order.
            adjacentLcp = new int[Math.max(0, n - 1)];
            int common = 0;
            for (int start = 0; start < n; start++) {
                int pos = rank[start];
                if (pos == n - 1) {
                    common = 0;
                    continue;
                }
                int other = sa[pos + 1];
                while (start + common < n &&
                        other + common < n &&
                        s.charAt(start + common) ==
                        s.charAt(other + common)) {
                    common++;
                }
                adjacentLcp[pos] = common;
                if (common > 0) common--;
            }

            int m = adjacentLcp.length;
            logarithm = new int[Math.max(2, n)];
            for (int i = 2; i < logarithm.length; i++)
                logarithm[i] = logarithm[i / 2] + 1;

            int levels = m == 0 ? 0 : logarithm[m] + 1;
            minimum = new int[levels][];
            if (m > 0) {
                minimum[0] = adjacentLcp.clone();
                for (int k = 1; k < levels; k++) {
                    int span = 1 << k;
                    int half = span >> 1;
                    minimum[k] = new int[m - span + 1];
                    for (int i = 0; i + span <= m; i++) {
                        minimum[k][i] = Math.min(
                                minimum[k - 1][i],
                                minimum[k - 1][i + half]);
                    }
                }
            }
        }

        // Prefix doubling with comparator sorting:
        // O(n log^2 n) time, not the optimized linear SA build.
        private static int[] buildSuffixArray(String s) {
            int n = s.length();
            Integer[] order = new Integer[n];
            int[] ranks = new int[n];
            for (int i = 0; i < n; i++) {
                order[i] = i;
                ranks[i] = s.charAt(i);
            }

            for (int step = 1; step < n; ) {
                final int hop = step;
                final int[] old = ranks;
                Arrays.sort(order, (x, y) -> {
                    int first = Integer.compare(old[x], old[y]);
                    if (first != 0) return first;
                    int sx = x + hop < n ? old[x + hop] : -1;
                    int sy = y + hop < n ? old[y + hop] : -1;
                    return Integer.compare(sx, sy);
                });

                int[] newer = new int[n];
                for (int i = 1; i < n; i++) {
                    int x = order[i - 1], y = order[i];
                    int sx = x + hop < n ? old[x + hop] : -1;
                    int sy = y + hop < n ? old[y + hop] : -1;
                    boolean different =
                            old[x] != old[y] || sx != sy;
                    newer[y] = newer[x] + (different ? 1 : 0);
                }
                ranks = newer;
                if (ranks[order[n - 1]] == n - 1) break;
                if (step >= n - step) break;
                step *= 2;
            }

            int[] result = new int[n];
            for (int i = 0; i < n; i++) result[i] = order[i];
            return result;
        }

        int[] suffixArray() { return sa.clone(); }
        int[] adjacentLcp() { return adjacentLcp.clone(); }

        private int rmq(int left, int right) {
            // Half-open nonempty interval [left, right).
            int span = right - left;
            int k = logarithm[span];
            return Math.min(
                    minimum[k][left],
                    minimum[k][right - (1 << k)]);
        }

        int lce(int i, int j) {
            int n = s.length();
            if (i < 0 || j < 0 || i > n || j > n)
                throw new IllegalArgumentException("Invalid suffix");
            if (i == j) return n - i;
            if (i == n || j == n) return 0;
            int x = rank[i], y = rank[j];
            return rmq(Math.min(x, y), Math.max(x, y));
        }

        int lcpSlices(int a, int b, int c, int d) {
            requireRange(s, a, b);
            requireRange(s, c, d);
            return Math.min(
                    Math.min(b - a, d - c), lce(a, c));
        }

        boolean same(int a, int b, int c, int d) {
            requireRange(s, a, b);
            requireRange(s, c, d);
            int len = b - a;
            return len == d - c &&
                    lcpSlices(a, b, c, d) == len;
        }

        int compare(int a, int b, int c, int d) {
            int k = lcpSlices(a, b, c, d);
            int lenA = b - a, lenB = d - c;
            int limit = Math.min(lenA, lenB);
            if (k == limit) return Integer.compare(lenA, lenB);
            return Character.compare(
                    s.charAt(a + k), s.charAt(c + k)) < 0
                    ? -1 : 1;
        }
    }

    static void show(String name, String s,
                     int a, int b, int c, int d) {
        RollingHash hash = new RollingHash(s);
        SuffixIndex index = new SuffixIndex(s);

        boolean exact = directSame(s, a, b, c, d);
        boolean hashOnly = hash.same(a, b, c, d);
        boolean verified = hash.verifiedSame(a, b, c, d);
        boolean indexed = index.same(a, b, c, d);
        int direct = directCompare(s, a, b, c, d);
        int usingHash = hash.compare(a, b, c, d);
        int usingIndex = index.compare(a, b, c, d);
        int lcp = index.lcpSlices(a, b, c, d);

        if (exact != verified || exact != indexed ||
                direct != usingIndex ||
                (hashOnly != exact || usingHash != direct) &&
                        s.length() < 100) {
            throw new AssertionError("Demo methods disagree");
        }

        System.out.println(name
                + " exact=" + exact
                + " hash=" + hashOnly
                + " verified=" + verified
                + " index=" + indexed
                + " lcp=" + lcp
                + " directCmp=" + direct
                + " hashCmp=" + usingHash
                + " indexCmp=" + usingIndex);
    }

    // Toy collision is NOT a collision for the double hash above.
    static int toySingleCharHash(String s) {
        if (s.length() != 1)
            throw new IllegalArgumentException(
                    "Toy function expects one UTF-16 unit");
        return (s.charAt(0) + 1) % 5;
    }

    static void checkIndexAgainstOracle(
            String s, SuffixIndex index) {
        int n = s.length();
        Integer[] oracleOrder = new Integer[n];
        for (int i = 0; i < n; i++) oracleOrder[i] = i;
        Arrays.sort(oracleOrder,
                (x, y) -> s.substring(x).compareTo(
                        s.substring(y)));
        int[] actualSA = index.suffixArray();
        int[] actualAdj = index.adjacentLcp();

        for (int k = 0; k < n; k++) {
            if (actualSA[k] != oracleOrder[k])
                throw new AssertionError("Suffix order mismatch");
            if (k + 1 < n) {
                int left = actualSA[k], right = actualSA[k + 1];
                int common = 0;
                while (left + common < n && right + common < n
                        && s.charAt(left + common) ==
                        s.charAt(right + common)) common++;
                if (actualAdj[k] != common)
                    throw new AssertionError("Kasai LCP mismatch");
            }
        }
    }

    static void randomCheck() {
        Random random = new Random(2026L);
        String[] atoms = {
            "a", "b", "n", "🙂", "é", "a\u0301"
        };
        int queries = 0;

        for (int test = 0; test < 300; test++) {
            StringBuilder builder = new StringBuilder();
            int tokenCount = random.nextInt(12);
            for (int i = 0; i < tokenCount; i++)
                builder.append(atoms[random.nextInt(atoms.length)]);
            String s = builder.toString();
            int n = s.length();

            RollingHash hash = new RollingHash(s);
            SuffixIndex index = new SuffixIndex(s);
            checkIndexAgainstOracle(s, index);

            for (int q = 0; q < 60; q++) {
                int a = random.nextInt(n + 1);
                int c = random.nextInt(n + 1);
                int b = a + random.nextInt(n - a + 1);
                int d = c + random.nextInt(n - c + 1);

                String left = s.substring(a, b);
                String right = s.substring(c, d);
                boolean expectedEq = left.equals(right);
                int expectedCmp = Integer.signum(
                        left.compareTo(right));

                if (directSame(s, a, b, c, d) != expectedEq
                        || hash.same(a, b, c, d) != expectedEq
                        || hash.verifiedSame(a, b, c, d) != expectedEq
                        || index.same(a, b, c, d) != expectedEq
                        || directCompare(s, a, b, c, d)
                                != expectedCmp
                        || hash.compare(a, b, c, d)
                                != expectedCmp
                        || index.compare(a, b, c, d)
                                != expectedCmp) {
                    throw new AssertionError(
                            "Random mismatch at test " + test);
                }

                int limit = Math.min(b - a, d - c);
                int k = 0;
                while (k < limit &&
                        s.charAt(a + k) == s.charAt(c + k)) k++;
                if (index.lcpSlices(a, b, c, d) != k ||
                        hash.lcpSlices(a, b, c, d) != k) {
                    throw new AssertionError("Random LCP mismatch");
                }
                queries++;
            }
        }

        System.out.println("randomCheck=PASS (300 strings, "
                + queries + " queries)");
    }

    public static void main(String[] args) {
        String s = "banana";
        SuffixIndex banana = new SuffixIndex(s);
        System.out.println("banana sa="
                + Arrays.toString(banana.suffixArray())
                + " lcp=" + Arrays.toString(
                        banana.adjacentLcp()));

        show("bananaSame", s, 1, 4, 3, 6);
        show("bananaLess", s, 0, 3, 2, 5);
        show("bananaPrefix", s, 1, 6, 3, 6);
        show("bananaEmpty", s, 2, 2, 6, 6);
        show("bananaEmptyLess", s, 0, 0, 1, 2);
        show("bananaEmptySame", s, 0, 0, 0, 0);

        String repeated = "aaaaa";
        SuffixIndex repeatIndex = new SuffixIndex(repeated);
        System.out.println("repeat sa="
                + Arrays.toString(repeatIndex.suffixArray())
                + " lcp=" + Arrays.toString(
                        repeatIndex.adjacentLcp()));
        show("repeatEqual", repeated, 0, 3, 2, 5);

        String unicode = "A🙂B🙂";
        show("unicodeEmoji", unicode, 1, 3, 4, 6);
        show("unicodeHighUnit", unicode, 1, 2, 4, 5);

        boolean toyCollision =
                toySingleCharHash("a") == toySingleCharHash("f");
        System.out.println("toyCollision=" + toyCollision
                + " exactEqual=" + "a".equals("f"));

        try {
            directSame("abc", 0, 4, 0, 0);
            throw new AssertionError("Expected invalid range");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidRange=rejected");
        }

        show("emptyText", "", 0, 0, 0, 0);
        randomCheck();
    }
}
~~~

### Compile and Run

Requires **JDK 17 or newer**:

~~~bash
javac -encoding UTF-8 SubstringIndexFingerprintDemo.java
java SubstringIndexFingerprintDemo
~~~

**Expected output** for the traversal order and dataset defined in `main`:

~~~text
banana sa=[5, 3, 1, 0, 4, 2] lcp=[1, 3, 0, 0, 2]
bananaSame exact=true hash=true verified=true index=true lcp=3 directCmp=0 hashCmp=0 indexCmp=0
bananaLess exact=false hash=false verified=false index=false lcp=0 directCmp=-1 hashCmp=-1 indexCmp=-1
bananaPrefix exact=false hash=false verified=false index=false lcp=3 directCmp=1 hashCmp=1 indexCmp=1
bananaEmpty exact=true hash=true verified=true index=true lcp=0 directCmp=0 hashCmp=0 indexCmp=0
bananaEmptyLess exact=false hash=false verified=false index=false lcp=0 directCmp=-1 hashCmp=-1 indexCmp=-1
bananaEmptySame exact=true hash=true verified=true index=true lcp=0 directCmp=0 hashCmp=0 indexCmp=0
repeat sa=[4, 3, 2, 1, 0] lcp=[1, 2, 3, 4]
repeatEqual exact=true hash=true verified=true index=true lcp=3 directCmp=0 hashCmp=0 indexCmp=0
unicodeEmoji exact=true hash=true verified=true index=true lcp=2 directCmp=0 hashCmp=0 indexCmp=0
unicodeHighUnit exact=true hash=true verified=true index=true lcp=1 directCmp=0 hashCmp=0 indexCmp=0
toyCollision=true exactEqual=false
invalidRange=rejected
emptyText exact=true hash=true verified=true index=true lcp=0 directCmp=0 hashCmp=0 indexCmp=0
randomCheck=PASS (300 strings, 18000 queries)
~~~

### Interpreting the Test Output

- **bananaSame:** both slices are `"ana"`, equal length and LCP 3; direct, double hash, and suffix-index give equality `true` and comparison 0.
- **bananaLess:** `"ban"` precedes `"nan"` by code unit; differs at the first character so `LCP=0` and lexicographic comparison is `−1`.
- **bananaPrefix:** `"ana"` is a prefix of `"anana"`; `LCP=3`, the longer slice comes after, so comparing `"anana"` against `"ana"` returns `+1`.
- **bananaEmpty / bananaEmptySame:** two empty slices are always equal, whether at different positions or the same position.
- **bananaEmptyLess:** empty slice precedes `"a"`; never reads out-of-bounds at end position n.
- **repeat:** many suffixes of `"aaaaa"` share long prefixes; SA and adjacent LCP grow regularly. Overlapping `"aaa"` slices compare equal.
- **unicodeEmoji:** emoji takes 2 UTF-16 code units; `[1,3)` and `[4,6)` match with `LCP=2`.
- **unicodeHighUnit:** two isolated high-surrogate code units still match **under UTF-16**, even though they are not complete visual characters.
- **toyCollision:** a real collision under tiny modulus 5, demonstrating why hash equality is not absolute proof.
- **invalidRange:** out-of-bounds indices are rejected with an exception rather than silently clamped.
- **emptyText:** handles `n=0` without indexing `sa[0]` or an empty RMQ.
- **randomCheck:** generates 300 random strings potentially containing ASCII, precomposed accents, combining marks, and emoji. Each string runs 60 half-open queries, totaling **18,000 queries**, comparing every equality/lexicographic check against `String.substring(...).equals/compareTo`, comparing SA against direct suffix sorting, and comparing adjacent LCP and slice LCP against direct character counting. Because tests may pick indices inside surrogate pairs, it deliberately validates the demo's **exact code-unit semantics**.

### Why Are These Tests Independent Enough to Catch Typical Bugs?

**First oracle:** `substring` allocates actual slices and `String.equals/compareTo` compares under Java rules; optimized methods never see oracle outputs before computing.

**Second oracle:** sorts suffixes via `s.substring(i).compareTo(s.substring(j))` and compares against prefix-doubling SA. Also verifies every adjacent LCP by direct character scanning.

**Third oracle:** counts common prefixes of each slice pair via `charAt` loops, comparing against RMQ-based LCE and binary-search hash LCP.

**Scope:** tests prove consistency on the tested inputs; they cannot turn rolling hash into an exact algorithm for all inputs. For long strings or adversarial inputs, collisions can still occur. When exact correctness is mandatory, use suffix-index or verified equality.

## 14. Correctness of the Structures

### 14.1. Slice Rolling Hash

Invariant after processing the first i units:

`prefix[i] = H(S[0,i))` and `pow[i]=B^i mod M`.

The recurrence appends `v_i` at the end, preserving the polynomial definition. When removing a prefix of length l, `prefix[l]·B^(r−l)` equals the contribution of characters before l inside `prefix[r]`; subtracting it modulo M recovers `H(l,r)` for `[l,r)`. Hence each fingerprint **is computed accurately per the hash definition**. This does **not** imply “equal fingerprints ⇒ equal strings”, because any finite hash admits collisions.

### 14.2. Prefix-Doubling Suffix Array

After step k, suffixes are ordered by **two rank segments of length k**, covering prefixes up to length 2k. Out-of-bounds ranks are treated as `−1` so suffixes ending earlier precede longer ones. Once no duplicate ranks remain or the covered length spans all suffixes, the rank order equals the full suffix order. Hence SA is exact in UTF-16 units.

### 14.3. Kasai and RMQ

Kasai maintains the known common prefix length, decreases it by at most one when advancing suffix start position, and extends only as needed; it accurately computes LCP for every adjacent pair in SA. The rank-interval minimum property proves LCE of any two suffixes equals RMQ on `adjacentLCP`. The sparse table takes the minimum of two blocks covering the interval, so LCE is exact.

### 14.4. Equality and Lexicographic Comparison of Two Substrings

With `k=min(|A|,|B|,LCE(a,c))`:

- If lengths match and `k=|A|`, every character of both slices matches, so `equality=true`.
- If k is less than the shorter slice's length, at position k the two slices differ; comparing those two characters decides lexicographic order.
- If k equals the shorter slice's length, the shorter slice is a prefix of the longer one; lengths decide lexicographic order.

Thus suffix-index yields **exact** equality, LCP, and lexicographic order, provided the source string and index remain unchanged after preprocessing.

## 15. Extensions and Alternatives

### 15.1. Multiple Strings and Cross-Comparison

Rolling hashes work across multiple strings provided they use **the same base, moduli, and character encoding**. To compare across two texts using suffix-array/LCE, build a **generalized suffix array** or concatenate texts with separator symbols absent from the data, ensuring boundaries prevent LCE from crossing between separate sources unintentionally.

Never pass offsets from string B into a `SuffixIndex` built on string A; those are two separate index spaces.

### 15.2. Character Updates in the String

Static prefix hashes and suffix arrays are computed from initial data. **Editing a single character** can alter many prefix hashes, suffix orders, and adjacent LCPs; you cannot mutate `s` in an immutable index object and continue querying as before.

If dynamic updates and slice hash queries are needed, consider a **segment tree** combining hashes; each update/query typically takes O(log n) depending on representation. Dynamic exact lexicographic comparison is considerably harder and requires specialized design.

### 15.3. Longest Common Extension / LCE Queries

Once `SuffixIndex` is built, `LCE(i,j)` between any two suffixes takes O(1) via `rank+RMQ`. From there:

- Test equality of two length-k substrings in O(1).
- Lexicographically compare two substrings of arbitrary lengths in O(1).
- Compute the common prefix length of two slices in O(1).
- Support repetition queries, finding repeated substrings, and interval algorithms.

**Caution:** *longest common substring between two different texts* is a larger problem, not merely calling LCE on a single-text index.

### 15.4. When Absolute Safety Is Required

Use **direct/verified equality** or a deterministic index. Double polynomial hashing is an algorithmic optimization relying on low collision probability under suitable assumptions—not semantic proof and not cryptographic integrity verification. If inputs are adversary-controlled, use exact algorithms or cryptographic hashing beyond rolling hash's scope.

## 16. Common Mistakes

1. Confusing `[l,r)` with `[l,r]`, causing off-by-one errors.
2. Allowing `r>n` or `l>r` without rejecting invalid inputs.
3. Computing length `r-l+1` for half-open slices.
4. Calling `substring` to copy strings on every large query while ignoring copy cost.
5. Comparing two hashes without comparing lengths.
6. Believing equal hashes guarantee equal strings.
7. Picking a tiny modulus and ignoring collisions.
8. Claiming double hashing eliminates all collisions.
9. Comparing hash numbers directly to infer lexicographic order.
10. Forgetting `pow[r-l]` in the slice-hash subtraction formula.
11. Forgetting to normalize negative remainders after modular subtraction.
12. Using `int` for hash multiplication with moduli around `10^9`, causing overflow.
13. Choosing `long` without checking whether `BASE×MOD` fits in 64 bits.
14. Mixing two bases or encodings and comparing fingerprints as compatible.
15. Using binary-search LCP with hashing without noting collision risk.
16. Computing slice LCP without capping by the shorter slice's length.
17. When one slice is a prefix of the other, reading characters past the slice end to break ties.
18. Using suffix ranks to conclude two bounded-length substrings are equal.
19. Confusing adjacent LCP with LCP of arbitrary suffix pairs.
20. Taking `max` instead of `min` over the rank interval when computing LCE.
21. Wrong RMQ interval: must span adjacent entries from the smaller rank to just before the larger rank.
22. Not handling `i=j` in LCE, querying RMQ over an empty range.
23. Indexing `rank[n]` when comparing slices starting at the end of the string.
24. Failing to handle `n=0` or `n=1` when building SA/Kasai/sparse table.
25. Omitting sentinel `−1` in prefix doubling, misordering short suffixes.
26. Assigning new ranks by original position rather than sorted order.
27. Assuming a comparator comparing full substrings each doubling round runs in O(1).
28. Claiming `Arrays.sort` prefix doubling is O(n log n) overall, whereas the demo is O(n log² n).
29. Claiming sparse table RMQ uses O(n) space, overlooking O(n log n).
30. Failing to test equal slices that overlap.
31. Equating UTF-16 code units with Unicode graphemes.
32. Comparing half-surrogates of emoji while labeling it “visual character comparison”.
33. Normalizing Unicode after building an index yet keeping old hashes/SA.
34. Returning normalized offsets as original offsets without mapping.
35. Blindly using cryptographic hashes without checking per-query cost, or conversely using rolling hashes for security.
36. Reusing an old index after editing the string.
37. Assuming a suffix array built on one text automatically queries substrings of another text.
38. Testing only strings that differ at the first character, skipping long shared prefixes and periodic strings.
39. Testing only equality without testing lexicographic order and LCP.
40. Treating passing random tests as proof that rolling hash can never collide.

## 17. Exercises with Solutions

**Exercise 1.** For `S="banana"`, what is slice `[1,4)`? **Answer:** `"ana"`, length 3.

**Exercise 2.** Is `[3,6)` equal to `[1,4)`? **Answer:** yes, both are `"ana"`.

**Exercise 3.** For `n=6`, is `[6,6)` valid? **Answer:** yes, it is the empty string.

**Exercise 4.** Are two empty slices at different positions equal? **Answer:** yes, both have length 0 and contain the same empty character sequence.

**Exercise 5.** Between `"ana"` and `"anana"`, which is lexicographically smaller? **Answer:** `"ana"` is smaller because it is a shorter prefix.

**Exercise 6.** Between `"ban"` and `"nan"`, which is smaller? **Answer:** `"ban"` is smaller at the very first character.

**Exercise 7.** Formula for the length of `[l,r)`? **Answer:** `r-l`.

**Exercise 8.** Do you need to copy substrings to store queries? **Answer:** no; store the original string and the index pair.

**Exercise 9.** On `S="aaaaa"`, are `[0,3)`, `[1,4)`, `[2,5)` equal? **Answer:** yes, all are `"aaa"` despite overlapping.

**Exercise 10.** Formula for prefix polynomial hash? **Answer:** `pref[i+1]=(pref[i]·B+v_i) mod M`, `pow[i+1]=pow[i]·B mod M`.

**Exercise 11.** Formula for slice hash `[l,r)`? **Answer:** `H=(pref[r]−pref[l]·pow[r-l]) mod M`, normalized to be nonnegative.

**Exercise 12.** Why store `pow`? **Answer:** to cancel the length-l prefix's contribution from the prefix hash up to r in O(1).

**Exercise 13.** Hash equality per query after preprocessing is O(?)? **Answer:** O(1), assuming constant word width and constant number of moduli.

**Exercise 14.** Do matching fingerprints guarantee matching strings? **Answer:** no, collisions can occur.

**Exercise 15.** Why does `hash("a")=hash("f") mod 5` in the example? **Answer:** with encoding `char+1`, 98 and 103 both leave remainder 3 modulo 5.

**Exercise 16.** Does double hashing make collisions impossible? **Answer:** no; it only reduces risk under suitable conditions.

**Exercise 17.** To achieve **absolute exactness** after hashes match, what do you do? **Answer:** compare directly with `regionMatches` or use an exact index.

**Exercise 18.** May numeric hash values be compared to deduce lexicographic order? **Answer:** no.

**Exercise 19.** How does hashing support lexicographic comparison? **Answer:** binary search the common prefix length using hash equality, then compare the first differing character or lengths.

**Exercise 20.** Complexity of finding LCP via double hashing? **Answer:** `O(log(min length))` hash queries, ignoring collision risk.

**Exercise 21.** What is the suffix array of `"banana"`? **Answer:** `[5,3,1,0,4,2]`.

**Exercise 22.** Adjacent LCP of `"banana"`? **Answer:** `[1,3,0,0,2]`.

**Exercise 23.** What is SA `rank` used for? **Answer:** maps a suffix starting position to its position in SA order.

**Exercise 24.** How is `LCE(i,j)` retrieved from adjacent LCP? **Answer:** minimum of the adjacent LCP slice between the two suffixes' ranks; if `i=j`, `n−i`.

**Exercise 25.** Why can sparse table RMQ for `min` use two overlapping blocks? **Answer:** `min` is idempotent; repeating elements does not change the result.

**Exercise 26.** How long does Kasai take to compute LCP given SA? **Answer:** O(n).

**Exercise 27.** What is the SA build time bound of prefix doubling using `Arrays.sort` comparator each round? **Answer:** O(n log² n).

**Exercise 28.** How long do equality and lexicographic queries take using SA + Kasai + sparse RMQ? **Answer:** O(1) after preprocessing, under the code-unit model.

**Exercise 29.** Space complexity of sparse table RMQ? **Answer:** O(n log n).

**Exercise 30.** For `S="A🙂B🙂"`, what are the UTF-16 ranges of the two emoji? **Answer:** `[1,3)` and `[4,6)`.

**Exercise 31.** Why can two isolated high-surrogate slices also compare equal in the demo code? **Answer:** the code compares **UTF-16 code units**, without segmenting graphemes.

**Exercise 32.** If NFC normalization changes length, are hash/index offsets valid for the original string? **Answer:** not by default; build the index on the corresponding normalized string or maintain a mapping.

**Exercise 33.** After mutating one character of S, is reusing the old prefix hash or suffix array valid? **Answer:** no; static indices become stale.

**Exercise 34.** Many equality queries, absolute exactness required, and sufficient memory: what to choose? **Answer:** SA+LCP+RMQ or another exact method; double hashing does not guarantee absolute certainty.

**Exercise 35.** Why should tests use direct substring comparison as an oracle? **Answer:** it compares independently and simply, catching bugs in indices, prefixes/hashes, or RMQ.

## 18. Pre-Implementation Checklist

1. Are `[l,r)`, 0-based indexing, and unit choice (UTF-16 / code point / grapheme) fixed?
2. Do all queries satisfy `0≤l≤r≤n`, including `r=n` and empty slices?
3. Is only equality needed, or also LCP / lexicographic comparison?
4. Does the string remain **immutable** over the index's lifetime?
5. Is query count large enough to amortize preprocessing?
6. Is **absolute exactness** required, or is rolling-hash risk acceptable?
7. When hashing, do both sides share B, M, and character encoding?
8. Are `prefix`, `power`, and modular normalization after subtraction handled correctly?
9. Have you verified `BASE×MOD` does not overflow the numeric type?
10. Does fingerprint comparison include **slice length** for equality?
11. Are matching fingerprints treated as **candidate matches**, not exact proof?
12. If exact equality is needed, is there direct verification or a deterministic index?
13. If lexicographic comparison uses hashes, does it find LCP and compare characters rather than comparing hash numbers?
14. Is slice LCP capped by the shorter slice's length?
15. Does suffix array construction handle sentinel `−1` and early-ending suffixes properly?
16. Does Kasai go in the right direction with `adjacentLCP` of length `n−1`?
17. Does RMQ take **minimum over the rank interval** and handle `i=j`/`i=n`?
18. Did you account for sparse table using O(n log n) memory?
19. Have you tested `"banana"`, repeated `"aaaaa"`, empty string, and emoji?
20. For Unicode, have you defined whether offsets refer to original or normalized text?
21. Have you tested overlapping equal slices and prefix-related slices?
22. Have equality, LCP, and lexicographic order all been checked against an independent oracle?
23. When comparing across two distinct strings, is an appropriate combined structure/format used?
24. If data changes, do you rebuild or use a dynamic structure rather than querying a stale index?

**Key takeaway:** index pairs **`[l,r)`** represent substrings without copying; **double rolling hash** provides very fast equality after preprocessing while still admitting **collisions**; **suffix array + Kasai LCP + sparse-table RMQ** supports **exact common-prefix and lexicographic comparisons** on a static string. Before optimizing speed, lock down **character units, boundaries, correctness guarantees, and the data's offset system**.
