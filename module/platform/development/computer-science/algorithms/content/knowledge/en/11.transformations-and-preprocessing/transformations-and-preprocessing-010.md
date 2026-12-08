# Data Fingerprints, Hash Collisions, and the Verification Step

## 1. The Problem: Fast Identification Does Not Mean Proof of Equality

When processing many strings, files, or data segments, we frequently want to answer: "Are these two objects equal?", "Does a pattern appear in a text?", or "Which objects are worth checking as duplicates?". Comparing full contents can be expensive when objects are long and candidate pairs are numerous. A common approach is to precompute a **data fingerprint**: a compact value representing the content.

For example:

~~~text
Data A ──> hash function ──> fingerprint h(A)
Data B ──> hash function ──> fingerprint h(B)

h(A) != h(B)  ──> A and B are definitely different,
                  given the same representation and hash function.
h(A) == h(B)  ──> A and B might be equal;
                  must verify content if an exact conclusion is required.
~~~

The hashing step is a **candidate filter**, not a proof that two contents are identical. Whenever the data domain has more possibilities than hash values, **hash collisions** cannot be eliminated completely.

This topic falls under **transformations and preprocessing**: we transform long data into easily comparable values to cut down expensive comparisons, then apply exact matching when needed. The "hash first, verify after" mindset appears in Rabin–Karp, string search, deduplication, hash tables, and many indexing systems.

## 2. Contracts and Concepts to Distinguish

First, define **precisely what constitutes equal data**. Two strings may look identical visually while having different Unicode encodings; two files may appear similar yet differ in bytes. For the Java string-matching example, we choose this contract:

- Inputs `text` and `pattern` are non-null `String` objects.
- An occurrence is an **equal sequence of UTF-16 code units in order**, case-sensitive, with no automatic Unicode normalization.
- Return the smallest 0-based Java `char` starting index if found; return `−1` otherwise.
- An empty pattern matches at index `0`, even when `text` is empty.
- Do not modify inputs; do not materialize every substring.
- Hashing is used strictly to select positions to inspect; **only character-by-character comparison determines a match**.

Key terminology:

| Term | Meaning |
| --- | --- |
| Original data | String, bytes, or record to compare |
| Hash function `H` | Deterministic mapping from content into a finite value domain |
| Fingerprint | Value `H(data)` used for preliminary identification |
| Collision | Two distinct contents `A≠B` sharing `H(A)=H(B)` |
| Candidate | Pair/segment with matching fingerprints requiring deep inspection |
| Exact verification | Comparing the defined content representation byte-by-byte or char-by-char |
| Hash false positive | Equal hashes trigger suspicion of a match, yet actual contents differ |
| Hash false negative | Should never occur when data is **genuinely equal** and hashed identically; if it happens, there is an implementation bug or inconsistent normalization |

A sound construction must guarantee: **equal content ⇒ equal fingerprint**. The converse generally fails. If semantic equality is desired, define normalization before hashing and verify on that same normalized representation.

## 3. Why Are Collisions Unavoidable?

Suppose a hash function returns a number in a range of `M` values, e.g., `0` through `M−1`. If more than `M` distinct inputs exist, the **pigeonhole principle** guarantees at least two distinct inputs share the same hash value.

~~~text
H: huge data domain ──> {0, 1, ..., M-1}

M+1 distinct inputs into only M output slots:
at least one slot holds the fingerprint of two different inputs.
~~~

This is a mathematical limit, not a bug in a specific library. A 32-bit hash has at most `2³²` fingerprints, far fewer than possible strings. Even a 256-bit digest still has a finite output domain: collisions still exist mathematically, differing only in difficulty of finding them or probability on random inputs under a suitable model.

### Hand-computable collision example

Consider a toy hash for two-character ASCII strings:

~~~text
H(s0 s1) = (31 * code(s0) + code(s1)) mod 101

H("aZ") = (31 * 97 + 90) mod 101
         = 3097 mod 101 = 67

H("b;") = (31 * 98 + 59) mod 101
         = 3097 mod 101 = 67
~~~

The two strings **`"aZ"` and `"b;"` are different**, yet both yield fingerprint `67`. This is a **real collision** under the toy hash (`base 31, mod 101`). The rolling hash in the Java program below uses **different parameters** to illustrate a more practical scale; do not assume those two strings collide under every hash function.

**Critical point:** equal fingerprints never prove equal content, whether from CRC, Java's `hashCode`, rolling hashes, or strong digests. If a system requires **absolute correctness**, compare the actual data or rely on a representation proven collision-free on a bounded input domain.

## 4. Two Steps: Filter by Fingerprint, Then Verify

General strategy:

1. **Preprocessing:** compute fingerprints for the pattern or queried objects. For sliding-window data, rolling hashes allow fast updates from the previous window.
2. **Filtering:** compare fingerprints. If they differ, discard the candidate immediately; equal contents cannot yield different fingerprints under the same hash rule.
3. **Verification:** if fingerprints match, compare every character/byte of both contents per contract.
4. **Conclusion:** accept a match only when verification succeeds; when verification fails, treat it as a false-positive candidate and continue searching.

~~~text
                   candidate fingerprint
                            |
                            v
                 Equals pattern fingerprint?
                         /      \
                       No        Yes
                       |          |
                       v          v
                    Skip    Compare original content
                                    /        \
                                Different    Equal
                                   |           |
                                   v           v
                                 Skip     Confirm match
~~~

This is the **filter-and-verify** pattern. Choosing fingerprints reduces the number of candidates needing full comparison, yet exact comparison cannot be dropped when exact equality is the goal.

### Example in file deduplication

A system may group files by `(size, fingerprint)`. Different sizes immediately prove different bytes. Equal size and equal fingerprint require reading and comparing actual bytes to confirm duplication before deleting copies or updating critical data. If only digests are stored and original contents are gone, **absolute verification against lost data is impossible**; one can only reason probabilistically based on digest strength and threat model.

Similarly, a `HashMap` uses `hashCode` to locate a **bucket**, yet key equality still relies on `equals`. Matching `hashCode` never implies two keys are identical objects or hold equal content.

## 5. Polynomial Fingerprints for Strings

To build a fingerprint **sensitive to character order**, use a polynomial hash:

~~~text
H(s[0..m)) =
    (s[0] * B^(m-1)
   + s[1] * B^(m-2)
   + ...
   + s[m-1]) mod P
~~~

where:

- `m` is the string length in the chosen code unit.
- `s[i]` is the numeric code of the character at position `i`.
- `B` is a positive base, e.g. `65,537`.
- `P` is a positive integer modulus, e.g. `1,000,000,007`.
- The result in `[0, P−1]` is stored as a Java `long`.

It can also be evaluated sequentially via Horner's rule:

~~~text
h = 0
for each codeUnit c:
    h = (h * B + c) mod P
~~~

Choosing `B` larger than the maximum `char` value `65,535` makes the pre-modulo polynomial representation cleaner, though it **does not eliminate collisions after modulo**. All arithmetic must use a sufficiently wide type: with `B=65,537` and `P=1,000,000,007`, the product of a remainder below `P` and `B` fits well inside `long`, preventing `long` overflow in these multiplications.

Some hashes also use multiple moduli to lower collision probabilities under appropriate models. Two independent or nearly independent hashes reduce risk without providing **mathematical proof**; for exactness, content verification remains decisive.

## 6. Rolling Hash: Updating the Next Window's Fingerprint

When searching for a pattern of length `m` inside text of length `n`, we examine consecutive windows of length `m`:

~~~text
text:    z z a b a c a b a
window:  [z z a]
          [z a b]
            [a b a]  <-- matches "aba" at 2
              ...
~~~

Hashing every window from scratch takes `O((n−m+1)·m)` just for hashing. **Rolling hash** avoids recomputing the whole window when sliding right by one character.

Let `oldHash` be the fingerprint of a window of length `m`, `oldFirst` be the outgoing first character code, and `newLast` be the incoming last character code. Set:

~~~text
power = B^(m-1) mod P

removed = (oldHash - oldFirst * power) mod P
newHash = (removed * B + newLast) mod P
~~~

We subtract the highest-weight term, multiply by `B` to shift remaining terms left by one position, and add the new character code. Each slide takes **`O(1)`** integer operations under the model.

To handle negative values after modular subtraction in Java:

~~~java
windowHash = (windowHash - outgoing + MOD) % MOD;
windowHash = (windowHash * BASE + incoming) % MOD;
~~~

If both `oldHash` and `outgoing` lie in `[0, MOD−1]`, adding `MOD` keeps the dividend non-negative before `%`. This detail is vital: Java's `%` operator can return negative remainders when the left operand is negative, so normalization must not be omitted.

### Rabin–Karp: Hash to Filter, Compare to Confirm

The Rabin–Karp string-search algorithm illustrates this cleanly:

- Compute `H(pattern)` once and `H(first window)` once.
- Iterate window start positions from left to right.
- If the two hashes differ, the window definitely differs from `pattern`.
- If the two hashes match, run an exact character comparison.
- If not matched, update the next window's hash using the rolling formula.

Note that this is **exact matching**, not "fuzzy/approximate" string search. Finding semantically similar records requires another similarity metric (such as edit distance or clustering) and cannot simply equate hash proximity with similarity.

## 7. Tracing a Concrete Example

Given `text = "zzabacaba"`, `pattern = "aba"`, `m=3`.

| start | Window | Filter outcome | Decision |
| ---: | --- | --- | --- |
| 0 | `zza` | Content differs from pattern | No match; continue |
| 1 | `zab` | Content differs from pattern | No match; continue |
| 2 | `aba` | Hashes equal and characters equal | Return index `2` |

At `start=2`, the three character codes match in order, so the hashes match too; exact comparison confirms an occurrence. The function returns the **first index** because it scans left to right without stopping at a hash-equal non-matching candidate.

Distinguish two counts:

- **Possible windows examined** when `m>0` and `m≤n`: `n−m+1`.
- **Actual verifications performed**: depends on data and hash quality. Never fabricate exact comparison counts or machine runtimes without measuring them.

For an empty pattern, the Java example follows `String.indexOf`'s contract: return `0` without constructing length-0 rolling windows. When `m>n`, return `−1` immediately since no window is long enough.

## 8. Java 17+: Rabin–Karp with Exact Verification

The program below **runs standalone** with no external libraries. Its goal is to find the **first** occurrence of `pattern` in `text` by Java UTF-16 code units. Empty pattern returns `0`; null inputs throw `NullPointerException`. Hashing uses a single modulus; collisions only increase verifications and **never return a wrong index**, because every candidate must pass character-by-character verification.

Save as **`FingerprintVerification.java`**:

~~~java
import java.util.Objects;

public final class FingerprintVerification {
    private static final long MOD = 1_000_000_007L;
    private static final long BASE = 65_537L;

    private FingerprintVerification() {}

    /**
     * Returns the first UTF-16 starting index of pattern in text.
     * Returns -1 when absent. Empty pattern matches at index 0.
     * Hash equality is always followed by exact character comparison.
     */
    public static int indexOf(String text, String pattern) {
        Objects.requireNonNull(text, "text");
        Objects.requireNonNull(pattern, "pattern");

        int n = text.length();
        int m = pattern.length();

        if (m == 0) {
            return 0;
        }
        if (m > n) {
            return -1;
        }

        long highestPower = 1L;
        for (int i = 1; i < m; i++) {
            highestPower = (highestPower * BASE) % MOD;
        }

        long patternHash = 0L;
        long windowHash = 0L;
        for (int i = 0; i < m; i++) {
            patternHash =
                    (patternHash * BASE + pattern.charAt(i)) % MOD;
            windowHash =
                    (windowHash * BASE + text.charAt(i)) % MOD;
        }

        for (int start = 0; start <= n - m; start++) {
            if (windowHash == patternHash
                    && equalsAt(text, pattern, start)) {
                return start;
            }

            // Advance to next window only if one exists.
            if (start < n - m) {
                long outgoing =
                        (text.charAt(start) * highestPower) % MOD;
                windowHash = (windowHash - outgoing + MOD) % MOD;
                windowHash =
                        (windowHash * BASE + text.charAt(start + m)) % MOD;
            }
        }
        return -1;
    }

    private static boolean equalsAt(
            String text, String pattern, int start) {
        for (int i = 0; i < pattern.length(); i++) {
            if (text.charAt(start + i) != pattern.charAt(i)) {
                return false;
            }
        }
        return true;
    }

    // Deliberately weak toy hash to exhibit a real collision.
    private static long toyHash(String value) {
        long hash = 0L;
        for (int i = 0; i < value.length(); i++) {
            hash = (hash * 31L + value.charAt(i)) % 101L;
        }
        return hash;
    }

    public static void main(String[] args) {
        System.out.println("First match: "
                + indexOf("zzabacaba", "aba"));
        System.out.println("Absent: "
                + indexOf("zzabacaba", "xyz"));
        System.out.println("Empty pattern: "
                + indexOf("abc", ""));
        System.out.println("Pattern longer: "
                + indexOf("ab", "abc"));
        System.out.println("Repeated: "
                + indexOf("aaaaa", "aaa"));

        // Java String indices count UTF-16 code units.
        System.out.println("Unicode: "
                + indexOf("A😀B😀", "😀B"));

        System.out.println("Toy hashes: "
                + toyHash("aZ") + ", " + toyHash("b;"));
        System.out.println("Toy strings equal: "
                + "aZ".equals("b;"));

        try {
            indexOf(null, "a");
        } catch (NullPointerException ex) {
            System.out.println("Null: NullPointerException");
        }
    }
}
~~~

Compile the UTF-8 source and run on JDK 17+:

~~~bash
javac -encoding UTF-8 FingerprintVerification.java
java FingerprintVerification
~~~

Expected stdout:

~~~text
First match: 2
Absent: -1
Empty pattern: 0
Pattern longer: -1
Repeated: 0
Unicode: 1
Toy hashes: 67, 67
Toy strings equal: false
Null: NullPointerException
~~~

The two strings `"aZ"` and `"b;"` in `toyHash` **are not equal**, despite sharing hash `67`; `equals` returns `false`. This directly illustrates **why equality must never be concluded from hashes alone**. `"😀B"` starts at char index `1` of `"A😀B😀"`: the emoji occupies **two UTF-16 code units**, so `String` indices do not always match user-perceived Unicode character counts.

**Arithmetic safety range:** all hashes remain in `[0, MOD−1]`. With `BASE=65,537` and `MOD=1,000,000,007`, the largest intermediate product during an update is below roughly `6.6×10¹³`, far below signed `long` limits. Adding `MOD` before the modulo after subtracting the outgoing term keeps values non-negative within these bounds.

## 9. Invariants and Proof of Correctness

Let `H(S)` denote the polynomial hash of string `S` of length `m` under the same modulus, base, and character convention.

### 9.1. Rolling hash invariant

At the start of each loop iteration for `start`, `windowHash` **equals `H(text[start..start+m))`** and `patternHash` equals `H(pattern)`. This holds at `start=0` because both are computed from scratch. If not at the last window, subtracting the leading term, multiplying by `BASE`, and adding the incoming character matches the formula `H` of the window shifted right by one unit; taking modulo preserves the residue. Hence the invariant holds for the next iteration.

### 9.2. Never missing a true match

If a window **genuinely equals** `pattern` code-unit by code-unit, both strings share the same length and code sequence, so `H(window)=H(pattern)`. Hence **the hash equality filter can never discard a true match**, provided hashing and rolling updates are implemented right. When hashes match, `equalsAt` returns `true` for that window.

If hashes differ, the window definitely differs from `pattern`, so skipping is safe. If hashes match while `equalsAt` returns `false`, it is a collision at that window, and skipping is also right because the actual contents differ.

### 9.3. Result is the first match

Values of `start` are inspected sequentially `0, 1, 2, ..., n−m`. Upon returning `start`, the method has already checked every prior position without finding an exact match; thus this is the earliest occurrence. If the loop completes without verifying any match, returning `−1` is right. The loop is finite and increments `start` every step, guaranteeing termination.

Cases `m=0` and `m>n` are handled explicitly per contract at the start of the method, without relying on positive-length window invariants.

**Corollary:** hash collisions can only increase verification work; they can never drop a match or produce a false match in this program. Correctness rests on content comparison, not on assuming the hash is "good enough."

## 10. Complexity Analysis Parameterized by Candidate Count

Let `n=text.length()`, `m=pattern.length()` in UTF-16 code units, assuming `m>0`, `m≤n`.

- Compute `highestPower=B^(m−1) mod P`: `Θ(m)`.
- Compute hashes of `pattern` and the first window: `Θ(m)`.
- Iterate at most `n−m+1` windows, updating the window hash in `O(1)` per step: `O(n)`.
- Whenever hashes match, `equalsAt` compares up to `m` characters: `O(m)` per candidate.

If `q` is the number of windows whose hash matches `pattern` and are actually checked before returning, total time is bounded by:

~~~text
O(n + m + q*m), where 0 <= q <= n-m+1.
~~~

On typical inputs with well-distributed hashes and few candidates, cost stays near `O(n+m)`. Yet **worst-case time remains `O(nm)`** if many colliding candidates trigger long comparisons that fail, such as adversarial collision inputs. Never claim "Rabin–Karp guarantees `O(n)` on all inputs" just because rolling updates take `O(1)`.

Auxiliary space of the program is **`O(1)`** besides the two input strings: a handful of scalar variables, with no prefix hash array or window substrings allocated. Preprocessing prefix hashes to serve many substring queries increases space to `O(n)`, depending on the structure.

### Collision probability is not a guarantee

A uniform random hash over `M` outputs typically gives a collision probability of roughly `1/M` for **a fixed pair**. Yet this program uses a deterministic polynomial hash with fixed base and modulus; real inputs or adversarial inputs **need not follow a uniform random distribution**. Therefore, expected-time bounds cannot be derived from `1/M` without stating distributional or randomization assumptions.

Across roughly `t` fingerprints under an ideal independence model, the probability of at least one collision grows significantly as `t` grows (birthday paradox), not merely scaling with a single pair's probability. Choosing two moduli versus adding content comparison target different goals: reducing candidate counts vs. **guaranteeing correctness**.

## 11. Applications in Preprocessing, Search, and Deduplication

### 11.1. Substring search in text

Rabin–Karp preprocesses the pattern's hash and maintains the text window's hash. It is a classic fit because **consecutive windows share almost all characters**, so rolling updates avoid redundant work. When 100% accuracy is required, verification remains mandatory for every hash-equal candidate.

### 11.2. Indexing content chunks

Documents can be split into chunks, fingerprinted to **group comparable chunks**, and then compared byte-for-byte. Hashing cuts down pairs to check; it never guarantees all chunks sharing a bucket hold identical data.

If chunks are sliced at fixed offsets, two sources sharing nearly identical content shifted by one byte produce completely different chunks. That is a **data chunking** problem, distinct from hash collisions.

### 11.3. Multi-range queries via prefix hashes

With the same base `B` and modulus `P`, preprocess:

~~~text
prefix[0] = 0
prefix[i+1] = (prefix[i] * B + code(s[i])) mod P
power[i]  = B^i mod P

H(s[l..r)) =
    (prefix[r] - prefix[l] * power[r-l]) mod P
~~~

Once `prefix` and `power` exist, any substring fingerprint takes `O(1)` arithmetic operations, at `O(n)` preprocessing time and **`O(n)` memory**. To conclude with certainty that two segments are identical, content comparison or another deterministic data structure is still required.

### 11.4. File duplicate detection

Different sizes ⇒ definitely different byte contents. Equal size and different hash ⇒ definitely different bytes if hashed identically over the full content. Equal size and equal hash ⇒ **duplicate candidate**, requiring byte verification whenever accuracy matters, such as before deleting the last extra copy or merging critical data.

Before persisting fingerprints long-term, record the algorithm version and encoding; changing hashing or normalization without versioning breaks later comparisons.

## 12. Text Data, Unicode, and Defining "Equality"

Java's `String.length()` and `charAt(i)` operate on **UTF-16 code units**, not always user-perceived "characters." An emoji outside the Basic Multilingual Plane usually takes two `char`s. The algorithm in Section 8 searches by UTF-16 code units, matching `String.indexOf(String)`'s indexing contract.

Different choices yield different fingerprints:

- **UTF-16 strings**: identical `char` sequences give identical fingerprints, including surrogate code unit order.
- **UTF-8 bytes**: encode both strings with the same charset (e.g., `StandardCharsets.UTF_8`) and hash exact bytes. Byte offsets no longer match `char` indices.
- **Unicode normalization**: "é" as a single code point vs. "e" plus combining accent can render identically while differing in UTF-16. If canonical equivalence is required, apply the same normalization—such as NFC—**before both hashing and verification**.
- **Case sensitivity, whitespace, punctuation**: document whether ignored or preserved in the contract. Never change rules on only one side.
- **Multi-field records**: specify unambiguous serialization (lengths, field order, encoding); otherwise distinct records can serialize to identical byte strings **before hashing**—for example, `("ab","c")` and `("a","bc")` both concatenate directly to `"abc"`.

Distinguish **hash collisions** (two distinct byte sequences yielding the same digest) from **encoding/serialization ambiguity** (two distinct objects serialized into the same byte sequence). Verification after hashing must use the exact equality definition intended by the application.

## 13. Non-Cryptographic Hashes, Cryptographic Hashes, and Authentication

Fingerprints used for algorithmic filtering (like rolling hashes modulo a small prime) **are not security authentication tools**. There are at least three distinct goals:

| Goal | More appropriate tool | What not to infer |
| --- | --- | --- |
| Fast substring positioning | Rolling hash + char comparison | Equal hashes prove two segments match |
| Detecting accidental transmission errors | Checksum/CRC or appropriate digest | CRC protects against an active attacker |
| Detecting adversarial tampering | Cryptographic hash with a trusted digest source; HMAC or digital signatures when authentication is needed | Publishing SHA-256 alongside data alone proves a trusted party created the data |

**SHA-256** is designed to resist collisions and attacks far better than rolling hashes, yet it creates no theorem saying "two messages with matching SHA-256 are certainly equal." When absolute certainty is required and original data is available, byte comparison remains the decisive check.

If an adversary can alter both the data and an adjacent stored digest, verifying SHA-256 against that attacker-supplied digest **does not prove authenticity**. With a shared secret key, HMAC authenticates integrity and origin for key holders; digital signatures address public-key authentication under the application's trust model.

These are two separate problems: **exact matching** and **security/authentication**. Never repurpose a fast string-search hash as a security mechanism.

## 14. Test Suite and Self-Verification

### 14.1. Fixed test cases

| text | pattern | Result | Meaning |
| --- | --- | ---: | --- |
| `"zzabacaba"` | `"aba"` | `2` | Returns first occurrence |
| `"zzabacaba"` | `"xyz"` | `−1` | Pattern absent |
| `"abc"` | `""` | `0` | Empty pattern |
| `""` | `""` | `0` | Both empty |
| `""` | `"a"` | `−1` | Empty text, non-empty pattern |
| `"ab"` | `"abc"` | `−1` | Pattern longer than text |
| `"aaaaa"` | `"aaa"` | `0` | Overlapping matches; returns first |
| `"A😀B😀"` | `"😀B"` | `1` | UTF-16 index |
| `"abc"` | `"ABC"` | `−1` | Case-sensitive |
| `null` | `"a"` | `NullPointerException` | Rejects `null` |

Beyond fixed cases, compare your `indexOf` against **`String.indexOf(pattern)`** across many short auto-generated string pairs, covering repeated characters, non-ASCII characters, emojis, empty patterns, and absent patterns. Both follow the same UTF-16 start-index contract and can be compared directly.

When writing property tests, do not check only "result is in bounds": verify that if `i≥0`, the slice of length `m` at `i` equals `pattern`, **no index before `i` matches**, and if `−1`, no match exists anywhere.

### 14.2. Testing intentional collisions

`toyHash` in the program gives `67` for both `"aZ"` and `"b;"`, even though the strings differ. This verifies **content comparison must never be skipped**.

For a real algorithmic hash, construct a small test using a toy `MOD` to induce frequent collisions and assert that colliding candidates **are rejected** when `equalsAt` fails. Note the main implementation uses a large `MOD` and still verifies characters; lowering `MOD` in a test must keep arithmetic overflow-free and rolling logic consistent across both pattern and windows.

### 14.3. Complexity testing without fabricated numbers

You can separately count window slides, hash matches, and characters actually compared. JVM timing requires warm-up, repeated runs, and identical inputs across compared algorithms. Never claim "always faster than `String.indexOf`" merely because a rolling hash is used: the JDK may employ highly optimized string search, and pattern length/data distribution strongly affect real speed.

Separate **preprocessing** complexity from **single-query** complexity, especially when using prefix hashes for many queries. Never confuse `O(n)` prefix-table space with the `O(1)` space of a single-window rolling scan.

## 15. Common Mistakes

1. **Comparing hashes and immediately returning "equal."** A single collision falsifies the conclusion. Exact requirements demand content verification.
2. **Believing cryptographic hashes cannot collide.** Finite-output hashes always have collisions over sufficiently large domains, even if hard to find.
3. **Treating `HashMap` `hashCode` as a unique identifier.** `equals` defines key equality per contract; `hashCode` only aids bucket selection.
4. **Mixing encodings.** UTF-8 bytes and UTF-16 code units produce different fingerprints even for visually identical text.
5. **Confusing implication direction.** `H(A)≠H(B)` proves `A≠B` if `H` is applied identically on the same representation; `H(A)=H(B)` does not prove `A=B`.
6. **Updating rolling hash wrongly when sliding.** Subtract the outgoing leading char weighted by `B^(m−1)`, multiply by `B`, then add the incoming char.
7. **Leaving negative remainders after subtraction.** Normalize modulo properly before multiplying/adding the next character.
8. **Using `int` for large products.** Multiplication can overflow before `%`; use `long` and check product bounds for the chosen `MOD`/`BASE`.
9. **Mishandling empty patterns or patterns longer than text.** Easily causes out-of-bounds bugs or unnecessary loops.
10. **Claiming worst-case `O(n+m)` for verified Rabin–Karp.** Many colliding non-matching candidates can cause `O(nm)`.
11. **Using two hashes and skipping verification because it is "almost certain."** Lowering risk is not equivalent to proving exactness.
12. **Binding a mutable object's old fingerprint to immutable results.** If content mutates after hashing, the old fingerprint no longer represents the new version.
13. **Equating byte equality with semantic equality.** Visually identical strings with differing Unicode normalization or serialization need explicit comparison rules.
14. **Using rolling hashes for tamper-resistant authentication.** They are algorithmic tools, not MACs or digital signatures.
15. **Ignoring verification costs.** Fast hashing with high false-positive rates can severely inflate total runtime.

## 16. Application Checklist

- [ ] Clearly defined the data unit compared: bytes, UTF-16, code points, or normalized records?
- [ ] Hash function applied consistently to both pattern and candidates?
- [ ] Understood that collisions exist even when fingerprints appear "unique"?
- [ ] Included an **exact content verification** step on hash matches whenever exact results are required?
- [ ] For rolling hashes, verified outgoing weight subtraction, base shift, and incoming addition?
- [ ] Checked numeric types and modulo arithmetic against overflow and negative remainders?
- [ ] Handled window bounds, empty patterns, `null`, and Unicode per contract?
- [ ] Distinguished rolling scan bound `O(n+m)` from candidate verification cost `O(qm)`?
- [ ] Included prefix-table build cost if preprocessing for many queries?
- [ ] Used proper cryptographic primitives instead of non-cryptographic hashes in adversarial settings?
- [ ] Tested toy collisions and cross-checked search outputs against an exact oracle?

**Conclusion:** data fingerprinting is a **preprocessing and fast-filtering** tool. Its reliable property is "equal content ⇒ equal hash"; the reverse fails due to **collisions**. Therefore, in algorithms like Rabin–Karp or deduplication systems requiring exact answers, **hashing selects candidates, while content comparison confirms the result**.