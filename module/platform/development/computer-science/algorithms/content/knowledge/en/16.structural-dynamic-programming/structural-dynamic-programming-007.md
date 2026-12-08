# Encoding State Sets with Bitmasks

In many **structural dynamic programming** problems, the information deciding the next step is not just an index or a sum of money, but **which items have already been selected, visited, or used**. For example: which tasks have been assigned to workers, which cities have been visited, or which elements belong to the current subset. When there is only a small number of items (typically around twenty or fewer), we can represent the entire set using the bits of an integer. This technique is called a **bitmask**.

Each bit corresponds to an item; a bit equal to **1** means the item is in the set, and **0** means it is not yet in the set. A subset is encoded as a single integer, letting us test, add, remove elements, or index DP states very quickly.

**Important warning:** Bitmasks do **not automatically** make a problem run in polynomial time. There are `2^n` subsets of `n` items, so DP over all masks is typically an **exponential-time algorithm in `n`**. Bitmasks organize states cleanly, save memory compared to storing arbitrary object sets, and reduce constant factors; you must always evaluate the practical `n` threshold.

This lesson explains how to encode sets, core bit operations in Java 17+, how to iterate over subsets, DP recurrences over selected sets, **optimal job assignment**, **shortest Hamiltonian path**, **sum over subsets (SOS DP)**, correctness proofs, and independent testing.

## 1. How Does a Set Become an Integer?

Given a universe of items indexed `0` through `n−1`:

```text
U = {0, 1, ..., n-1}
```

For a subset `S⊆U`, define:

```text
mask(S) = sum(2^i), over all i in S
```

Bit `i` (counting from right to left, starting at 0) is 1 **if and only if** `i∈S`.

Example for `n=4`:

| Subset `S` | 4-bit binary | Integer mask |
| --- | --- | ---: |
| `{}` | `0000` | `0` |
| `{0}` | `0001` | `1` |
| `{1}` | `0010` | `2` |
| `{0,2}` | `0101` | `5` |
| `{0,2,3}` | `1101` | `13` |
| `{0,1,2,3}` | `1111` | `15` |

With `n` bits, valid masks range from **`0` to `(1<<n)−1`** (in Java expressions, only use that formula directly when `n` is small enough not to overflow the shift). The total number of masks is **`2^n`**, because each of the `n` bits has two independent choices: 0 or 1.

**The mapping is one-to-one:** two distinct subsets differ in at least one element, so they differ in at least one bit and have different masks. Conversely, reading the positions of 1-bits uniquely recovers the original set. This is the foundation for using `dp[mask]` as a **subset-indexed state array**.

### A Mask Is a Set, Not an Order

`{1,3}` and `{3,1}` share the same mask because **sets are unordered**. If a problem also needs to know **which item was chosen last** (paths, operation sequences), a mask **alone is not enough**; you usually need an extra dimension such as `last`:

```text
dp[mask][last]
```

If a problem requires recording the **full selection order**, you can reconstruct it from `parent` pointers or use another state representation. **Do not confuse the selected set with the selected permutation.**

## 2. Essential Bit Operations

Let `bit(i)=1<<i` for a valid bit index `i`, safely using `int` when `0≤i≤30` for nonnegative masks. In the Java code in this lesson, algorithms cap `n≤20` or `n≤15` to bound **the number of allocated states**, well below integer width limits.

| Purpose | Java expression | Meaning |
| --- | --- | --- |
| Test if item `i` is in set | `(mask & (1 << i)) != 0` | AND to inspect bit `i` |
| Add item `i` | `mask \| (1 << i)` | OR sets bit to 1 |
| Remove item `i` | `mask & ~(1 << i)` | AND with complement to clear |
| Toggle state of `i` | `mask ^ (1 << i)` | XOR flips 0→1, 1→0 |
| Count elements | `Integer.bitCount(mask)` | Number of 1-bits in `int` |
| Empty set | `mask == 0` | No 1-bits |
| Full set of `n` elements | `(1 << n) - 1` | Lowest `n` bits are 1 |
| Remaining elements | `fullMask & ~mask` | Bits in universe `U` not yet chosen |
| Extract lowest 1-bit | `mask & -mask` | Keeps only lowest 1-bit when `mask!=0` |
| Clear lowest 1-bit | `mask & (mask - 1)` | Decrements number of 1-bits by one |
| Index of lowest 1-bit | `Integer.numberOfTrailingZeros(mask)` | Use as index only when `mask!=0` |
| Test if `A` is a subset of `B` | `(A & B) == A` | Every 1-bit of `A` is also in `B` |
| Intersection of two sets | `A & B` | Bits set in both |
| Union of two sets | `A \| B` | Bits set in at least one |
| Difference `A\B` | `A & ~B` | Keeps bits of A not in B |

In Markdown tables, `\|` in the expression column denotes Java's **bitwise OR** operator; it is not logical OR `||`. In actual Java code, write `|` normally.

### Example with `mask=13`

`13=1101₂` represents `{0,2,3}`:

```text
mask = 13                    // 1101
mask & (1 << 2) != 0         // true, contains element 2
mask | (1 << 1)             // 1111 = 15, adds element 1
mask & ~(1 << 2)            // 1001 = 9, removes element 2
mask ^ (1 << 1)             // 1111 = 15, toggles bit 1
Integer.bitCount(mask)      // 3
mask & -mask                // 0001 = 1, lowest set bit
mask & (mask-1)             // 1100 = 12, drops lowest set bit
fullMask & ~mask            // 0010 = 2, unselected elements
```

**Removal and toggle are different:** `mask & ~(1<<i)` guarantees bit `i` becomes 0, even if it was already 0. `mask ^ (1<<i)` **flips** the bit: if the bit was 0, it becomes 1. Never use toggle to "remove" an element unless you have proven the bit is currently set in the mask.

### Remember Java Type Limits and Shift Semantics

Java `int` has **32 bits**, and `long` has **64 bits**. Shift operators on `int` use only the lowest 5 bits of the shift distance (effectively modulo 32), while on `long` they use only the lowest 6 bits (modulo 64):

```java
1 << 32     // Equals 1 << 0, not 2^32.
1L << 64    // Equals 1L << 0.
1 << 31     // Sign bit set; negative int result.
1L << 31    // Positive long, distinct from 1 << 31.
```

Therefore, **validate `n` before computing `1<<n`**, and never use `1<<n` when `n≥31` to allocate a `2^n`-element array. Even at `n=30`, an array of over a billion elements is usually **infeasible in RAM**.

If you want to store up to about **63 unsigned set bits** in a `long`, handle the sign bit and shift limits explicitly; the clearest boundary is keeping `n≤62` if you want nonnegative `long` masks and `(1L<<n)-1`. For larger `n`, consider `BitSet` or another set representation. **`BitSet` does not solve the `2^n` state-count explosion** if DP still has to visit every subset.

When operator precedence is easy to misread, use parentheses:

```java
boolean selected = (mask & (1 << i)) != 0;
int remaining = fullMask & ~mask;
```

Never omit parentheses and rely on memory for precedence among `&`, `==`, `<<`, or `^`.

## 3. Iterating Over Set Bits and Submasks

### 3.1. Iterating Over Selected Elements

The simple approach loops `0..n−1` and checks each bit; this takes `O(n)` even when the set has one element. When masks are sparse, iterate over lowest set bits:

```java
int remaining = mask;
while (remaining != 0) {
    int bit = remaining & -remaining;
    int index = Integer.numberOfTrailingZeros(bit);
    // Process element index.
    remaining &= remaining - 1;
}
```

This loop executes **exactly `popcount(mask)` iterations**. `remaining & -remaining` relies on two's complement representation, which Java integers guarantee; the code examples use nonnegative masks.

### 3.2. Iterating Over Unselected Elements

If `full=(1<<n)-1` and `mask` holds already-chosen bits, set `available=full & ~mask`. Iterate over the 1-bits in `available` to enumerate **items eligible to be chosen next**.

This forms the core of many DP transitions:

```text
for each mask:
    available = full & ~mask
    for each bit i in available:
        next = mask | (1 << i)
        relax(dp[next], dp[mask] + cost(mask,i))
```

**Invariant:** `next` has exactly **one new element** compared to `mask`, because `i` is picked solely from 0-bits. Hence `popcount(next)=popcount(mask)+1`. Dependency edges point strictly from smaller sets to larger sets, forming a **state DAG**; we can iterate `mask` upward because turning a 0-bit into a 1-bit always increases the integer value of the mask.

### 3.3. Iterating Over All Nonempty Submasks of a Mask

The classic idiom:

```java
for (int sub = mask; sub != 0; sub = (sub - 1) & mask) {
    // sub is a nonempty subset of mask.
}
```

For `mask=13` (`1101₂`, three 1-bits), `sub` visits:

```text
13 (1101) -> 12 (1100) -> 9 (1001) -> 8 (1000)
           -> 5 (0101) -> 4 (0100) -> 1 (0001)
```

There are **`2^3−1=7` nonempty subsets**, including `mask` itself. If you also need the empty set, handle `sub=0` **separately**; never let the loop decrement from 0 and AND with `mask`, or it will wrap back to `mask` and loop forever.

**Do not call these `sub` values "proper subsets"** when the loop starts at `mask`, because `mask` itself is included. A proper subset must differ from `mask` and may include the empty set depending on mathematical convention.

### Why Can Iterating Over All `(mask, submask)` Pairs Cost `O(3^n)`?

Suppose you run:

```text
for every mask in [0,2^n):
    for every sub subset of mask:
        process(mask,sub)
```

For each item in `U`, there are **three possibilities** in a pair `(mask,sub)`: outside `mask`, inside `mask` but outside `sub`, or inside both. Thus the number of pairs `sub⊆mask⊆U` including the empty subset is **`3^n`**. If iterating only nonempty `sub`, the count is **`3^n−2^n`**, since there are `2^n` pairs with `sub=0`.

**Trade-off:** using bitmasks does not make nested submask iteration over all masks `O(n2^n)`. Always distinguish `2^n` masks, `n2^n` single-bit-addition transitions, and `3^n` mask/submask pairs.

## 4. Subset DP Design: State Meaning Determines Transitions

Common pattern:

```text
dp[mask] = best answer after selecting exactly the set mask.
```

For example, with `n` distinct tasks, pick one unused task at each step. If `k=popcount(mask)` steps are complete, the next step is `k` without storing `k` separately in the state. You must verify:

1. Every path reaching the same `mask` has the same step count `popcount(mask)`.
2. Valid future choices depend only on `mask` (and fixed input), **not on past ordering**.
3. The best value at `mask` combines cleanly with every next choice via addition, `min`, or `max`.

When all three hold, paths reaching the same `mask` can be **merged** into one DP cell while preserving optimality. If the future also depends on the **last vertex**, **current time**, **remaining energy**, or another variable, you must **expand the state** accordingly.

### Proper Initialization for Optimization Problems

For minimum cost:

```text
dp[0] = 0
dp[mask != 0] = INF

for each reachable mask:
    for each legal next choice:
        dp[nextMask] = min(dp[nextMask], dp[mask] + transitionCost)
```

Here `INF` denotes **unreachable**, not cost 0. When zero-cost transitions are possible, initializing every cell to 0 yields wrong results because unreachable states look like zero-cost states. With `long`, choose a large sentinel and **never add costs to `INF`** to prevent overflow.

For **counting**, initialize `ways[0]=1` and sum counts across transitions. For **feasibility**, use `boolean` and logical OR. The combination operator depends on the problem; "bitmask DP" describes **state encoding**, not the objective function.

### Why Usually Iterate `mask` Upward?

If every transition turns at least one `0→1` bit and clears no bits, then `nextMask > mask` as nonnegative integers. Looping `mask=0..full` ensures sources precede targets in the DAG. If transitions **clear bits**, reverse the loop or follow a proven bit-count/dependency order. Never reverse loop direction arbitrarily.

## 5. Optimal Task Assignment: 1D `dp[mask]`

Given `n` workers `0..n−1` and `n` jobs `0..n−1`. Each worker receives **exactly one** job, and each job goes to **exactly one** worker. Costs `cost[person][job]≥0` are given. Find the minimum total cost.

### State

```text
dp[mask] = minimum cost to assign the first k workers
           (workers 0..k-1) to the exact job set mask,
           where k = popcount(mask).
```

No separate `k` dimension is needed: every path reaching `mask` has assigned `k` jobs, so the next worker is always `k`.

**Base case:** `dp[0]=0`; all other masks start at `INF`.

**Transition:** while `k<n`, pick an unassigned `job` not in `mask`:

```text
next = mask | (1 << job)
dp[next] = min(dp[next], dp[mask] + cost[k][job])
```

**Answer:** `dp[(1<<n)-1]`, when all jobs are assigned.

### Three-Worker Example

```text
           job0 job1 job2
person0:     9    2    7
person1:     6    4    3
person2:     5    8    1
```

An optimal assignment:

```text
person0 -> job1, cost 2
person1 -> job0, cost 6
person2 -> job2, cost 1

Total = 2 + 6 + 1 = 9
```

Masks visited:

```text
000 (0): nobody assigned; dp=0
010 (2): assign person 0 to job1; dp=2
011 (3): assign person 1 to job0; dp=8
111 (7): assign person 2 to job2; dp=9
```

Here we also store `parentMask[next]` and `parentJob[next]` whenever a transition **improves** `dp[next]`. Tracing back from the full mask recovers each worker's assigned job.

### Correctness and Complexity

- Invariant: `dp[mask]` equals the minimum cost over all assignments of the **first `popcount(mask)` workers** to the jobs whose bits are 1. Exact at empty mask; adding an unused job yields a valid assignment for the next worker.
- Every complete assignment can be built by adding one job per worker in index order. Keeping the **min** across all predecessors ensures `dp[full]` is optimal.
- There are `2^n` masks. Each mask checks up to `n` jobs, giving **`O(n2^n)` time**; `dp` and parent arrays use **`O(2^n)` space** (plus the `O(n²)` input cost matrix).
- When `n=0`, there is one empty assignment with cost `0`. With nonnegative costs on a full square matrix, no full-mask state is infeasible.

This formulation shines when `n` is small (roughly up to 20 depending on RAM/time limits). For large `n`, assignment has specialized polynomial-time algorithms such as the **Hungarian algorithm**; never use `2^n` DP merely because bitmasks are easy to write.

## 6. Why Does Hamiltonian Path Need `dp[mask][last]`?

A **Hamiltonian path** visits every vertex of the graph **exactly once**; vertex order matters because outgoing edges depend on the **current ending vertex**.

Consider two paths having visited the exact same set `{0,1,2}`:

```text
0 -> 1 -> 2      ends at 2
2 -> 1 -> 0      ends at 0
```

Both share mask `111₂`, yet **eligible next edges** and extension costs depend on `last`. Merging them into a single `dp[mask]` could keep a cheaper prefix ending at a dead-end vertex and miss the globally optimal path.

### Correct State and Recurrence

Given an `n`-vertex graph with edge weights `w[u][v]≥0` where present, and `−1` indicating **no edge**:

```text
dp[mask][last] =
   minimum cost of a path visiting the exact vertices in mask,
   each once, and ending at vertex last in mask.
```

If **starting at any vertex is allowed**:

```text
dp[1<<v][v] = 0, for all v
```

All other cells start at `INF`. From any reachable `(mask,last)`, pick an unvisited `next` **with an edge** `last→next`:

```text
nextMask = mask | (1 << next)

dp[nextMask][next] =
    min(dp[nextMask][next],
        dp[mask][last] + w[last][next])
```

The shortest Hamiltonian path cost is:

```text
min(dp[full][last]), over all last
```

If all are `INF`, **no Hamiltonian path exists** respecting edge directions; the sample API returns `−1` and an empty order. A Hamiltonian path differs from a **Hamiltonian cycle**: a cycle must also include an edge **returning to the start vertex**, and a **TSP tour** typically fixes the start vertex to avoid counting cyclic rotations repeatedly.

### Cost and Valid Specification

- At most `n·2^n` pairs `(mask,last)`, of which pairs with `last∉mask` are invalid.
- Each pair checks up to `n` candidates `next`.
- Time **`O(n²2^n)`**, table and parent space **`O(n2^n)`**.
- A single-vertex path has cost 0; for `n=0`, the demo adopts the convention that an empty path has cost 0.
- If negative edges exist while graph and step count remain finite, sentinels and arithmetic bounds require re-analysis; the demo intentionally allows only **nonnegative costs** or `−1` for missing edges.

### Four-Vertex Illustration

Suppose an undirected graph (stored as symmetric directed weights) has:

```text
      0   1   2   3
0:   -1   3   8   7
1:    3  -1   2   6
2:    8   2  -1   1
3:    7   6   1  -1
```

Path `3→2→1→0` has cost `1+2+3=6`; the reverse `0→1→2→3` also costs `6`. If tie-breaking picks the **smallest ending vertex**, a solver can return `[3,2,1,0]`. Never assume every undirected graph has a Hamiltonian path or that Hamiltonian path equals TSP tour cost.

## 7. Iterating All Submasks and Sum Over Subsets (SOS DP)

Another common task: given values `f[mask]` for **every mask**, compute:

```text
F[mask] = sum(f[sub]) over all sub ⊆ mask,
          including sub = 0 and sub = mask.
```

Looping over every `sub` for each `mask` directly takes `3^n` pairs. When **all `F[mask]`** are needed, **sum over subsets DP (SOS DP)** processes one bit at a time in **`O(n2^n)`**:

```text
F = copy of f

for bit = 0 .. n-1:
    for mask = 0 .. 2^n-1:
        if mask has bit set:
            F[mask] += F[mask ^ (1<<bit)]
```

### Why SOS Works

After processing the first group of bits, `F[mask]` holds the sum of `f[sub]` over subsets `sub` allowed to include or drop **already-processed bits**, while matching `mask` on all unprocessed bits.

When processing bit `b` set in `mask`, partition those submasks into two **disjoint** groups:

- Those with bit `b` set: already stored in `F[mask]`.
- Those without bit `b`: retrieved from `F[mask ^ (1<<b)]`.

Adding both adds every submask once. After all `n` bits are processed, every 1-bit in `mask` may independently be kept or dropped, so `F[mask]` sums over **all submasks**.

### Example

With `n=3`, let `f[mask]=Integer.bitCount(mask)`:

```text
f[0..7] = [0,1,1,2,1,2,2,3]

F[5] = f[0]+f[1]+f[4]+f[5]
     = 0+1+1+2 = 4

F[7] = sum of f[0..7] = 12
```

SOS DP generalizes to many subset-aggregation formulas. Depending on the operation, there are variants summing over **supermasks**, or using `min`/`max` or other associative operators. Never replace addition with an arbitrary operator without verifying its properties and invariants.

**Complexity:** `O(n2^n)` additions and `O(2^n)` storage slots. With `long`, ensure sums cannot overflow if exact results are needed; the sample tests small values.

## 8. Alternative State Representations and Practical Limits

| Scenario | Reasonable choice | Remarks |
| --- | --- | --- |
| `n≤20`, many subsets needed | `int mask` + `long[]/int[] dp` | `2^20=1,048,576` states; still budget RAM |
| `n≈25..30`, few reachable states | `int mask` + `HashMap<Integer,...>` | Avoids allocating all masks, yet **does not** shrink worst-case reachable states |
| `n≤62`, only representing a single set | Nonnegative `long mask` | Use `1L<<i`; cannot blindly allocate `dp[1L<<n]` |
| Very large `n`, sparse set bits | `BitSet` or sparse set | Set operations work, yet DP over all subsets remains infeasible |
| Extra `last`, `capacity`, `turn` | `dp[mask][last]` or composite state | Never drop info that affects future choices |
| Assignment with large `n` | Specialized polynomial algorithm | Bitmask DP scales as `2^n`, unsuitable for large sizes |
| Near-Hamiltonian paths for large `n` | Pruning, meet-in-the-middle, specialized algorithms | Analyze correctness and bounds separately |

Visualizing exponential growth:

| `n` | Number of masks `2^n` |
| ---: | ---: |
| 10 | 1,024 |
| 15 | 32,768 |
| 20 | 1,048,576 |
| 25 | 33,554,432 |
| 30 | 1,073,741,824 |

Masks double with every added item. If `dp[mask][last]` stores `n` values per mask, table size scales as `n·2^n`, before counting `parent` tables or Java array overhead. Thus "the mask fits in an `int`" **does not mean the DP fits in memory**.

### Top-Down Memoization or Bottom-Up?

Top-down can be written as:

```text
solve(mask, last):
    if state in memo: return result
    if base condition met: return base
    answer = combine choices over unused bits
    store answer for (mask,last)
    return answer
```

Pros: visits only reachable states and expresses recursion directly. Cons: needs memoization lookup, unreachable-state handling, and risks stack overflow at large depth. Bottom-up works well when states progress by `popcount(mask)` or bit addition and the table fits comfortably in RAM.

**A mask can represent either selected items or remaining items.** Both are valid if used consistently; a common bug is deriving transitions for "selected" while coding base cases as "remaining", inverting every bit check.

## 9. Complete Java 17+ Program

**BitmaskStateDemo.java** includes:

1. Core bitset helpers: add, remove, test, iterate members, and iterate submasks.
2. **Minimum assignment** via `dp[mask]`, returning optimal cost and reconstructed `jobForPerson`.
3. **Minimum Hamiltonian path** via `dp[mask][last]`, allowing any start vertex, using `−1` for missing edges, and returning an optimal path.
4. **SOS DP**: summing `f[sub]` over all submasks of every mask.
5. **Independent verification**: assignment against all job permutations, Hamiltonian path against all vertex permutations, SOS against direct submask enumeration, and submask loop properties.

Functions enforce vertex-count caps **deliberately** to prevent huge `2^n` allocations in the demo; `n=0` is supported with an empty-solution cost of 0.

### Complete Source Code

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Random;

public class BitmaskStateDemo {
    private static final long INF = Long.MAX_VALUE / 4;

    record Assignment(long cost, int[] jobForPerson) {}
    record Path(long cost, int[] order) {}
    record Verification(int assignments, int paths,
                        int sosMasks, int submaskMasks) {}

    static void checkN(int n, int maximum) {
        if (n < 0 || n > maximum) {
            throw new IllegalArgumentException(
                "n outside allowed state budget");
        }
    }

    static int add(int mask, int i) {
        return mask | (1 << i);
    }

    static int remove(int mask, int i) {
        return mask & ~(1 << i);
    }

    static boolean contains(int mask, int i) {
        return (mask & (1 << i)) != 0;
    }

    static int[] members(int mask) {
        int[] result = new int[Integer.bitCount(mask)];
        int k = 0;
        for (int remaining = mask; remaining != 0;
                remaining &= remaining - 1) {
            result[k++] =
                Integer.numberOfTrailingZeros(remaining);
        }
        return result;
    }

    static int[] nonEmptySubmasksDescending(int mask) {
        int count = (1 << Integer.bitCount(mask)) - 1;
        int[] result = new int[count];
        int index = 0;
        for (int sub = mask; sub != 0;
                sub = (sub - 1) & mask) {
            result[index++] = sub;
        }
        return result;
    }

    // cost[person][job] >= 0; n<=20 to bound 2^n states.
    static Assignment minAssignment(int[][] cost) {
        if (cost == null) {
            throw new IllegalArgumentException("null cost");
        }
        int n = cost.length;
        checkN(n, 20);
        for (int[] row : cost) {
            if (row == null || row.length != n) {
                throw new IllegalArgumentException("not square");
            }
            for (int value : row) {
                if (value < 0) {
                    throw new IllegalArgumentException("negative cost");
                }
            }
        }

        int states = 1 << n;
        int full = states - 1;
        long[] dp = new long[states];
        int[] previousMask = new int[states];
        int[] chosenJob = new int[states];
        Arrays.fill(dp, INF);
        Arrays.fill(chosenJob, -1);
        dp[0] = 0L;

        for (int mask = 0; mask < states; mask++) {
            int person = Integer.bitCount(mask);
            if (person == n || dp[mask] == INF) {
                continue;
            }

            int available = full & ~mask;
            for (int rest = available; rest != 0;
                    rest &= rest - 1) {
                int job = Integer.numberOfTrailingZeros(rest);
                int next = mask | (1 << job);
                long candidate = dp[mask] + cost[person][job];

                if (candidate < dp[next]) {
                    dp[next] = candidate;
                    previousMask[next] = mask;
                    chosenJob[next] = job;
                }
            }
        }

        int[] jobForPerson = new int[n];
        int current = full;
        for (int person = n - 1; person >= 0; person--) {
            jobForPerson[person] = chosenJob[current];
            current = previousMask[current];
        }
        return new Assignment(dp[full], jobForPerson);
    }

    // Shortest Hamiltonian path; any vertex may be the start.
    // -1 means no edge; all other weights >= 0.
    static Path minHamiltonianPath(int[][] edge) {
        if (edge == null) {
            throw new IllegalArgumentException("null graph");
        }
        int n = edge.length;
        checkN(n, 15);
        for (int[] row : edge) {
            if (row == null || row.length != n) {
                throw new IllegalArgumentException("not square");
            }
            for (int weight : row) {
                if (weight < -1) {
                    throw new IllegalArgumentException("bad weight");
                }
            }
        }
        if (n == 0) {
            return new Path(0L, new int[0]);
        }

        int states = 1 << n;
        int full = states - 1;
        long[][] dp = new long[states][n];
        int[][] parent = new int[states][n];
        for (int mask = 0; mask < states; mask++) {
            Arrays.fill(dp[mask], INF);
            Arrays.fill(parent[mask], -1);
        }
        for (int v = 0; v < n; v++) {
            dp[1 << v][v] = 0L;
        }

        for (int mask = 1; mask < states; mask++) {
            for (int ending = 0; ending < n; ending++) {
                if (!contains(mask, ending)
                        || dp[mask][ending] == INF) {
                    continue;
                }
                int available = full & ~mask;
                for (int rest = available; rest != 0;
                        rest &= rest - 1) {
                    int next = Integer.numberOfTrailingZeros(rest);
                    int w = edge[ending][next];
                    if (w == -1) {
                        continue;
                    }
                    int nextMask = mask | (1 << next);
                    long candidate = dp[mask][ending] + w;
                    if (candidate < dp[nextMask][next]) {
                        dp[nextMask][next] = candidate;
                        parent[nextMask][next] = ending;
                    }
                }
            }
        }

        long best = INF;
        int end = -1;
        for (int v = 0; v < n; v++) {
            if (dp[full][v] < best) {
                best = dp[full][v];
                end = v;
            }
        }
        if (end == -1) {
            return new Path(-1L, new int[0]);
        }

        int[] order = new int[n];
        int mask = full;
        int v = end;
        for (int i = n - 1; i >= 0; i--) {
            order[i] = v;
            int before = parent[mask][v];
            mask ^= 1 << v;
            v = before;
        }
        return new Path(best, order);
    }

    // F[mask] = sum of base[sub] over all sub <= mask.
    static long[] subsetSumsSOS(long[] base, int n) {
        checkN(n, 20);
        if (base == null || base.length != (1 << n)) {
            throw new IllegalArgumentException("wrong base length");
        }
        long[] result = base.clone();
        for (int bit = 0; bit < n; bit++) {
            for (int mask = 0; mask < result.length; mask++) {
                if ((mask & (1 << bit)) != 0) {
                    result[mask] +=
                        result[mask ^ (1 << bit)];
                }
            }
        }
        return result;
    }

    // Assignment oracle: enumerate all job permutations.
    static long bruteAssignment(int[][] cost,
                                int person, int used) {
        if (person == cost.length) {
            return 0L;
        }
        long best = INF;
        for (int job = 0; job < cost.length; job++) {
            if ((used & (1 << job)) == 0) {
                long candidate = cost[person][job]
                        + bruteAssignment(
                            cost, person + 1, used | (1 << job));
                best = Math.min(best, candidate);
            }
        }
        return best;
    }

    // Hamiltonian path oracle: try all vertex permutations.
    static long brutePath(int[][] edge, int[] permutation,
                          int depth, int used, long running) {
        if (depth == edge.length) {
            return running;
        }
        long best = INF;
        for (int v = 0; v < edge.length; v++) {
            if ((used & (1 << v)) != 0) {
                continue;
            }
            if (depth > 0 && edge[permutation[depth - 1]][v] == -1) {
                continue;
            }
            permutation[depth] = v;
            long extra = depth == 0
                    ? 0L : edge[permutation[depth - 1]][v];
            best = Math.min(
                best, brutePath(
                    edge, permutation, depth + 1,
                    used | (1 << v), running + extra));
        }
        return best;
    }

    static boolean validAssignment(int[][] cost, Assignment a) {
        int n = cost.length;
        if (a.jobForPerson().length != n) {
            return false;
        }
        int used = 0;
        long total = 0L;
        for (int i = 0; i < n; i++) {
            int job = a.jobForPerson()[i];
            if (job < 0 || job >= n || contains(used, job)) {
                return false;
            }
            used = add(used, job);
            total += cost[i][job];
        }
        return used == (1 << n) - 1 && total == a.cost();
    }

    static boolean validPath(int[][] edge, Path path) {
        int n = edge.length;
        if (path.cost() == -1L) {
            return path.order().length == 0;
        }
        if (path.order().length != n) {
            return false;
        }
        int seen = 0;
        long total = 0;
        for (int i = 0; i < n; i++) {
            int v = path.order()[i];
            if (v < 0 || v >= n || contains(seen, v)) {
                return false;
            }
            seen = add(seen, v);
            if (i > 0) {
                int w = edge[path.order()[i - 1]][v];
                if (w == -1) {
                    return false;
                }
                total += w;
            }
        }
        return seen == (1 << n) - 1 && total == path.cost();
    }

    static Verification verifySmallCases() {
        Random random = new Random(2026L);
        int assignments = 0;
        int paths = 0;
        int sosMasks = 0;
        int submaskMasks = 0;

        // 6 lengths 0..5 x 50 matrices = 300 cases.
        for (int n = 0; n <= 5; n++) {
            for (int trial = 0; trial < 50; trial++) {
                int[][] cost = new int[n][n];
                for (int i = 0; i < n; i++) {
                    for (int j = 0; j < n; j++) {
                        cost[i][j] = random.nextInt(10);
                    }
                }
                Assignment actual = minAssignment(cost);
                long expected = bruteAssignment(cost, 0, 0);
                if (actual.cost() != expected
                        || !validAssignment(cost, actual)) {
                    throw new AssertionError("assignment");
                }
                assignments++;
            }
        }

        // 6 lengths 0..5 x 25 directed graphs = 150 cases.
        for (int n = 0; n <= 5; n++) {
            for (int trial = 0; trial < 25; trial++) {
                int[][] edge = new int[n][n];
                for (int i = 0; i < n; i++) {
                    for (int j = 0; j < n; j++) {
                        edge[i][j] = i == j || random.nextInt(5) == 0
                                ? -1 : random.nextInt(9);
                    }
                }
                Path actual = minHamiltonianPath(edge);
                long brute = brutePath(edge, new int[n], 0, 0, 0L);
                long expected = brute == INF ? -1L : brute;
                if (actual.cost() != expected
                        || !validPath(edge, actual)) {
                    throw new AssertionError("Hamilton path");
                }
                paths++;
            }
        }

        // All masks for sizes n=0..5: 63 SOS masks.
        for (int n = 0; n <= 5; n++) {
            int states = 1 << n;
            long[] base = new long[states];
            for (int mask = 0; mask < states; mask++) {
                base[mask] = (mask * 7 + n) % 9 - 4;
            }
            long[] result = subsetSumsSOS(base, n);
            for (int mask = 0; mask < states; mask++) {
                long expected = base[0];
                for (int sub = mask; sub != 0;
                        sub = (sub - 1) & mask) {
                    expected += base[sub];
                }
                if (result[mask] != expected) {
                    throw new AssertionError("SOS");
                }
                sosMasks++;
            }
        }

        // All masks for n=0..6: 127 masks.
        for (int n = 0; n <= 6; n++) {
            for (int mask = 0; mask < (1 << n); mask++) {
                int[] subs = nonEmptySubmasksDescending(mask);
                int count = (1 << Integer.bitCount(mask)) - 1;
                if (subs.length != count) {
                    throw new AssertionError("submask count");
                }
                int prior = Integer.MAX_VALUE;
                for (int sub : subs) {
                    if (sub == 0 || sub >= prior
                            || (sub & mask) != sub) {
                        throw new AssertionError("bad submask");
                    }
                    prior = sub;
                }
                submaskMasks++;
            }
        }
        return new Verification(
            assignments, paths, sosMasks, submaskMasks);
    }

    public static void main(String[] args) {
        int mask = 0;
        mask = add(mask, 0);
        mask = add(mask, 2);
        mask = add(mask, 3);
        int full = (1 << 4) - 1;
        System.out.println("Mask: " + mask
                           + " | members=" + Arrays.toString(members(mask))
                           + " | count=" + Integer.bitCount(mask));
        System.out.println("Contains 2: " + contains(mask, 2));
        System.out.println("Remove 2: " + remove(mask, 2));
        System.out.println("Available: " + (full & ~mask));
        System.out.println("Submasks: "
                           + Arrays.toString(
                               nonEmptySubmasksDescending(mask)));

        int[][] costs = {
            {9, 2, 7},
            {6, 4, 3},
            {5, 8, 1}
        };
        Assignment assignment = minAssignment(costs);
        System.out.println("Assignment: cost=" + assignment.cost()
                           + " jobs=" + Arrays.toString(
                               assignment.jobForPerson()));

        int[][] edges = {
            {-1, 3, 8, 7},
            {3, -1, 2, 6},
            {8, 2, -1, 1},
            {7, 6, 1, -1}
        };
        Path path = minHamiltonianPath(edges);
        System.out.println("Hamilton path: cost=" + path.cost()
                           + " order=" + Arrays.toString(path.order()));

        long[] values = new long[8];
        for (int s = 0; s < values.length; s++) {
            values[s] = Integer.bitCount(s);
        }
        long[] sos = subsetSumsSOS(values, 3);
        System.out.println("SOS(mask=5): " + sos[5]);
        System.out.println("SOS(mask=7): " + sos[7]);

        Path unreachable = minHamiltonianPath(
            new int[][]{
                {-1, -1, -1},
                {-1, -1, -1},
                {-1, -1, -1}
            });
        System.out.println("No Hamilton path: " + unreachable.cost());
        System.out.println("Empty assignment: "
                           + minAssignment(new int[0][0]).cost());

        Verification checked = verifySmallCases();
        System.out.println(
            "Verified: " + checked.assignments() + " assignments, "
            + checked.paths() + " paths, "
            + checked.sosMasks() + " SOS masks, "
            + checked.submaskMasks() + " submask masks");
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac -encoding UTF-8 BitmaskStateDemo.java
java BitmaskStateDemo
```

Expected stdout:

```text
Mask: 13 | members=[0, 2, 3] | count=3
Contains 2: true
Remove 2: 9
Available: 2
Submasks: [13, 12, 9, 8, 5, 4, 1]
Assignment: cost=9 jobs=[1, 0, 2]
Hamilton path: cost=6 order=[3, 2, 1, 0]
SOS(mask=5): 4
SOS(mask=7): 12
No Hamilton path: -1
Empty assignment: 0
Verified: 300 assignments, 150 paths, 63 SOS masks, 127 submask masks
```

### Explaining Results and Verification

- Mask `13` represents `{0,2,3}`. Removing element `2` leaves mask `9`, and the remaining element in the 4-item universe is mask `2`, i.e., `{1}`.
- The submask loop for mask `13` produces **7 nonempty subsets**, in strictly descending integer order without duplicates.
- The three-worker assignment picks jobs `[1,0,2]`, totaling `2+6+1=9`. `jobForPerson` is indexed by **worker index**, not sorted by job cost.
- Hamiltonian path `[3,2,1,0]` visits each vertex once with total cost `1+2+3=6`. When multiple paths tie, updating only on **strict inequality** combined with traversal order selects **one** valid solution; do not expect all solvers to pick the same tied order.
- `SOS(mask=5)` sums submasks `0,1,4,5`; `SOS(mask=7)` sums all 8 submasks. Answers `4` and `12` verify the subset-sum formula.
- An edgeless graph (with `n=3`) has no Hamiltonian path, so the API returns cost `−1`; `n=0` returns an empty assignment with cost 0.
- The test harness generates **300 cost matrices** of sizes `0..5` verified against **all job permutations**; **150 directed graphs** of sizes `0..5` verified against vertex permutations; **63 SOS masks** verified against direct submask summation; and **127 masks** verifying submask counts, subset membership, and descending order. It also verifies that reconstructed assignments/paths actually achieve the reported cost.
- Exhaustive checks on small domains are **empirical verification**, not a replacement for the invariant and dependency proofs earlier. Real programs must still verify RAM budgets and arithmetic bounds at maximum scale.

### Notable Technical Details

**No mutation of caller inputs:** `minAssignment` only reads `cost[][]` and `minHamiltonianPath` only reads `edge[][]`. `dp`, `parent`, and reconstructed arrays are freshly allocated. `subsetSumsSOS` calls `base.clone()`, leaving caller data intact.

**Arithmetic safety:** input costs are nonnegative `int`s, summed in `long` with `INF=Long.MAX_VALUE/4`. Under `n≤20` or `15`, summing up to `n` nonnegative `int`s never reaches `INF`. Checking `dp==INF` skips unreachable states so costs are never added to the sentinel.

**Array overhead:** each `long[][]` and `int[][]` in Java allocates sub-arrays with object overhead. Storing both DP and parent tables for Hamilton `n=15` uses noticeable RAM, yet remains far more reasonable than attempting `n=30`. Limits `n≤20` and `n≤15` are **demo guards**, not absolute theoretical limits.

**Bit count and mask ordering:** assignment computes `person=Integer.bitCount(mask)` to find the next worker; transitions always **turn on one new bit**. Iterating `mask` upward guarantees every source state precedes its targets, even without grouping masks by popcount.

**SOS sums can be negative:** tests include negative `base[mask]` entries, confirming SOS computes algebraic sums rather than just counting elements. Production code must still ensure `long` does not overflow.

## 10. Correctness and Per-Layer Cost Analysis

A quick reference for evaluating bitmask DP costs:

| Technique | Number of states | Transitions / work | Memory |
| --- | ---: | ---: | ---: |
| Read/set/clear a single bit | 1 | `O(1)` | `O(1)` |
| Scan all `n` bits of a mask | 1 | `O(n)` | `O(1)` |
| Scan 1-bits of a mask | 1 | `O(popcount(mask))` | `O(1)` |
| Enumerate all submasks of a mask with `k` 1-bits | `2^k` | `O(2^k)` | `O(1)` extra if processed inline |
| Iterate all `(mask, submask)` pairs | `2^n` masks | `Θ(3^n)` pairs including empty sub | `O(1)` loop extra, excluding output storage |
| Minimum assignment DP | `2^n` masks | `O(n2^n)` | `O(2^n)` for dp + parent |
| Hamiltonian path DP | `O(n2^n)` | `O(n²2^n)` | `O(n2^n)` |
| SOS subset sums | `2^n` | `O(n2^n)` | `O(2^n)` |

### Counting Total "Add-One-Bit" Transitions

For each item `i`, there are `2^(n−1)` masks **without `i`**. Adding `i` from each of those masks creates exactly:

```text
n * 2^(n-1)
```

transition edges across the **entire subset hypercube** when adding one bit at a time. That is `Θ(n2^n)`, not `Θ(n²2^n)`. Hamiltonian path adds a `last` dimension, multiplying both states and transitions by `n` to give `O(n²2^n)`.

### Why Do the Algorithms Terminate?

When transitions turn on one previously 0 bit, `popcount(mask)` increases **strictly**. At most `n` bits can be turned on, preventing cyclic dependencies. Base cases are the empty mask (assignment) or single-bit masks (Hamiltonian path). Every reachable state depends strictly on states with fewer set bits.

SOS DP does not "add selected items" in the same sense; it runs an **outer loop over bit positions**, combining two disjoint submask classes at each step. Its invariant tracks **processed bits**, not item count.

## 11. Common Mistakes and How to Avoid Them

**1. Confusing bit `i` with `2*i` or `i`.** To set bit `i`, use `1<<i`, not `mask|i` or `mask+i`. To add an element, use OR; addition matches OR only when the bit is guaranteed to be 0.

**2. Using `1<<n` for large `n` without bounds checks.** `int` shifts modulo 32; `1<<31` is negative and `1<<32` wraps to 1. Validate bounds and memory before allocating DP tables.

**3. Using `^` to remove an item whose presence is uncertain.** XOR flips the bit, accidentally **adding** a missing item. Remove safely with `mask & ~(1<<i)`.

**4. Forgetting to mask complements with `fullMask`.** `~mask` flips **all bits of `int`**, including bits outside the `n`-element universe. Use `full & ~mask`.

**5. Mishandling `mask=0` in submask loops.** The loop `sub=(sub−1)&mask` must terminate properly and handle `0` separately when needed to avoid infinite loops.

**6. Calling `Integer.numberOfTrailingZeros(0)` and indexing with it.** For `int`, it returns `32` on 0—not a valid element index. Only call it inside loops where `rest!=0`.

**7. Using `dp[mask]` alone when the last vertex matters.** The visited set alone cannot determine legal outgoing edges in Hamiltonian path; use `dp[mask][last]`.

**8. Initializing DP tables to 0 for minimization.** Cost 0 is a valid cost; unreachable states must use `INF` or a reachability flag.

**9. Iterating in an order violating dependencies.** When adding bits, iterate `mask` upward; when clearing bits, ensure order matches dependencies. Never read unfinished states.

**10. Mis-sizing the state array.** For `n` items there are `2^n` masks indexed `0..2^n−1`. Never allocate `new long[n]` and index by `mask`.

**11. Confusing Hamiltonian path with Hamiltonian cycle / TSP tour.** A path does not return to the start; a TSP tour closes the cycle and usually fixes a start vertex. Answers and recurrences differ.

**12. Forgetting directed graphs or missing edges.** On matrix `w[u][v]`, do not assume `w[v][u]` is identical if the graph is directed. Check missing-edge sentinel `−1` before adding.

**13. Reconstruction bugs.** Update `parent` whenever `dp[next]` improves. Storing only costs without paths makes reconstruction impossible from the final scalar alone.

**14. Ignoring `long` overflow in SOS sums or optimal scores.** `long` is wider than `int`, not infinite. Enforce input bounds or use `BigInteger` as specified.

**15. Claiming bitmask DP is "fast" for `n=30` because masks fit in `int`.** `2^30` states exceed typical RAM budgets. Packing bits into a primitive does not eliminate exponential growth.

**16. Confusing a "set" with an "ordered sequence".** Mask `{0,2,3}` does not distinguish `0→2→3` from other orders; if order affects future transitions or output, add `last` or `parent`.

**17. Thinking nested submask loops cost only `O(n2^n)`.** Iterating all `(mask, submask)` pairs generally costs `3^n`; use SOS DP or another technique when appropriate.

## 12. Practice Exercises

**Exercise 1 — Reading and manipulating masks.** For `n=5`, encode `S={0,2,4}` as an integer and binary string. Add 1, remove 2, and find remaining elements in the full set. Why is `mask^bit(2)` unsafe as a general remove operation?

**Exercise 2 — Enumerating submasks.** For `mask=13`, list all nonzero submasks generated by `(sub−1)&mask` in order. Why are there 7 values? Where should the empty set be handled if needed?

**Exercise 3 — Counting `(mask, submask)` pairs.** Prove using three choices per item that there are `3^n` pairs `sub⊆mask⊆U`. How many pairs exist if empty `sub` is excluded?

**Exercise 4 — Assignment.** Given 3 workers and cost matrix `[[9,2,7],[6,4,3],[5,8,1]]`, list all 6 job permutations and their total costs; compare against `dp[mask]` and optimal solution `[1,0,2]` with cost 9.

**Exercise 5 — Designing states.** Two paths visit `{0,1,2}` ending at 0 and 2 respectively. Why is `dp[mask]` insufficient for shortest Hamiltonian path? Write a valid transition using `dp[mask][last]`.

**Exercise 6 — Graph with no Hamiltonian path.** Given 3 vertices with only edge `0→1`, find the minimum Hamiltonian path result. Why does returning `−1` differ from a zero-cost path?

**Exercise 7 — SOS DP.** Let `n=3` and `f[mask]=popcount(mask)`. Compute `F[mask]` for all masks both by direct submask enumeration and via three bit passes. Verify `F[5]=4` and `F[7]=12`.

**Exercise 8 — Comparing complexities.** Compare `n2^n`, `n²2^n`, and `3^n` for `n=10,15,20`. Why must you count transition edges instead of only counting states?

**Exercise 9 — Java shift limits.** Predict the values of `1<<31`, `1<<32`, `1L<<31`, and `1L<<64`. Why must `int` and `long` shifts be distinguished? When does `BitSet` help represent sets without solving the `2^n` DP storage problem?

**Exercise 10 — Changing the objective.** Adapt assignment from min cost to counting valid assignments where each worker has a set of allowed jobs. Write `ways[0]=1` and transitions summing counts for unused jobs; why can two assignments reaching the same `mask` be summed?

**Exercise 11 — TSP cycle.** Starting from Hamiltonian path DP, fix start `s` and add the return edge to `s` to form a tour. Identify changes to base cases and final answer; do not confuse tour cost with path cost.

**Exercise 12 — Independent verification.** Generate random cost matrices for `n≤5` and directed graphs for `n≤5`, comparing bitmask DP against exhaustive permutations. For SOS, verify every mask against direct submask summation, including the empty set.

## 13. Pre-Implementation Checklist for Bitmask DP

1. **What set does the state represent?** Does bit 1 mean selected, visited, or remaining? Are all bit operations and base cases consistent?
2. **Is extra history needed?** If the last vertex or a resource affects future steps, is `dp[mask]` sufficient?
3. **Is the mask domain bounded?** What is `n`; is `1<<n` shift-safe and feasible in RAM?
4. **Are bit operations exact?** Are AND/OR/XOR used properly, and complements masked with `fullMask`?
5. **Is the DP invariant clear?** What exact set of solutions does `dp[mask]` or `dp[mask][last]` optimize/count?
6. **Do transitions reach only valid states?** Unset bits only, no duplicate items, valid edges and costs?
7. **Is initialization accurate?** Base state set, `INF` for unreachable, empty-set/empty-graph conventions handled?
8. **Does evaluation order respect dependencies?** Adding bits, clearing bits, or SOS bit loops; no cyclic dependencies?
9. **Does complexity include transitions?** `O(n2^n)`, `O(n²2^n)`, or `O(3^n)` matching the actual loops?
10. **Are memory and numeric types sufficient?** `long[]`, `long[][]`, `parent`, Java array overhead, overflow risk?
11. **Is solution reconstruction needed?** If yes, store `parent` and verify reconstructed output against original input.
12. **Tested against independent oracles?** Permutations for assignment/Hamiltonian path, direct submasks for SOS, plus `n=0`, `n=1`, and edgeless cases.

**Completion criteria:** You can convert fluently between subsets and bitmasks, apply core bit operations accurately, iterate over subsets and unset bits, design `dp[mask]` or `dp[mask][last]` based on what truly affects future steps, prove transitions neither miss nor double-count solutions, analyze `2^n`/`n2^n`/`3^n` bounds, and build a Java 17+ implementation verified against independent oracles within RAM limits.
