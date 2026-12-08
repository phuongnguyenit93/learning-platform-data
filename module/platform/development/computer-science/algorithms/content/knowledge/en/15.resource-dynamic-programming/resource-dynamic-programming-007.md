# Set Partitioning by Sum or Difference

## 1. What Is the Set Partitioning Problem?

Given n elements **distinguished by index**, where each element i has a nonnegative integer value a[i]. We want to split the elements into **two disjoint groups A and B whose union is the entire original index set**: every element appears in exactly one group, even when multiple elements share equal values.

Let:

~~~text
S    = a[0] + a[1] + ... + a[n-1]
sumA = sum of element values in group A
sumB = sum of element values in group B

sumA + sumB = S
difference  = |sumA - sumB|
~~~

Common questions in **resource-based dynamic programming** include:

1. **Equal partition:** can the elements be split into two groups of equal sum?
2. **Minimum-difference partition:** how should we split so |sumA-sumB| is minimized?
3. **Given difference:** how many partitions achieve an exact difference D?
4. **Solution reconstruction:** output the **element indices belonging to each group**, not just the optimal scalar value.
5. **Counting solutions:** distinguish **labeled** groups A/B from **unlabeled** groups, and count by index sets rather than colliding sums.

Example a=[1,6,11,5], S=23:

- Group A={11} has sum 11, B={1,6,5} has sum 12.
- Difference = |11-12|=1, the smallest possible since total S is odd.
- Another choice is A={6,5} and B={1,11}; these two ways of forming the lighter group are **two distinct index sets** with the same sum 11.

Asking simply "does a subset with sum t exist?" is **subset sum**. Partitioning relates directly to subset sum because choosing one group uniquely determines the other as its **complement**.

**Lesson scope:** DP formulas indexing 0..S assume every a[i] ≥ 0. With negative elements, subset sums can be negative and require a different state representation (see the end). Weights/sums must also use a sufficiently wide numeric type.

## 2. Algebraic Transformation: From Two Groups to One Target Sum

If group A has sum s, group B is its complement so sumB=S-s. Therefore:

~~~text
difference = |s - (S-s)| = |S - 2s|
~~~

The two-group problem reduces to picking **one subset** with sum s such that |S-2s| meets the goal. This is the single most important algebraic step.

### Equal Partition

If sumA=sumB, both must equal S/2:

~~~text
sumA = sumB
    <=> S is even and there exists a subset with sum S/2
~~~

Therefore:

- If S is **odd**, return false immediately; no DP is needed.
- If S is **even**, run subset sum with target=S/2 to check feasibility.
- If a subset summing to S/2 exists, its complement automatically sums to S/2 as well.

Example: a=[1,5,11,5] has S=22. Subset {11} sums to 11, and its complement {1,5,5} also sums to 11, so it **can be partitioned equally**. With [1,2,3,5], S=11 is odd, so equal partitioning is **impossible**.

**Evenness is necessary, not sufficient.** Array [2,2,2] has even sum 6 yet has no subset summing to 3, so it cannot be partitioned equally. Never see an even S and assume a solution exists.

### Minimum Difference

Between the two groups, call the lighter group A, so s=sumA≤S/2. Then:

~~~text
difference = S - 2s        (with s <= floor(S/2))
~~~

To minimize difference, we need the **largest reachable sum s** such that s≤floor(S/2). Thus:

1. Set capacity=floor(S/2).
2. Find all reachable sums s from 0 to capacity.
3. Let best=max{reachable s | s≤capacity}.
4. Answer minDifference=S-2×best.

When S is odd, the smallest arithmetically possible difference is at least 1; when S is even, difference 0 is achievable if and only if target S/2 is reachable. Still, item value constraints may force the answer above the parity floor.

### Exact Difference D

If |sumA-sumB|=D is required with D≥0 and sumA+sumB=S, the lighter group's sum is:

~~~text
smallerSum = (S-D) / 2
largerSum  = (S+D) / 2
~~~

Necessary conditions:

- 0≤D≤S (when all a[i]≥0).
- S-D is even, meaning S and D have the same parity.
- A subset with sum (S-D)/2 exists.

If the bound or parity fails, the count is 0. Even when arithmetic checks pass, DP is still needed to determine whether the specific elements can form that sum.

## 3. Subset Sum DP: Feasibility

Define:

~~~text
can[i][s] = true if some elements among the first i elements
            can be chosen to sum to exact s
~~~

Since a[i] are nonnegative, s only needs to span 0 to target (or capacity). When target is small enough to allocate, this is a boolean table of size (n+1)×(target+1).

**Base cases:**

~~~text
can[0][0] = true
can[0][s>0] = false
can[i][0] = true  (because taking zero elements is allowed)
~~~

For new element x=a[i-1], a subset summing to s either **skips x** or **takes x**:

~~~text
can[i][s] =
    can[i-1][s]
    OR (s>=x AND can[i-1][s-x])
~~~

Both branches read row i-1: each element is decided **once**, matching **0/1** partitioning. Never read `can[i][s-x]` in the take branch, as that would allow reusing x multiple times.

Example a=[1,5,11,5], target=11:

- After 1: sums 0 and 1.
- After the first 5: sums 0,1,5,6.
- After 11: sum 11 appears, so `can[3][11]=true`.
- The remaining 5 preserves previously reached sums; `can[4][11]=true`, so equal partition returns true.

**Complexity:** O(n×target) states/updates, O(n×target) memory if keeping the full table. If only a boolean answer is needed without reconstruction, it compresses to 1D in O(target) space.

### Why Don't We Need Sums Greater Than S/2?

In partitioning, if a subset has sum s>S/2, its **complement** has sum S-s<S/2, giving the same two-group difference. Thus minimizing difference only requires scanning sums on one side, s≤floor(S/2).

When **counting partitions** with difference D, any sum below (S-D)/2 or above (S+D)/2 cannot yield difference D; we only need to count subsets reaching the corresponding target sum rather than tabulating the entire range once D is known.

## 4. Compressing 2D DP to 1D and Loop Direction

Since `can[i][s]` depends only on `can[i-1][s]` and `can[i-1][s-x]`, we can use a single boolean array `reachable[s]`:

~~~text
reachable[0] = true
reachable[1..target] = false

for each x in a:
    for s from target down to x:
        reachable[s] = reachable[s] OR reachable[s-x]
~~~

The **descending s** loop is crucial for correctness. When processing x, `reachable[s-x]` must reflect results **before taking x**, preventing repeated use of x in the same pass.

### Counterexample When Scanning Ascending

Suppose there is one element x=3 and target=6. Initially reachable[0]=true, all others false.

- **Ascending** at s=3: `reachable[3]` becomes true from `reachable[0]`.
- Then at s=6: `reachable[6]` reads `reachable[3]` just updated by **the same x=3**, turning true.
- The buggy program claims a single 3 can form sum 6.

With **descending** scan, when visiting s=6, `reachable[3]` is still false from the previous layer; the true result is that sum 6 is unreachable.

**Rule of thumb:** **0/1** problems scan capacity **descending** for in-place updates; an **unbounded** variant allowing reuse may scan ascending, which is a different problem.

For element x=0, the take branch creates no new sums: `reachable[s] OR reachable[s]` equals `reachable[s]`. Thus `0` elements **do not change feasibility**, though they **greatly affect way counts** (see counting section). In boolean DP, no special handling is needed as long as loop bounds work cleanly.

### 1D Invariant

After processing the first i elements, `reachable[s]` is true if and only if a subset of those elements sums to s. Initially only sum 0 is reachable. Adding x keeps old sums via skipping and produces s from old s-x via taking. Descending updates preserve prior-layer data, maintaining the invariant.

If only asking **whether equal partition is possible**, check parity of S first, run `reachable` up to target=S/2, and return `reachable[target]`.

## 5. Finding Minimum Difference and Reconstructing Both Groups

For optimization, boolean DP tells us which sums are **reachable**. After computing `reachable[0..floor(S/2)]`, scan s down from floor(S/2) to 0 and take the first true entry. That s is the closest reachable sum to half the total, minimizing difference.

Example:

~~~text
a = [1, 6, 11, 5]
S = 23
capacity = floor(23/2) = 11

Sum 11 is reachable:
    {11} or {6,5}

best = 11
minimum difference = 23 - 2*11 = 1
~~~

To output **the exact chosen elements**, keep the full `can[i][s]` table and backtrack from (i=n, s=best):

1. If `can[i-1][s]` is still true, **skip** element i-1 and move to (i-1,s). This rule chooses skipping when multiple plans reach s.
2. If `can[i-1][s]` is false, element i-1 **must be taken** along the chosen path. Verify x≤s and `can[i-1][s-x]` is true, record index i-1, and move to (i-1,s-x).
3. Repeat down to i=0. At that point s must be 0; reverse the recorded list if collected back-to-front.
4. Unselected indices belong to the other group. Recompute each group's sum and verify the difference.

With `[1,6,11,5]` and the tie-breaking policy **skip higher-indexed elements when possible**, traceback places **index [2]** (value 11) into the smaller group and **[0,1,3]** (values 1,6,5) into the other. Their sums are 11 and 12.

**Why can't we reconstruct directly from the final 1D boolean array?** Compression discards the `can[i][s]` history for each prefix. An unversioned parent pointer can be overwritten in later passes, leading to element reuse or an inconsistent path. To reconstruct, keep the 2D table, record per-layer decisions/parents, recompute from checkpoints, or use a specialized proven reconstruction method.

When only the minimum difference is asked, 1D suffices. When **two concrete groups** are required, plan the reconstruction strategy before compressing memory.

## 6. Counting Partitions with Difference D

For counting, boolean `reachable` tells only **whether** a sum is reachable, not how many subsets make sum t. We need a counting DP:

~~~text
ways[s] = number of index subsets chosen from processed elements
          whose values sum to exact s

ways[0] = 1
ways[s>0] = 0
~~~

When adding an element x≥0:

~~~text
for s from target down to x:
    ways[s] = ways[s] + ways[s-x]
~~~

Again, scan s **descending** so each element is used at most once. The **skip x** and **take x** groups are disjoint because they differ on whether **x's index** is included.

Given total S and difference D≥0:

~~~text
if D > S or (S-D) is odd:
    answer = 0
else:
    target = (S-D)/2
    countSubsetWays(target)
~~~

Yet there is one crucial step left: **are the two groups labeled or unlabeled?**

### Counting Unlabeled Two-Group Partitions

In the common interpretation of "partition into two groups" **without distinguishing names** A and B, `{X,Y}` equals `{Y,X}`. When D>0, one group has strictly smaller sum than the other, so **every partition has a unique lighter group**. Hence the number of subsets with sum `target=(S-D)/2` equals the number of **unlabeled** partitions with difference D.

When D=0, every subset summing to S/2 has a complement **also summing to S/2**. If n>0, those two index sets are distinct yet form the **same unlabeled partition**. Therefore:

~~~text
D > 0:
    unorderedPartitions = ways[(S-D)/2]

D = 0, n > 0:
    unorderedPartitions = ways[S/2] / 2

D = 0, n = 0:
    unorderedPartitions = 1
~~~

When n=0, the empty set's complement is itself, so there is only one partition (empty, empty); **do not divide 1 by 2**. `ways[S/2]` is always even when n>0 and D=0, because taking complements pairs subsets into distinct pairs.

If the problem defines **labeled groups A and B** (swapping A and B counts as a different way), count accordingly. For D=0 and n>0, do not divide by 2; for D>0, each unlabeled partition corresponds to **two** labeled assignments. Never divide by 2 if the problem counts ways to **assign elements into labeled groups A/B**.

### Equal-Value Elements Remain Distinct Objects

Example a=[1,1,2,2], total S=6. To achieve D=0, one group must sum to 3, meaning picking **one of the two indices holding 1** and **one of the two indices holding 2**: `2×2=4` index subsets.

- Number of subsets summing to 3 = **4**.
- Number of **unlabeled** two-group partitions = 4/2 = **2**.

For D=2, the lighter group must sum to (6-2)/2=2. There are three index choices: take either of the two elements with value 2 (two ways), or take both elements with value 1 (one way). Thus there are **3 unlabeled partitions** with difference 2.

### Zero-Valued Elements and Way Counts

When processing x=0, the update is:

~~~text
ways[s] = ways[s] + ways[s] = 2 * ways[s]
~~~

This is **not a double-counting bug** when elements are distinguished by index: placing a 0 in group A vs. group B leaves sums unchanged yet produces a different index partition.

Example a=[0,0], S=0, D=0:

- There are 2²=4 subsets summing to 0, because the two 0s can be taken or skipped independently.
- With **unlabeled** groups and n>0, the partition count is 4/2=**2**.
- When n=0 and D=0, there is **1** way; no division by 2 applies.

If a problem treats duplicate values as **indistinguishable**, counts can differ completely. Always determine whether "one way" is defined by **index set** or **value multiset** before applying counting DP.

## 7. Huge Counts: BigInteger and Modulo

Boolean DP stores only true/false, whereas counting DP can reach up to 2^n subsets. With n zeros and target=0, the count is 2^n. Around n=63 this already exceeds signed `long` (`2^63 > Long.MAX_VALUE`).

If the problem requires the **exact count**, use `BigInteger` or an equivalent arbitrary-precision type:

~~~text
ways[0] = 1
ways[s>0] = 0

for each x:
    for s from target down to x:
        ways[s] = ways[s] + ways[s-x]
~~~

In Java, cells are **`BigInteger`** objects; initialize them to `BigInteger.ZERO`, rather than expecting primitive zero defaults. Additions and halving even counts can use `BigInteger.add` and `shiftRight(1)`.

If the problem specifies modulo M>0, you can update:

~~~text
ways[s] = (ways[s] + ways[s-x]) mod M
~~~

**Warning when counting unlabeled partitions with D=0:** if only keeping counts **mod M**, never **naively integer-divide the remainder by 2**. When M is even, dividing by 2 modulo M may have no modular inverse; even when M is odd, a proper modular inverse is needed rather than plain integer division on the residue. The cleanest approach in this lesson is to **compute exact counts with `BigInteger`, integer-divide by 2, and take mod afterward if needed**. For large limits, use a dedicated counting convention or proven modular technique to avoid huge integers.

### Computational Cost with Big Integers

Saying O(n×target) time assumes O(1) addition. With `BigInteger`, each addition costs time proportional to operand bit-length, and memory also scales with digit length rather than cell count alone. Still, `BigInteger` returns **exact** answers without negative `int`/`long` overflow.

When only feasibility is required, use `boolean[]` instead of `BigInteger[]`: state types must match the objective.

## 8. Java 17 — Complete Program for All Three Problem Types

The program demonstrates:

1. **canPartitionEqual:** checks equal partition using descending 1D boolean DP.
2. **minimumDifferencePartition:** finds minimum difference and **reconstructs both groups** from a 2D table.
3. **countUnorderedPartitionsByDifference:** computes exact **unlabeled** partition counts, distinguishing elements by index, via `BigInteger`.

To stay safe when running on learning machines, the demo bounds `target≤200,000` for DP arrays and `≤2,000,000` cells for the 2D reconstruction table. These are **demo allocation safeguards**, not mathematical limits of the problem. Inputs exceeding these thresholds fail explicitly instead of attempting massive allocations.

Save as **PartitionBySumDemo.java**:

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class PartitionBySumDemo {
    private static final int MAX_TARGET = 200_000;
    private static final long MAX_2D_STATES = 2_000_000L;

    record Partition(long difference,
                     long smallerSum,
                     long largerSum,
                     List<Integer> smallerIndices,
                     List<Integer> largerIndices) {}

    private static long validatedTotal(int[] a) {
        Objects.requireNonNull(a, "a");
        long total = 0L;
        for (int x : a) {
            if (x < 0) {
                throw new IllegalArgumentException(
                        "all values must be nonnegative");
            }
            total += x;
        }
        return total;
    }

    private static int checkedTarget(long target) {
        if (target < 0 || target > MAX_TARGET) {
            throw new IllegalArgumentException(
                    "target too large for demo DP");
        }
        return (int) target;
    }

    // Needs only true/false: O(S/2) memory.
    static boolean canPartitionEqual(int[] a) {
        long total = validatedTotal(a);
        if ((total & 1L) != 0L) {
            return false;
        }

        int target = checkedTarget(total / 2L);
        boolean[] reachable = new boolean[target + 1];
        reachable[0] = true;

        for (int x : a) {
            for (int s = target; s >= x; s--) {
                reachable[s] |= reachable[s - x];
            }
        }
        return reachable[target];
    }

    // Returns both index sets and the minimum difference.
    static Partition minimumDifferencePartition(int[] a) {
        long total = validatedTotal(a);
        int capacity = checkedTarget(total / 2L);
        int n = a.length;

        long states = ((long) n + 1L) * (capacity + 1L);
        if (states > MAX_2D_STATES) {
            throw new IllegalArgumentException(
                    "2D DP too large for demo");
        }

        boolean[][] can = new boolean[n + 1][capacity + 1];
        can[0][0] = true;

        for (int i = 1; i <= n; i++) {
            int x = a[i - 1];
            for (int s = 0; s <= capacity; s++) {
                boolean skip = can[i - 1][s];
                boolean take = x <= s && can[i - 1][s - x];
                can[i][s] = skip || take;
            }
        }

        int best = capacity;
        while (!can[n][best]) {
            best--;
        }

        // On ties, prefer skipping higher-indexed elements.
        List<Integer> selected = new ArrayList<>();
        int remaining = best;

        for (int i = n; i >= 1; i--) {
            if (can[i - 1][remaining]) {
                continue;
            }

            int x = a[i - 1];
            if (x > remaining || !can[i - 1][remaining - x]) {
                throw new IllegalStateException("broken traceback");
            }

            selected.add(i - 1);
            remaining -= x;
        }
        if (remaining != 0) {
            throw new IllegalStateException("trace did not reach zero");
        }
        Collections.reverse(selected);

        boolean[] chosen = new boolean[n];
        for (int idx : selected) {
            chosen[idx] = true;
        }
        List<Integer> other = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            if (!chosen[i]) {
                other.add(i);
            }
        }

        return new Partition(
                total - 2L * best,
                best,
                total - best,
                List.copyOf(selected),
                List.copyOf(other));
    }

    // Two UNLABELED groups; elements distinguished by index.
    static BigInteger countUnorderedPartitionsByDifference(
            int[] a, long difference) {
        long total = validatedTotal(a);
        if (difference < 0) {
            throw new IllegalArgumentException(
                    "difference must be nonnegative");
        }
        if (difference > total || ((total - difference) & 1L) != 0L) {
            return BigInteger.ZERO;
        }

        int target = checkedTarget((total - difference) / 2L);
        BigInteger[] ways = new BigInteger[target + 1];
        Arrays.fill(ways, BigInteger.ZERO);
        ways[0] = BigInteger.ONE;

        for (int x : a) {
            for (int s = target; s >= x; s--) {
                ways[s] = ways[s].add(ways[s - x]);
            }
        }

        BigInteger count = ways[target];
        if (difference == 0 && a.length > 0) {
            // Two complementary subsets form one unlabeled partition.
            if (count.testBit(0)) {
                throw new IllegalStateException("odd complement count");
            }
            return count.shiftRight(1);
        }
        return count;
    }

    public static void main(String[] args) {
        int[] values = {1, 6, 11, 5};
        Partition p = minimumDifferencePartition(values);
        System.out.println("minimum difference = " + p.difference());
        System.out.println("smaller indices = " + p.smallerIndices());
        System.out.println("larger indices = " + p.largerIndices());
        System.out.println("sums = " + p.smallerSum() +
                " and " + p.largerSum());

        System.out.println("equal [1,5,11,5] = " +
                canPartitionEqual(new int[]{1, 5, 11, 5}));
        System.out.println("equal [1,2,3,5] = " +
                canPartitionEqual(new int[]{1, 2, 3, 5}));
        System.out.println("equal [] = " +
                canPartitionEqual(new int[0]));

        int[] duplicates = {1, 1, 2, 2};
        System.out.println("count D=0 = " +
                countUnorderedPartitionsByDifference(duplicates, 0));
        System.out.println("count D=2 = " +
                countUnorderedPartitionsByDifference(duplicates, 2));
        System.out.println("count zeros D=0 = " +
                countUnorderedPartitionsByDifference(
                        new int[]{0, 0}, 0));
        System.out.println("count empty D=0 = " +
                countUnorderedPartitionsByDifference(new int[0], 0));

        try {
            canPartitionEqual(new int[]{-1, 1});
        } catch (IllegalArgumentException ex) {
            System.out.println("negative rejected: " + ex.getMessage());
        }
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac PartitionBySumDemo.java
java PartitionBySumDemo
~~~

**Exact stdout:**

~~~text
minimum difference = 1
smaller indices = [2]
larger indices = [0, 1, 3]
sums = 11 and 12
equal [1,5,11,5] = true
equal [1,2,3,5] = false
equal [] = true
count D=0 = 2
count D=2 = 3
count zeros D=0 = 2
count empty D=0 = 1
negative rejected: all values must be nonnegative
~~~

### Explaining the Methods

**validatedTotal** requires a non-null array and nonnegative integers, accumulating the sum in `long`. Because every `a[i]` is a nonnegative `int` and Java array length fits in `int`, their sum fits in `long`. Still, the sum can easily exceed `Integer.MAX_VALUE`, so never sum in `int` before converting to `long`.

**canPartitionEqual** checks parity first, then uses `boolean[]` for `target=S/2`. Descending updates ensure each element is used at most once. For `a=[]` or all zeroes, total is 0 and the empty subset makes 0, returning true.

**minimumDifferencePartition** searches sums up to `floor(S/2)`, builds a 2D table retaining per-element history, finds the largest reachable `best`, and backtracks from row n to 0. When both take and skip work, it prefers skipping, stably placing index `[2]` into the smaller group for `[1,6,11,5]`. It returns both index lists and both sums for easy self-verification.

**countUnorderedPartitionsByDifference** converts D into `target=(S-D)/2` when valid. `BigInteger[]` stores how many **index subsets** reach each sum. For D=0 and n>0, each unlabeled partition pairs two complementary A/B choices, so it divides by 2; for `a=[]`, it keeps 1 empty partition. When D>0, it does not divide by 2 because the lighter group is uniquely determined by sum.

### Method Complexity

| Method | DP Time (by state count) | Auxiliary Space | Output |
| --- | --- | --- | --- |
| canPartitionEqual | O(n×S/2) | O(S/2) booleans | true/false |
| minimumDifferencePartition | O(n×S/2) | O(n×S/2) booleans + O(n) lists | Difference and two groups |
| countUnorderedPartitionsByDifference | O(n×(S-D)/2) | O((S-D)/2) `BigInteger` refs | Exact unlabeled partition count |

Bounds reflect actual targets and omit bit-length costs of `BigInteger`. Code enforces `MAX_TARGET=200_000` and `MAX_2D_STATES=2_000_000` to prevent excessive allocation; exceeding them throws `IllegalArgumentException` instead of producing an approximation.

Note: if S=0 with n zero elements, counting DP has target=0 yet `2^n` ways; **`BigInteger` arithmetic and bit-space still grow**.

## 9. Proofs of Correctness: Feasibility, Optimality, and Counting

### 9.1 Feasibility Recurrence Is Correct

Proof by induction on processed element count. At i=0, only the empty subset makes sum 0, so `can[0][0]=true` and positive sums are false. Assume row i-1 is exact. Any subset of i elements summing to s either excludes the last element (`can[i-1][s]`) or includes it (`can[i-1][s-x]` with s≥x). Both cases cover all subsets and create no invalid states, proving the OR recurrence.

The 1D version scans s descending, so every read `can[s-x]` still comes from layer i-1; thus it is equivalent to 2D updates through all n elements.

### 9.2 Optimal `best` for Minimum Difference

In any partition, we can swap group labels so the chosen group has sum s≤S/2. Difference is S-2s, decreasing as s increases. Since DP evaluates all reachable sums in `[0,floor(S/2)]`, the maximum reachable sum `best` yields the minimum difference. The complement of the `best` subset forms the other group without reusing elements.

2D traceback is valid because at any reachable `(i,s)`, either skip `(i-1,s)` is reachable or take `(i-1,s-x)` is reachable. Following a reachable branch preserves target reachability and decrements i at every step, terminating at `(0,0)` with valid indices summing to `best`. The resulting difference is exactly `S-2best`.

### 9.3 Exact Counting and Halving

Just like feasibility, every subset summing to s is partitioned **disjointly** by whether it includes the last element; summing counts neither misses nor double-counts any index subset. Counting DP therefore computes the exact number of subsets summing to `target`.

When D>0, in every unlabeled partition the group summing to `(S-D)/2` is the **unique lighter group**, so subset count equals partition count. When D=0 and n>0, taking complements is a fixed-point-free involution on index subsets: no subset equals its own complement when at least one element exists. Thus target subsets pair into **complementary pairs**, each pair giving one unlabeled partition, so the count halves. Case n=0 is the lone exception because the empty set equals its own complement.

## 10. Pseudo-Polynomial Complexity and Algorithm Selection

General 0/1 subset sum / partition has no known polynomial-time algorithm in **input bit-length**; the decision version PARTITION is **weakly NP-complete**. However, when total sum S is modest, sum-indexed DP runs in O(nS), which is often very effective.

**Pseudo-polynomial:** O(nS) is polynomial in the **numeric value S**, not necessarily in the bit-length encoding S. For instance, W=10^9 needs only ~30 bits to store, yet a directly indexed DP array needs one billion cells. Thus "O(nS) DP" does not mean every large-number input is solvable.

Practical selection guide:

| Scenario | Approach to Consider | Limitations |
| --- | --- | --- |
| Moderate n, small sum S | 1D boolean DP | O(S) space, O(nS) time |
| Need both groups output | 2D DP or per-layer parents | O(nS) memory may be too large |
| Feasibility only, bit ops desired | Bitset / bit-parallel subset sum | Still depends on sum range and stored bits |
| Small–moderate n, huge S | Meet-in-the-middle | Roughly O(n×2^(n/2)) list/sort time and O(2^(n/2)) space |
| Large values, few actual reachable sums | `HashSet` of reachable sums | State count can still blow up |
| Only **near-optimal** difference needed | Suitable heuristic or approximation | Never claim optimality without proof |
| Many target queries on same elements | Precompute reachable sums once | Must recompute if elements change |

### Bitset Instead of `boolean[]`

With nonnegative values and a sufficiently long bitset, bit s=1 indicates sum s is reachable. Start with bit 0 set; each element x updates:

~~~text
reachableBits = reachableBits OR (reachableBits << x)
~~~

The right-hand side uses the **old state** of the bitset (semantically a shift and OR), preventing element reuse. In hardware, word-level bit operations update many sums at once and beat boolean loops; yet space still scales with sum range, and bits above target should be masked off if unneeded.

Some languages/libraries offer convenient bitset shifts; in Java, `BigInteger` can act as a bitset or you can pack machine words manually, noting that `shiftLeft` by large offsets allocates significant memory. A **`BigInteger` bitset** for feasibility is completely different from **`BigInteger` way counts** in counting DP.

### Greedy Two-Group Balancing Can Fail

A popular heuristic: sort elements descending and place each next item into whichever group currently has the smaller sum. It is fast and often decent, yet not guaranteed optimal.

With a=[8,7,6,5,4], total S=30:

- Put 8 in A, 7 in B.
- Put 6 in lighter group B ⇒ A=8, B=13.
- Put 5 in A ⇒ A=13, B=13.
- Put 4 in either group ⇒ sums become 17 and 13, difference **4**.

Meanwhile, partition A={8,7}, B={6,5,4} gives **15** on both sides, optimal difference **0**. This counterexample shows that greedily picking the lighter group can miss better global combinations.

## 11. Negative Numbers, Reals, and Variant Constraints

### If Elements Can Be Negative

Algebraic identities `sumA+sumB=S` and `difference=|S-2s|` **still hold** with negatives. However, many bounds and state assumptions change:

- S can be negative, so subset sums need not lie in `[0,S]`.
- "The lighter group has sum in `[0,S/2]`" no longer holds; the lighter group's sum can be negative.
- Reachable sums can range from **L=sum of all negative elements** to **U=sum of all positive elements**.
- You can use DP with **offset -L** over range L..U if small enough, or `HashSet<Long>` for feasibility and `Map<Long,BigInteger>` for counts when sums are sparse.
- When updating Map/Set states, read from a **snapshot of the previous layer**; mutating in place and reading new states in the same pass can reuse elements.

Example: a=[-3,1,2], S=0 has group `{-3,1,2}` summing to 0 and empty group summing to 0, among other splits. You cannot allocate `boolean[S+1]` and expect to cover negative intermediate sums.

With negatives, difference D gives two target sums `(S±D)/2`, and you must drop the `D≤S` and nonnegative-target assumptions of the standard model. Counting and identifying the lighter group must operate across the full signed sum domain.

### If Elements Are Real Numbers

With real numbers, targets need not be integers, so integer-indexed boolean arrays do not apply. If values are finite-precision decimals in a clear unit, they can be **scaled to integers** (e.g., currency to cents) when scaling is exact and the sum range stays feasible. With `double`, rounding errors can make mathematically equal sums differ in machine representation.

Never round arbitrarily and claim an exact answer: rounding changes the problem. If bounded-error approximation is desired, specify the tolerance and approximation algorithm.

### If Partitioning Into More Than Two Groups

With **k groups**, one subset no longer uniquely determines the remaining k-1 groups. Multiway / k-partition has different states and constraints. The "choose sum near S/2 and take complement" method only solves the **two-group** case directly.

Likewise, constraints such as "each group must have p elements", "certain pairs must stay together", or "per-group item count caps" require **additional state dimensions or different algorithms**—never assume 1D sum DP handles them automatically.

## 12. Common Bugs and How to Prevent Them

| Bug | Consequence | Prevention |
| --- | --- | --- |
| Treating even S as sufficient for equal partition | Returns true for `[2,2,2]` even though sum 3 is unreachable | Always check subset sum S/2 |
| Using `int` to sum large S | Signed overflow, wrong target | Sum with `long` from the start |
| Initializing `can[0]=false` | No starting state | Set true for sum 0 |
| Forgetting empty subset | Wrong on S=0 or n=0 | Allow picking 0 elements |
| Scanning s ascending in 0/1 | Reuses same element multiple times | Scan s descending |
| Picking any largest sum instead of near S/2 | Fails to minimize difference | Find `best≤floor(S/2)` |
| Returning `S-best` instead of `S-2best` | Wrong difference | Use `difference=|S-2s|` |
| Backtracking from final 1D DP without history | Can emit invalid groups | Use 2D table or per-layer parents |
| Treating duplicate values as one element | Undercounts index-distinct ways | Clarify definition of "one way" |
| Skipping `x=0` in counting DP | Undercounts positional assignments | `x=0` doubles the count at every sum |
| Halving every counting result | Wrong for D>0 or n=0 | Halve only when D=0, n>0, unlabeled groups |
| Naively halving modulo residues | Wrong unlabeled counts | Halve exact integer or use proper modular arithmetic |
| Using `long` for huge way counts | Overflow, possibly negative | `BigInteger` or modulo if specified |
| Allocating by huge total S | Out-of-memory despite small n | Check limits, choose another method |
| Keeping `0..S` DP for negatives | Misses negative-sum states | Use offset/Map with layer-by-layer updates |
| Confusing labeled vs. unlabeled two groups | Wrong factor of 2 | Specify counting convention explicitly |
| Treating greedy as optimal | Fails on balancing counterexamples | Use DP/exact solver when optimality is required |

**Quick sanity check:** for `a=[]`, min difference is 0; equal partition is true with two empty groups; unlabeled count at D=0 is 1. For `a=[0,0]`, all sums remain 0 yet the **index-based** unlabeled partition count is 2. Returning 1 for both cases suggests missing the per-element significance of `0`.

## 13. Property-Based Testing and Edge-Case Suite

### Invariants to Verify

**Feasibility / Boolean:**

- `reachable[0]` is always true.
- After i elements, `reachable[s]` is true only if an actual subset of those i elements sums to s.
- `canPartitionEqual` returning true can occur only when S is even.
- Adding more elements never removes previously reachable sums.

**Optimization and Reconstruction:**

- The two index lists are disjoint and their union equals `{0,...,n-1}`.
- No index lies outside `[0,n)`; every index appears exactly once.
- `smallerSum` sums the lighter group's indices; `largerSum` sums the complement.
- `smallerSum+largerSum=S`.
- `difference=largerSum-smallerSum=|S-2smallerSum|`.
- No other partition has a smaller difference; for small n, verify against brute force.
- Traceback must terminate at sum 0 and i=0.

**Counting Partitions:**

- For D<0, API rejects; for D>S or odd S-D, result is 0 when a[i]≥0.
- If n=0, D=0, result is 1.
- For D=0 and n>0, subset count for S/2 is always even; unlabeled partition count is half.
- For D>0, count subsets summing to (S-D)/2 without halving.
- With k zeroes, index-subset counts multiply by 2^k; for D=0, n>0, unlabeled partition counts also halve by 2 once after multiplying.
- Exact answers use nonnegative `BigInteger`.

### Suggested Test Table

| Array a | Query | Expected |
| --- | --- | --- |
| [] | Equal partition | true |
| [] | Min difference | 0, two empty groups |
| [] | Count D=0, unlabeled | 1 |
| [0] | Count D=0, unlabeled | 1 |
| [0,0] | Count D=0, unlabeled | 2 |
| [1,5,11,5] | Equal partition | true |
| [2,2,2] | Equal partition | false despite even sum |
| [1,2,3,5] | Equal partition | false since odd sum |
| [1,6,11,5] | Min difference | 1, e.g. `[2]` or `[1,3]` |
| [8,7,6,5,4] | Min difference | 0, greedy counterexample |
| [1,1,2,2] | Count D=0, unlabeled | 2 |
| [1,1,2,2] | Count D=2, unlabeled | 3 |
| [1,1,2,2] | Count D=1, unlabeled | 0 due to parity mismatch |
| [0,0,3] | Count D=3, unlabeled | 4, each 0 chosen independently |
| [-1,1] | Does demo accept negatives? | Rejected per contract |
| Huge sum, target>200,000 | Does demo allocate DP? | Rejected intentionally |

### Brute-Force Reference for Small n

For n≤20, iterate over all 2^n bitmasks. Each bitmask defines group A (with complement B). Compute A's sum s and difference `|S-2s|`, keeping the minimum to verify optimal DP.

To count **unlabeled** partitions, when n>0 normalize by requiring **index 0 always belongs to group A**. Every complementary subset pair has exactly one representative obeying this rule; for n=0 keep one empty representative. Iterate over representative masks, compute differences, and tally by D. This normalization works for both D=0 and D>0, providing an **independent oracle** to verify the halving rule. It is unsuitable for large n because 2^n grows exponentially.

If using subsets of sum `target` as an oracle for D>0, they always represent the **lighter** group, whereas for D=0 complementary pairs must not be double-counted; n=0 remains a special case.

## 14. Practice Exercises

1. For a=[1,5,11,5], compute S, target=S/2, build `can[i][s]` up to s=11, and reconstruct an equal-sum partition. Then test a=[2,2,2] to see why even sum is insufficient.
2. For a=[1,6,11,5], list all reachable subset sums ≤11; prove best=11 gives difference 1. Show two ways to form a lighter group summing to 11 and their complements.
3. For a=[8,7,6,5,4], simulate the heuristic that puts each next element into the lighter group. Compare the greedy difference against the DP optimum.
4. Count unlabeled partitions with D=0 and D=2 for a=[1,1,2,2]. Distinguish the **indices** of the two 1s and two 2s; explain why you halve only when D=0.
5. For a=[0,0,3], count unlabeled partitions with D=3. How does the count change if one 0 is removed? If both 0s are removed?
6. Rewrite `minimumDifferencePartition` to return only the difference using 1D `boolean[]`. Compare time and memory with the 2D reconstruction version.
7. Write a counting DP modulo M, then explain why you cannot integer-divide the residue by 2 when D=0. Propose a way to preserve exact answers before taking modulo or a direct unlabeled counting rule.
8. When negatives are present, let L=sum of negative values and U=sum of positive values. Describe an offset mapping for sums s∈[L,U]; give an example showing `boolean[0..S]` fails.
9. With n=40 and huge values, compare sum-indexed DP against meet-in-the-middle. Estimate subset count per half and memory needed to store the sum lists.
10. Build a brute-force test for n≤16 checking min difference, equal partition, and counts for all feasible D against DP, including empty arrays, all-zero arrays, and duplicate values.

**Takeaways:** two-group partitioning reduces to picking one subset of sum s. Equal partition requires even S and reachable s=S/2; minimum difference needs the **largest reachable sum not exceeding S/2**; counting difference D needs `target=(S-D)/2`, clarifying **whether groups are labeled**, and handling `0` elements properly. Compressed 1D 0/1 DP must scan sums **descending**. Before allocating a sum-indexed table, check negative values, memory limits, overflow, and reconstruction needs.
