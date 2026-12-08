# Digit Dynamic Programming and Prefix Constraints

## 1. What Problems Does Digit DP Solve?

**Digit dynamic programming (digit DP)** is a technique for counting, summing, or optimizing over integers whose digits satisfy specific constraints, especially when the search range is huge yet the number of digits is relatively small. Rather than iterating every integer from 0 to `N`, we construct numbers **digit by digit from left to right**, keeping only enough summary state to decide the remaining digits.

Typical questions:

- How many integers `x` in `[0,N]` have a **digit sum divisible by 3**?
- How many integers in `[L,R]` **do not contain the digit 7**?
- How many integers have **no two adjacent equal digits**?
- How many integers **not exceeding `N`** have exactly `k` nonzero digits?
- How many integers in a range have a **required prefix** or avoid a forbidden digit pattern?
- What is the sum of all valid `x`? Or what is the largest valid integer?

The essence of digit DP is not that `N` is small, but that **the constraints imposed by a chosen prefix can be summarized in a small state space**. When `N` has `k` decimal digits, we process roughly `k` positions, trying at most 10 digits per position instead of enumerating `N+1` numbers.

Running example throughout this lesson: count nonnegative integers `x≤N` such that:

1. The standard decimal representation of `x` **contains no digit 7**.
2. Its **digit sum is divisible by 3**.
3. **No two adjacent digits are equal**.

We **count 0 as valid**: the standard representation of 0 is `"0"`, which has no digit 7, digit sum 0, and no adjacent digit pair to violate. The answer for `N=20` is 7: **`0, 3, 6, 9, 12, 15, 18`**.

This model simultaneously demonstrates all three major state mechanisms: prefix upper-bound constraint, leading-zero padding, and history dependence on previously chosen digits. From here it generalizes cleanly to many digit DP tasks.

## 2. Why Is Brute Force Unsuitable for Large `N`?

In brute force, we test each `x` from 0 to `N`, extract digits, and check constraints. Checking a `k`-digit number takes O(k), giving total time around `O((N+1)×k)`.

When `N≈10^18`, testing every number is impossible. Yet such an `N` has only **19 decimal digits**. Digit DP exploits that gap:

- States hold only the current digit position and a few summary fields.
- Different prefixes with identical summaries **share the same suffix counts**.
- Every next digit respects the **upper bound `N`**.

For our running example, states track position, upper-bound tight flag, started flag, digit sum modulo 3, and last real digit. The number of distinct state values is tiny compared to `N`.

**Precondition for effective digit DP:** after reading a prefix, its entire influence on future choices must compress into a finite—or at least tractably small—state tuple. If the future depends on an uncompressed full prefix, standard digit DP loses its advantage.

### Distinguishing from Single-Number Validation

If you only need to check whether **one** given number `x` satisfies constraints, scanning `x`'s digits once suffices in O(k). Digit DP shines when **counting or aggregating over a vast interval** or answering multiple range bounds.

## 3. Prefix-Based Digit Construction and the Upper Bound

Write `N` as decimal digit string `B=b[0]b[1]...b[k-1]` without redundant leading zeros, except `"0"` itself. We build a `k`-position sequence `d[0]...d[k-1]` left to right, allowing **leading zeros** so every number in `[0,N]` has length `k`.

Example for `N=250`:

~~~text
N               = 2 5 0
9 padded        = 0 0 9
42 padded       = 0 4 2
231 padded      = 2 3 1
250 padded      = 2 5 0
~~~

Prefixes compare against `N` just like fixed-width numbers:

- If the chosen prefix **equals** the corresponding prefix of `N`, the next digit cannot exceed `b[pos]`.
- If the chosen prefix is **strictly smaller** than `N`'s prefix, remaining positions may freely pick `0..9`.
- Never allow the chosen prefix to **exceed** `N`'s prefix; prune at digit selection time.

We use a boolean flag **`tight`**:

~~~text
tight = true:
    all chosen digits match N's prefix so far
    next digit can only range from 0 to b[pos]

tight = false:
    prefix is already strictly smaller than N's prefix
    next digit can range from 0 to 9
~~~

When `tight=true` and picking digit `d`:

~~~text
maxDigit = b[pos]
nextTight = (d == b[pos])
~~~

If `tight=false`, then `maxDigit=9` and `nextTight` stays `false`, **even if `d` happens to equal `b[pos]` at this position**. Once a prefix falls strictly below `N`, later digits cannot push it back up to equality with `N`.

Exact general formula:

~~~text
limit     = tight ? boundDigit : 9
nextTight = tight AND (digit == boundDigit)
~~~

**Example `N=250`:**

- Pick first digit 1: `1<2`, `tight=false`; both remaining digits may be `0..9`.
- Pick first digit 2 then second digit 3: prefix 23 is less than 25, `tight=false`; last digit may be `0..9`.
- Pick 2 then 5: prefix still matches 25, `tight=true`; last digit can only be 0.
- Picking 2, 5, 1 is forbidden because 251 exceeds `N`.

The `tight` flag encodes the **prefix upper-bound constraint from `N`**, a core pillar of digit DP.

## 4. Leading Zeros and `started`: Padding Zeros Are Not Real Digits

When padding short numbers to `k` digits, 9 becomes `"009"` during traversal of `N=250`. The first two zeros are **padding characters**, not real digits in the standard decimal representation of 9.

When counting occurrences of digit 0, forbidding adjacent equal digits, or matching real number prefixes, treating padding zeros as real digits causes severe bugs.

Use flag **`started`**:

- `started=false`: no nonzero real digit has been chosen yet; all zeros chosen so far are **leading zeros**.
- `started=true`: the first nonzero digit has already been chosen; every subsequent digit, including 0, is a **real** digit of the constructed number.

When trying digit `d` at the next position:

~~~text
if started == false AND d == 0:
    nextStarted = false
    // Still in leading-zero padding.
else:
    nextStarted = true
    // d is a real digit; enforce constraints.
~~~

Consequences:

- For `N=250`, `"009"` is interpreted as 9, with no adjacent real zeros.
- `"010"` is interpreted as 10: the leading 0 is padding, while the trailing 0 **is a real digit**.
- `"100"` has two adjacent real zeros, so it is rejected when adjacent equal digits are forbidden.
- `"000"` represents **the single integer 0**, not three real zero digits under positional constraints.

### How to Handle Zero?

If no nonzero digit is ever picked, the final state has `started=false` and represents `x=0`. In the running example, `x=0` is valid, so this state is **counted as one solution**.

In problems requiring **positive** integers, exclude `started=false` when summing the answer. In problems asking for "numbers with exactly one digit 0", clarify whether 0 counts as having one zero digit; typically standard `"0"` has one zero digit, requiring special handling for `x=0`.

**Never blindly count the unstarted state in every problem.** Whether `x=0` is accepted comes from the problem specification, interpreted consistently with leading-zero padding.

## 5. Designing States for Specific Constraints

For our running example, a state after choosing a prefix consists of:

~~~text
pos      : next position to fill, from 0 to k
tight    : 1 if prefix equals N's prefix, 0 if strictly smaller
started  : 1 if number has started, 0 if only leading zeros so far
rem      : sum of real digits modulo 3, in {0,1,2}
prev     : most recent real digit in {0,...,9},
           or sentinel 10 if no real digit yet
~~~

This is a **sufficient state** because future transitions need only:

- `pos` to know progress and remaining digits.
- `tight` to enforce `b[pos]` from `N`.
- `started` to avoid treating leading zeros as real digits.
- `rem` to check final divisibility by 3.
- `prev` to verify the next digit differs from the immediately preceding real digit.

We **do not need to remember the whole prefix**, since no constraint depends on prefix details beyond these five variables.

### State Transitions

From `(pos,tight,started,rem,prev)`, try `d` from 0 to `limit`, where `limit=tight?b[pos]:9`.

**Case A: `d` is a leading zero**

If `started=false` and `d=0`:

~~~text
nextStarted = false
nextRem     = 0
nextPrev    = 10  // No real digit yet.
nextTight   = tight AND (d == b[pos])
~~~

No adjacent-digit check occurs; there are no real digits to compare. Real digit sum remains 0.

**Case B: `d` is a real digit**

If `started=true` or `d≠0`, apply constraints:

1. If `d=7`: prune branch, since **digit 7 is forbidden**.
2. If `started=true` and `d=prev`: prune branch, since two consecutive real digits are equal.
3. Otherwise:

~~~text
nextStarted = true
nextRem     = (rem + d) % 3
nextPrev    = d
nextTight   = tight AND (d == b[pos])
~~~

When `d` is the first real digit, `prev` is sentinel 10, so no adjacent pair is checked. Subsequent `d=0` **are real digits** once `started=true` and must obey all constraints.

### Acceptance Condition at End of Digits

When `pos=k`, only states with `rem=0` are accepted, as digit sum must be divisible by 3. Branches containing digit 7 or adjacent equal digits were already pruned during transitions.

We sum:

- All states with `started=true`, `rem=0`, `prev` in `0..9`, regardless of `tight`.
- State `started=false`, `rem=0`, `prev=10`, representing **`x=0`**, regardless of `tight`.

No extra check on the last digit is needed: violations were pruned earlier. Nor do we pick a single "best" prefix; this is a **counting** problem, so every valid prefix contributes its count.

## 6. Top-Down Memoization: `dfs` and Base Cases

A natural recursive formulation:

~~~text
dfs(pos, tight, started, rem, prev):
    if pos == numberOfDigits:
        return 1 if rem == 0 and 0 is allowed, else 0

    answer = 0
    limit = boundDigit[pos] if tight else 9

    for digit from 0 to limit:
        if digit violates forbidden digit / adjacent digits:
            continue
        nextState = update(tight, started, rem, prev, digit)
        answer += dfs(pos+1, nextState)

    return answer
~~~

This recursion revisits identical states across distinct prefixes. Many prefixes already below `N` (`tight=false`) sharing `(rem, prev, started)` have identical suffix completion counts. **Memoization** caches those counts so each logical state is evaluated once.

In common implementations, you may **cache only `tight=false` states**, since their suffixes no longer depend on `N`'s upper digits. Caching `tight=true` is also valid for a fixed bound `N` if the cache key includes `(pos,tight,started,rem,prev)`, though cached `tight=true` values depend on `N`'s digits and **must never be reused blindly** across calls with different `N`.

For our example constraints, at `pos=k`, `started=false` represents 0, which we defined as valid. For problems requiring positive numbers or exact `k`-digit numbers, the base case must check `started` or real digit count accordingly.

### When to Prefer Top-Down?

Top-down expresses branching constraints cleanly and skips unreachable states. However, when `N` has tens of thousands of digits, deep recursion risks JVM stack overflow. In such cases, **iterative bottom-up by digit position** (next section) is more reliable.

Memoization never justifies merging states with different constraint histories without proof. If `"13"` is forbidden, remembering only `rem` without remembering pattern progress or `prev` yields wrong answers.

## 7. Bottom-Up by Digit Position: Counting Prefixes Reaching Each State

Instead of `dfs` returning "ways to complete the suffix", iterative DP tracks the dual quantity:

~~~text
dp[tight][started][rem][prev]
    = number of valid prefixes built up to current position
      having attributes tight, started, rem, prev
~~~

Given normalized `N` (no redundant leading zeros), before choosing the first digit:

~~~text
dp[1][0][0][10] = 1
all other states = 0
~~~

Nothing has been chosen yet, so the empty prefix **matches** the empty prefix of `N` (`tight=1`), has not started (`started=0`), has digit sum 0, and has no previous real digit (`prev=10`).

Advancing to the next position:

1. Allocate a zero-filled `next` table.
2. For each state with count `c>0`:
   - Loop `digit` from 0 to `limit`.
   - Skip `digit` if it violates constraints.
   - Compute `nextTight`, `nextStarted`, `nextRem`, `nextPrev`.
   - **Add `c`** to `next[nextTight][nextStarted][nextRem][nextPrev]`.
3. Set `dp=next` and proceed to the next digit.

**Why a fresh `next` table?** Every transition at `pos` must read states after **exactly `pos` digits**, never accidentally consuming states just written for `pos+1`. This parallels why 1D DP requires careful loop direction: never use a digit twice in one step.

### Small Sanity-Check Values

For `N=20`, valid numbers are `0,3,6,9,12,15,18`. We have:

| Value / group | Answer |
| --- | ---: |
| `F(0)` | 1 |
| `F(9)` | 4 (`0,3,6,9`) |
| `F(20)` | 7 |
| `F(99)` | 25 |
| `F(100)` | 25, since 100 has `0–0` pair |
| `F(250)` | 62 |

Here `F(N)` counts `x` satisfying all three rules with **`0≤x≤N`**. Cross-checking small bounds with brute force is a highly effective test for digit DP.

## 8. Range Counting via Prefix-Function Difference

Most digit DPs are simplest when querying **0 to `N`**. To count in closed interval `[L,R]` with `0≤L≤R`, define:

~~~text
F(N) = count of valid x with 0 <= x <= N

countInRange(L,R) = F(R) - F(L-1)
~~~

Reason: every valid number in `[0,R]` falls into exactly one of the disjoint intervals `[0,L-1]` and `[L,R]`; subtracting removes the lower part.

**Critical boundary:** when `L=0`, **never call `F(-1)`**; the answer is `F(R)`. Function `F` here accepts only nonnegative bounds. If negative numbers are allowed by a problem, define digit semantics for negatives explicitly and split negative ranges into nonnegative ones rather than passing negative `N` into nonnegative digit DP.

Examples under our running rules:

~~~text
F(150) - F(39) = 25
countInRange(40,150) = 25

countInRange(7,7) = 0
countInRange(30,30) = 1
countInRange(0,0) = 1
~~~

Bounds are **closed**: both `L` and `R` are included. For half-open `[L,R)`, use `F(R-1)-F(L-1)`, handling boundaries and empty intervals properly.

### Why Accept Bounds as Strings?

Java `long` tops out at `9,223,372,036,854,775,807`. Many digit DP problems specify bounds with dozens or hundreds of digits that cannot fit in `long`. Accepting bounds as **nonnegative decimal strings** lets us read digits directly without overflowing the bound.

To compute `L-1`, use `BigInteger(L).subtract(BigInteger.ONE).toString()` or subtract 1 directly on the string. The Java demo uses `BigInteger` for clean subtraction. Counts also use `BigInteger`, since `F(N)` itself easily exceeds `long` for multi-digit `N`.

**Normalizing leading zeros:** `"000250"` and `"250"` represent the same bound; `tight` should compare against the **canonical representation** of the bound. Without normalization, DP can still work under fixed-width padding if length/zero rules are handled carefully. The Java demo normalizes upfront for a clean contract.

## 9. Java 17 — Complete Standalone Digit DP Program

This program counts nonnegative integers in `[0,N]` or `[L,R]` simultaneously satisfying:

- Contains no digit 7.
- Digit sum divisible by 3.
- No two adjacent **real** digits equal.
- 0 is counted as valid.

**Design:** bottom-up using `BigInteger[2][2][3][11]` for `(tight, started, remainder, previousDigit)`. Index `previousDigit=10` is the sentinel for "no real digit yet". Each bound position creates a fresh `next` table to avoid mixing layers.

Save in **`DigitPrefixDpDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.Arrays;

public class DigitPrefixDpDemo {
    private static final int MOD = 3;
    private static final int NO_PREV = 10;

    // Create a fresh count table filled with BigInteger.ZERO.
    private static BigInteger[][][][] zeroStates() {
        BigInteger[][][][] states =
                new BigInteger[2][2][MOD][11];

        for (int tight = 0; tight < 2; tight++) {
            for (int started = 0; started < 2; started++) {
                for (int rem = 0; rem < MOD; rem++) {
                    Arrays.fill(
                            states[tight][started][rem],
                            BigInteger.ZERO);
                }
            }
        }
        return states;
    }

    // Bounds are given as strings containing only [0-9].
    private static String normalize(String text) {
        if (text == null || !text.matches("[0-9]+")) {
            throw new IllegalArgumentException(
                    "bound must contain decimal digits only");
        }

        int first = 0;
        while (first + 1 < text.length()
                && text.charAt(first) == '0') {
            first++;
        }
        return text.substring(first);
    }

    // F(N): count x in [0,N] satisfying all three constraints.
    static BigInteger countUpTo(String inclusiveUpper) {
        String bound = normalize(inclusiveUpper);

        BigInteger[][][][] dp = zeroStates();
        dp[1][0][0][NO_PREV] = BigInteger.ONE;

        for (int pos = 0; pos < bound.length(); pos++) {
            int boundDigit = bound.charAt(pos) - '0';
            BigInteger[][][][] next = zeroStates();

            for (int tight = 0; tight < 2; tight++) {
                for (int started = 0; started < 2; started++) {
                    for (int rem = 0; rem < MOD; rem++) {
                        for (int prev = 0; prev <= NO_PREV; prev++) {
                            BigInteger count = dp[tight][started][rem][prev];
                            if (count.signum() == 0) {
                                continue;
                            }

                            int limit = tight == 1 ? boundDigit : 9;
                            for (int digit = 0; digit <= limit; digit++) {
                                int nextTight =
                                        tight == 1 && digit == boundDigit
                                                ? 1 : 0;

                                int nextStarted;
                                int nextRem;
                                int nextPrev;

                                if (started == 0 && digit == 0) {
                                    // Still leading-zero padding.
                                    nextStarted = 0;
                                    nextRem = 0;
                                    nextPrev = NO_PREV;
                                } else {
                                    // From here digit is a real digit.
                                    if (digit == 7) {
                                        continue;
                                    }
                                    if (started == 1 && digit == prev) {
                                        continue;
                                    }

                                    nextStarted = 1;
                                    nextRem = (rem + digit) % MOD;
                                    nextPrev = digit;
                                }

                                next[nextTight][nextStarted]
                                        [nextRem][nextPrev] =
                                        next[nextTight][nextStarted]
                                                [nextRem][nextPrev]
                                                .add(count);
                            }
                        }
                    }
                }
            }
            dp = next;
        }

        BigInteger answer = BigInteger.ZERO;
        for (int tight = 0; tight < 2; tight++) {
            // Unstarted state = one valid zero.
            answer = answer.add(dp[tight][0][0][NO_PREV]);

            // Numbers with at least one real digit and sum mod 3 = 0.
            for (int prev = 0; prev <= 9; prev++) {
                answer = answer.add(dp[tight][1][0][prev]);
            }
        }
        return answer;
    }

    // CLOSED range [lower,upper], nonnegative bounds only.
    static BigInteger countRange(String lower, String upper) {
        String l = normalize(lower);
        String r = normalize(upper);
        BigInteger left = new BigInteger(l);
        BigInteger right = new BigInteger(r);

        if (left.compareTo(right) > 0) {
            throw new IllegalArgumentException(
                    "lower must be <= upper");
        }

        BigInteger result = countUpTo(r);
        if (left.signum() == 0) {
            return result; // Do not compute F(-1).
        }
        return result.subtract(
                countUpTo(left.subtract(BigInteger.ONE).toString()));
    }

    // Small brute-force check only; never use on large bounds.
    private static boolean validSmall(int x) {
        String digits = Integer.toString(x);
        int rem = 0;
        int prev = -1;

        for (int i = 0; i < digits.length(); i++) {
            int digit = digits.charAt(i) - '0';
            if (digit == 7 || digit == prev) {
                return false;
            }
            rem = (rem + digit) % MOD;
            prev = digit;
        }
        return rem == 0;
    }

    static long bruteUpTo(int bound) {
        if (bound < 0 || bound > 100_000) {
            throw new IllegalArgumentException(
                    "brute bound must be in [0,100000]");
        }

        long count = 0;
        for (int x = 0; x <= bound; x++) {
            if (validSmall(x)) {
                count++;
            }
        }
        return count;
    }

    public static void main(String[] args) {
        System.out.println("F(0) = " + countUpTo("0"));
        System.out.println("F(9) = " + countUpTo("9"));
        System.out.println("F(20) = " + countUpTo("20"));
        System.out.println("F(99) = " + countUpTo("99"));
        System.out.println("F(250) = " + countUpTo("250"));
        System.out.println("F(9999) = " + countUpTo("9999"));

        System.out.println("range [40,150] = " +
                countRange("40", "150"));
        System.out.println("range [7,7] = " +
                countRange("7", "7"));
        System.out.println("range [30,30] = " +
                countRange("30", "30"));
        System.out.println("range [0,0] = " +
                countRange("0", "0"));

        System.out.println("leading zeros = " +
                countUpTo("000250"));
        System.out.println("brute F(250) = " +
                bruteUpTo(250));

        try {
            countRange("200", "100");
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid range: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac DigitPrefixDpDemo.java
java DigitPrefixDpDemo
~~~

**Exact stdout:**

~~~text
F(0) = 1
F(9) = 4
F(20) = 7
F(99) = 25
F(250) = 62
F(9999) = 1567
range [40,150] = 25
range [7,7] = 0
range [30,30] = 1
range [0,0] = 1
leading zeros = 62
brute F(250) = 62
invalid range: lower must be <= upper
~~~

### Key Implementation Details

**`zeroStates`:** `BigInteger` is a reference type; uninitialized cells are `null` and calling `add`/`signum` throws `NullPointerException`. `BigInteger.ZERO` is immutable, so filling cells via `Arrays.fill` is safe.

**`normalize`:** accepts only ASCII digits `0..9` and strips leading zeros, preserving at least one digit for 0. Empty strings, signs, spaces, or decimal points are rejected rather than silently altering the nonnegative integer model.

**`tight`:** at each step, `limit` is `boundDigit` when `tight=1` and `9` when `tight=0`. `nextTight` requires **both current `tight` and `digit == boundDigit`**, preventing smaller prefixes from ever flipping back to tight.

**`started`:** while unstarted and picking 0, `rem=0` and `prev=10`; once started, 0 is treated as a real digit. The sole zero case `x=0` is counted by adding the `started=0` state at the end.

**`prev`:** checks repeated adjacent digits only when `started=1`, so leading zeros are never treated as adjacent duplicates. Digit 7 is rejected immediately whenever it is a real digit. Sentinel 10 cannot collide with any digit `0..9`.

**`BigInteger`:** counts in `[0,N]` do not exceed `N+1`, yet `N` can have hundreds of digits, overflowing `long`. `BigInteger.add` ensures exact arithmetic without sign overflow.

**`countRange`:** computes `F(R)-F(L-1)`, handles `L=0` separately, and validates `0≤L≤R`. Using `BigInteger` for `L-1` avoids overflow regardless of bound length.

**`bruteUpTo`:** strictly an oracle for small bounds capped at `100,000`. Never apply brute force to huge `N`, where digit DP shines.

### Complexity Analysis of the Code

With `k` = digit length of `N`, we have at most:

~~~text
tight     : 2 states
started   : 2 states
remainder : 3 states
prev      : 11 states (0..9 and sentinel 10)
digit     : up to 10 choices per step

cells per layer = 2 * 2 * 3 * 11 = 132
~~~

One position step checks at most roughly `132×10` transitions, giving **O(k×2×2×3×11×10)** transitions in the unit-cost model. Two layers occupy `O(2×2×3×11)` **`BigInteger` slots**, excluding the bound string and arbitrary-precision payloads.

Because counts can grow to `O(k)` bits, `BigInteger.add` is not bit-level `O(1)`: bit cost scales with `k`. With the fixed state count here, a coarse upper bound is **`O(k²)` bit operations** for additions when `k` is large, and payload memory grows up to **`O(k)` bits per cell**. That reflects real cost when bounds have many digits; actual JVM memory also includes multidimensional array and `BigInteger` object overhead.

## 10. Extending Constraints: What Extra State to Add?

A useful strategy is starting from the minimal skeleton: **`(pos,tight,started)`**. Each added constraint should introduce only the **minimum information future digits need**.

| Constraint on constructed number | Extra state | Transition |
| --- | --- | --- |
| Digit sum divisible by `M` | `remSum ∈ [0,M)` | `(remSum + digit) mod M` |
| Number value divisible by `M` | `remValue ∈ [0,M)` | `(10×remValue + digit) mod M` |
| Exactly `K` nonzero digits | `countNonzero` from `0..K` | Increment if real digit and nonzero |
| No two adjacent equal digits | `prevDigit` | Reject if real `digit == prevDigit` |
| Non-decreasing digits left to right | `prevDigit` | Once started, require `digit ≥ prevDigit` |
| Avoid forbidden substring pattern | Automaton / KMP state | Update per digit, prune forbidden states |
| Designated digit has appeared | `seenFlag` | OR with digit match condition |
| Exact real digit count equals `K` | `lengthStarted`/`count` | Increment only for real digits |
| Real prefix must equal pattern `P` | `indexMatched` or automaton | Once started, match digits of `P` |
| Multiple constraints together | Cartesian product of needed states | Guard against state-space explosion |

### Number Remainder vs. Digit-Sum Remainder Are Different

To check **digit sum** mod `M`:

~~~text
sumRemNext = (sumRem + digit) % M
~~~

To check **numeric value** mod `M` when appending a digit on the right:

~~~text
numberRemNext = (numberRem * 10 + digit) % M
~~~

These two coincide only for specific moduli (like 3 and 9 in base 10); never mix them up in general. Number 12 has digit sum 3, while 12 mod 5 is 2—different from 3.

### Counting Zero Digits Requires `started`

If counting numbers with **exactly two digit 0s**, incrementing on `digit=0` when `started=false` would count leading zeros: e.g., `"0009"` has three padding zeros, yet canonical `"9"` has zero real 0s.

If 0 itself is the entire number (`x=0`), you may need to count **one** zero digit when finishing with `started=false`, depending on the spec. That is why base cases in digit DP must follow exact semantics rather than blind copying.

### Specific Prefix Constraints

Distinguish two uses of "prefix":

- **`tight` flag** compares the prefix being built **against the bound `N`'s prefix**.
- **Domain prefix constraint**, such as "number starts with 12", constrains the **real** digits.

To require starting with `"12"`, a `matchedPrefix` state enforces the first real digit to be 1 and the second real digit to be 2; once matched, remaining digits follow normal rules. Leading zeros must be ignored before matching the real prefix; otherwise 12 padded as `"0012"` would be wrongly rejected.

To forbid an arbitrary **digit pattern** like `"202"`, storing only `prevDigit` is insufficient. Build a finite automaton whose state tracks the longest pattern prefix matched at the suffix of the digits seen so far, and embed that state into digit DP.

## 11. General Prefix Constraints via Finite Automata

Whenever a condition defines a **regular language** over decimal digits (e.g., forbid `"13"`, require `"25"`, or bounded digit rules), model it with a **finite-state automaton**.

Idea:

1. Build automaton states `q` capturing the needed history.
2. On each real digit `d`, apply the automaton transition: `qNext=transition(q,d)`.
3. At the end, accept only allowed automaton states.
4. Run DP over `(pos,tight,started,q)`, combined with remainder or count dimensions if needed.

Example to **forbid `"13"`**:

~~~text
q=0 : previous real digit was not 1
q=1 : previous real digit was 1
q=BAD: "13" has appeared (prune immediately)

If q=1 and digit=3 -> BAD.
If digit=1 -> q=1.
Otherwise -> q=0.
~~~

Leading zeros do not advance the automaton while `started=false`. For 103, real digits are `1,0,3`, never forming `"13"` adjacently; for 132, reading 3 right after 1 transitions to `BAD` and is pruned.

With multiple forbidden patterns, build a trie / Aho–Corasick automaton to detect any match immediately. This generalizes `prev` cleanly to patterns longer than two digits.

### Multiplicative State Spaces and Explosion Risk

If a problem tracks:

- `R` states for number remainder,
- `S` states for digit-sum remainder,
- `P` automaton states,
- `K` states counting special digits,

each position has roughly `2×2×R×S×P×K` states, each testing 10 digits—growing huge even when `k` is only a few dozen. Estimate total states **before coding**, avoiding redundant DP dimensions.

You can shrink state spaces when one quantity derives from another or via sparse memoization over reachable states, provided you prove merged states truly share identical suffix behavior.

## 12. How Counting, Optimization, and Summing Differ

Our DP tracks **counts of valid prefixes**. Changing the question changes both state payload and transition algebra.

### Counting

Each state holds `count`; a prefix with `c` ways adds `c` to every valid successor state. The answer sums accepted end states. This is the classic form for "how many numbers satisfy".

### Summing Valid Numbers

To compute the **sum of all valid `x`**, storing `count` alone is not enough. Store two quantities per state:

- `cnt`: number of prefixes reaching the state.
- `sum`: sum of **numeric values of those prefixes**.

Appending `digit` on the right turns each prefix `x` into `10x+digit`. Thus:

~~~text
nextCnt += cnt
nextSum += 10 * sum + digit * cnt
~~~

Handle leading zeros and acceptance rules just as in counting. The arithmetic stays valid with leading-zero padding because appending 0 to a zero-valued prefix keeps value 0; however, **real-digit-count** constraints still need `started`.

If asked for the **sum of digits across all valid numbers**, the update becomes:

~~~text
nextDigitSum += priorDigitSum + digit * cnt
~~~

Add real digits only when required by the model. This is **aggregated-value DP**, not simple counting.

### Optimizing and Reconstructing a Specific Number

To find the largest valid integer `≤N`, use boolean DP recording whether a valid suffix exists, then reconstruct greedily left to right, picking the largest digit that still allows completion. You cannot simply replace addition in counting DP with `max` while ignoring feasibility and digit structure; prove your reconstruction respects `tight` and side constraints.

If asked to output **all valid numbers**, the output size itself can be huge. Digit DP computes aggregate answers without listing numbers, yet cannot avoid output cost if every number must be enumerated.

## 13. Proof of Correctness for Digit DP

**Claim:** after processing `pos` digits of bound `B`, `dp[tight][started][rem][prev]` equals the number of length-`pos` digit prefixes **not exceeding the corresponding prefix of `B`** that satisfy all enforced constraints and match the summary `(tight,started,rem,prev)`.

**Base case:** at `pos=0`, there is one empty prefix. It equals `B`'s empty prefix, has not started, has digit sum mod 3 equal to 0, and has no real digit. Hence `dp[1][0][0][10]=1`, and all other states are 0.

**Inductive step:** assume all counts at layer `pos` are exact. For any valid prefix counted in a state:

1. Any next digit of a number `≤B` must lie in `0..boundDigit` when `tight=true`, or `0..9` when `tight=false`. The loop tests **all and only** bound-valid digits.
2. Number start, forbidden digit, and adjacent-digit rules are checked strictly for the chosen prefix. No invalid branch propagates.
3. Each digit `d` produces a unique length-`(pos+1)` prefix; distinct `(prefix, d)` transitions never yield the same **length-`(pos+1)` digit string**, so adding counts never double-counts.
4. `tight, started, rem, prev` after transition update per state definitions, capturing everything needed for subsequent positions.

Every valid length-`(pos+1)` prefix comes from a unique valid length-`pos` parent prefix and final digit `d`, both visited by the loops, so nothing is missed. Thus layer `pos+1` is exact.

**Termination:** every integer `x` in `[0,N]` has a unique `k`-digit zero-padded representation, giving a unique path in the DP. Invalid branches are pruned; remaining paths with `rem=0` are accepted. The unstarted state uniquely represents 0, which is valid by specification. Hence summing accepted states yields `F(N)` exactly.

**Range counting:** since `[0,R]` is the disjoint union of `[0,L-1]` and `[L,R]` when `0<L≤R`, `F(R)-F(L-1)` is exact; when `L=0`, `F(R)` is returned directly.

This proof framework adapts readily to other digit DP tasks once state definitions and base cases match the new constraints.

## 14. Common Mistakes and How to Spot Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Iterating numbers up to `N≈10^18` | Far too slow | Use DP over digit length |
| Forgetting `tight` | Counts numbers exceeding `N` | Cap digits while prefix matches `N` |
| Computing `nextTight` from `digit` alone | Smaller prefixes wrongly regain `tight` | `nextTight = tight AND digit==boundDigit` |
| Using `limit=boundDigit` when `tight=false` | Undercounts | Allow `0..9` once strictly below bound |
| Treating leading zeros as real digits | Miscounts 0s, adjacency, or length | Track `started` and sentinel |
| Forgetting 0 in final acceptance | Off-by-one when 0 is valid | Handle all-leading-zero state explicitly |
| Counting 0 when positives only (`x≥1`) | Overcounts by 1 | Accept only `started=true` if 0 excluded |
| Not resetting `next` per position | Mixes old and new layers | Allocate fresh `next` and set `dp=next` |
| Wrong number-value modulo formula | Confuses digit sum with numeric value | Numeric value: `(10×rem+digit) mod M` |
| Omitting `prev` for adjacency constraints | Allows real `00, 11, ...` | Add last real digit to state |
| Calling `charAt` on arbitrary numeral scripts | Breaks on non-ASCII digits/formats | Specify ASCII decimal `[0-9]` |
| Evaluating `F(L-1)` at `L=0` | Invalid negative bound | Return `F(R)` directly |
| Using `long` for huge counts | Overflows negative | Use `BigInteger` or modulo per spec |
| Sharing `tight=true` cache across different bounds | Stale bound-dependent counts | Include bound or cache only `tight=false` |
| Deep recursion on huge digit strings | `StackOverflowError` | Use iterative bottom-up digit DP |
| Combining too many state dimensions | Time/memory blowup | Estimate state product; prune redundancy |

**Very sensitive sanity check:** for `N=20`, our running constraints must give **7** (including 0). For `N=100`, `F(100)=F(99)=25` because 100 has two adjacent real zeros. If your counts differ, inspect `started` and `prev` first.

## 15. Test Suite and Exercises

### Boundary Test Cases

| Query | Expected | Reason |
| --- | ---: | --- |
| `F(0)` | 1 | 0 is valid |
| `F(9)` | 4 | `0,3,6,9` |
| `F(20)` | 7 | `0,3,6,9,12,15,18` |
| `F(99)` | 25 | Verified by brute force |
| `F(100)` | 25 | 100 has adjacent real `00` |
| `F(250)` | 62 | Verified by brute force |
| `F(9999)` | 1567 | Multi-digit check |
| `[40,150]` | 25 | `F(R)-F(L-1)` difference |
| `[7,7]` | 0 | Forbidden digit |
| `[30,30]` | 1 | `3+0` divisible by 3, no 7 or adjacent pair |
| `[0,0]` | 1 | `L=0` handling |
| `F("000250")` | 62 | Normalizes leading zeros in bound |
| Empty, negative, or non-digit bound | Rejected | Contract accepts nonnegative decimals only |
| `[200,100]` | Rejected | `L>R` |

### Property-Based Automated Tests

1. **Brute-force cross-check:** for every `N` from 0 to 1,000, confirm `F(N)` matches directly counting valid `x` in `0..N`.
2. **Monotonicity:** since `F` counts nonnegative valid integers, `F(N+1)≥F(N)` for all `N≥0`. (Under modulo, **remainders** need not be monotonic.)
3. **Unit step:** `F(N+1)-F(N)` is 1 if `N+1` is valid, else 0. This is a sharp oracle because each increment adds one specific integer.
4. **Range identity:** `countRange(L,R) == F(R)-F(L-1)` for `L>0`, and `F(R)` for `L=0`.
5. **Range additivity:** for `L≤M<R`, `countRange(L,R) == countRange(L,M) + countRange(M+1,R)`.
6. **Nonnegativity:** `countRange(L,R)≥0` for all `0≤L≤R`.
7. **Bound formatting:** `F("000" + N) == F(N)` after normalizing equal numeric bounds.
8. **Forbidden digit:** no number accepted by brute force contains digit 7.
9. **Leading zeros:** padded leading zeros never behave like real leading zeros.
10. **Huge bounds:** verify structural invariants (such as `0 ≤ F(N) ≤ N+1`) with `BigInteger` where brute force is infeasible.

### Practice Exercises

1. For `N=250`, trace `tight` updates along prefixes `1`, `23`, `25`, and `251`. Why can prefix `251` never reach a valid DP state?
2. Keep forbidding digit 7 and digit sum mod 3, but **remove the no-adjacent-equal-digits constraint**. Which state dimensions can be dropped? Update the code.
3. Replace digit sum divisible by 3 with **numeric value divisible by 7**. Write the correct remainder recurrence and verify small `N` against brute force.
4. Count numbers in `[L,R]` with **exactly two real 0 digits**. Explain how leading zeros and `x=0` behave under the new rule; never count padding zeros.
5. Count numbers with **non-decreasing digits** left to right. Add `prev` and require `digit≥prev` once `started=true`, testing numbers with repeated digits if allowed.
6. Given the constraint "number starts with prefix 12", design a state tracking progress matching the real prefix. Why can't `tight` alone tell whether a number starts with 12?
7. Build a three-state automaton forbidding `"13"` combined with `tight` and `started`. Verify 132 is rejected while 103 is accepted.
8. Extend states from `count` to `(count,sumOfNumbers)`, write `nextSum += 10×sum + digit×count`, and verify the sum over `[0,100]` against brute force.
9. Compare top-down memoization vs. bottom-up when `N` has 100,000 digits. Analyze stack depth, state count, and big-integer cost rather than just call counts.
10. Write an automated test suite over all `N≤10,000` comparing digit DP `F(N)` against incremental brute force, checking `0/1` increments and random ranges.
11. If only **positive** valid integers are desired, what exact change at the acceptance step excludes 0 without affecting numbers padded with leading zeros?
12. When forbidding `"202"`, explain why remembering only `prevDigit` is insufficient and an automaton or partial-suffix state is required.

**Conclusion:** digit DP **groups digit prefixes sharing identical future-relevant information**. `tight` enforces the upper bound, `started` separates padding zeros from real digits, and dimensions like remainder, `prev`, or automaton states capture domain rules. Given `F(N)` counting `[0,N]`, range queries use **`F(R)-F(L-1)`** with special handling for `L=0`. A sound digit DP solution nails state definitions, transitions, final acceptance, sufficient integer types, and thorough boundary testing.
