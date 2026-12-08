# Binary Splitting for Bounded Knapsack

> **Topic:** Computer Science Algorithms → Dynamic Programming Optimization.  
> **Goal:** Master how to convert **bounded knapsack** into **0/1 knapsack over groups of copies**, via decomposing quantities into powers of two `1, 2, 4, ...` and a **remainder**. Know how to prove no solutions are lost, derive complexity, implement 1D DP with the right traversal direction, reconstruct item counts, distinguish it from 0/1 and unbounded knapsack, understand arithmetic boundaries, and know a competing technique: monotonic queue optimization.

## 1. Three knapsack variants to distinguish

Given an integer capacity `W >= 0`. Each **item type** `i` has:

- `w_i`: weight of one copy, usually a **positive** integer.
- `v_i`: value of one copy.
- `k_i`: maximum number of copies available, a **nonnegative** integer.

We seek integers `x_i` such that:

`0 <= x_i <= k_i`,  
`Σ_i x_i · w_i <= W`,

and **maximize**:

`Σ_i x_i · v_i`.

This problem is called **bounded knapsack**, or *multiple knapsack with bounded item multiplicities* (here there is only **one knapsack**, with multiple **copies of each type**).

| Variant | Copies per type | Common transition rule |
|---|---|---|
| **0/1 knapsack** | `x_i ∈ {0,1}` | Each item can be chosen at most once |
| **Unbounded/complete knapsack** | `x_i >= 0`, no per-type limit | Same type can be picked repeatedly while capacity remains |
| **Bounded knapsack** | `0 <= x_i <= k_i` | Each type has a finite limit `k_i` |

With `k_i=1`, type i becomes a 0/1 item. If `k_i=0`, skip that type. If `k_i` is huge while `w_i>0`, we still cannot take more than `floor(W/w_i)` copies even if stock has more.

**Lesson assumptions:** the Java programs use `w_i>0`, `v_i>=0`, `k_i>=0`, nonnegative capacity, and values/sums fitting within `long`. These conditions clarify maximization DP with **the option to pick nothing** and allow pruning copies beyond capacity. Variants with zero weight, negative values, and **exact W** requirements are discussed later.

### 1.1. Warm-up example

Capacity `W=10`:

| Type | Weight per copy | Value per copy | Max count |
|---|---:|---:|---:|
| A | 3 | 5 | 4 |
| B | 2 | 4 | 3 |

An optimal solution chooses:

- Two copies of A: weight `2×3=6`, value `2×5=10`.
- Two copies of B: weight `2×2=4`, value `2×4=8`.
- Total weight `10`, total value **18**.

If we **dropped the quantity limit** on B, we could pick five copies of B for weight 10 and value 20. But stock only has 3 copies of B, so the value-20 plan is **invalid** for the bounded problem.

## 2. Full transition relation before optimization

First write the standard recurrence, then transform the algorithm.

Let `F[i][c]` be the maximum total value considering the **first i types**, with capacity **at most c** and all counts within limits. Exact capacity c is not required.

**Base case:** `F[0][c]=0` for all `0<=c<=W`, because the empty set is always feasible with value 0.

For type i weighing `w`, value `v`, with `k` copies, we can take `q` copies:

`0 <= q <= min(k, floor(c/w))`.

Previous types get remaining capacity `c-qw`; hence:

`F[i][c] = max_(0<=q<=min(k,floor(c/w))) { F[i-1][c-qw] + qv }`.

This is the **exact transition relation by definition** of bounded knapsack:

- `q=0` skips type i.
- Every `q>0` in the valid range takes exact q copies of type i.
- The predecessor is always `F[i-1]`: previously considered types, **never reusing the current type** beyond its limit.

### 2.1. Why can the direct approach be slow?

Scanning every c from 0 to W, then trying every q from 0 to k, costs about `O(W·k)` per item type. Total time:

`O(W · Σ_i k_i)`,

in a straightforward implementation/upper bound, with `O(W)` space if keeping previous and next layers.

If k is large—for instance, one type has 1,000,000 copies—the q loop can be very long even with few types. We want to **reduce the number of 0/1 decisions to consider** while still representing every valid q.

### 2.2. Do not use a single forward pass for bounded knapsack

A common wrong implementation is:

```text
for c = w .. W:
    dp[c] = max(dp[c], dp[c-w] + v)
```

As `c` increases, `dp[c-w]` may already include **the current item type**, so the transition allows picking **unlimited copies**. That formula fits *unbounded knapsack*, not bounded without count tracking.

Conversely, running a single backward update for the whole **type** only allows picking **one** copy, failing to utilize all `k` copies. Binary splitting turns k copies into a few 0/1 groups, then runs a backward update for **each group**.

## 3. Key idea: bundling copies into 0/1 groups

Suppose an item type has **13 identical copies**, each with weight `w` and value `v`.

Rather than creating 13 separate 0/1 items, we create **groups**:

`[1, 2, 4, 6]`.

Each group is **a 0/1 pseudo-item**: that group can be chosen **at most once**. A group of t copies has:

- Group weight `t·w`.
- Group value `t·v`.
- Original copies represented: `t`.

The sum of copies across groups is `1+2+4+6=13`. Subsets of these groups can represent **every quantity from 0 to 13**.

Examples:

| Desired count | Chosen groups | Total copies |
|---:|---|---:|
| 0 | None | 0 |
| 1 | 1 | 1 |
| 3 | 1+2 | 3 |
| 5 | 1+4 | 5 |
| 6 | 6 | 6 |
| 8 | 2+6 | 8 |
| 9 | 1+2+6 | 9 |
| 10 | 4+6 | 10 |
| 11 | 1+4+6 | 11 |
| 12 | 2+4+6 | 12 |
| 13 | 1+2+4+6 | 13 |

Getting 8 via **2+6** is valid; the last group need not be a power of two. Some quantities may have **multiple ways to pick groups** (e.g., 6 via group 6 or groups 2+4), which is not a problem when only **optimizing total value**: those choices yield the same weight and value for the item type.

### 3.1. General group generation

```text
remaining = k
power = 1

while remaining > 0:
    take = min(power, remaining)
    create group of `take` copies
    remaining -= take
    power *= 2
```

Examples:

| k | Resulting groups |
|---:|---|
| 0 | `[]` |
| 1 | `[1]` |
| 2 | `[1,1]` |
| 3 | `[1,2]` |
| 4 | `[1,2,1]` |
| 5 | `[1,2,2]` |
| 6 | `[1,2,3]` |
| 7 | `[1,2,4]` |
| 8 | `[1,2,4,1]` |
| 13 | `[1,2,4,6]` |
| 15 | `[1,2,4,8]` |

**Do not assume the last group still equals `power`.** If `remaining<power`, we must take the exact remainder; creating more than available stock would let pseudo-items exceed inventory.

### 3.2. Why are there sometimes two groups of the same size?

With `k=4`, the algorithm creates `[1,2,1]`. The two size-1 groups are **two distinct 0/1 pseudo-items**, so both can still be selected. Their sum is 4 and all quantities `0..4` are representable.

There is no need to force groups into a unique binary number representation; we need **coverage of all counts**, not encoding k by its exact set bits.

### 3.3. Terminology

This technique is commonly called:

- **Binary splitting** or **binary decomposition of multiplicities**.
- **Binary grouping**.
- **Splitting into powers of 2** in bounded/multiple knapsack.

The "binary" idea lies in **doubling group sizes**, not requiring item weights or values to be binary numbers.

## 4. Proof that every count from 0 to k is representable

This is the key point making the optimization **mathematically exact**.

### 4.1. Contiguous sum interval lemma

Suppose previously created groups allow representing **every integer from 0 to S** (where the sum of group sizes is S). Add a new group of size t, with:

`1 <= t <= S+1`.

Sums **excluding the new group** cover `[0,S]`.

Sums **including the new group** cover `[t,t+S]`.

Because `t<=S+1`, there is no integer gap between the two intervals. Their union contiguously covers:

`[0,S+t]`.

Therefore, after adding group t, every count from 0 to S+t remains representable by the 0/1 groups.

### 4.2. Applying to the sequence `1,2,4,...,remainder`

Initially with no groups, `S=0`, so the first group `t=1=S+1` is valid.

After full groups `1,2,4,...,2^(h-1)`, the used sum is:

`S=1+2+...+2^(h-1)=2^h-1`.

The next group takes `t=min(2^h, remaining)`, so:

`t<=2^h=S+1`.

By the lemma, after each group we continue covering every count `0..S` contiguously. When the algorithm finishes, the sum of group sizes equals `k`, proving the groups represent **every integer q from 0 to k**.

This is a general proof, not merely checking `k=13`.

### 4.3. Solution-preserving bijection

For each item type i:

- Every selection of pseudo-item groups produces a total copy count `x_i` with `0<=x_i<=k_i` because each group is picked at most once and their total size is k_i.
- Conversely, for every valid `x_i`, the lemma guarantees a subset of type i's groups whose sizes sum to exact `x_i`.

A group t represents exact `t·w_i` weight and `t·v_i` value. Thus the mapping preserves **all total weights, total values**, and feasibility within capacity W.

Item types are independent with respect to splitting. Hence the set of achievable objective values in the 0/1 pseudo-item problem **equals** that of the original bounded problem.

**Conclusion:** solving 0/1 knapsack on the groups returns the **exact optimal value** of bounded knapsack; it is not a heuristic and loses no solutions.

### 4.4. Why does it not create phantom copies?

The total weight of all groups of a type equals `k_i·w_i`, and more importantly **each group can be taken at most once**. If one ran an **increasing** capacity loop on a 0/1 group, that same group could be picked multiple times, breaking the original count bound. Proper splitting is **not enough** if the DP traversal direction is wrong.

## 5. Number of groups and improved complexity

For `k>=1`, the number of groups from the algorithm above does not exceed:

`floor(log₂ k)+1`.

Clearly each initial group uses at least powers 1,2,4,..., while the last group takes the remainder. The loop count is therefore **`O(log(k+1))`**.

Examples:

| Copy limit k | Max pseudo-items (from splitting above) |
|---:|---:|
| 1 | 1 |
| 2 | 2 |
| 7 | 3 |
| 8 | 4 |
| 13 | 4 |
| 1,000 | 10 |
| 1,000,000 | 20 |

If the total number of groups after splitting is `M`, solving 0/1 over M groups with an array `dp[0..W]` has:

- **Time:** `O(M·(W+1))`.
- **DP table space:** `O(W+1)`.
- **Group storage space:** `O(M)` if building a list of groups; groups can be processed on the fly to avoid that list.

Since `M=O(Σ_i log(k_i+1))`, we get the bound:

`O((W+1) · Σ_i log(k_i+1))` time,

not counting non-unit machine arithmetic costs.

Comparison with trying every count:

| Method | Time upper bound | DP space |
|---|---|---|
| Trying `q=0..k_i` at each c | `O((W+1)·Σ k_i)` | `O(W+1)` keeping two layers |
| Expanding each copy into a 0/1 item | `O((W+1)·Σ k_i)` | `O(W+1)` |
| **Binary splitting + 0/1** | **`O((W+1)·Σ log(k_i+1))`** | **`O(W+1)`** |
| Monotonic queue by residue class | `O(n(W+1))` under suitable conditions | `O(W+1)` |

This is **pseudo-polynomial** in W: if W is huge while encoded in few bits, `O(W)` is not polynomial in the binary input length.

## 6. Reducing groups using capacity: `k' = min(k, floor(W/w))`

If `w_i>0`, no feasible solution can use more than `floor(W/w_i)` copies of type i, since that type alone would exceed capacity.

Therefore, before splitting, we can substitute:

`k_i' = min(k_i, floor(W/w_i))`.

This is an **exact** optimization, not an approximation. For example, with `k=1,000,000` copies, `w=3`, `W=10`, at most `3` copies can ever be used:

```text
k' = min(1,000,000, floor(10/3)) = 3
Groups to create: [1,2].
```

There is no need to generate ~20 groups on the raw k when copies exceeding capacity can never be picked.

**Boundary notes:**

- `W=0`, `w>0` ⇒ `k'=0`, create no groups.
- `w>W` ⇒ `k'=0`, item type cannot be chosen regardless of stock.
- `k=0` ⇒ create no groups.
- `w=0` ⇒ **must not divide W by w**; handle separately.

If all weights are positive, the total useful groups can be bounded by:

`M = O(Σ_i log(1 + min(k_i, floor(W/w_i))))`.

This formula reflects the benefit of capping large counts upfront.

## 7. From 0/1 groups to the 1D DP recurrence

After splitting into M pseudo-items, each group `g` has weight `wg`, value `vg`, and may be chosen **at most once**.

Define:

`dp[c] = maximum value using only already processed groups with total weight at most c`.

**Base case:** `dp[c]=0` for all `c∈[0,W]`, because the empty set is feasible.

**Transition for each group:**

```text
for c = W downTo wg:
    dp[c] = max(dp[c], dp[c-wg] + vg)
```

**`c` MUST be iterated DESCENDING.** When computing `dp[c]`, the smaller-index entry `dp[c-wg]` has not yet been updated by the **current group**. That preserves the 0/1 property of the group.

### 7.1. Correctness via two layers of reasoning

1. **Correctness of splitting:** groups represent all and only counts `0..k_i`, while preserving weight/value.
2. **Correctness of 0/1 DP:** for each group, any optimal solution either **skips the group** or **takes the group once**. `max` checks both branches; descending iteration ensures the predecessor of the take branch uses only earlier groups.

Combined, 1D DP over the groups returns the optimum of the **original bounded problem**.

### 7.2. Counterexample if iterating ascending

A type has `w=2`, `v=5`, `k=1`; capacity `W=4`.

After splitting there is **one group** `(weight=2, value=5)`.

If iterating ascending:

```text
c=2: dp[2] = 5
c=4: dp[4] = dp[2] + 5 = 10  // Reuses the exact same group!
```

The result 10 is **wrong** because there is only one copy. Iterating descending computes `dp[4]` before `dp[2]`, yielding `dp[4]=5`, obeying the constraint.

## 8. Java 17: creating groups and verifying full count coverage

The first program checks only **count splitting**, before doing weight DP. Running it first helps clarify that "having a remainder" does not mean "losing the ability to represent copy counts."

Save as **BinaryGroupingCoverageDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;

public class BinaryGroupingCoverageDemo {
    static List<Integer> split(int count) {
        if (count < 0) {
            throw new IllegalArgumentException("Negative count");
        }

        List<Integer> groups = new ArrayList<>();
        int remaining = count;
        long power = 1L;

        while (remaining > 0) {
            int take = (int) Math.min(power, (long) remaining);
            groups.add(take);
            remaining -= take;
            power *= 2L;
        }
        return groups;
    }

    static boolean coversEveryCount(List<Integer> groups, int count) {
        boolean[] reachable = new boolean[count + 1];
        reachable[0] = true;

        // Each group is 0/1, so iterate count DESCENDING.
        for (int g : groups) {
            for (int x = count; x >= g; x--) {
                if (reachable[x - g]) {
                    reachable[x] = true;
                }
            }
        }

        for (boolean seen : reachable) {
            if (!seen) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        List<Integer> groups13 = split(13);
        System.out.println("k=13 groups: " + groups13);
        System.out.println("Covers 0..13: "
                + coversEveryCount(groups13, 13));
        System.out.println("k=4 groups: " + split(4));
        System.out.println("k=0 groups: " + split(0));
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 BinaryGroupingCoverageDemo.java
java BinaryGroupingCoverageDemo
```

Stdout:

```text
k=13 groups: [1, 2, 4, 6]
Covers 0..13: true
k=4 groups: [1, 2, 1]
k=0 groups: []
```

`coversEveryCount` runs a boolean DP over total copy count, iterating downward so no group is taken twice. This is an **example-verification tool**; when k is large, allocating `boolean[k+1]` can take too much RAM, so it is unnecessary in real bounded knapsack solutions. General correctness was already proven in section 4.

## 9. Java 17: optimizing bounded knapsack with binary splitting

The second example is the main solution: split groups **on the fly**, update 1D `dp` descending, and cross-check against trying count `q` directly.

Save as **BoundedBinarySplitKnapsackDemo.java**:

```java
import java.util.Objects;

public class BoundedBinarySplitKnapsackDemo {
    record Type(int weight, long value, int count) {}

    static void validate(Type[] types, int capacity) {
        Objects.requireNonNull(types, "types");
        if (capacity < 0 || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid capacity");
        }
        for (Type type : types) {
            Objects.requireNonNull(type, "type");
            if (type.weight() <= 0 || type.value() < 0
                    || type.count() < 0) {
                throw new IllegalArgumentException("Invalid item type");
            }
        }
    }

    // O((W+1) * sum log(k_i'+1)); plus O(W) DP table.
    static long binarySplitBest(Type[] types, int capacity) {
        validate(types, capacity);
        long[] dp = new long[capacity + 1];

        for (Type type : types) {
            int usable = Math.min(type.count(),
                    capacity / type.weight());
            int remaining = usable;
            long power = 1L;

            while (remaining > 0) {
                int copies = (int) Math.min(power, (long) remaining);
                int groupWeight = (int) ((long) type.weight() * copies);
                long groupValue = Math.multiplyExact(
                        type.value(), (long) copies);

                // Each pseudo-item is 0/1.
                for (int c = capacity; c >= groupWeight; c--) {
                    long take = Math.addExact(
                            dp[c - groupWeight], groupValue);
                    dp[c] = Math.max(dp[c], take);
                }

                remaining -= copies;
                power *= 2L;
            }
        }
        return dp[capacity];
    }

    // Slower oracle: directly tries every copy count q per type.
    static long naiveBounded(Type[] types, int capacity) {
        validate(types, capacity);
        long[] previous = new long[capacity + 1];

        for (Type type : types) {
            long[] next = previous.clone();
            int usable = Math.min(type.count(),
                    capacity / type.weight());

            for (int c = 0; c <= capacity; c++) {
                int limit = Math.min(usable, c / type.weight());
                for (int q = 1; q <= limit; q++) {
                    long value = Math.addExact(
                            previous[c - q * type.weight()],
                            Math.multiplyExact(type.value(), (long) q));
                    next[c] = Math.max(next[c], value);
                }
            }
            previous = next;
        }
        return previous[capacity];
    }

    public static void main(String[] args) {
        Type[] types = {
            new Type(3, 5, 4),  // A
            new Type(2, 4, 3)   // B
        };

        System.out.println("Binary split best: "
                + binarySplitBest(types, 10));
        System.out.println("Naive bounded best: "
                + naiveBounded(types, 10));
        System.out.println("Capacity zero: "
                + binarySplitBest(types, 0));
        System.out.println("No item types: "
                + binarySplitBest(new Type[0], 10));
    }
}
```

Run:

```bash
javac -encoding UTF-8 BoundedBinarySplitKnapsackDemo.java
java BoundedBinarySplitKnapsackDemo
```

Stdout:

```text
Binary split best: 18
Naive bounded best: 18
Capacity zero: 0
No item types: 0
```

### 9.1. Interpreting results

- Both splitting and direct search return **18**, matching picking two A and two B.
- `capacity=0` with positive item weights ⇒ take nothing, value 0.
- Empty item-type list ⇒ only the empty set, value 0.

### 9.2. Why does computing group weight not overflow `int` in the example?

We first cap:

`usable <= floor(capacity / weight)`.

Each group has `copies<=usable`, so:

`copies * weight <= capacity`.

The multiplication is done in **`long` first**, then cast to `int`, and `capacity` is checked to lie in the valid integer range for arrays. With `int` inputs, this bound keeps group weights within array-index range.

Group value uses `Math.multiplyExact(long,long)` and DP addition uses `Math.addExact(long,long)`. On overflow, the program detects it via an exception instead of silently wrapping signs. This does not mean every input with huge total values is solvable in `long`.

### 9.3. Cost of the two approaches

Let `k_i' = min(k_i, floor(W/w_i))`:

- **Binary splitting:** number of pseudo-items `M = O(Σ log(k_i'+1))`. Time `O((W+1)M)`, space `O(W+1)` since no group list is stored.
- **Naive:** tries up to `k_i'` counts per capacity. Time `O((W+1)Σ k_i')` by a simple bound, space `O(W+1)` for two layers `previous/next`.

On small examples, both may take roughly the same effort; binary splitting's benefit becomes clear when some `k_i'` is large. If `W` is too large, both still need a table of size W, requiring another method or data constraints.

### 9.4. Can `long` be used for copy count k?

Yes, though if copy counts larger than `int` must be supported, all validation code, `remaining`, `copies`, group weight/value estimation, and input contracts must be redesigned consistently. One cannot simply change `int count` to `long` while keeping the old multiplications and casts.

## 10. When knowing how many copies of each type were chosen: reconstruction

A function returning only **value** cannot automatically return the count vector `x_i`. Because the 1D version overwrites states across pseudo-items, to reconstruct directly and clearly, we can keep **one DP row per group**:

`F[g][c]` = optimal value using the first g pseudo-items, weight at most c.

Base case `F[0][c]=0`.

For group g with weight `wg`, value `vg`:

`F[g][c] = max(F[g-1][c], F[g-1][c-wg]+vg)` if `c>=wg`, else `F[g-1][c]`.

Trace back from `(g=M,c=W)`:

- If `F[g][c] == F[g-1][c]`, there is an optimal solution **not picking group g**; skip group g (tie-break chooses skip).
- If `F[g][c] > F[g-1][c]`, group g must be chosen to achieve the value; add the group's `copies` to the original type and subtract `wg` from c.

In the `value>=0` version, this rule produces a valid solution; if multiple solutions tie for optimal, the tie-breaking policy is deterministic, though **not necessarily fewest items**.

### 10.1. Java 17: reconstructing counts per type

Save as **BoundedBinarySplitReconstructionDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class BoundedBinarySplitReconstructionDemo {
    record Type(String id, int weight, long value, int count) {}
    record Group(int typeIndex, int copies, int weight, long value) {}
    record Result(long value, int[] counts, int usedWeight,
                  int pseudoItems) {}

    static Result solve(Type[] types, int capacity) {
        Objects.requireNonNull(types, "types");
        if (capacity < 0 || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid capacity");
        }

        List<Group> groups = new ArrayList<>();

        for (int typeIndex = 0; typeIndex < types.length; typeIndex++) {
            Type type = Objects.requireNonNull(types[typeIndex], "type");
            Objects.requireNonNull(type.id(), "id");
            if (type.weight() <= 0 || type.value() < 0
                    || type.count() < 0) {
                throw new IllegalArgumentException("Invalid item type");
            }

            int remaining = Math.min(type.count(),
                    capacity / type.weight());
            long power = 1L;

            while (remaining > 0) {
                int copies = (int) Math.min(power, (long) remaining);
                int weight = (int) ((long) copies * type.weight());
                long value = Math.multiplyExact(
                        type.value(), (long) copies);

                groups.add(new Group(typeIndex, copies, weight, value));
                remaining -= copies;
                power *= 2L;
            }
        }

        int m = groups.size();
        long[][] dp = new long[m + 1][capacity + 1];

        for (int g = 1; g <= m; g++) {
            Group group = groups.get(g - 1);
            for (int c = 0; c <= capacity; c++) {
                long best = dp[g - 1][c];
                if (c >= group.weight()) {
                    long take = Math.addExact(
                            dp[g - 1][c - group.weight()],
                            group.value());
                    best = Math.max(best, take);
                }
                dp[g][c] = best;
            }
        }

        int[] counts = new int[types.length];
        int c = capacity;
        int usedWeight = 0;

        for (int g = m; g >= 1; g--) {
            Group group = groups.get(g - 1);
            if (c >= group.weight()
                    && dp[g][c] > dp[g - 1][c]) {
                counts[group.typeIndex()] += group.copies();
                usedWeight += group.weight();
                c -= group.weight();
            }
        }

        return new Result(dp[m][capacity], counts,
                usedWeight, m);
    }

    public static void main(String[] args) {
        Type[] types = {
            new Type("A", 3, 5, 4),
            new Type("B", 2, 4, 3)
        };

        Result result = solve(types, 10);
        System.out.println("Best value: " + result.value());
        System.out.println("Counts [A, B]: "
                + Arrays.toString(result.counts()));
        System.out.println("Used weight: " + result.usedWeight());
        System.out.println("Pseudo-items: " + result.pseudoItems());
    }
}
```

Run:

```bash
javac -encoding UTF-8 BoundedBinarySplitReconstructionDemo.java
java BoundedBinarySplitReconstructionDemo
```

Stdout:

```text
Best value: 18
Counts [A, B]: [2, 2]
Used weight: 10
Pseudo-items: 4
```

**Why only 4 pseudo-items?** After capping by capacity:

- For A, `k'_A=min(4,floor(10/3))=3` ⇒ groups `[1,2]`.
- For B, `k'_B=min(3,floor(10/2))=3` ⇒ groups `[1,2]`.

Total `2+2=4` groups. Traceback picks the 2-copy group of A and the 2-copy group of B; weight `6+4=10`, value `10+8=18`.

**Complexity:** time `O((W+1)M)` as in the value-only version, but the traceback table takes **`O((W+1)(M+1))` space** plus `O(M)` groups and `O(n)` result vector. Do not claim the reconstruction version also uses only `O(W)` space.

**Limitation:** `counts[]` stores counts in the order of `types[]`. If the problem requires printing IDs and counts in a particular order, build output from `types[i].id()` and `counts[i]`; the code just prints the count array labeled `[A,B]` for the illustrative input.

## 11. Filling capacity exactly vs at most: two different problems

In the earlier examples, `dp[c]` meant **total weight at most c**, so initializing every `dp[c]` to 0 was valid (empty choice).

If the problem requires **exactly W**, that is the **exact-fill bounded knapsack** problem. Before considering any groups, only weight 0 is reachable:

```text
exact[0] = 0
exact[c>0] = -INF  (unreachable)
```

Transition with a 0/1 pseudo-item `(wg,vg)`:

```text
for c = W downTo wg:
    if exact[c-wg] is feasible:
        exact[c] = max(exact[c], exact[c-wg] + vg)
```

Do not add `vg` to a `-INF` state. If `exact[W]` remains infeasible, the problem has **no solution**, not value 0.

### 11.1. Distinguishing example

Available are at most two copies of A `(w=3,v=5)` and one copy of B `(w=4,v=6)`:

- With `W=5`, **at most 5**: pick B weighing 4, value 6. But **exact 5** cannot be formed ⇒ *impossible*.
- With `W=6`, pick two A, exact 6, value 10.
- With `W=7`, pick A+B, exact 7, value 11.
- With `W=0`, the empty set uses exact 0, value 0.

### 11.2. Java 17: exact-fill via binary splitting

Save as **BoundedExactFillDemo.java**:

```java
import java.util.Arrays;
import java.util.Objects;

public class BoundedExactFillDemo {
    record Type(int weight, long value, int count) {}

    // null = no combination uses exact capacity.
    static Long bestExact(Type[] types, int capacity) {
        Objects.requireNonNull(types, "types");
        if (capacity < 0 || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid capacity");
        }

        long unreachable = Long.MIN_VALUE;
        long[] dp = new long[capacity + 1];
        Arrays.fill(dp, unreachable);
        dp[0] = 0L;

        for (Type type : types) {
            Objects.requireNonNull(type, "type");
            if (type.weight() <= 0 || type.value() < 0
                    || type.count() < 0) {
                throw new IllegalArgumentException("Invalid item type");
            }

            int remaining = Math.min(type.count(),
                    capacity / type.weight());
            long power = 1L;

            while (remaining > 0) {
                int copies = (int) Math.min(power, (long) remaining);
                int wg = (int) ((long) copies * type.weight());
                long vg = Math.multiplyExact(
                        type.value(), (long) copies);

                for (int c = capacity; c >= wg; c--) {
                    if (dp[c - wg] != unreachable) {
                        long take = Math.addExact(dp[c - wg], vg);
                        dp[c] = Math.max(dp[c], take);
                    }
                }

                remaining -= copies;
                power *= 2L;
            }
        }
        return dp[capacity] == unreachable ? null : dp[capacity];
    }

    static String show(Long value) {
        return value == null ? "impossible" : value.toString();
    }

    public static void main(String[] args) {
        Type[] types = {
            new Type(3, 5, 2),
            new Type(4, 6, 1)
        };

        System.out.println("Exact 5: " + show(bestExact(types, 5)));
        System.out.println("Exact 6: " + show(bestExact(types, 6)));
        System.out.println("Exact 7: " + show(bestExact(types, 7)));
        System.out.println("Exact 0: " + show(bestExact(types, 0)));
    }
}
```

Run:

```bash
javac -encoding UTF-8 BoundedExactFillDemo.java
java BoundedExactFillDemo
```

Stdout:

```text
Exact 5: impossible
Exact 6: 10
Exact 7: 11
Exact 0: 0
```

**Why can `Long.MIN_VALUE` serve as a sentinel here?** The model accepts only **nonnegative item values** and computed total values valid within `long`, so a valid optimal value cannot be `Long.MIN_VALUE`. If negative values are allowed or valid values could collide with the sentinel, add `boolean[] reachable` or an `OptionalLong`/explicit structure.

**Do not equate exact-fill with "at least W"**. A problem requiring reaching a minimum threshold W while allowing excess is a different model, which may need a threshold-reached state and clamping if proven valid.

## 12. Zero weights, negative values, and huge counts

The programs above use `weight>0` so `W/weight` division and usable-count capping are valid. This section explains how to extend when a problem has a different contract.

### 12.1. Zero weight, finite count

A type with `w=0`, `v>0`, `k>=0`:

- Taking all k copies **uses zero capacity** and increases total value by `k·v`.
- In maximization with optional empty choice and `v>=0`, one can add `k·v` separately to the answer after checking overflow, or create 0/1 groups of weight 0.
- **Do not** compute `floor(W/w)` because of division by 0.

If `w=0`, `v=0`, taking or skipping does not change the objective; usually skipped when only value is needed, though if the problem requires **counting solutions** the number of ways can change significantly.

### 12.2. Unlimited copies and zero weight

If a type can be taken **infinitely many times** with `w=0` and `v>0`, the maximization objective **has no finite value**: one can keep taking more copies without consuming capacity. Bounded knapsack with finite `k` does not encounter this infinity.

### 12.3. Negative values

For **maximization**, nonnegative weights, and **permission to skip everything**, a type with negative value never improves the answer. It can be ignored in the "at most capacity" model.

However, if the problem requires **picking an exact number of items**, **using exact weight**, or satisfying a minimum-count constraint, a negative-value type may be needed for feasibility. Then negative values must not be dropped automatically; the state definition and base case must be adjusted appropriately.

### 12.4. Large count but small W

With `w>0`, use `min(k,W/w)` before splitting. A type with 10^9 copies where `w=100`, `W=500` needs at most 5 copies considered; split into `[1,2,2]`.

### 12.5. Overflow and Java memory

- `weight * copies` must be computed in `long` before casting to `int`; cast only after proving it does not exceed capacity.
- `value * copies` and `dp[c-wg] + groupValue` can overflow `long`; the examples use `Math.multiplyExact` and `Math.addExact`.
- `capacity+1` when `capacity=Integer.MAX_VALUE` overflows `int`; the examples reject this value, though practical memory limits still apply to smaller W.
- Never expand `k` copies into an array when k is huge.
- `int[] dp` can overflow in total value even when each individual `value` is small; `long` is usually better, though still bounded.

## 13. Alternative optimization: monotonic queue by residue class

Binary splitting is easy to remember and effective, though not the only optimization for single-resource bounded knapsack. Another technique achieving **`O(nW)`** for `w_i>0` is **monotone queue optimization** over residue classes modulo weight.

Start from the per-type recurrence:

`next[c] = max_(0<=q<=k, q·w<=c) { old[c-qw] + qv }`.

For weight `w>0`, partition capacities c by the same remainder r:

`c = r + t·w`, with `0 <= r < w`.

Substituting `u=t-q` gives:

`old[r+u·w] + (t-u)v = t·v + (old[r+u·w] - u·v)`.

The condition `0<=q<=k` is equivalent to:

`max(0,t-k) <= u <= t`.

Hence:

`next[r+t·w] = t·v + max_{max(0,t-k)<=u<=t} (old[r+u·w] - u·v)`.

This is a **maximum over a sliding window** in u. A monotonic deque can hold candidate indices u with the best adjusted values. Each index enters/leaves the deque at most once, so total updates across all residue classes take `O(W+1)` **per type**, independent of log k.

### 13.1. Deque invariants

For fixed r, iterate `t=0,1,...`:

1. Compute `score(t) = old[r+t·w] − t·v`.
2. Pop from the back of the deque indices whose `score` is no greater than the new score (since the newer index survives longer in future windows).
3. Push t to the back.
4. Pop from the front indices `u < t−k`, which would use more than k copies.
5. The index at the front of the deque is the u with the largest score in the valid window; compute `next[r+t·w]` from it.

**Crucially:** processing one item type must read from a **fixed `old` array** and write to a **new `next` array**. If within the deque loop one reads back already updated cells of the current type, the layer formula is broken and more than k copies could be used.

### 13.2. Java 17: monotone queue version for comparison

Save as **BoundedMonotoneQueueDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.Objects;

public class BoundedMonotoneQueueDemo {
    record Type(int weight, long value, int count) {}

    static long adjusted(long[] old, int residue, int weight,
                         int index, long value) {
        int capacity = (int) ((long) residue + (long) index * weight);
        return Math.subtractExact(old[capacity],
                Math.multiplyExact((long) index, value));
    }

    static long solve(Type[] types, int capacity) {
        Objects.requireNonNull(types, "types");
        if (capacity < 0 || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid capacity");
        }

        long[] old = new long[capacity + 1];

        for (Type type : types) {
            Objects.requireNonNull(type, "type");
            if (type.weight() <= 0 || type.value() < 0
                    || type.count() < 0) {
                throw new IllegalArgumentException("Invalid item type");
            }

            int w = type.weight();
            long value = type.value();
            int k = Math.min(type.count(), capacity / w);
            long[] next = new long[capacity + 1];

            for (int r = 0; r < Math.min(w, capacity + 1); r++) {
                ArrayDeque<Integer> deque = new ArrayDeque<>();

                int t = 0;
                for (long cap = r; cap <= capacity; cap += w, t++) {
                    int c = (int) cap;
                    long score = Math.subtractExact(old[c],
                            Math.multiplyExact((long) t, value));

                    while (!deque.isEmpty()
                            && adjusted(old, r, w,
                                    deque.peekLast(), value) <= score) {
                        deque.removeLast();
                    }
                    deque.addLast(t);

                    while (!deque.isEmpty()
                            && deque.peekFirst() < t - k) {
                        deque.removeFirst();
                    }

                    int u = deque.peekFirst();
                    next[c] = Math.addExact(
                            old[(int) ((long) r + (long) u * w)],
                            Math.multiplyExact((long) (t - u), value));
                }
            }

            old = next;
        }
        return old[capacity];
    }

    public static void main(String[] args) {
        Type[] types = {
            new Type(3, 5, 4),
            new Type(2, 4, 3)
        };

        System.out.println("Monotone queue best: "
                + solve(types, 10));
        System.out.println("Many copies, W=7: "
                + solve(new Type[]{new Type(2, 3, 20)}, 7));
        System.out.println("Capacity zero: "
                + solve(types, 0));
    }
}
```

Run:

```bash
javac -encoding UTF-8 BoundedMonotoneQueueDemo.java
java BoundedMonotoneQueueDemo
```

Stdout:

```text
Monotone queue best: 18
Many copies, W=7: 9
Capacity zero: 0
```

**Explanation:** first, solution 18 matches binary splitting. In the case of a type with 20 copies, weight 2, value 3, capacity 7, we can take only `floor(7/2)=3` copies, total value `3×3=9`.

**Complexity:** each capacity belongs to **exactly one residue class**, and each index t is pushed and popped by the deque a bounded number of times; hence `O(n(W+1))` time and `O(W+1)` space for the two arrays `old/next` and deque. Treating `Math.multiplyExact` as constant time under a machine-word integer model makes this bound valid. The technique requires **positive weights** and the same overflow policy as the example.

Monotone queue usually has higher implementation/testing complexity than binary splitting. When not hitting tight performance limits, binary splitting is usually **simpler, easier to prove, and easier to reconstruct**.

## 14. Choosing a method by data characteristics

| Situation | Method to consider | Reason |
|---|---|---|
| `k_i=1` for all types | 0/1 knapsack | No splitting needed |
| Small `k_i` | Loop over copy counts or binary split | Both easy, acceptable cost |
| Large `k_i`, moderate W | **Binary splitting + 0/1** | `O(W Σ log(k_i'+1))`, easy to implement |
| Large n, moderate W, tight time limit | Monotone queue | `O(nW)` for positive weights |
| Huge W, small n | Meet-in-the-middle / branch and bound depending on constraints | DP over W may be infeasible |
| Need counts per type | Keep group history or decisions | Value-only 1D version cannot directly trace back |
| Must use exact W | Exact-fill with `−INF` | Different base case from at-most |
| Multiple resource bounds | Multi-dimensional DP or sparse/Pareto depending on problem | Splitting still works, but state count grows as budget product |

### 14.1. Remember binary splitting's limit when W is large

Reducing k to log k does not eliminate the **W** factor. If W is near 10^9, a `dp[W+1]` array in Java already exceeds common allocation limits even if M is tiny. One must check **both the number of groups and the number of state cells**.

### 14.2. Splitting and multiple resources

If each copy also consumes volume, time, or energy, a group of t copies has a **resource vector** equal to t times the original vector. The count-representation property still holds. After splitting, solve **multi-resource 0/1 knapsack** with each group as a pseudo-item; for instance, with two resources `(w,volume)`, update `dp[m][v]` with **two descending loops**.

The number of pseudo-items drops to `O(Σ log(k_i+1))`, yet the number of budget states remains the **product** of the limits. These two cost sources must be accounted for separately.

## 15. Common mistakes when using binary splitting

### Mistake 1 — Dropping the remainder

With k=13, creating `[1,2,4]` and stopping only represents up to 7 copies; solutions taking 8..13 are lost. **Fix:** the last group must take all of `remaining=6`.

### Mistake 2 — Making the last group a power of 2 despite exceeding stock

With k=13, creating `[1,2,4,8]` totals 15 copies, exceeding k. **Fix:** `take=min(power,remaining)`.

### Mistake 3 — Keeping only 1-bits in the binary representation of k

If k=13 has 1-bits at 8,4,1, creating `[8,4,1]` cannot represent counts 2,3,6,... using 0/1 groups. **Fix:** groups must be generated sequentially `[1,2,4,6]` to cover **every** count up to k, not merely represent total k.

### Mistake 4 — Iterating capacity ascending

Pseudo-items are **0/1** items, so capacity must iterate **descending**. Iterating ascending can reuse the same group and exceed the copy limit.

### Mistake 5 — One descending pass per type without splitting

Having only one `dp[c]=max(dp[c],dp[c-w]+v)` update per **type** behaves as if only one copy exists, missing counts 2 through k. **Fix:** split into groups or use full transition over q.

### Mistake 6 — Miscomputing group weight and value

A group of t copies must have **weight `t·w` and value `t·v`**. Do not multiply weight while leaving value unscaled or vice versa.

### Mistake 7 — Forgetting to cap k by capacity

For `w>0`, counts only matter up to `floor(W/w)`; not capping may still be correct but wastes splitting/looping work. Do not apply this cap if `w=0`.

### Mistake 8 — Initializing 0 for exact-fill problems

When requiring **exact W**, an initial `dp[W]=0` can create phantom solutions. Only `dp[0]=0`, while positive weights must be unreachable until a valid transition occurs.

### Mistake 9 — Transitioning from an unreachable cell

`-INF + groupValue` is not a valid candidate. If the sentinel is `Long.MIN_VALUE` and addition is unchecked, it can overflow. **Fix:** check predecessor feasibility first.

### Mistake 10 — Allowing zero-weight types in division

`W/w` causes division by 0. For bounded `w=0`, handle separately; for unbounded `w=0,v>0` there is no finite optimum.

### Mistake 11 — Confusing pseudo-item count with copy count

Fewer groups **does not mean** fewer copies can be chosen. Picking a size-8 group means taking **eight copies of that type**, not one copy. When reconstructing counts, add `copies`, not 1.

### Mistake 12 — Using `int` for large products

`copies*weight` and `copies*value` can overflow before casting if multiplied as `int`. **Fix:** promote to `long` **before multiplication**, and check result bounds.

### Mistake 13 — Ignoring tie-breaking policy during reconstruction

When multiple choices achieve the same optimal value, using `>` instead of `>=` when deciding whether a group was taken chooses **skip** on ties. This is valid, though it does not necessarily return the fewest copies or lexicographically smallest order. If the problem specifies tie-breaking, extra design is required.

### Mistake 14 — Counting time only by number of types n

A large-k type splits into multiple groups. Binary splitting's complexity depends on **total group count M**, not just n. Writing `O(nW)` for binary splitting while dropping `log k` is wrong unless k is bounded by a constant.

### Mistake 15 — Thinking every optimization is binary splitting

Monotone queue can achieve `O(nW)` in 1D bounded knapsack with positive weights. Binary splitting is **one valid option**, not always the best asymptotic complexity.

## 16. Testing with an independent oracle

A reliable way to verify bounded knapsack for small n is **enumerating copy counts per type**:

```text
brute(i, remainingCapacity):
    if i == n:
        return 0
    ans = 0
    for q = 0..min(k_i, remainingCapacity / w_i):
        ans = max(ans,
                  q * v_i + brute(i+1, remainingCapacity-q*w_i))
    return ans
```

This is **pseudocode**, not a standalone Java program. For small n and small k, it explores every valid count vector, providing an oracle independent of binary splitting.

Check:

1. **Value:** binary splitting result equals oracle on the same input.
2. **Feasibility:** total weight of the reconstructed count vector does not exceed W.
3. **Bounds:** every `0<=x_i<=k_i`.
4. **Reconstructed value:** `Σ x_i·v_i` equals the DP optimum.
5. **Problem distinction:** bounded must not return the unbounded result when the latter exceeds inventory.
6. **Base cases:** `W=0`, no items, `k=0`, item heavier than W.
7. **Group counts:** group sum equals k' and every count `0..k'` is representable.
8. **Arithmetic:** for large numbers, check numeric types/overflow and RAM limits rather than checking only normal results.

### 16.1. Core test suite

| Input | Problem | Correct result |
|---|---|---|
| A `(w=3,v=5,k=4)`, B `(2,4,3)`, W=10 | Bounded, at most | **18**; two A, two B |
| Same A,B without k | Unbounded | **20** (five B) |
| One type `(w=2,v=5,k=1)`, W=4 | Bounded | **5**, not 10 |
| One type `(w=2,v=3,k=20)`, W=7 | Bounded | **9**, three copies |
| One type `(w=5,v=8,k=0)`, W=10 | Bounded | **0** |
| One type `(w=5,v=8,k=9)`, W=4 | Bounded | **0** |
| No item types, W=10 | Bounded | **0** |
| Any positive-w types, W=0 | Bounded | **0** |
| A `(3,5,2)`, B `(4,6,1)`, W=5 | Exact-fill | **No solution** |
| Same A,B, W=6 | Exact-fill | **10** |
| Same A,B, W=7 | Exact-fill | **11** |
| One type w=0, v>0, finite k | Bounded, extended case | Can take all k copies |
| One type w=0, v>0, unlimited k | Unbounded | Infinite optimum |

### 16.2. Why do small tests quickly catch traversal-direction bugs?

With a single type `k=1,w=2,v=5,W=4`, 0/1 knapsack must yield 5. If a program outputs 10, it certainly reused the same group twice or has an equivalent constraint bug.

With a single type `k=3,w=2,v=5,W=6`, a program must output 15. If it only outputs 5, it likely updated each type once and **forgot to split groups**.

Such single-type tests are especially useful because they isolate away interactions between multiple item types; any bug lies directly in handling `count` or loop direction.

## 17. Practice exercises and solutions

### Exercise 1 — Creating groups

Split `k=13` copies into 0/1 groups using binary splitting.

**Answer:** `[1,2,4,6]`. The last group is 6, not 8, because the sum must equal 13.

### Exercise 2 — Groups when k is not 2^p−1

For `k=8`, why are there not just three groups `[1,2,4]`?

**Answer:** those three groups sum only to 7. A final group containing remainder 1 is needed: `[1,2,4,1]` to represent count 8 as well.

### Exercise 3 — Not just keeping 1-bits

If for k=13 someone takes the 1-bits to form `[8,4,1]`, give a valid count that cannot be represented.

**Answer:** `2`. Cannot form 2 from groups 8,4,1 when each group is chosen at most once. The correct `[1,2,4,6]` represents 2.

### Exercise 4 — Capping count by capacity

A type has k=100 copies, `w=7`, `W=20`. How many copies at most need consideration? What are the groups?

**Answer:** `k'=min(100,floor(20/7))=2`. Groups `[1,1]`. Even with 100 in stock, no more than 2 can be chosen.

### Exercise 5 — Traversal direction

A pseudo-item `(weight=2,value=5)` may be chosen only once, W=4. What wrong result does an ascending loop produce?

**Answer:** after updating c=2 to 5, c=4 reuses `dp[2]+5=10`. That uses the group twice; a descending loop gives 5.

### Exercise 6 — Complexity

There are n types, max copies of type i is k_i, capacity W. Compare the time bound of trying q directly vs binary splitting.

**Answer:** direct search `O((W+1)Σ k_i)`; binary splitting `O((W+1)Σ log(k_i+1))`, or replacing k_i with `min(k_i,floor(W/w_i))` when weights are positive. Table memory for both can be `O(W+1)`.

### Exercise 7 — Reconstructing counts

Model problem W=10, A `(3,5,4)`, B `(2,4,3)`. How many of each type does an optimal solution pick?

**Answer:** `x_A=2`, `x_B=2`, total weight `2×3+2×2=10`, value `2×5+2×4=18`. If storing per pseudo-item, group sizes must be summed to recover x.

### Exercise 8 — Exact W

With A `(3,5,k=2)` and B `(4,6,k=1)`, W=5, why can we not return 6 like the at-most problem?

**Answer:** B uses weight 4, which does not **equal** 5; no combination of weights 3 and 4 sums to exact 5. The exact-fill answer is *impossible*. Initializing `dp[c>0]=0` would fabricate a fake solution.

### Exercise 9 — Zero weight

Type X has k=3, weight 0, value 7. For bounded maximization with W=0, how should it be handled?

**Answer:** take all three copies of X, value 21, because it uses no capacity and quantity is finite. Do not divide `W/w`. If type X had unlimited copies, the maximum value would not be finite.

### Exercise 10 — Monotonic queue

Starting from `next[c]=max_(0<=q<=k)(old[c-qw]+qv)`. Setting `c=r+tw`, `u=t-q`, what is the expression inside max after factoring out `t·v`?

**Answer:** `old[r+uw]−u·v` with window `max(0,t-k)<=u<=t`. A monotonic deque maintains the maximum of this expression in the window, giving O(1) amortized update per position.

### Exercise 11 — Multiple dimensions

If each copy also consumes volume z with an additional limit V, does binary splitting remain valid? What is the DP cost after splitting?

**Answer:** still valid; a group of t copies consumes `(t·w,t·z)` with value `t·v`. Each group is 0/1, updating two dimensions (weight and volume) **descending**. With M groups, time bound is `O(M(W+1)(V+1))` and space `O((W+1)(V+1))` for the value-only version.

### Exercise 12 — Memory limit

With W=10^9 but only a few groups, is binary splitting guaranteed to run on a typical JVM?

**Answer:** no. Even though M is small, array `dp[W+1]` has roughly one billion elements; a raw `long` array alone takes ~8 GB plus overhead, exceeding many environments. Alternative methods or data properties must be considered.

## 18. Design checklist before submitting

1. **Variant confirmed?** 0/1, bounded, or unbounded; at most W or exact W?
2. **Item parameters accurate?** `w_i`, `v_i`, `k_i`; value and weight scaled by copy count.
3. **DP base cases properly set?** At-most: zero table; exact: only weight 0 reachable.
4. **Handled `k_i=0`?** Create no groups for out-of-stock types.
5. **For positive w, capped `k_i` at `floor(W/w_i)`?** Preserves optimum, cuts work.
6. **Groups formed via `take=min(power,remaining)`?** Neither drop remainder nor exceed k.
7. **All counts q from 0 to k' still representable?** Based on the contiguous sums lemma.
8. **Total copies across groups equal k'?** Do not inflate inventory.
9. **Scaled both group weight and group value?** Pseudo-item t represents t copies.
10. **Each group chosen at most once?** 1D DP must iterate capacity **descending**.
11. **If reconstruction is needed, stored enough history/parent?** Never infer directly from the final 1D array.
12. **If zero weights exist, handled separately?** Avoid dividing by 0 and distinguish bounded/unbounded.
13. **If negative values or minimum-pick constraints exist, are base cases still right?** Revisit `0` and `−INF`.
14. **Checked overflow and allocation?** Group products and `W+1`.
15. **Stated complexity accurately?** `O((W+1)M)` with `M=O(Σ log(k_i'+1))`; O(W+1) memory when processing groups directly.
16. **Compared against brute force on small cases?** Confirm quantity bounds and feasibility.
17. **If faster speed is needed, considered monotone queue?** Can reach `O(nW)` though harder to implement.
18. **If multiple resources exist, kept all constraints?** Splitting does not eliminate budget-dimension blowup.

**Remember:** split quantity k into groups **`1,2,4,...,remainder`**, turning each group into a 0/1 pseudo-item with weight and value scaled by its copy count. By the contiguous sums lemma, all quantities `0..k` remain representable, so the optimal value of bounded knapsack is **preserved**. Then apply 0/1 knapsack **iterating capacity descending**, reducing processing rounds from linear dependence on copy counts to **logarithmic**; one must still properly verify base cases, resources, overflow, and reconstruction requirements.
