# Controlling Memory Limits and Tracking Choices During Table Compression

**Memory optimization in dynamic programming (DP)** reduces how many states are stored simultaneously without **changing the optimal answer**. However, when a problem also requires **traceback/reconstruction** to output an explicit solution—such as items chosen in a knapsack, a longest common subsequence, or a grid path—compressing the table can erase the history of earlier choices.

Consequently, a sound DP design must address **two separate requirements**: (1) compute the optimal value accurately within time and RAM budgets; (2) retain enough information to reconstruct a solution if the problem asks for one. Never assume that because a value-only algorithm runs in O(W) space, outputting the full choice list also takes O(W) space.

This lesson belongs to **Resource-Based Dynamic Programming**, focusing on calculating memory budgets, dependency-driven table compression, bit-packed decision storage, blockwise recomputation, space–time trade-offs, and verifying traceback under state compression. The primary example is **0/1 knapsack**; additional examples include LCS, grid paths, and interval DP.

**Objectives:** distinguish "value only" from "must output a solution"; estimate cells and bytes before allocating; prove scan directions when compressing 2D to 1D; recognize why naive parent pointers over overwritten DP arrays fail; implement Java 17+ using `long[]` for values and `BitSet[]` for decisions; explain when checkpoint recomputation or Hirschberg applies; provide tests cross-checked against brute force.

## 1. Clarify Output Requirements Before Optimizing Memory

Suppose a problem selects items under total weight limit W. There are at least three distinct output contracts:

1. **Optimal value only:** e.g., result `11`. Only the optimum needs computing, with no list of chosen items.
2. **Value plus one solution:** e.g., total value `11`, choosing item indices `[0,2]`. The algorithm must store or reconstruct choice history.
3. **All optimal solutions / count of optimal solutions:** demands even more information; a single traceback path cannot represent all plans.

These three contracts are **not equivalent in memory**. Code using a single `dp[c]` array can find the optimal value, yet cannot infer every per-item choice on its own. Conversely, when only the value is needed, allocating a decision matrix can be a major waste.

### Classification Table

| Requirement | Data to Preserve | Reference Techniques |
|---|---|---|
| Optimal value | States still needed by transitions | Rolling array, 1D DP |
| One solution | Path from target back to base, or ability to recompute it | Parent/take table, checkpoints, divide and conquer |
| Count solutions | Ways reaching each state; rules to prevent double-counting | Counting DP, possibly modulo/`BigInteger` |
| List all solutions | Branching info and large output space | Traceback DAG, controlled backtracking |

**Important:** multiple solutions may share the same value; the algorithm must specify a tie-breaking rule or accept any valid optimal plan. "Returning the right value" is not enough to validate an emitted item list.

## 2. Estimating RAM via Cells, Data Types, and Overhead

Suppose there are n items and capacity W. A full 2D DP table typically has `(n+1)(W+1)` states. Using 8-byte `long` values, the **elements alone** occupy roughly:

**`8·(n+1)·(W+1) bytes`.**

In Java, `long[][]` is an array of references to subarrays, adding overhead for the outer array, each row header, alignment, and references. That figure is **not exact heap usage**. Likewise, for `boolean[][]`, never assume Java stores one bit per boolean.

Keeping only one `long[W+1]` row brings raw elements down to roughly:

**`8·(W+1) bytes`**.

If storing one yes/no decision per `(item, capacity)` pair, a packed bit structure like `BitSet[]` needs roughly:

**`n·(W+1)/8 bytes`** ideally (rounded up to machine words plus object overhead).

### Large-Scale Example

With `n=4,000`, `W=100,000`:

- Full `long[][]` table takes roughly `8×4001×100001 ≈ 3.20 GB` **just for element payloads**.
- 1D value array takes `8×100001 ≈ 0.80 MB`.
- Storing one decision bit per `(item,c)` takes roughly `4000×100001/8 ≈ 50.0 MB` of raw bits, excluding rounding, headers, and auxiliary structures.

A `boolean[][]` matrix is not equivalent to a bit-packed matrix: bytes per cell and overhead depend on Java's object representation; `BitSet` is a clear choice for bit-level decisions.

**Unit conversions:** 1 decimal MB = 1,000,000 bytes; 1 MiB = 1,048,576 bytes. Do not mix them up when checking heap limits. Beyond DP tables, account for input arrays, reconstruction state, Java objects, buffers, stacks, and the rest of the process heap.

### Checking Overflow When Computing Sizes

Never write:

~~~java
// Can overflow int before checking.
int numberOfCells = (n + 1) * (capacity + 1);
~~~

Use a wide type and validate before allocating:

~~~java
long valueCells = (long) capacity + 1L;
long decisionCells = (long) n * valueCells;
if (capacity < 0 || capacity == Integer.MAX_VALUE) {
    throw new IllegalArgumentException("Invalid capacity");
}
if (decisionCells > 40_000_000L) {
    throw new IllegalArgumentException("Trace budget exceeded");
}
~~~

**The check above is purely illustrative:** 40 million bits equals ~5 MB of raw bits; `BitSet[]` and other objects use additional RAM. In production systems, thresholds must reflect actual heap budgets, live memory, thread counts, and GC headroom. Never promise that passing a threshold guarantees no out-of-memory errors.

In particular, `new long[capacity+1]` overflows when `capacity` is `Integer.MAX_VALUE`. Validate bounds **before** computing `capacity+1` in `int` or allocating arrays.

## 3. Which Dependencies Allow Table Compression?

Memory optimization starts with the **state dependency graph**:

- If `dp[i]` reads only `dp[i−1]` and `dp[i−2]`, like Fibonacci, keep just two variables.
- If `dp[r][c]` reads only row r−1 and position c−1 of the current row, like right/down grid path counting, use one row and scan c **ascending**.
- If 0/1 knapsack `dp[i][c]` reads only **row i−1**, use one row and scan c **descending**.
- If LCS `dp[i][j]` reads only row i−1 and the left cell in the current row, two rows suffice for computing **length**.

**Rule:** discard a state layer only when no transition still needs to read it; and separate the questions "keep **values**?" from "reconstruct the **path**?".

### Opposite Scan-Direction Examples

For grid path counting when computing `ways[c]`:

- Old `ways[c]` holds ways from **above**.
- New `ways[c−1]` holds ways from the **left** in the current row.

Because we need the **new** left cell, scan c ascending.

For 0/1 knapsack at item i and capacity c:

- Old `dp[c]` holds the optimal value **skipping** item i.
- Old `dp[c−w[i]]` holds the value before considering item i, ensuring item i is added **at most once**.

Because we need the **un-updated** lower-index cell, scan c descending. Different orders arise from state definitions, not array-naming conventions.

## 4. Case Study: 0/1 Knapsack

Given n items, where item i has **positive** integer weight `w[i]` and **nonnegative** integer value `v[i]`. Each item can be chosen **at most once**. With capacity W≥0, find the maximum value of a subset with total weight ≤W.

### 2D State Definition

**`DP[i][c]` = maximum total value using only the first i items, with capacity at most c.**

Domain `0≤i≤n`, `0≤c≤W`. Base case `DP[0][c]=0` since no items are available.

For the i-th item (1-based, weight `w[i−1]`, value `v[i−1]`):

- If `w[i−1]>c`: `DP[i][c]=DP[i−1][c]`.
- Otherwise:

**`DP[i][c] = max(DP[i−1][c], DP[i−1][c−w[i−1]]+v[i−1])`.**

The two branches skip the last item or take it once. Both must read only the **previous row**, never a result that already used the same item.

### Example Table

Given:

`weights=[2,3,4]`, `values=[4,5,7]`, `W=6`.

| i items / c | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 items | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| After item 0 (2,4) | 0 | 0 | 4 | 4 | 4 | 4 | 4 |
| After item 1 (3,5) | 0 | 0 | 4 | 5 | 5 | 9 | 9 |
| After item 2 (4,7) | 0 | 0 | 4 | 5 | 7 | 9 | 11 |

**Optimal value:** `DP[3][6]=11`, achieved by picking items **0 and 2**, total weight 2+4=6, total value 4+7=11.

For W=5, the answer is **9**, picking items **0 and 1**. When two subsets tie for the optimal value, either can be returned unless a specific tie-breaker is specified.

## 5. Compressing to One Array for Value Only

Use `dp[c]` to store the best value for capacity c after processed items. Initialize all entries to 0. For each item i, scan c **descending from W down to w[i]**:

~~~java
// Snippet inside the item loop, using long[] dp.
for (int c = capacity; c >= weight; c--) {
    dp[c] = Math.max(dp[c], dp[c - weight] + (long) value);
}
~~~

**Invariant:** before starting an item's pass, every `dp[c]` equals `DP[i−1][c]`. When processing c in descending order, `dp[c−weight]` has not been modified in this pass because `c−weight<c`. Thus updates read from the previous row, computing `DP[i][c]` for each c. After the pass, `dp` equals row i.

### Counterexample for Wrong Scan Direction

Suppose there is **only one item** `(w=2,v=4)` and capacity W=6.

- Correct 0/1 answer is **4** (cannot reuse the item to get 8 or 12).
- Scanning c **ascending** sets `dp[2]=4`, then reads it to set `dp[4]=8`, then `dp[6]=12` within **the same item's pass**.
- That is **unbounded knapsack** behavior (allowing item reuse), not 0/1.

**Time:** O(n(W+1)) worst case; **space:** Θ(W+1) for the value array. When W is encoded in binary, this is **pseudo-polynomial**, not polynomial in the bit-length of W.

**Limitation:** the 1D array returns `dp[W]`. It cannot tell whether item i was taken at some capacity c in an earlier pass; earlier rows were overwritten.

## 6. Why Can Naive Parent Pointers on 1D DP Fail?

A tempting yet dangerous idea is setting `parent[c]=i` whenever item i improves `dp[c]`, then following parent pointers from c=W to collect chosen items. This is **not always valid** because a pointer can reference `dp[c−w[i]]` **from an earlier time**, while that predecessor's own `parent` is later overwritten by other items.

Example with three items:

`weights=[2,1,1]`, `values=[3,2,2]`, `W=2`.

- After item 0: `dp[2]=3` (pick item 0).
- After item 1: `dp[2]` stays 3; `dp[1]=2` (pick item 1).
- After item 2: at c=2, `dp[2]` improves to 4 using item 2 plus `dp[1]=2` **from before item 2's pass**. Thus value 4 corresponds to **item 1 and item 2**.
- Then at c=1 within item 2's pass, `dp[1]=2` ties and stays unchanged under `candidate>dp[c]`. In this example the pointer happens to preserve item 1. However, if tie-breaking changes to overwrite pointers on equality, `parent[1]` changes to **item 2** after `dp[2]` already used item 2. Following `parent[2]→2` then `parent[1]→2` uses item 2 **twice**, violating 0/1.

The root issue is not merely `>` vs. `>=`: `parent[c]` **lacks the time dimension i**, so it cannot accurately represent decisions at state `DP[i][c]`. Persistent pointers or immutable node chains can work, yet the simplest provably correct approaches store **decisions per `(i,c)`** or recompute lost rows.

**Conclusion:** never tack "exact reconstruction" onto an array whose invariant was proved only for **values**. Reconstruction structures need their own invariant.

## 7. BitSet Decision Storage: 1D Values + Valid Reconstruction

To use less memory than `long[][]` while still returning chosen items, store:

- One value array `long[] dp`, length W+1.
- One `BitSet` per item pass i, called `take[i]`. Bit c is set if when processing item i at capacity c, **taking item i strictly improved the value** over skipping it.

Specifically, during item i's pass (descending c):

`candidate = dp[c−w[i]] + v[i]`.

If **`candidate > dp[c]`**, set `dp[c]=candidate` and `take[i].set(c)`. On ties, keep the **skip item i** branch so the bit stays false. This is the example's tie-breaking rule; it creates a deterministic path, though it **does not promise** the lexicographically smallest index list for all inputs.

### Backtracking from the Last Item

After processing all n items, start at `c=W`. Loop i from n−1 down to 0:

- If `take[i].get(c)` is true, item i belongs to **a recorded optimal solution** at state `(i+1,c)`. Add i to the list and subtract `w[i]` from c.
- If the bit is false, state `(i+1,c)` took its value from the prior row without item i; keep c unchanged.
- After n steps, reverse the list since we walked backward.

Whenever item i is taken at capacity c, the set bit came from reading the **previous row** at `c−w[i]`. Decrementing c and i lands on that exact predecessor state. Thus every item is considered once with no reuse bug.

### Walkthrough

With `weights=[2,3,4]`, `values=[4,5,7]`, W=6:

1. Start after item 2 at c=6, `take[2].get(6)=true`: pick item 2, reduce c=2.
2. At item 1 and c=2, weight 3 is too heavy: skip.
3. At item 0 and c=2, `take[0].get(2)=true`: pick item 0, reduce c=0.

Reversing yields **`[0,2]`**, weight 6, value 11.

### BitSet Memory

`BitSet` packs bits into 64-bit words; `BitSet[]` per item requires roughly `n·ceil((W+1)/64)` 64-bit words if fully populated, plus per-array and object overhead. Total storage:

**`O(W+1 + n·(W+1)/wordBits)`** machine words, or simply **O(W) `long` values + O(nW) decision bits**.

Converting everything to bytes, bit-packed decisions still grow as nW—this is not O(W) total memory for solution reconstruction. When both n and W are huge, even bit storage can exceed budget, calling for other techniques.

## 8. Full-Table Storage and Trade-Offs

An easier-to-trace alternative keeps `DP[i][c]` for all i,c. After filling, backtrack:

- If `DP[i][c]==DP[i−1][c]`, an optimal plan **skips item i**; per the skip-on-tie rule, follow that branch.
- Otherwise, if item i fits, we must have `DP[i][c]==DP[i−1][c−w[i]]+v[i]`; pick item i and reduce c.

This table is straightforward to inspect by hand and debug, at the cost of **Θ(nW) numeric cells**, which is often huge.

| Approach | Gets value | Returns one plan | Primary memory | Fill time |
|---|---|---|---|---|
| Table `long[n+1][W+1]` | Yes | Yes, backtrack table | Θ(nW) `long`s | O(nW) |
| Rolling `long[W+1]` | Yes | No direct path | Θ(W) `long`s | O(nW) |
| Rolling + `BitSet[n]` | Yes | Yes, trace bits `(i,c)` | Θ(W) `long`s + Θ(nW) bits | O(nW) |
| Blockwise snapshot/checkpoint | Yes | Yes via recomputation | Depends on block size | O(nW) with recompute factor |

The table assumes fairly large W and n; when W=0 or n=0, arrays/results are simpler. Also, every approach requires space for the **input or output** itself in overall application memory.

## 9. Checkpointing and Recomputation: Trading Time for Lower RAM

If an n×W bit table is still too large, we can avoid storing every decision. Instead, split the n items into blocks of **B items**.

**Forward pass:**

1. Run 1D DP across the items.
2. Save a **copy of the `dp` array** at block boundaries, e.g., after 0, B, 2B, ... items.
3. Keep the final optimal value as the traceback starting point.

**Backward pass (block by block):**

1. Take the last un-traced block.
2. Starting from the checkpoint at the **beginning of the block**, recompute DP for the at most B items in that block using a local table holding all block rows.
3. Backtrack decisions within the block at current capacity c. Subtract weights for chosen items; upon finishing the block, move to the previous checkpoint/block.
4. Discard the local table and proceed to the previous block.

Only **one block** is reconstructed at a time, avoiding a full 2D table for all n items.

### Cost

- Roughly `ceil(n/B)` checkpoints, each holding W+1 values.
- Local table holds at most `(B+1)(W+1)` values.
- Auxiliary numeric-cell memory is roughly:

**`O((W+1)·(ceil(n/B)+B))`**,

plus input and output lists.

- Forward pass takes `O(n(W+1))`.
- Each block recomputes at most B rows, so total recomputed rows across all blocks is O(n); thus traceback by recomputation still runs in **O(n(W+1))** total time with an increased constant factor (not O(n²W) when checkpoints are managed properly).

Choosing B around `sqrt(n)` balances `n/B+B` at O(sqrt(n)), achieving roughly **O(W sqrt(n))** cells in this model. This trades **runtime and implementation complexity** for RAM. If a single local block table is still too big, multi-level blocking or another reconstruction method can be used.

**Warning:** do not store just one scalar optimal value per block. Because **capacity c changes** while walking backward, checkpoints must retain **the full `dp` vector across all capacities** needed. Every block must recompute from the state of all items **preceding the block**, never restarting from all zeroes.

## 10. LCS and Divide-and-Conquer Reconstruction

For two strings of lengths m,n, the standard LCS table has `(m+1)(n+1)` cells:

`LCS[i][j] = LCS[i−1][j−1]+1` if the last characters match, else `max(LCS[i−1][j], LCS[i][j−1])`.

If **only the length** is needed, two rows of size O(n)—or O(min(m,n)) by placing the shorter string along columns—suffice. Yet discarding old rows loses traceback pointers for the **actual LCS string**.

A classic solution is **Hirschberg's algorithm**:

1. Split one string at its midpoint.
2. Run two single-row LCS passes: score the first half against all prefixes of the second string, and score the second half against all suffixes of the second string (computed in reverse).
3. Pick a split index in the second string maximizing the **sum of the two half-scores**.
4. Recursively reconstruct LCS for both sub-pairs and concatenate results.

Carefully implemented, Hirschberg finds **an LCS** in **O(mn)** time and roughly **O(min(m,n))** working DP-row memory (beyond input/output and recursion overhead). It is not free: code is more intricate than a full table and recomputes many sub-tables. If every byte of stack, scratch arrays, and output matters, count those auxiliary costs rather than only two DP rows.

**Transferable principle:** compress tables to compute **values**, then use a structured recomputation plan to build the **solution**. This applies not just to LCS, but also to checkpointed 0/1 knapsack and many sequence DPs.

## 11. Grid Path Problems: Way Counts vs. One Path

On a grid allowing only right or down moves:

- When **only counting paths**, update a single `ways[c]` array row-by-row in O(C) space.
- When returning **one valid path** to the goal, keeping only the final row's way counts does not preserve earlier path choices.
- You can store one predecessor-direction bit per reachable cell (e.g., from left vs. from above) and backtrack from the goal, or keep a reachability table to trace.
- If the grid has obstacles, direction bits must respect reachability; never pick "go up" purely by tie-breaking preference without verifying the upper predecessor is reachable.

On an R×C grid, the output path can have length up to R+C−2 steps. This **output memory** must be budgeted separately if stored in RAM. Streaming output step-by-step is sometimes possible, provided a deterministic valid next step is known before emitting.

**Counting many paths** differs from **printing all paths**. Path counts can grow huge; memory/time cannot remain O(RC) if every path must be enumerated.

## 12. Complete Java 17+: Rolling DP and BitSet Reconstruction

The program below provides two separate APIs:

- `bestValueOnly`: returns **optimal value** using one `long[]` array; retains no choice history.
- `solveWithTrace`: returns value, total weight, and **item index list** (0-based). Uses the same 1D recurrence while saving per-`(item,c)` decisions in `BitSet[]`.

To avoid accidental out-of-memory errors during practice, the code enforces demo limits: `capacity≤1_000_000` and `n·(W+1)≤40_000_000` total trace bits when reconstructing. **These are example policy limits**, not mathematical limits of DP and not substitutes for real heap sizing. `bestValueOnly` skips the trace-bit budget check because it does not allocate `BitSet[]`.

**Contract:** weight and value arrays are non-null and equal-length; all weights are **positive**, all values **nonnegative**; `capacity≥0`. Each item is taken at most once. `solveWithTrace` **skips the item on equal-value ties**, without guaranteeing the smallest solution under other criteria.

Save as **`DpMemoryTraceDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.BitSet;
import java.util.Collections;
import java.util.List;

public final class DpMemoryTraceDemo {
    private static final int MAX_CAPACITY = 1_000_000;
    private static final long MAX_TRACE_BITS = 40_000_000L;

    record Solution(
            long bestValue, int totalWeight, List<Integer> indices) {}

    private static void validate(
            int[] weights, int[] values, int capacity) {
        if (weights == null || values == null
                || weights.length != values.length
                || capacity < 0 || capacity > MAX_CAPACITY) {
            throw new IllegalArgumentException("Invalid input or budget");
        }
        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Weights positive, values nonnegative");
            }
        }
    }

    // Computes value only; does not retain selection history.
    static long bestValueOnly(
            int[] weights, int[] values, int capacity) {
        validate(weights, values, capacity);
        long[] dp = new long[capacity + 1];

        for (int i = 0; i < weights.length; i++) {
            int weight = weights[i];
            int value = values[i];
            // 0/1: scan capacity descending to prevent item reuse.
            for (int c = capacity; c >= weight; c--) {
                long candidate = dp[c - weight] + value;
                if (candidate > dp[c]) {
                    dp[c] = candidate;
                }
            }
        }
        return dp[capacity];
    }

    // Stores one decision bit per (item, capacity).
    static Solution solveWithTrace(
            int[] weights, int[] values, int capacity) {
        validate(weights, values, capacity);

        long bitBudget = (long) weights.length * (capacity + 1L);
        if (bitBudget > MAX_TRACE_BITS) {
            throw new IllegalArgumentException("Trace budget exceeded");
        }

        long[] dp = new long[capacity + 1];
        BitSet[] take = new BitSet[weights.length];

        for (int i = 0; i < weights.length; i++) {
            take[i] = new BitSet(capacity + 1);
            int weight = weights[i];
            int value = values[i];

            for (int c = capacity; c >= weight; c--) {
                long candidate = dp[c - weight] + value;
                // On ties, keep skipping item i.
                if (candidate > dp[c]) {
                    dp[c] = candidate;
                    take[i].set(c);
                }
            }
        }

        int remaining = capacity;
        List<Integer> indices = new ArrayList<>();

        for (int i = weights.length - 1; i >= 0; i--) {
            if (take[i].get(remaining)) {
                indices.add(i);
                remaining -= weights[i];
            }
        }
        Collections.reverse(indices);

        int totalWeight = capacity - remaining;
        return new Solution(
                dp[capacity], totalWeight, List.copyOf(indices));
    }

    private static void show(String label,
            int[] weights, int[] values, int capacity) {
        Solution result = solveWithTrace(weights, values, capacity);
        long withoutTrace = bestValueOnly(weights, values, capacity);
        if (result.bestValue() != withoutTrace) {
            throw new AssertionError("Value and trace disagree");
        }
        System.out.printf(
                "%s: value=%d, weight=%d, items=%s%n",
                label, result.bestValue(),
                result.totalWeight(), result.indices());
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4};
        int[] values = {4, 5, 7};

        System.out.println("Value only (W=6): "
                + bestValueOnly(weights, values, 6));

        show("Trace (W=6)", weights, values, 6);
        show("Trace (W=5)", weights, values, 5);
        show("Tie (W=1)", new int[] {1, 1},
                new int[] {5, 5}, 1);
        show("Zero capacity", weights, values, 0);
        show("No items", new int[0], new int[0], 5);
    }
}
~~~

Compile and run on **JDK 17 or higher**:

~~~bash
javac DpMemoryTraceDemo.java
java DpMemoryTraceDemo
~~~

**Exact output:**

~~~text
Value only (W=6): 11
Trace (W=6): value=11, weight=6, items=[0, 2]
Trace (W=5): value=9, weight=5, items=[0, 1]
Tie (W=1): value=5, weight=1, items=[0]
Zero capacity: value=0, weight=0, items=[]
No items: value=0, weight=0, items=[]
~~~

### Case-by-Case Analysis

**W=6:** item 0 (2,4) and item 2 (4,7) reach weight 6 and value 11. During traceback, item 2 is taken at c=6, then item 0 at c=2, yielding ascending indices `[0,2]`.

**W=5:** picks item 0 (2,4) and item 1 (3,5), total value 9; item 2 (weight 4, value 7) falls short of the optimum.

**Tie:** with two `(w=1,v=5)` items and W=1, after item 0 we have `dp[1]=5`. At item 1, candidate=5 equals the existing value so **no update happens**; item 1's bit at c=1 remains false, and traceback selects item 0. This follows the "skip new item on tie" policy.

**Zero capacity:** all items have positive weight, so W=0 forces the empty selection, value 0.

**No items:** n=0, no items exist to pick. Length-0 `BitSet[]` and `dp` remain valid; value 0, empty list.

### Proof of Correctness for the Reconstruction Solution

**Values:** during item i's pass, descending c keeps `dp[c−w[i]]` at its previous-row value, matching 0/1 knapsack's take/skip recurrence. By induction on item count, `dp[c]` after pass i equals the optimal value of the first i+1 items with capacity c.

**Decisions:** bit `take[i][c]` is set **only when** taking item i strictly beats skipping it. If false, skipping achieves the optimum (or ties). Hence each bit identifies a valid optimal branch from the corresponding row-`(i+1)` state.

**Traceback:** from `(n,W)`, if bit `(i,c)` is true, step to `(i,c−w[i])` and record item i; if false, step to `(i,c)`. Each step decrements considered items, repeats no items, and transitions preserve optimal total value plus chosen item values. Terminating at row 0 produces a list whose total weight is at most W and total value equals `dp[W]`.

**Tie-breaking:** strict `candidate > dp[c]` skips on ties. Do not infer this produces fewest items or lexicographically smallest indices in all cases; if a different tie-breaker is needed, extend the state/comparisons and decision tracking accordingly.

### Code Memory and Specific Limits

- `bestValueOnly`: uses one `long[W+1]`, auxiliary space **Θ(W+1)**.
- `solveWithTrace`: besides `dp`, allocates one `BitSet` per item. Space is roughly O(W+1) `long`s plus O(n(W+1)) bits, plus Java overhead.
- Time for both methods: **O(n(W+1))** worst case; final traceback adds O(n).
- The returned index list has at most n elements, wrapped as immutable via `List.copyOf`.
- Total weight is computed as `capacity−remaining`, avoiding re-summing weights in a potentially overflowing type. Since `remaining` stays within `0..capacity`, the result is valid.

`MAX_CAPACITY` and `MAX_TRACE_BITS` are **illustrative safeguards**; they do not inspect actual heap size. Before raising thresholds for larger W, budget real RAM. Never treat `OutOfMemoryError` as normal control flow to "see if it fits", because the process may already be under severe memory pressure.

## 13. Independent Testing: Check More Than Just the Value

When an **item list** must be returned, verify **both the value and list validity**. Tests checking only `dp[W]` against a reference will miss traceback bugs that duplicate items or exceed capacity.

### Invariants to Assert

For output `Solution(bestValue,totalWeight,indices)`:

1. Every index lies in `0..n−1`.
2. Indices are strictly increasing with no duplicates.
3. Sum of chosen item weights equals `totalWeight` and is **≤W**.
4. Sum of chosen item values equals `bestValue`.
5. `bestValue` matches an independent solver's optimum on small inputs.
6. When n=0 or W=0 (with positive weights), the list is empty and value is 0.
7. When two branches tie in value, the "skip current item" tie-breaker is reflected in decision bits.

### Using Brute Force for Small Inputs

For n≤20, enumerate up to `2^n` subsets; compute each subset's total weight and value, discard subsets exceeding W, and take the max value. This is an **oracle** independent of DP: for small n, it verifies optimal values.

Example:

~~~text
weights = [2,3,4]
values  = [4,5,7]
W = 6

Feasible subsets:
[] -> 0
[0] -> 4, weight 2
[1] -> 5, weight 3
[2] -> 7, weight 4
[0,1] -> 9, weight 5
[0,2] -> 11, weight 6
[1,2] -> exceeds W
[0,1,2] -> exceeds W

Optimum = 11, one solution is [0,2].
~~~

For large n, never use brute force in production because subset count grows exponentially; it is strictly for verifying logic on small inputs.

### Edge-Case Test Suite

| Test Case | Expected Behavior |
|---|---|
| No items | Value 0, empty list |
| W=0, all positive weights | Value 0, no items selected |
| One fitting item | Correct value and item index |
| One overweight item | Value 0, not selected |
| Multiple equal-value items | Exact optimum, ties follow convention |
| Multiple 0-value items | Not forced to take useless items |
| Item heavier than W | Skipped without bad `dp` indexing |
| Capacity much smaller than weights | Value never updates |
| Mismatched or null w/v arrays | Rejected per contract |
| Zero/negative weight or negative value | Rejected per example contract |
| W or n exceeding budget | Checked before allocating `BitSet`/tables |
| Large values and many items | Sum using `long`, avoid `int` multiplication bugs |

**Randomized testing:** generate arrays with n from 0 to 10, weights 1..8, values 0..12, capacities 0..20. For each case, check `bestValueOnly` and `solveWithTrace` against brute force; verify all chosen indices, total weight, total value, and uniqueness. Specifically generate duplicate weights/values to exercise tie-breaking.

## 14. Common Misconceptions

1. **"Compressing the table still lets me trace back the same way."** False: prior rows are overwritten; you need decision records or recomputation.
2. **"`parent[c]` suffices for 0/1 knapsack."** Not in general: `parent` lacks the time dimension and can point to states overwritten later.
3. **"Every problem only needs a 1D dp array."** False: dependency graphs may require multiple rows or fail to compress along that axis.
4. **"Capacity loops work in either direction."** 0/1 knapsack requires descending; variants allowing reuse may intentionally scan ascending.
5. **"`BitSet` keeps total space O(W) even with reconstruction."** False: n item passes × W bits still scales as nW.
6. **"`boolean[][]` uses one bit per cell."** No such guarantee exists in Java; use bit-packed structures when bit density is needed.
7. **"If the value is right, the item list must be valid."** False: traceback can duplicate items, exceed capacity, or fail to sum to the optimal value.
8. **"Saving a checkpoint means saving just one final number."** Insufficient to restore DP across **varying capacities** inside a block; save a snapshot of needed capacity states.
9. **"Hirschberg just drops the table and still has the path."** False: it runs forward/backward DP passes and selects split points to rebuild the path.
10. **"O(nW) always runs fast because it looks polynomial."** W can be enormous despite taking only a few dozen bits; check real time and RAM.
11. **"Allocating by `int` multiplication is safe."** False: `n*(W+1)` can overflow before threshold checks; use `long`.
12. **"Byte estimates from elements equal exact heap size."** False: headers, alignment, references, objects, and other heap allocations add up.
13. **"Reconstruction doesn't count toward space."** A solution list can have length Θ(n), whose storage/output cost must be included.
14. **"Ties don't matter."** If a problem specifies a tie-breaker, encode it in transitions and trace records.
15. **"Way counting and finding one solution have the same needs."** Counting may require big integers/modulo; parent pointers do not count ways.

## 15. Pre-Implementation Decision Checklist

- Does the problem ask for **value**, **one solution**, **solution count**, or **all solutions**?
- Is the DP state defined precisely? What are the cell dependency directions?
- Can 2D compress to 1D while still reading the right **old/new** state versions?
- If a solution is needed, will we keep the full table, decision bits, checkpoints, or use divide-and-conquer recomputation?
- Does the reconstruction data capture both **item layer i** and resource index c?
- What happens on ties? Does the trace structure preserve that exact tie-breaking rule?
- Have `(n+1)(W+1)` cell counts, bytes, and overhead been estimated using **`long`**?
- Are real heap budgets, thread counts, and auxiliary memory considered when setting safe limits?
- Have you budgeted time for both the **fill pass** and **recomputation/traceback**?
- Have you distinguished O(nW) in value W from polynomial time in the bit-length of W?
- Have you verified that the output item list is actually feasible, duplicate-free, within weight, and hits the optimal value?
- For LCS/paths, when compressing rows for values, do you have a concrete plan to **reconstruct** the sequence/path?

**Conclusion:** when optimizing DP tables, treat the **optimal value** and the **witness constructing that value** as two distinct kinds of data. Compressing a table to 1D lowers RAM for values; if a solution is required, store per-state decisions, recompute from checkpoints, or apply a suitable divide-and-conquer strategy. A sound solution doesn't just achieve neat big-O bounds—it **fits in memory, reconstructs accurately, and passes verification against an independent oracle**.
