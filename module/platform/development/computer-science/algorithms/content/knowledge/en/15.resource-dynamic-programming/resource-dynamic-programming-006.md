# Subset Sum and State Compression with Bitsets

## 1. The Subset Sum Problem

Given an integer array `a[0..n-1]` and a target `T`, we ask: **does there exist a subset of indices** whose selected values sum to **exactly** `T`?

In the version solved in this lesson:

- `a[i]` and `T` are **nonnegative integers**.
- Each element at index `i` can be selected **at most once** (**0/1** model).
- Two elements with the same value at different positions are **two distinct elements**.
- The empty subset is allowed and has sum `0`.
- The primary output is **true/false**, not the number of ways or the maximum sum not exceeding the target. A secondary version constructs **one witness subset** if one exists.

Example:

```text
a = [3, 34, 4, 12, 5, 2]
T = 9

Pick a[2]=4 and a[4]=5 => 4+5=9.
Or pick a[0]=3, a[2]=4, a[5]=2.

Result: true.
```

With the same array and target `30`, element `34` cannot be selected because it already exceeds the target; all remaining elements sum to `26`, so the answer is **false**.

You must distinguish **0/1 Subset Sum** from **Coin Change / Unbounded Sum**, which allows using each denomination arbitrarily many times. Array length and value multiplicity matter. For example, `[4]` cannot make `8`, whereas `[4,4]` can make `8` because there are two separate elements.

### Some Common Variants

| Problem | Goal | Information to Store |
|---|---|---|
| Subset Sum 0/1 | Can **exact `T`** be achieved? | Boolean / one bit per sum |
| Counting Subset Sum | How many index subsets sum to `T`? | Number of ways (can be huge) |
| Knapsack 0/1 | Maximize value under a weight limit | Optimal value, not just true/false |
| Partition Equal Subset Sum | Can array split into two equal-sum groups? | Subset Sum with half the total sum |
| Unbounded Sum | Can `T` be reached reusing each value? | Different recurrence and scan direction |

## 2. Boolean Dynamic Programming Before Compression

Define `dp[s]`:

> After considering some prefix of elements, can **exact sum `s`** be formed by a subset of the considered elements?

For `0<=s<=T`, the base cases are:

```text
dp[0] = true
dp[s] = false for all s > 0
```

`dp[0]=true` because the **empty subset** is a valid choice. Positive sums are initially unreachable before considering any elements.

When adding an element with value `x`, any solution reaching `s` falls into one of two categories:

1. **Skip `x`:** sum `s` was already reachable beforehand.
2. **Take `x`:** sum `s-x` was reachable beforehand and `s>=x`.

Therefore:

\[
dp_{\mathrm{new}}[s]
=dp_{\mathrm{old}}[s]\lor
\bigl(s\ge x\land dp_{\mathrm{old}}[s-x]\bigr).
\]

Key point: both sides of the OR must read **states from before the current element is used**. Reading a state newly created by `x` itself accidentally permits choosing `x` multiple times.

### Why Must the Loop Run from Larger Sums Down to Smaller Sums?

A one-dimensional boolean array can be updated in place:

```java
// Illustrative code when x > 0.
for (int sum = target; sum >= x; sum--) {
    dp[sum] |= dp[sum - x];
}
```

Because `sum-x<sum` and we scan **descending**, `dp[sum-x]` still holds its **old** value during element `x`'s pass. Thus each element is used at most once.

Scanning ascending can fail:

```text
a = [3], T = 6

Initially only dp[0]=true.

If scanning ascending:
  sum=3: dp[3] |= dp[0] => true
  sum=6: dp[6] |= dp[3] => true (dp[3] was just created)

Buggy algorithm turns one 3 into two 3s.

If scanning descending:
  sum=6: dp[3] is still false, dp[6] stays false
  sum=3: dp[0] is true, dp[3] becomes true

Correct answer for a=[3], T=6 is false.
```

In **0/1** problems, scan **descending**; in many **unbounded** problems, scan **ascending** to allow reusing the same element. Scan direction must follow **state semantics**, not habit.

### Tracking Reachable Sums

With `a=[3,5,2]`, `T=8`:

| Processed | Reachable sums in `0..8` |
|---|---|
| No elements | `{0}` |
| Add `3` | `{0,3}` |
| Add `5` | `{0,3,5,8}` |
| Add `2` | `{0,2,3,5,7,8}` |

In the last pass, sum `10=3+5+2` is mathematically reachable too, but need not be stored when only target `T=8` is asked.

## 3. A Bitset Represents a Set of Sums Using Bits

Instead of storing `T+1` booleans, we use a **bit sequence** `B`:

\[
bit(B,s)=1 \iff \text{exact sum }s\text{ is reachable}.
\]

- Bit `0` represents sum `0`.
- Bit `1` represents sum `1`.
- ...
- Bit `T` represents sum `T`.

Initially only bit `0` is set:

```text
B = ...00000001
```

When adding a nonnegative element `x`, every old sum `s` produces a new sum `s+x` if `x` is taken. **Left-shifting the bitset by `x` bits** transforms sum set `R` into `R+x`. OR-ing with the old bitset represents skipping the element.

Formula:

\[
B_{\mathrm{new}}=B_{\mathrm{old}}\;|\;(B_{\mathrm{old}}\ll x).
\]

If we only care about sums `0..T`, after each step we **mask off bits beyond this range**:

\[
B_{\mathrm{new}}
=(B_{\mathrm{old}}\;|\;(B_{\mathrm{old}}\ll x))
\;\&\;(2^{T+1}-1).
\]

This is **DP state compression**, not compressing input values. Every bit remains an independent logical state, yet many states update simultaneously in **machine-word** operations.

### Left-Shift Example

Suppose previously reachable sums are `R={0,3,5}` and we process `x=2`:

```text
R_old        = {0,3,5}
R_old + 2    = {2,5,7}
R_new        = {0,2,3,5,7}
```

Bits `0,2,3,5,7` are all set after the OR. Bit `5` can be formed in multiple ways, yet the bitset stores only **existence**, not the count of ways.

### Why Is Truncating Sums Larger Than Target Safe?

When all remaining elements are **nonnegative**, an intermediate sum `s>T` can never drop back to exact `T` by adding more elements. Therefore we do not need to keep bits `s>T`.

This is a critical assumption. For example, `a=[10,-7]` and `T=3` has solution `10+(-7)=3`; truncating sum `10` after the first step would lose the solution. **The implementation here accepts only nonnegative values**, rather than silently mishandling negatives with invalid bit truncation.

## 4. Zeroes and Duplicate Elements

Edge cases that frequently expose logic bugs:

- `a=[]`, `T=0`: **true** (empty subset).
- `a=[]`, `T=1`: **false**.
- `a=[4]`, `T=8`: **false** (cannot reuse the sole element).
- `a=[4,4]`, `T=8`: **true** (two distinct indices).
- `a=[0,0,5]`, `T=0`: **true**.
- `a=[0,0,5]`, `T=5`: **true**.

For `x=0`, shifting leaves the reachable-sum set unchanged:

\[
B\;|\;(B\ll 0)=B.
\]

Hence **`0` elements can be skipped when only asking true/false**. However, in **counting index subsets**, two `0`s multiply the ways to make `5` to `4`: pick `5` and independently take or skip each `0`. Never skip `0`s when **counting ways**.

Similarly, never deduplicate equal-valued elements from the array: each **occurrence** can be selected independently. Merging two `4`s into one would break `[4,4]`, `T=8`.

## 5. Using `long[]` to Pack 64 States per Word

The formula `B | (B << x)` is concise, yet **Java 17's `java.util.BitSet` has no whole-bitset `<<` shift operator**. A single `long` holds only 64 bits, insufficient when `T>=64`.

There are two implementation paths:

- Use `BigInteger`, with `shiftLeft` and `or`, then mask off bits beyond target.
- Use a `long[]` array. Each word holds **64 bits**, making word-level shifting explicit and avoiding big-integer allocations per pass.

This lesson illustrates the second approach. For a sum `s`:

```text
wordIndex = s / 64
bitIndex  = s % 64

Bit to test:
  (words[wordIndex] & (1L << bitIndex)) != 0
```

Key milestones:

| Sum | Machine word index | Bit offset in word |
|---:|---:|---:|
| 0 | 0 | 0 |
| 63 | 0 | 63 |
| 64 | 1 | 0 |
| 65 | 1 | 1 |
| 127 | 1 | 63 |
| 128 | 2 | 0 |

### 5.1. Left-Shifting Across 64-Bit Word Boundaries

For an element `x>0`:

```text
wordShift = x / 64
bitShift  = x % 64
src = dest - wordShift
```

Destination word `dest` receives the main portion:

```java
long shifted = words[src] << bitShift;
```

If `bitShift>0` and `src>0`, it must also pull **high bits from the preceding word**:

```java
shifted |= words[src - 1] >>> (64 - bitShift);
```

You must use `>>>` (**unsigned** right shift) rather than `>>`, because a `long` word may have bit `63` set and look negative as a signed integer. Yet we are manipulating **raw bits**, not signed arithmetic values.

**Java warning:** shift distances on `long` use only the low 6 bits. Thus `x >>> 64` acts like `x >>> 0`, not a mathematical 64-bit shift. Pull the carry portion only when **`bitShift != 0`** to avoid this bug.

### 5.2. Update from High Words Down to Low Words

When shifting the bitset **in place**, source bits must come from the bitset before `x` was processed. Since `x>0`, every source sum is smaller than its target sum. Scanning `dest` **from high index down to low index** guarantees source words have not yet been modified.

If `wordShift=0`, source and destination can be the **same word**. The implementation still reads the old value of that word **before OR-ing into that destination word**, so the current element is never reused within the same pass.

Scanning low to high lets a newly set bit in a lower word act as a source for a higher word in the same pass, turning 0/1 into unbounded reuse.

### 5.3. Masking Excess Bits in the Last Word

We need `T+1` bits, so the number of words is:

\[
W=\left\lceil\frac{T+1}{64}\right\rceil.
\]

When `T` does not land on bit `63` of a word, clear bits strictly above `T` in the last word:

```java
int keepBits = (target & 63) + 1;  // 1..64
if (keepBits < 64) {
    words[words.length - 1] &= (1L << keepBits) - 1L;
}
```

When `keepBits=64`, the entire word is valid: **no mask is needed**. Writing `1L << 64` in Java would shift by `0`, yielding the wrong mask.

A word with bit `63` set prints as a negative number, yet `& (1L << offset)` still tests bits accurately. **Never test a bit by checking `words[word]>0`.**

## 6. Java 17+: Three Approaches, One Contract

The complete program below provides:

1. `canMakeSumBoolean(a,T)` — descending boolean DP.
2. `canMakeSumPacked(a,T)` — `long[]` bitset packing 64 sums per word.
3. `findSubsetIndices(a,T)` — stores predecessor info to build **one set of original indices** summing to `T`.

The reconstruction method returns `Optional<List<Integer>>`: if no solution exists, it returns `Optional.empty()`; if target is `0`, it returns **a valid empty list** wrapped in `Optional.of`. These two cases mean very different things.

All three methods reject `null` arrays, negative values, and negative targets. To prevent `target+1` overflow in direct array allocations, this version also rejects `target=Integer.MAX_VALUE`. Inputs exceeding available RAM can still run out of memory despite valid parameters.

Save with exact filename **`SubsetSumBitsetDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class SubsetSumBitsetDemo {
    private SubsetSumBitsetDemo() {
    }

    private static void validate(int[] values, int target) {
        Objects.requireNonNull(values, "values");
        if (target < 0 || target == Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "target must be in 0..Integer.MAX_VALUE-1"
            );
        }
        for (int value : values) {
            if (value < 0) {
                throw new IllegalArgumentException(
                    "negative values are unsupported"
                );
            }
        }
    }

    // O(n*T) time, O(T) memory.
    public static boolean canMakeSumBoolean(int[] values, int target) {
        validate(values, target);
        boolean[] dp = new boolean[target + 1];
        dp[0] = true;

        for (int x : values) {
            if (x == 0 || x > target) {
                continue;
            }
            for (int sum = target; sum >= x; sum--) {
                dp[sum] |= dp[sum - x];
            }
        }
        return dp[target];
    }

    // Pack 64 states into each long.
    // Scan words descending so the current element is not used twice.
    public static boolean canMakeSumPacked(int[] values, int target) {
        validate(values, target);
        int wordCount = (target >>> 6) + 1;
        long[] words = new long[wordCount];
        words[0] = 1L; // Sum 0 is always reachable.

        for (int x : values) {
            if (x == 0 || x > target) {
                continue;
            }

            int wordShift = x >>> 6;
            int bitShift = x & 63;

            for (int dest = wordCount - 1; dest >= 0; dest--) {
                int src = dest - wordShift;
                if (src < 0) {
                    continue;
                }

                long shifted = words[src] << bitShift;
                if (bitShift != 0 && src > 0) {
                    shifted |= words[src - 1]
                        >>> (64 - bitShift);
                }
                words[dest] |= shifted;
            }

            int keepBits = (target & 63) + 1;
            if (keepBits < 64) {
                words[wordCount - 1] &= (1L << keepBits) - 1L;
            }
        }

        int word = target >>> 6;
        int offset = target & 63;
        return (words[word] & (1L << offset)) != 0L;
    }

    // Return a set of ORIGINAL INDICES (0-based), no repeated indices.
    // Optional.empty(): unreachable. Optional.of([]): valid sum 0.
    public static Optional<List<Integer>> findSubsetIndices(
            int[] values, int target) {
        validate(values, target);
        boolean[] reachable = new boolean[target + 1];
        int[] previousSum = new int[target + 1];
        int[] pickedIndex = new int[target + 1];
        Arrays.fill(pickedIndex, -1);
        reachable[0] = true;

        for (int index = 0; index < values.length; index++) {
            int x = values[index];
            if (x == 0 || x > target) {
                continue;
            }

            for (int sum = target; sum >= x; sum--) {
                if (!reachable[sum] && reachable[sum - x]) {
                    reachable[sum] = true;
                    previousSum[sum] = sum - x;
                    pickedIndex[sum] = index;
                }
            }
        }

        if (!reachable[target]) {
            return Optional.empty();
        }

        List<Integer> result = new ArrayList<>();
        for (int sum = target; sum > 0; sum = previousSum[sum]) {
            result.add(pickedIndex[sum]);
        }
        Collections.reverse(result);
        return Optional.of(result);
    }

    public static void main(String[] args) {
        int[] sample = {3, 34, 4, 12, 5, 2};

        System.out.println("Sample target 9 (boolean): "
            + canMakeSumBoolean(sample, 9));
        System.out.println("Sample target 9 (packed): "
            + canMakeSumPacked(sample, 9));
        System.out.println("Sample target 30 (packed): "
            + canMakeSumPacked(sample, 30));

        List<Integer> indices =
            findSubsetIndices(sample, 9).orElseThrow();
        List<Integer> chosen = new ArrayList<>();
        for (int index : indices) {
            chosen.add(sample[index]);
        }
        System.out.println("Witness indices target 9: " + indices);
        System.out.println("Witness values target 9: " + chosen);

        System.out.println("Single 4 target 8: "
            + canMakeSumPacked(new int[] {4}, 8));
        System.out.println("Two 4s target 8: "
            + canMakeSumPacked(new int[] {4, 4}, 8));
        System.out.println("Zeros target 0: "
            + canMakeSumPacked(new int[] {0, 0, 5}, 0));
        System.out.println("Zeros target 5: "
            + canMakeSumPacked(new int[] {0, 0, 5}, 5));
        System.out.println("Empty target 0: "
            + canMakeSumPacked(new int[0], 0));
        System.out.println("Empty target 1: "
            + canMakeSumPacked(new int[0], 1));

        System.out.println("Cross 64 bits: "
            + canMakeSumPacked(new int[] {63, 1}, 64));
        System.out.println("Cross word carry: "
            + canMakeSumPacked(new int[] {63, 2}, 65));
        System.out.println("Near signed bit: "
            + canMakeSumPacked(new int[] {63}, 63));
        System.out.println("Two whole words: "
            + canMakeSumPacked(new int[] {64, 64}, 128));
        System.out.println("Oversized value ignored: "
            + canMakeSumPacked(new int[] {1, 1_000_000}, 1));

        boolean rejected = false;
        try {
            canMakeSumPacked(new int[] {-1, 2}, 1);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Negative rejected: " + rejected);
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 SubsetSumBitsetDemo.java
java SubsetSumBitsetDemo
```

Expected output:

```text
Sample target 9 (boolean): true
Sample target 9 (packed): true
Sample target 30 (packed): false
Witness indices target 9: [2, 4]
Witness values target 9: [4, 5]
Single 4 target 8: false
Two 4s target 8: true
Zeros target 0: true
Zeros target 5: true
Empty target 0: true
Empty target 1: false
Cross 64 bits: true
Cross word carry: true
Near signed bit: true
Two whole words: true
Oversized value ignored: true
Negative rejected: true
```

### Meaning of the Output

- `[3,34,4,12,5,2]` reaches sum `9` via two elements at indices `2` and `4`, values `4` and `5`. Target `30` is unreachable.
- A single `4` cannot be used twice; two copies of `4` at separate indices can both be chosen.
- `0` values do not affect **feasibility**. The empty subset makes sum `0` even on an empty input.
- Cases `63`, `64`, `65`, `128` thoroughly test 64-bit word boundaries and sign-bit handling.
- `findSubsetIndices` returns one witness without promising uniqueness or fewest elements. It tracks parents separately from the packed bitset.

### Why Does Reconstruction Need Parent Tracking?

When a sum `sum` first becomes reachable from old sum `sum-x`, the function records element index `index` and predecessor sum. Descending iteration guarantees `sum-x` was not created by `index` itself in the same pass. Afterward, the parent links of `sum` are never overwritten, so backtracking never repeats an element.

Example:

```text
sum=9: pickedIndex=4 (value 5), previousSum=4
sum=4: pickedIndex=2 (value 4), previousSum=0
sum=0: stop

Indices after reversing: [2,4].
Sum of values: 4+5=9.
```

The final bitset only tells you **bit `9` is on**, not **which subset** turned it on. If a concrete subset is needed, you must store parents or per-stage info.

## 7. Proof of Correctness

Let `R_i` be the set of sums formable by a subset of the **first `i` elements**. With no elements considered:

\[
R_0=\{0\}.
\]

Suppose we consider element `x=a[i-1]`. Every subset falls into one of two cases:

- Skip `x`: its sum already belongs to `R_{i-1}`.
- Take `x` once: removing `x` leaves a subset of the first `i-1` elements with some sum `s` in `R_{i-1}`; the new sum is `s+x`.

Conversely, every sum in either set comes from a valid subset. Thus:

\[
R_i=R_{i-1}\cup\{s+x:s\in R_{i-1}\}.
\]

By induction, this relation holds after every step. Boolean DP represents the union via **OR** on each `dp[s]`; the bitset represents the union via **OR after left-shifting by `x`**. Since both express the same set relation, they yield identical answers.

### Why Are In-Place Updates Correct?

In boolean DP, sums are processed from **high to low**. With `x>0`, source index `s-x` is smaller than destination `s`, so the source has not changed in the current pass. In the packed bitset, we scan **from high words down to low words** because every source bit lies at a strictly lower position than its destination bit; when source and destination lie in the same word, we read the old word before OR-ing. Hence no newly set bit ever acts as a predecessor for the element currently being processed.

If `x=0`, the reachable-sum set does not change, so skipping it is valid. If `x>T`, since all other values are nonnegative, no subset containing `x` can sum to `T`; skipping it is also safe.

Truncating sums `>T` is valid in the nonnegative version because adding nonnegative numbers never decreases a sum. Finally, bit `T` is set **if and only if** a subset sums exactly to target.

## 8. Complexity: Faster via Machine-Word Operations

Let `n` be the element count, `T` be the target, and `W=ceil((T+1)/64)` be the number of `long` words required.

| Approach | Time | Auxiliary Space |
|---|---|---|
| Try all subsets via bitmask scan | `O(n 2^n)` if re-summing each subset; generation can be `O(2^n)` | Depends on generation |
| 1D boolean DP | `O(nT)` | `O(T)` booleans |
| Packed `long[]` bitset | `O(nW)` machine-word ops | `O(W)` `long` words |
| DP with parent arrays for witness | `O(nT)` | `O(T)` |
| Meet-in-the-middle | Roughly `O(n 2^{n/2})` depending on impl | Roughly `O(2^{n/2})` |

The packed version in our program scans all `W` words for each positive `x<=T`, so `O(nW)` is a clear bound in the **64-bit word computation model**. Each shift/OR on a `long` updates many boolean states at once, typically saving substantial time and memory over per-sum loops.

Nevertheless, this remains a **pseudo-polynomial** algorithm: runtime depends on the **numeric value `T`**, not just the `log₂T` bits encoding the target in the input. When `T` is huge, even dividing by 64 leaves a state table exceeding RAM.

For `T=1,000,000,000`, roughly `15.6` million `long` words are needed, over `125` MB for raw bitset data alone. Never call this approach "lightweight" when targets are gigantic.

### How to Choose an Algorithm?

- **Small or moderate `T`, large `n`:** simple boolean DP; bitset is usually faster under repeated updates.
- **Small `n` (e.g., a few dozen), huge `T`:** consider **meet-in-the-middle**, splitting the array in half, listing half-sums, and matching pairs summing to `T`.
- **Very few reachable sums:** `HashSet<Long>` can track reached sums, though state count can still grow exponentially.
- **Many queries on the same array:** build the bitset up to the largest queried target and read individual bits instead of re-running DP per query.
- **Need a witness index subset or way counts:** a 0/1 bitset alone is insufficient; store extra metadata or change DP formulations.

Never conclude `O(nT/64)` is polynomial in input representation length: `T` can still be exponential in its bit count.

## 9. Critical Traps When Extending

### 9.1. Negative Numbers

Truncating sums above target is valid only when all values are nonnegative. With `[10,-7]` and `T=3`, sum `10` must be retained so `-7` brings it down to `3`. Supporting negatives requires another model: e.g., storing a range `[minPossible, maxPossible]` with an **offset**, shifting in both directions and managing bounds. The range can grow very large; never replace `x` with `abs(x)`.

### 9.2. Counting Subsets

With `[0,0,5]` and target `5`, there are **4** index subsets because the two `0`s can be independently taken or skipped. A bitset only stores **true**. When counts are needed, use a counting DP (with a wide numeric type, often `BigInteger`), rather than counting set bits.

### 9.3. Partition Equal Subset Sum

With nonnegative numbers summing to `S`, if `S` is odd then two equal-sum groups are impossible; if `S` is even, solve Subset Sum for `T=S/2`. For instance, `[1,5,11,5]` sums to `22`; picking `11` as one group leaves `1+5+5` as the other.

### 9.4. Maximum Sum Not Exceeding a Limit

If asked for the **maximum sum at most `T`**, bit `T` need not be set. You must find the **highest set bit at position `s<=T`**. That is a different objective from **exact `T`**, even though both can use a bitset.

### 9.5. Weighted or Profit Variants

Each bit only tells whether sum `s` is reachable. It **does not store maximum reward**, fewest elements, or number of ways. When those quantities are needed, redefine the DP for the new objective. You cannot replace a `maxScore[s]` array with a boolean bitset and retain optimal scores.

### 9.6. `BitSet` vs. `BigInteger` in Java

`java.util.BitSet` provides `get`, `set`, and `or`, but lacks a whole-bitset `<<` operator in Java 17. `BigInteger.ONE` is a bitset with only bit `0` set; `bits.or(bits.shiftLeft(x))` expresses the recurrence, though bits above target must be masked off and object allocation overhead considered. Using `long[]` exposes word-boundary carries and descending scans clearly to preserve 0/1 semantics.

## 10. Common Bugs

| Bug | Consequence | Fix |
|---|---|---|
| Forgetting `dp[0]=true` | Positive sums never become reachable | Initialize empty subset |
| Scanning `sum` ascending in 0/1 | Reuses one element multiple times | Scan sum **descending** |
| Scanning `long[]` low-to-high in place | Newly set bits act as sources in the same pass | Scan from **high to low** |
| Using a single `long` when `T>=64` | Drops sums beyond bit 63 | Use a `long[]` array |
| Forgetting `words[src-1] >>> (...)` | Wrong shifts across word boundaries | Include carry bits |
| Shifting `>>>64` when `bitShift=0` | Java executes `>>>0` instead | Check `bitShift!=0` |
| Using `>>` instead of `>>>` | Unwanted sign-bit propagation | Use unsigned right shift |
| Checking `words[word] > 0` | Fails when highest bit is set (`long` negative) | Test with `&` bitmask |
| Forgetting to mask bits `>T` | Retains excess state and risks bound bugs | Mask final word |
| Removing duplicate elements | Wrong since distinct indices can both be picked | Keep all occurrences |
| Skipping `0`s when **counting ways** | Wrong way counts | Skip `0`s only for **existence** |
| Allowing negatives while masking at `T` | Can discard needed intermediate sums | Change representation or reject |
| Returning final bitset when subset is required | Cannot tell which indices were picked | Track parents or staged layers |
| Forgetting `target+1` can overflow `int` | Allocation failure | Validate input domain |
| Assuming `O(nT/64)` is polynomial in bits of `T` | Misjudges complexity | Remember pseudo-polynomial growth |

## 11. Differential Testing

For short arrays (e.g., `n<=20`), you can test independently by brute-forcing all `2^n` index subsets:

```text
for each mask from 0 to 2^n-1:
    sum = 0
    for i from 0 to n-1:
        if bit i of mask is set:
            sum += a[i]
    if sum == T:
        conclude solution exists
```

Verify **all three methods** of the program:

1. Boolean DP and packed bitset must return identical `true/false`.
2. Results must match brute force.
3. When reconstruction returns indices, indices must be valid, distinct, and sum to exactly `T`.
4. For `T=0`, witness may be a valid empty list.
5. For unreachable `T>0`, witness must return `Optional.empty()`.

Be sure to test **`T=0`**, empty arrays, all-`0` arrays, ensuring single elements are not reused, duplicate values, values exceeding target, rejected negative values, and milestones `63`, `64`, `65`, `127`, `128`. The 64-bit boundaries expose shift, sign-bit, and carry bugs that small targets miss.

Randomized testing with duplicate elements helps catch implementation bugs; however, the **sum-set invariant `R_i` and the proof of reading old states under descending updates** establish correctness for all valid inputs.

## 12. Practice Exercises

**Exercise 1 — Tracking sums.** With `a=[3,5,2]` and `T=8`, list the reachable sums after each pass.

*Answer:* `{0}` → `{0,3}` → `{0,3,5,8}` → `{0,2,3,5,7,8}` after truncating at `8`.

**Exercise 2 — Element reuse bug.** Why must `a=[4]`, `T=8` return `false`, while `a=[4,4]`, `T=8` returns `true`?

*Answer:* 0/1 allows each **index** to be used once. The first array has one index; the second has two separate indices of value `4`.

**Exercise 3 — Bit shift.** If `R={0,2,5}` and we add element `3`, what is the new sum set?

*Answer:* `R+3={3,5,8}`, so `R_{\mathrm{new}}={0,2,3,5,8}` before target truncation.

**Exercise 4 — Zeroes and counts.** Given `a=[0,0,5]`, `T=5`, what is the decision result? How many index subsets sum to `5`?

*Answer:* `true`; there are **4** distinct subsets because each of the two `0`s can be independently chosen or skipped.

**Exercise 5 — 64-bit boundary.** Which `long` word and bit (0-based) store sum `65`? With `a=[63,2]`, is it reachable?

*Answer:* Word `1`, bit `1`; yes, since `63+2=65`.

**Exercise 6 — Negative numbers.** With `a=[10,-7]`, `T=3`, why can't we discard sum `10` after the first pass?

*Answer:* Adding `-7` brings sum `10` down to `3`. This is a limitation of models storing only sums `0..T` for nonnegative numbers.

**Exercise 7 — Equal partition.** Prove `[1,5,11,5]` can split into two equal-sum groups; find an index subset summing to `11`.

*Answer:* Total sum is `22`; selecting index `2` (value `11`) leaves `1,5,5`, which also sum to `11`.

**Exercise 8 — Algorithm selection.** If `n` is small while `T` is around `10^12`, why might a packed bitset still be unsuitable?

*Hint:* Word count still scales with `T/64`, blowing up RAM; consider meet-in-the-middle on the two halves of indices.

**Exercise 9 — Reconstruction.** With `a=[3,34,4,12,5,2]`, check whether index subset `[2,4]` is valid for `T=9`. Explain the difference between `Optional.empty()` and `Optional.of(emptyList())`.

*Answer:* `a[2]+a[4]=4+5=9`. Empty `Optional` reports **no solution**; an empty list inside `Optional` reports a **valid empty subset** when target is `0`.

## Takeaways

**0/1 Subset Sum** asks whether a subset of indices, **each element at most once**, sums to the exact target. Boolean DP initializes `dp[0]=true` and scans sums **descending** as each new element is processed.

A **bitset** encodes `dp[s]` in bit `s`. For nonnegative `x`, update `B_new = B_old | (B_old << x)` and mask bits `>T`. In Java 17, `long[]` packs 64 states per word; in-place updates must **scan from high words to low words**, merge carries via `>>>`, and handle `63/64` boundaries carefully. Word-level runtime is roughly `O(n ceil((T+1)/64))` with `O(ceil((T+1)/64))` `long` words of space.

Before applying it, confirm **0/1 vs. unbounded**, **nonnegative inputs**, **whether way-counting or witness reconstruction is needed**, and **whether target fits in bitset memory**. State compression is a powerful representation optimization, yet it must still uphold the DP invariant.
