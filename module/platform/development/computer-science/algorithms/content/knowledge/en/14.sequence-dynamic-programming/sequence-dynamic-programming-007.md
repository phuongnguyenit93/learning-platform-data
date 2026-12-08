# Counting Ways to Form a Target Subsequence with Dynamic Programming

## 1. The Problem: In How Many Ways Can a Target Be Formed?

Given two character sequences (or two sequences of arbitrary elements) **S** and **T**. We want to count the number of ways to **choose a subset of positions in S in strictly increasing order** so that the chosen elements concatenate to equal T. The positions chosen in S do not have to be adjacent.

A **subsequence** is defined by an increasing sequence of indices:

~~~text
0 <= i0 < i1 < ... < i(m-1) < n
S[i0] S[i1] ... S[i(m-1)] = T[0] T[1] ... T[m-1]
~~~

Here n is the length of S and m is the length of T. Two selections count as **two distinct ways if their chosen index sets differ**, even if the resulting characters concatenated are identical. This is the standard semantics of counting subsequences matching a target (commonly called distinct subsequences by position selection).

Example S="aaa", T="aa": there are three 0-based index selections:

- (0,1): choose the first two `a`s.
- (0,2): choose the first and third `a`s.
- (1,2): choose the last two `a`s.

The answer is **3 ways**, even though all three yield the same string `"aa"`. If a problem truly asks to **count distinct subsequence strings by content**, that is a different problem; do not apply the formula in this lesson and interpret its output as the number of distinct strings.

Typical examples:

| S | T | Ways | Explanation |
| --- | --- | ---: | --- |
| "rabbbit" | "rabbit" | 3 | Three `b`s in S, pick two `b`s in order |
| "babgbag" | "bag" | 5 | Five valid b–a–g index tuples |
| "aaa" | "aa" | 3 | Choose 2 out of 3 positions |
| "aaaaa" | "aaa" | 10 | Choose 3 out of 5 positions |
| "abc" | "abc" | 1 | Choose all three positions |
| "abc" | "ac" | 1 | Skip `b` |
| "abc" | "ca" | 0 | Cannot reverse order `c` before `a` |
| "abc" | "" | 1 | Exactly one way to select the empty position sequence |
| "" | "a" | 0 | Cannot form a non-empty target from an empty source |
| "" | "" | 1 | Only the empty position tuple |

The key points are **order** and **multiplicity**. A subsequence differs from a **contiguous substring/subarray**: to form `"ac"` from `"abc"`, we can skip `b`; if contiguity were required, `"ac"` would not appear.

## 2. From the Last-Element Choice to the DP Formula

We define:

~~~text
dp[i][j] = number of ways to form T[0..j) from S[0..i)

0 <= i <= n
0 <= j <= m
~~~

The interval `[0..j)` is the **prefix of length j** (exclusive right bound); `dp[i][j]` considers only the **first i elements** of S and the **first j elements** of T.

To compute `dp[i][j]` when i>0, j>0, consider the **last character of the source prefix**, namely `S[i-1]`. Every selection falls into exactly one of two **disjoint** groups:

1. **Do not use `S[i-1]`:** every way to form `T[0..j)` from `S[0..i-1)` is valid. There are `dp[i-1][j]` ways.
2. **Use `S[i-1]` as the last character of the target subsequence:** this is possible only when `S[i-1] == T[j-1]`. In that case, the first `j-1` characters of T must be chosen from the preceding `i-1` characters of S. There are `dp[i-1][j-1]` ways.

Because the two groups do not overlap and cover all solutions, the total count is the sum of the two groups:

~~~text
if S[i-1] == T[j-1]:
    dp[i][j] = dp[i-1][j] + dp[i-1][j-1]
else:
    dp[i][j] = dp[i-1][j]
~~~

The **skip** `S[i-1]` branch always exists; the **take** branch exists only if the two last characters match. There is no need to construct substrings or enumerate index sets; only two prior DP values are needed.

Do not confuse with LCS: LCS seeks the **maximum length** and therefore uses `max`, whereas this problem counts **all valid ways** and therefore adds disjoint branches. Using `max` here would lose distinct ways.

### Why is `dp[i-1][j-1]` exact for the take branch?

If we force position `i-1` to serve as the `j`-th element of the solution, the earlier `j-1` positions must lie inside `[0,i-1)`. Because indices strictly increase, every way to form `T[0..j-1)` from prefix `S[0..i-1)` combined with index `i-1` produces **exactly one** way in the take group. Conversely, removing index `i-1` from any way in the take group yields a way for that subproblem. This is a bijection, so the count is precisely `dp[i-1][j-1]`.

If `S[i-1]` differs from `T[j-1]`, `S[i-1]` cannot be the last element; all ways belong to the skip group.

## 3. Base Cases and Table Traversal Order

Base cases must be specified by **number of position selections**, not by character count:

~~~text
dp[i][0] = 1       for all i from 0 to n
dp[0][j] = 0       for all j > 0
dp[0][0] = 1
~~~

**Why is `dp[i][0]=1`, not 0?** For an empty target, there is **one valid choice**: select no elements from S. Putting 0 would cause counting recurrences to fail by cascade starting from the very first character match.

**Why is `dp[0][j>0]=0`?** There are no source positions to select from, so a non-empty target cannot be formed.

If m>n then the result is 0: one cannot pick m strictly increasing indices from n positions when m exceeds n. That is a valid quick check without building the table.

### 2D table filling order

The recurrence `dp[i][j]` depends only on **row `i-1`**, so we can iterate i from 1 to n, and for each i iterate j from 1 to m. Each cell needs only one or two lookups and an addition.

~~~text
init dp[0..n][0..m] = 0
for i = 0..n:
    dp[i][0] = 1

for i = 1..n:
    for j = 1..min(i,m):
        dp[i][j] = dp[i-1][j]
        if S[i-1] == T[j-1]:
            dp[i][j] += dp[i-1][j-1]

answer = dp[n][m]
~~~

Iterating j only up to `min(i,m)` works because for `j>i`, the number of ways is guaranteed to be 0. This is a minor optimization and does not alter the formula. If the array is initialized to 0, unreachable cells can be skipped.

**Complexity by DP additions:** O(nm) worst-case, O(nm) table value cells of memory. When counts grow large enough to require `BigInteger`, each addition's cost depends on the result's bit length; analyzing "O(nm)" implicitly treats integer addition as O(1).

## 4. Tracing the DP Table with Duplicate Characters

Consider S="aab", T="ab". There are **two** ways to form `"ab"`:

- Pick `a` at index 0 and `b` at index 2.
- Pick `a` at index 1 and `b` at index 2.

DP table, with j as the prefix length of T:

| Source prefix read | j=0, T="" | j=1, T="a" | j=2, T="ab" |
| --- | ---: | ---: | ---: |
| i=0, "" | 1 | 0 | 0 |
| i=1, "a" | 1 | 1 | 0 |
| i=2, "aa" | 1 | 2 | 0 |
| i=3, "aab" | 1 | 2 | 2 |

Explaining the last step when reading `b`:

~~~text
dp[3][2] = dp[2][2] + dp[2][1]
         = 0 + 2
         = 2
~~~

`S[i-1]='b'` matches the last character `T[1]='b'`, so both ways of forming `"a"` from `"aa"` can append `b`. Checking merely whether `"a"` exists is insufficient; we must **count all its positions**.

For S="rabbbit", T="rabbit", the parts before and after the `b`s have only one way; the three consecutive `b`s offer three choices for picking two positions, so the result is `C(3,2)=3`. For S="babgbag", T="bag", the count is 5 because multiple `b–a` pairs can connect to a later `g`.

### Counting by indices, not by content

When every element of S is `'a'` and every element of T is `'a'` with `m≤n`, every tuple of m increasing indices gives a valid subsequence:

~~~text
S = "a" repeated n times
T = "a" repeated m times

answer = C(n,m) = n! / (m! * (n-m)!)
~~~

For instance, `C(5,3)=10`. This is a strong property for testing DP with many duplicate characters. At the same time, it proves the number of ways can grow **exponentially** in n, even though the program never enumerates those ways directly.

## 5. Compressing the 2D Table into 1D DP

At step i, `dp[i][j]` needs only two cells from the previous row: `dp[i-1][j]` and `dp[i-1][j-1]`. Thus we can maintain **a single row**:

~~~text
ways[j] = number of ways to form T[0..j) after reading
          a prefix of S
~~~

Initially with no source characters read:

~~~text
ways[0] = 1
ways[1..m] = 0
~~~

Upon encountering a character `s` in S, if `s==T[j-1]` we add the number of ways to form the target prefix of length `j-1` **before reading `s`** into the ways for prefix length `j`:

~~~text
for each s in S, from left to right:
    for j from m down to 1:
        if s == T[j-1]:
            ways[j] = ways[j] + ways[j-1]

answer = ways[m]
~~~

**Crucial point: j must run right-to-left (descending).** When updating `ways[j]`, `ways[j-1]` still holds the value **before processing the current source character**. That guarantees each position of S is used at most once in any single selection.

If iterating `j` from 1 up to m, `ways[j-1]` may already have been incremented by **the current character `s` itself**, and then `ways[j]` reads that updated value. You accidentally reuse **the same source position multiple times**.

### Counterexample for wrong-direction loop

S="a", T="aa". The right answer is 0 since the source has only one position.

Initially `ways=[1,0,0]`. If iterating **ascending**:

1. j=1: `s='a'` matches `T[0]`, `ways[1] += ways[0]` => `ways=[1,1,0]`.
2. j=2: `s='a'` also matches `T[1]`, `ways[2] += ways[1]` => `ways=[1,1,1]`.
3. The buggy algorithm returns **1**, as if the single source position could serve as both the first and second character.

If iterating **descending**:

1. j=2: `ways[2] += ways[1]` (still 0 at this moment) => `ways[2]=0`.
2. j=1: `ways[1] += ways[0]` => `ways[1]=1`.
3. Returns `ways[2]=0`, correct.

This is a fundamental pattern in **sequence DP**: during in-place updates, loop direction depends on whether transitions must read the **old layer** or may read the **newly updated layer**. For subsequence counting, the old layer is mandatory, so iterate `j` backwards.

### Invariant of 1D DP

After processing the first `i` characters of S, `ways[j]` equals the number of ways to pick subsequence `T[0..j)` from `S[0..i)`, for all `0≤j≤m`. Initially `i=0`, `ways[0]=1` and `j>0` are 0, so it holds.

When processing `S[i]`, iterating `j` from m down to 1 ensures `ways[j]` and `ways[j-1]` at read time reflect states from layer `i`. Skipping keeps `ways[j]`; taking (if matching `T[j-1]`) adds `ways[j-1]` from the old layer. Thus the invariant holds for layer `i+1`. At the end, `ways[m]` equals the exact answer.

**Cost:** O(nm) character/transition steps, O(m) DP cells of memory. If `m>n`, can return 0 early. The `j` loop can be bounded by `min(i+1,m)` because a source prefix of length `i+1` cannot form a target longer than itself.

## 6. Overflow: `int`, `long`, `BigInteger`, and Modulo Arithmetic

The number of ways to choose positions can exceed even the range of Java `long`. With S consisting of 70 `'a'`s and T consisting of 35 `'a'`s:

~~~text
answer = C(70,35) = 112186277816662845432
~~~

This exceeds `Long.MAX_VALUE = 9223372036854775807`, so it cannot be stored accurately in `long`; `int` overflows even sooner.

### Choosing the numeric type based on requirements

| Requirement | Storage | Note |
| --- | --- | --- |
| Guaranteed small counts | `int` or `long` when upper bound is proven | Do not blindly assume small from n,m |
| Need **exact count** on large data | `java.math.BigInteger` | Uses memory and time proportional to bit length |
| Only need result **mod M** | Store remainders, add modulo M | M must be >0; use wide enough intermediate type |
| Need comparisons or exact verification | `BigInteger` or arbitrary-precision integers | Cannot recover exact integer from a single remainder |

If the problem asks for the answer mod `1_000_000_007`, each step computes:

~~~text
ways[j] = (ways[j] + ways[j-1]) mod 1000000007
~~~

Both values are smaller than the modulus, yet their sum can exceed `Integer.MAX_VALUE` if stored in `int`. Use `long` for the addition, then take the remainder and cast back to `int` only if needed. In the Java example below, `modulus` is passed as a positive `int` and the array stores **`long`**, so adding two values below `int` max is safe within `long` range.

When `modulus=1`, all remainders—including the 1 way for an empty target—equal 0 under modular arithmetic. If **exact counts** are needed, do not take a modulo result and treat it as the true count.

### Bit cost when using `BigInteger`

The O(nm) time statement refers to **the number of states and additions**. For huge counts, each `BigInteger.add` may process multiple machine words. If L is the maximum bit length of DP values, arithmetic cost can scale with L (roughly O(nmL) bit operations in a simple model), and the memory of O(m) `BigInteger` objects also depends on number sizes.

For a source of length n, the number of position selections never exceeds `2^n`, so the result's bit length is O(n) in general. This explains why **reducing DP cells from O(nm) to O(m)** does not always mean O(m) bytes of memory when cells hold big integers.

## 7. Java 17+: Three Counting Versions

The complete program below demonstrates:

1. **`count2D`:** keeps the full table for easy comparison against the formula and proof.
2. **`count1D`:** compresses memory by iterating `j` descending; returns exact `BigInteger`.
3. **`countModulo`:** also compresses memory but returns only the remainder mod M, suited for problems specifying modular bounds.

For a cleaner character definition, the code converts `String` to a **Unicode code point** array via `codePoints().toArray()` before running DP. This differs from comparing individual UTF-16 `char`s directly. It handles ASCII and non-BMP characters properly, though it **does not normalize Unicode automatically**; see the text-semantics notes below.

Save the complete code in **SubsequenceCountDemo.java**:

~~~java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;

public class SubsequenceCountDemo {

    private static int[] points(String text, String name) {
        return Objects.requireNonNull(text, name)
                .codePoints().toArray();
    }

    // EXACT value, table dp[i][j] over prefixes.
    static BigInteger count2D(String source, String target) {
        int[] s = points(source, "source");
        int[] t = points(target, "target");
        int n = s.length, m = t.length;

        if (m == 0) return BigInteger.ONE;
        if (m > n) return BigInteger.ZERO;

        BigInteger[][] dp = new BigInteger[n + 1][m + 1];
        for (int i = 0; i <= n; i++) {
            Arrays.fill(dp[i], BigInteger.ZERO);
            dp[i][0] = BigInteger.ONE;
        }

        for (int i = 1; i <= n; i++) {
            for (int j = 1; j <= Math.min(i, m); j++) {
                BigInteger answer = dp[i - 1][j];
                if (s[i - 1] == t[j - 1]) {
                    answer = answer.add(dp[i - 1][j - 1]);
                }
                dp[i][j] = answer;
            }
        }
        return dp[n][m];
    }

    // EXACT value, keeping only one dp row of length m+1.
    static BigInteger count1D(String source, String target) {
        int[] s = points(source, "source");
        int[] t = points(target, "target");
        int n = s.length, m = t.length;

        if (m == 0) return BigInteger.ONE;
        if (m > n) return BigInteger.ZERO;

        BigInteger[] ways = new BigInteger[m + 1];
        Arrays.fill(ways, BigInteger.ZERO);
        ways[0] = BigInteger.ONE;

        for (int i = 0; i < n; i++) {
            for (int j = Math.min(i + 1, m); j >= 1; j--) {
                if (s[i] == t[j - 1]) {
                    ways[j] = ways[j].add(ways[j - 1]);
                }
            }
        }
        return ways[m];
    }

    // Returns only count MOD modulus; modulus is a positive integer.
    static long countModulo(String source, String target, int modulus) {
        if (modulus <= 0) {
            throw new IllegalArgumentException("modulus must be positive");
        }
        int[] s = points(source, "source");
        int[] t = points(target, "target");
        int n = s.length, m = t.length;

        if (m > n) return 0L;
        if (m == 0) return 1L % modulus;

        long[] ways = new long[m + 1];
        ways[0] = 1L % modulus;

        for (int i = 0; i < n; i++) {
            for (int j = Math.min(i + 1, m); j >= 1; j--) {
                if (s[i] == t[j - 1]) {
                    // ways[j] and ways[j-1] are both < modulus <= int max.
                    ways[j] = (ways[j] + ways[j - 1]) % modulus;
                }
            }
        }
        return ways[m];
    }

    public static void main(String[] args) {
        System.out.println("rabbit 2D = " +
                count2D("rabbbit", "rabbit"));
        System.out.println("rabbit 1D = " +
                count1D("rabbbit", "rabbit"));
        System.out.println("babgbag -> bag = " +
                count1D("babgbag", "bag"));
        System.out.println("aaa -> aa = " +
                count1D("aaa", "aa"));
        System.out.println("aab -> ab = " +
                count2D("aab", "ab"));

        System.out.println("empty target = " +
                count1D("abc", ""));
        System.out.println("empty source = " +
                count1D("", "a"));
        System.out.println("both empty = " +
                count1D("", ""));
        System.out.println("cannot reuse index = " +
                count1D("a", "aa"));

        System.out.println("large count = " +
                count1D("a".repeat(70), "a".repeat(35)));
        System.out.println("10 mod 7 = " +
                countModulo("aaaaa", "aaa", 7));

        // U+1F600 is represented by two UTF-16 chars.
        String emoji = new String(Character.toChars(0x1F600));
        System.out.println("Unicode code points = " +
                count1D(emoji.repeat(2), emoji));

        try {
            countModulo("abc", "a", 0);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid modulo: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac SubsequenceCountDemo.java
java SubsequenceCountDemo
~~~

**Exact expected stdout:**

~~~text
rabbit 2D = 3
rabbit 1D = 3
babgbag -> bag = 5
aaa -> aa = 3
aab -> ab = 2
empty target = 1
empty source = 0
both empty = 1
cannot reuse index = 0
large count = 112186277816662845432
10 mod 7 = 3
Unicode code points = 2
invalid modulo: modulus must be positive
~~~

### Implementation notes

- **`points`** uses `Objects.requireNonNull`; `null` inputs are rejected immediately, not interpreted as empty sequences.
- **`count2D`** uses `BigInteger.ZERO` and `BigInteger.ONE` for base cases, since `BigInteger` is a reference type rather than a primitive default in arrays. `Arrays.fill` prevents `NullPointerException` when adding to an uninitialized cell. Cells with `j>i` stay `ZERO` because a target longer than the source prefix cannot be formed.
- **`count1D`** traverses source left-to-right but **target right-to-left**, avoiding reusing a source index at the same step. `Math.min(i+1,m)` limits iterations to reachable states.
- **`countModulo`** uses `long[]` so summing two remainders smaller than a positive `int` modulus cannot overflow. Returns result in `[0,modulus)` for `modulus>0`, including `modulus=1`.
- **`String.repeat`** is a Java 17 API (available since Java 11). `BigInteger` computes `C(70,35)` accurately beyond `long` limits. The emoji example uses `Character.toChars` so it does not depend on the compiler reading literal non-BMP characters from source files.
- Functions **do not mutate inputs**; they only read strings and build code point arrays and DP tables.
- All examples use **exact code-point equality**; there is no fuzzy matching, accent stripping, or case-insensitivity.

### Complexity

| Method | State transitions | DP memory | Needs big integers? |
| --- | --- | --- | --- |
| `count2D` | O(nm) | O(nm) cells | Exact `BigInteger` |
| `count1D` | O(nm) | O(m) cells | Exact `BigInteger` |
| `countModulo` | O(nm) | O(m) cells | No, remainder only |

All three functions also allocate code point arrays of size `O(n+m)` to keep Unicode handling clean. Therefore, in terms of **total auxiliary memory**, `count1D` and `countModulo` allocate `O(n+m)` element integers plus `O(m)` DP slots; `count2D` uses `O(nm)` DP slots plus `O(n+m)` for the decoded strings. You can avoid the source code point array via an appropriate `IntStream`/offset scan to save memory, provided Unicode indices and update order remain exact.

`BigInteger` operations scale with bit length, so `O(nm)` cells or additions should not be mistaken for absolute bytes or constant-time bit cost independent of answer magnitude.

## 8. Proof of Correctness by Induction

A counting problem easily fails when case groups **double-count** or **miss** cases. With this DP, partitioning by whether the last element of the source prefix is used creates a clean, disjoint split.

**Proposition:** `dp[i][j]` equals the number of strictly increasing `j`-index tuples selected from the first `i` positions of S whose chosen characters form the first `j` characters of T.

**Base case:** for `j=0`, only the empty index tuple exists, so `dp[i][0]=1`. For `i=0, j>0`, no `j`-index tuple exists, so `dp[0][j]=0`. Cell `dp[0][0]=1` agrees with both.

**Inductive step:** assume all states using `i-1` source positions are correct. Consider any valid index tuple forming `T[0..j)`:

- If the tuple does not contain `i-1`, it is counted in `dp[i-1][j]`.
- If the tuple contains `i-1`, since indices increase, `i-1` must be the last index. This can occur only when `S[i-1]=T[j-1]`; dropping `i-1` leaves a tuple counted in `dp[i-1][j-1]`.

The two groups are disjoint and every valid tuple belongs to exactly one group. Adding the two counts (or keeping only the skip branch on mismatch) gives the exact `dp[i][j]`. By induction, `dp[n][m]` is correct.

**For 1D:** after `i` source characters, `ways[j]` holds `dp[i][j]`. Before processing the new character, descending `j` guarantees `ways[j-1]` has not been modified at the current step; thus the 1D recurrence accurately performs the transition from row `i` to `i+1`. State `j=0` stays 1 and is untouched. The invariant holds across all `n` characters.

**For modulo:** addition and remainder commute: `(a+b) mod M = ((a mod M)+(b mod M)) mod M`. Computing mod M at every step produces the same remainder as computing the exact integer result and taking mod once at the end. Note that this **cannot recover** the original integer count from the remainder.

## 9. What Changes When the Problem Specification Differs?

The phrase "count subsequences" can refer to different problems. Confirm what is being counted before reusing this DP.

| Question variant | Directly solved here? | Difference |
| --- | --- | --- |
| Count **index tuples** forming T from S | Yes | Different index tuples count separately |
| Check if T exists as a subsequence of S | No counting DP needed | Two pointers `O(n+m)` suffice for a single query |
| Count occurrences of T as a **contiguous substring** | No | Only adjacent positions allowed; use pattern matching |
| Count **distinct subsequence strings** of S | No | Index tuples yielding the same content must merge; requires deduplicating DP |
| Find **LCS length** of S and T | No | Optimization problem; `max` instead of addition |
| Count **distinct optimal LCSs** | Not directly | Must combine length DP with counting and deduplication |
| List **all index tuples** forming T | Returning a count isn't enough | Output size can be huge; requires backtracking all branches |
| Count subsequences matching T modulo M | Yes, change numeric type | Each addition takes modulo |
| Wildcards or custom matching rules | Redesign match condition | Must verify branches remain disjoint and determine per-position multiplicity |

### Existence check differs from counting ways

If asked only "Is T a subsequence of S?", use two pointers:

~~~text
j = 0
for each value x in S:
    if j < len(T) and x == T[j]:
        j += 1
return j == len(T)
~~~

The existence algorithm scans S once and does not count ways. It can return `true` even when millions of index selections exist. Using `O(nm)` DP for a purely Boolean query is usually unnecessary.

### Enumerating all ways can be far costlier than counting

With n `'a'`s and `m≈n/2` `'a'`s, the number of index tuples forming T is near the central binomial coefficient and grows rapidly. DP computes the **count** in polynomial states (with `BigInteger`), whereas **enumerating every index tuple** must output a massive number of results, so `O(nm)` total time cannot be expected.

If you need just one index selection, a simple left-to-right two-pointer scan takes the earliest matching character; if you need one obeying secondary criteria (lexicographically smallest, fewest gaps), those criteria must be defined and solved separately.

## 10. Unicode, Characters, and the Meaning of "Equal"

In Java, `String.length()` and `charAt()` operate on **UTF-16 code units**. A non-BMP Unicode character (like `U+1F600`) occupies two `char`s. If an algorithm indexes and compares using `charAt`, "length" means UTF-16 length, not necessarily Unicode code points or user-perceived character clusters.

The Java example uses `codePoints().toArray()`, so DP indices correspond to **Unicode code points**:

- A string of two `U+1F600` characters has two code points but four UTF-16 code units.
- Selecting one `U+1F600` from two identical code points has **two** positional ways, so the example outputs 2.
- Do not treat two halves of a surrogate pair as independent positions if the specification defines selection by characters/code points.

However, **code point is not synonymous with grapheme cluster**. An accented character can be represented by a precomposed code point or a base letter plus combining mark. Two visually identical strings might not match code-point-by-code-point.

If the specification requires linguistic character equivalence, you may need normalization such as `Normalizer.Form.NFC` first, or a grapheme segmentation / locale-aware comparison strategy. **Changing normalization changes the counting problem** and sometimes even position counts, so specify it clearly before applying.

For non-string data (e.g., `int[]`, `token[]`, event lists), the DP formula is unchanged; only the comparison between `S[i]` and `T[j]` changes. If objects use `equals`, the equality relation must be consistent and immutable during computation.

## 11. Practical Optimizations and Trade-offs

### 11.1 Pruning impossible cases upfront

- If `m=0`, there is exactly one way, even when `n=0`.
- If `m>n`, there are zero ways.
- If the target needs a character or element whose frequency in the source is insufficient, the result is 0. You can pre-check frequency counts, though that overhead may not pay off on small inputs.
- If n and m are large, 1D drops DP slots from `O(nm)` to `O(m)`; however, standard evaluation still requires `O(nm)` state transitions.

For a single source and single target, `O(nm)` is usually a solid choice. If **the same source is queried with very many targets**, consider character position tables, a next-occurrence automaton, or multi-pattern methods, analyzing the query type carefully without assuming they compute **counts** at the same cost as existence checks.

### 11.2 Arrays vs. Map

When m is target length, a direct `ways[m+1]` array is simple and cache-friendly. If states form a sparse multi-dimensional pair or large state graph, a `Map` for memoization can avoid allocating all states, at the cost of hashing, boxing, and object allocation overhead. Do not convert dense DP to a `HashMap` just assuming "a cache is always faster".

### 11.3 When to keep 2D despite RAM cost

The 2D table is helpful for:

- Drawing tables, stepping through tests, and proving the recurrence.
- Tracing way counts across branches by prefix.
- Inspecting intermediate states after a given number of source characters.
- Comparing against 1D output to catch update-direction bugs.

If only a final total is needed, 1D is usually preferable. If reporting the full `dp[i][j]` matrix is required, you cannot discard all previous rows while still fulfilling intermediate output requirements.

### 11.4 Output cost and `BigInteger`

When counts are huge, an exact `BigInteger` can span thousands of digits. Beyond CPU time for addition, converting to decimal string for printing also scales with digit count. For problems specifying modulo, maintaining remainders throughout saves substantial resources.

If the caller did not ask for modulo and counts can exceed `long`, returning a negative `long` from overflow is **mathematically wrong**, not an "approximation". Choose `BigInteger`, overflow checks, or tighter input constraints.

## 12. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing subsequence with substring | Undercounts by requiring adjacent characters | Allow skipping source positions |
| Confusing "index tuples" with "distinct strings" | Miscounts relative to a different problem | Clarify exactly what is being counted |
| Setting `dp[i][0]=0` | Loses all ways to start matching T | Set to 1 for empty target |
| Using `max` instead of addition | Keeps one branch instead of counting both | Add skip + take when characters match |
| Adding take branch even on mismatch | Counts ways that do not form T | Add only when `S[i-1]==T[j-1]` |
| Iterating `j` ascending in 1D | Reuses a single source position multiple times | Iterate `j` from m down to 1 |
| Not initializing `BigInteger[]` | `NullPointerException` on `add` | `Arrays.fill(..., BigInteger.ZERO)` |
| Using `int`/`long` when answers are huge | Overflow, possibly negative results | `BigInteger` or modulo as specified |
| Taking modulo after numeric overflow | Wrong remainder | Apply modulo at each step in a wide enough intermediate type |
| Forgetting empty target | Returns 0 instead of 1 | Test `S="", T=""` and `T=""` |
| Counting by `char` while reporting Unicode code point | Wrong index meaning on surrogate pairs | Use `codePoints()` if code points are desired |
| Mixing normalized and unnormalized strings | Mismatches business expectations | Define normalization and equality |
| Iterating `i,j` in wrong order in 2D | Reads uncomputed cells | Iterate source rows ascending |
| Enumerating all ways when only count is needed | Time and output blowup | Count with DP, don't generate every tuple |

**Best self-test pattern:** always test `S="a", T="aa"`. A correct algorithm must return **0**. If 1D returns 1, you almost certainly updated `j` in the wrong direction and reused the same source position.

## 13. Property-Based Testing and Brute-Force Cross-Checks

Do not test only one example whose answer is 3. To be sure the recurrence and counting conventions are right, use multiple test groups.

### Invariant properties

1. **Non-negativity:** exact counts are always `≥0`.
2. **Empty target:** `count(S,"")=1` for every S.
3. **Target longer than source:** if `m>n` then `count(S,T)=0`.
4. **Order preservation:** `S="ab", T="ba"` must return 0.
5. **Extending source prefix:** appending a character to S cannot decrease the count for the same T (it only adds options); this holds for exact integer counts, **not** monotonically for modular remainders.
6. **If S=T and equal lengths:** there is exactly one way—selecting all positions.
7. **All identical characters:** `count("a"^n,"a"^m)=C(n,m)` when `0≤m≤n`.
8. **2D and 1D must agree:** under the same character/matching convention.
9. **Modulo matches remainder:** `countModulo(S,T,M)` equals `count1D(S,T).mod(BigInteger.valueOf(M))` when `M>0`.
10. **Source data untouched:** counting functions must never mutate input strings.

### Representative test suite

| Source S | Target T | Answer | Purpose |
| --- | --- | ---: | --- |
| "" | "" | 1 | Both sequences empty |
| "" | "a" | 0 | No source positions |
| "abc" | "" | 1 | Unique empty subsequence |
| "a" | "aa" | 0 | Cannot reuse a single index |
| "aab" | "ab" | 2 | Two interchangeable `a` positions |
| "aaa" | "aa" | 3 | Counts index tuples rather than content |
| "aaaaa" | "aaa" | 10 | Binomial property |
| "rabbbit" | "rabbit" | 3 | Classic benchmark case |
| "babgbag" | "bag" | 5 | Multiple interleaved choices |
| "abcdef" | "ace" | 1 | Skipping source positions |
| "abcdef" | "cae" | 0 | Order cannot be reversed |
| "😀😀" | "😀" | 2 | Two identical Unicode code points |
| `"a"` × 70 | `"a"` × 35 | 112186277816662845432 | Exceeds `long` |

### Brute-force oracle for small n

For sources with `n≤20`, test every bitmask from 0 to `2^n-1`. Each bitmask represents a chosen position set; scanning source indices ascending, collect elements with bit 1. If the resulting sequence equals T, increment the counter.

~~~text
bruteForce(S,T):
    count = 0
    for mask = 0 .. (2^len(S))-1:
        subsequence = values at set bits, in increasing index order
        if subsequence == T:
            count += 1
    return count
~~~

This takes `O(n×2^n)` in a simple implementation and serves purely as an **oracle for small inputs**, not as the main solution. Generating random string pairs over a small alphabet like `{'a','b','c'}` and comparing 2D, 1D, and brute force effectively catches base-case and `j`-loop direction bugs. For modulo, compare the remainder of the `BigInteger` result against the modulo function.

## 14. Self-Practice Exercises

1. Build the `dp[i][j]` table for `S="aaba", T="aa"`, including row `i=0` and column `j=0`. From valid index tuples, count ways by hand and compare with `dp[n][m]`.
2. For `S="babgbag", T="bag"`, number positions from 0 and list all five ascending `b–a–g` index tuples; explain why every tuple is counted once.
3. Write a 2D DP version using `long` with `Math.addExact` to **detect overflow**. Test `S="a"^70, T="a"^35` and compare behavior against `BigInteger`.
4. Change the descending `j` loop in 1D to ascending and observe the bug on `S="a", T="aa"`; explain the role of the old DP row.
5. Write a function counting ways to form an **integer sequence target** from an integer sequence source; prove the formula is independent of character type.
6. Add a positive `modulus` parameter to the 1D solution, test `modulus=1`, `modulus=7`, `modulus=1_000_000_007`, and compare against `BigInteger` remainders.
7. Prove `C(n,m)` when all characters match using both the combinatorics argument of picking m positions and Pascal's triangle recurrence.
8. Solve the **existence** problem of whether `target` is a subsequence of `source` using two pointers. Compare `O(n+m)` with `O(nm)` for counting, and give an example where the count is huge yet existence checking remains simple.
9. For precomposed vs. combining-mark Unicode representations, analyze when normalizing to NFC changes position counts or equality; write corresponding test cases.
10. If asked to return **one index tuple** instead of the count, propose a greedy earliest-match approach; if asked to return **all index tuples**, explain why output time can grow exponentially.

**Key Takeaway:** the formula for counting target subsequences is **skip the last source character** plus **take it if it matches the last target character**. Initialize an empty target with **one** way; when compressing to 1D, iterate the target index **descending** so the same source position is never reused. Before choosing `int`, `long`, `BigInteger`, or modulo, check answer bounds and exactness requirements.
