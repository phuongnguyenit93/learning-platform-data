# Bounded Knapsack

## 1. Problem Statement and Example

The **bounded knapsack** problem gives n item types and a knapsack capacity W. Type i has an integer weight wᵢ, a value vᵢ, and a maximum available count qᵢ. We must choose integer copy counts xᵢ from 0 to qᵢ to maximize total value while keeping total weight at most W:

~~~text
Maximize  Σ xᵢ · vᵢ
Subject to Σ xᵢ · wᵢ ≤ W
           0 ≤ xᵢ ≤ qᵢ
           xᵢ integer
~~~

Example with W=10:

| Type | Weight | Value | Available Quantity |
| --- | ---: | ---: | ---: |
| A | 3 | 6 | 2 |
| B | 4 | 7 | 2 |
| C | 2 | 3 | 3 |

Choosing 2A+1B uses 2·3+4=10 weight and yields value 2·6+7=**19**. That is the optimal value for this example. We cannot take 3A because q_A=2; we cannot take three B's even if we wanted higher value because q_B=2.

This is dynamic programming over the **capacity resource**. A state represents an allowed capacity level, and the decision is how many copies of a type to take. This differs from 0/1 knapsack (each item at most one copy) and complete/unbounded knapsack (unlimited copies within capacity).

## 2. Contract and Preconditions

In this lesson and its Java 17 program:

- W is a nonnegative integer; each type has **positive integer** wᵢ and nonnegative integer qᵢ.
- Value vᵢ may be negative, zero, or positive.
- Selecting the **empty set** with weight 0 and value 0 is allowed.
- Only **weight ≤ W** is required; filling W completely is not mandatory.
- Output includes the maximum total value; when reconstruction is needed, it also returns the copy count for each type and actual used weight.
- Two types are distinguished by their input position, even if their weights and values match.
- The input list is not modified. If W is too large to allocate a table, the problem requires a different resource approach.
- When intermediate values exceed the numeric type used, an error must be raised or a wider numeric type used rather than overflowing silently.

This implementation **does not support wᵢ=0**: it relies on integer division W/wᵢ to cap the effective limit. For general bounded knapsack, weight-0 types can be preprocessed separately: if their value is positive, take all qᵢ copies; if nonpositive, skip them when the empty set is permitted. Negative weights do not belong to the standard resource model.

With the ≤W objective, items with vᵢ<0 do not help: skipping them stays valid and gives a better value. Items with vᵢ=0 also add no value; the example adopts the convention of **skipping types with nonpositive value**. That rule cannot be used if **exact fill W** or a minimum item count is required.

## 3. Do Not Confuse with 0/1 and Unbounded Knapsack

| Problem | Copies per type | 1D DP update direction when looping items outer |
| --- | --- | --- |
| 0/1 | 0 or 1 | Descending capacity to prevent reuse |
| Unbounded | Unlimited except by capacity | Ascending capacity to allow reuse |
| Bounded | 0 to qᵢ | Enforce limit via copy counts or binary-split bundles |

Suppose there is only one type with w=2, v=5, W=6:

- Under 0/1, the answer is 5.
- Under bounded with q=2, the answer is 10.
- Under unbounded, the answer is 15.

Using an **ascending** unbounded update loop for a bounded type allows copy counts to exceed qᵢ. This is a very common bug.

## 4. DP Recurrence by Type and Capacity

Let F[i][c] be the maximum total value using the **first i types**, when allowed to use **at most c units of weight**. Base case:

~~~text
F[0][c] = 0, for 0 ≤ c ≤ W
~~~

Because the empty set is a valid solution at every capacity.

For type i with wᵢ>0, vᵢ, qᵢ:

~~~text
F[i][c] =
    max ( F[i-1][c-k*wᵢ] + k*vᵢ )
    over k = 0..min(qᵢ, floor(c/wᵢ))
~~~

Choosing k=0 means skipping type i. Choosing k>0 uses k copies and leaves capacity c−k·wᵢ for the **preceding types**. Since the formula always references F[i−1], it never reuses type i beyond the chosen k.

Example for type A: w=3, v=6, q=2, at c=7:

~~~text
F[i][7] = max(
    F[i-1][7],
    F[i-1][4] + 6,
    F[i-1][1] + 12
)
~~~

We must not try k=3, nor access negative capacities.

**Proof of recurrence:** any valid solution uses some specific k within the stated range. Fixing k, the remaining items come solely from the first i−1 types with capacity c−k·wᵢ; by definition of F, the optimal value for that remainder is F[i−1][c−k·wᵢ]. Taking the max over all valid k covers every valid solution and creates no invalid ones.

## 5. Direct Solution and Effective Limits

The clearest implementation uses two rows `previous`/`current`; for each i and c, iterate over all k per the formula above. Only two rows of O(W) memory are needed when only the optimal value is required.

Time bound:

~~~text
O(W * Σᵢ (min(qᵢ, floor(W/wᵢ)) + 1))
~~~

If copy limits are large, trying every k slows down the algorithm. We can cap the limit upfront:

~~~text
effectiveᵢ = min(qᵢ, floor(W / wᵢ))
~~~

No valid solution can use more than W/wᵢ copies because that type's weight alone would exceed W. Thus replacing qᵢ with effectiveᵢ **loses no feasible solutions**.

Another simple approach expands each copy into a separate 0/1 item and runs descending updates. It is correct, but takes O(W·Σ effectiveᵢ) time. With qᵢ=1,000,000,000 while W=3, w=1, only 3 effective copies need consideration rather than a billion; yet when W is large, faster techniques are still preferable.

## 6. Binary Splitting to Reduce to 0/1 Knapsack

**Binary splitting** replaces t effective copies with **bundles** of sizes 1,2,4,8,… plus a remainder bundle. Each bundle acts as an independent 0/1 item:

~~~text
groupWeight = copies * wᵢ
groupValue  = copies * vᵢ
~~~

For example, t=13 splits into bundles of sizes [1,2,4,6]. Taking or skipping each bundle represents **every integer from 0 to 13**, never exceeding 13 since the bundle sizes sum to 13.

Explanation: powers 1,2,4,…,2^(h−1) represent every integer in [0,2^h−1]. The remainder bundle r≤2^h adds the interval [r,r+2^h−1]; the two intervals overlap or touch, covering [0,t] completely.

Each type splits into O(log(t+1)) bundles instead of t copies. Let K be the total number of bundles across types with positive value. The problem then becomes **0/1 knapsack over K bundles**.

**Critical note when counting solutions:** bundle representations may not be unique. For t=2, the bundles are [1,1]; choosing the first bundle or the second both represent taking **one copy of the same type**. Splitting is valid for maximizing value, but if you need to count ways to choose **per-type quantities**, you must not directly apply 0/1 solution counting to the bundles because it can overcount the same original assignment.

## 7. One-Dimensional DP over Bundles

Let dp[c] be the best value with weight at most c. Initialize dp[c]=0 for all c.

For bundle g with weight gw>0 and value gv:

~~~text
for c = W downTo gw:
    dp[c] = max(dp[c], dp[c-gw] + gv)
~~~

The **descending** loop is mandatory. When updating dp[c], dp[c−gw] still holds the value from **before bundle g**, because c−gw<c has not been updated in this pass. Thus bundle g can be taken at most once.

If the loop runs **ascending**, the same bundle can be taken multiple times in one update pass, breaking the copy-count limit.

After all bundles are processed, the answer is dp[W]. Because dp[c] represents **weight at most c**, initializing to 0 allows the empty solution; filling W completely is not required. This distinguishes it from **exact-fill**.

## 8. Reconstructing an Optimal Solution

To return only the optimal value, a single `dp[W+1]` array suffices. To recover how many copies of each type were taken, record decisions **per bundle stage**.

An easy-to-verify approach:

1. Create a boolean table `take[g][c]` for each bundle g and capacity c.
2. When choosing bundle g **strictly increases** dp[c], set `take[g][c]=true`.
3. On **ties**, keep the previous solution so `take[g][c]` remains false.
4. Scan g backward from K−1 down to 0, starting at `remaining=W`.
5. If `take[g][remaining]` is true, add the bundle's `copies` to the corresponding type's count and subtract `groupWeight` from `remaining`.

The `take` table records choices at **each stage**. Do not merely maintain a single `parent[c]` array pointing into overwritten DP states: those pointers can point to decisions mutated in later stages, causing reconstruction to assemble incompatible choices.

For the A/B/C example, reconstruction accurately yields:

~~~text
Counts [A, B, C] = [2, 1, 0]
Used weight     = 2*3 + 1*4 = 10
Best value      = 2*6 + 1*7 = 19
~~~

The decision table uses O(KW) booleans; **the reconstruction version no longer runs in O(W) memory**.

## 9. Java 17: Standalone Runnable Program

Each type is `Item(name, weight, value, limit)`. The program provides two methods:

- `bestValueOnly`: optimizes value only using a 1D `dp` array.
- `solve`: optimizes and reconstructs counts in the input type order.

Both use the same binary splitting. Negative limits, zero or negative weights, and negative capacities are rejected; null inputs are rejected. `Math.addExact`/`Math.multiplyExact` prevent silent numeric overflow. `capacity=0` is valid.

Save as **`BoundedKnapsackExample.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BoundedKnapsackExample {
    private BoundedKnapsackExample() {}

    public record Item(
            String name, int weight, long value, int limit) {}

    public record Solution(
            long bestValue, int usedWeight, List<Integer> counts) {}

    private record Chunk(
            int itemIndex, int copies, int weight, long value) {}

    private static List<Chunk> makeChunks(
            List<Item> items, int capacity) {
        Objects.requireNonNull(items, "items");
        if (capacity < 0 || capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("invalid capacity");
        }

        List<Chunk> chunks = new ArrayList<>();
        for (int i = 0; i < items.size(); i++) {
            Item item = Objects.requireNonNull(items.get(i), "item");
            Objects.requireNonNull(item.name(), "item.name");
            if (item.weight() <= 0 || item.limit() < 0) {
                throw new IllegalArgumentException(
                        "weight <= 0 or limit < 0");
            }

            // Valid only for the <= capacity, optional-empty variant.
            if (item.value() <= 0) {
                continue;
            }

            int remaining = Math.min(
                    item.limit(), capacity / item.weight());
            long bundle = 1L;

            while (remaining > 0) {
                int copies = (int) Math.min(bundle, remaining);
                int groupWeight = Math.multiplyExact(
                        copies, item.weight());
                long groupValue = Math.multiplyExact(
                        item.value(), (long) copies);

                chunks.add(new Chunk(
                        i, copies, groupWeight, groupValue));
                remaining -= copies;
                bundle *= 2L;
            }
        }
        return chunks;
    }

    public static long bestValueOnly(
            List<Item> items, int capacity) {
        List<Chunk> chunks = makeChunks(items, capacity);
        long[] dp = new long[capacity + 1];

        for (Chunk g : chunks) {
            for (int c = capacity; c >= g.weight(); c--) {
                long candidate = Math.addExact(
                        dp[c - g.weight()], g.value());
                if (candidate > dp[c]) {
                    dp[c] = candidate;
                }
            }
        }
        return dp[capacity];
    }

    public static Solution solve(
            List<Item> items, int capacity) {
        List<Chunk> chunks = makeChunks(items, capacity);
        long[] dp = new long[capacity + 1];
        boolean[][] take =
                new boolean[chunks.size()][capacity + 1];

        for (int g = 0; g < chunks.size(); g++) {
            Chunk chunk = chunks.get(g);
            for (int c = capacity; c >= chunk.weight(); c--) {
                long candidate = Math.addExact(
                        dp[c - chunk.weight()], chunk.value());
                // On ties, keep the previously stored solution.
                if (candidate > dp[c]) {
                    dp[c] = candidate;
                    take[g][c] = true;
                }
            }
        }

        int[] countArray = new int[items.size()];
        int remaining = capacity;

        for (int g = chunks.size() - 1; g >= 0; g--) {
            if (take[g][remaining]) {
                Chunk chunk = chunks.get(g);
                countArray[chunk.itemIndex()] += chunk.copies();
                remaining -= chunk.weight();
            }
        }

        List<Integer> counts = new ArrayList<>();
        for (int amount : countArray) {
            counts.add(amount);
        }
        return new Solution(
                dp[capacity],
                capacity - remaining,
                List.copyOf(counts));
    }

    public static void main(String[] args) {
        List<Item> items = List.of(
                new Item("A", 3, 6, 2),
                new Item("B", 4, 7, 2),
                new Item("C", 2, 3, 3));

        Solution main = solve(items, 10);
        System.out.println("Best value: " + main.bestValue());
        System.out.println("Counts [A, B, C]: " + main.counts());
        System.out.println("Used weight: "
                + main.usedWeight() + "/10");
        System.out.println("Value only: "
                + bestValueOnly(items, 10));

        Solution tie = solve(List.of(
                new Item("X", 2, 3, 2),
                new Item("Y", 4, 6, 1)), 4);
        System.out.println("Tie: value=" + tie.bestValue()
                + ", counts=" + tie.counts());

        Solution negative = solve(List.of(
                new Item("D", 2, -4, 3),
                new Item("E", 5, 8, 1)), 5);
        System.out.println("Negative: value="
                + negative.bestValue()
                + ", counts=" + negative.counts());

        Solution large = solve(List.of(
                new Item("G", 1, 2, 1_000_000_000)), 3);
        System.out.println("Huge limit: value="
                + large.bestValue()
                + ", counts=" + large.counts());

        Solution zero = solve(items, 0);
        System.out.println("Zero capacity: value="
                + zero.bestValue()
                + ", counts=" + zero.counts());

        try {
            solve(List.of(new Item("bad", 0, 5, 1)), 5);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Zero weight: IllegalArgumentException");
        }
    }
}
~~~

Run with JDK 17 or higher:

~~~bash
javac -encoding UTF-8 BoundedKnapsackExample.java
java BoundedKnapsackExample
~~~

Exact expected stdout:

~~~text
Best value: 19
Counts [A, B, C]: [2, 1, 0]
Used weight: 10/10
Value only: 19
Tie: value=6, counts=[2, 0]
Negative: value=8, counts=[0, 1]
Huge limit: value=6, counts=[3]
Zero capacity: value=0, counts=[0, 0, 0]
Zero weight: IllegalArgumentException
~~~

In Tie, taking two X's gives value 6 or one Y also gives value 6. Because the code **leaves decisions unchanged on ties**, it returns [2,0]; this is one optimal solution, not the only one. In Huge limit, capacity 3 caps the one-billion limit down to 3 copies, avoiding a billion loop iterations.

## 10. Proof of Optimization Correctness

**Step 1 — Quantity equivalence:** each binary bundle contributes a nonnegative copy count; the sum of all bundles equals the effective limit t. Thus selecting any subset of bundles never exceeds t. Conversely, every k∈[0,t] can be represented by a subset of bundles, so no feasible copy count from the original problem is lost. Each bundle's weight and value equal the totals for those exact copies.

**Step 2 — 0/1 DP correctness:** before the first bundle, the empty solution is optimal at all capacities and dp[c]=0. Assume the previous dp is correct. For bundle g, every valid solution either skips g (value dp_old[c]) or takes g once (value dp_old[c−gw]+gv). The descending loop ensures reads come from dp_old. Taking the max of both cases yields the true new dp. Induction over bundles proves dp[W] is optimal.

**Step 3 — Reconstruction correctness:** `take[g][c]` records that selecting bundle g improved that stage's solution based on the prior stage. Walking backward from the last bundle to the first tracks the exact corresponding capacity, and each bundle is considered at most once. Each type's copy count sums the `copies` of taken bundles, never exceeding qᵢ; total weight is at most W, and total value equals dp[W].

On ties, keeping the old solution stays optimal; this rule simply selects one deterministic solution among multiple optima. The above argument does not require all values to be positive, though **skipping nonpositive-value bundles** is valid only because empty selection is allowed and the constraint is ≤W.

## 11. Complexity and Trace Storage Cost

Let tᵢ=min(qᵢ, floor(W/wᵢ)), and let K be the number of bundles from types with positive value.

| Method | Time | Auxiliary Space |
| --- | --- | --- |
| DP trying every k | O(W·Σ(tᵢ+1)) | O(W) with two rows |
| Expanding each copy into 0/1 items | O(W·Σtᵢ) | O(W) when returning value only |
| Binary splitting + 1D dp | O(WK) | O(W+K) |
| Binary splitting + `take[K][W+1]` trace | O(WK) | O(WK+W+K+n) |
| Monotone queue per residue class | O(nW), under O(1) arithmetic | O(W) or more depending on trace |

Typically K=O(Σ log(tᵢ+1)); if tᵢ=0, that type creates no bundles. Sorting is **not required** in binary splitting, unlike some greedy algorithms.

Even when W fits in an `int`, not every machine can allocate `dp[W+1]`, especially a `take` table with K rows. This algorithm is **pseudo-polynomial** in W: if W is encoded in b bits, W can be exponential in b. Do not describe O(nW) time as polynomial in *input bit-length* without stating the model.

If values exceed `long` range, `Math.addExact` throws `ArithmeticException`. Using `BigInteger` overcomes range limits, though addition cost then depends on digit length.

## 12. O(nW) Optimization via Monotone Queue: When Is It Needed?

An advanced optimization avoids creating K bundles by grouping **capacities with the same remainder modulo weight wᵢ**. For a type (w,v,q), from the old DP row:

~~~text
new[c] = max over k=0..min(q,floor(c/w)):
             old[c-k*w] + k*v
~~~

Fix remainder r∈[0,w), write c=r+jw, and let t=j−k:

~~~text
new[r+j*w] =
    j*v + max over t ∈ [max(0,j-q),j]:
                (old[r+t*w] - t*v)
~~~

The bracketed expression is a **sliding-window maximum** over index t. Maintaining a decreasing deque and popping indices that fall out of window gives amortized O(1) per position, O(W) per type, and O(nW) across n types.

This is useful when W is moderate yet limits are high, though the implementation is more complex, especially with reconstruction. It **does not** eliminate the pseudo-polynomial factor: you still iterate over W capacity states.

## 13. Exact-Fill Capacity W Variant

The **exact-fill bounded knapsack** differs from the Java implementation:

- Requires Σxᵢwᵢ= W.
- The empty solution is valid only when W=0.
- Negative values may have to be selected to meet the exact weight.
- Must distinguish **unreachable** states from states with score 0 or negative.

Exact-fill 0/1 DP initialization:

~~~text
reachable[0] = true,  dp[0] = 0
reachable[c] = false for all c > 0

When processing bundle of weight gw:
    scan c descending from W down to gw
    transition only if reachable[c-gw] == true
    update best/reachable[c] when a better solution is found
~~~

The Java program cannot be reused as-is because it skips negative-value types and initializes dp[c]=0 for all c. For instance, with W=3 and one type w=3, v=−5, q=1: the **≤W** variant picks empty for value 0, whereas the **exact W** variant must take that copy for value −5.

Another variant requires choosing **exactly T items** or satisfying two resources simultaneously. Then the state needs an extra dimension for item count or the second resource; never infer its answer from the current 1D DP.

## 14. Testing Against an Exhaustive Enumeration Oracle

For small n and qᵢ, build a reference solver using recursion over every valid copy count k of each type:

~~~text
brute(i, weight, value):
    if i == n:
        if weight <= W:
            update best
        return

    for k = 0 .. qᵢ:
        if weight + k*wᵢ <= W:
            brute(i+1, weight+k*wᵢ, value+k*vᵢ)
~~~

The number of combinations can reach the product ∏(qᵢ+1), so this is **strictly a test oracle for small inputs**, not a production algorithm.

Key test cases:

| Input | Result to Verify |
| --- | --- |
| A(3,6,2), B(4,7,2), C(2,3,3), W=10 | Value 19, solution [2,1,0] |
| X(2,3,2), Y(4,6,1), W=4 | Value 6, multiple solutions possible |
| D(2,−4,3), E(5,8,1), W=5 | Value 8, D not chosen |
| G(1,2,1,000,000,000), W=3 | Value 6, 3 copies taken |
| W=0, all w>0 | Value 0, all counts 0 |
| All q=0 | Value 0 |
| Type with w>W | Cannot be chosen |
| Type with v=0 | Can be skipped without hurting optimum |
| Weight 0 or negative q | IllegalArgumentException |
| Empty list | Value 0 |

When results include reconstruction, verify **every constraint**, not just `best`: each count[i] is an integer in [0,qᵢ], total weight ≤W, total value of counts equals `best`, and the original list is unmodified.

Because an instance may have **multiple optimal solutions**, the oracle should not enforce identical count vectors. It should compare the optimal value and validate the returned solution.

## 15. Common Bugs and Checklist

Common bugs:

1. **Using an ascending loop for a 0/1 bundle:** the bundle gets reused indefinitely.
2. **Not capping by qᵢ:** turns bounded into unbounded.
3. **Iterating k and reading same-type states carelessly:** can duplicate copies beyond intended k.
4. **Forgetting k=0:** forces taking an unprofitable new type.
5. **Treating dp[c] as exact weight c** while initializing dp[c]=0 everywhere.
6. **Skipping negative items in exact-fill:** can discard the only valid solution.
7. **Computing groupWeight/groupValue in too narrow a type:** overflows before DP runs.
8. **Storing only parent[c] in an overwritten DP without versioning:** can reconstruct an invalid combination.
9. **Confusing value-optimizing binary splitting with solution counting:** bundles can represent the same count in multiple ways.
10. **Ignoring the `take` table in memory accounting:** the reconstruction version uses O(KW), not O(W).
11. **Assuming O(nW) is always fast:** W is a numerical value that can be huge.
12. **Checking only the total score without verifying count and weight limits:** can return the score of an infeasible plan.

Checklist before applying:

- [ ] Is the problem 0/1, bounded, or unbounded?
- [ ] Must capacity be **at most W** or **exactly W**?
- [ ] Is the empty solution valid?
- [ ] Are wᵢ>0, qᵢ≥0, and handling of negative values / zero weights specified?
- [ ] Is qᵢ capped to min(qᵢ, floor(W/wᵢ))?
- [ ] If binary splitting, do the bundle copy counts sum to the effective limit?
- [ ] Is each 0/1 bundle updated in **descending** capacity order?
- [ ] If reconstruction is needed, are decisions stored per stage and memory budgeted?
- [ ] Has it been tested against brute force on small cases?
- [ ] Are numeric overflow, huge W, and value optimization vs. solution counting addressed?

**Conclusion:** Bounded knapsack is capacity-and-count-constrained DP. The direct recurrence tests all k from 0 to qᵢ; **binary splitting** turns each type into O(log qᵢ) 0/1 bundles and updates dp in **descending** capacity order. The ≤W condition, empty-solution validity, nonpositive weight/value handling, and reconstruction requirements must all be stated explicitly to avoid running valid code on the wrong problem variant.
