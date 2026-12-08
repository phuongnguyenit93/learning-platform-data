# Knuth Optimization and Its Mandatory Conditions

**Knuth optimization** is a technique for reducing the number of partition/root positions tried in a class of **interval dynamic programming**. For problems satisfying the proper mathematical conditions, this technique reduces time from **O(n³)** to **O(n²)** while keeping **O(n²)** space. The classic example is the **Optimal Binary Search Tree (OBST)**.

The hardest part is not changing a `for` loop, but proving **the optimal choice position can be confined** to a very narrow interval. Following a "trick" blindly without checking the transition form, segment-weight monotonicity, and the **quadrangle inequality** can **miss the optimal answer**. Problems differing only by a root-dependent fee or arbitrary segment weights break Knuth's bounds.

This lesson explains how to:

1. Recognize the **interval DP form** eligible for Knuth.
2. State the **sufficient conditions** accurately and distinguish them from "happening to work on one dataset."
3. Understand **optimal-position monotonicity** `opt[i][j−1] ≤ opt[i][j] ≤ opt[i+1][j]`.
4. Know **when it applies**, **when it does not**, and **how to construct counterexamples**.
5. Implement both **basic O(n³) DP** and **Knuth O(n²) DP** in Java 17+, comparing results and candidate counts.
6. Prove the O(n²) cost via **telescoping sums of candidate interval widths**, rather than claiming each interval tries O(1) roots.

## 1. Context: many interval DP problems take O(n³) at root selection

Suppose items are ordered `1,2,...,n`. Each state `dp[i][j]` returns the optimal cost for the **closed** interval [i,j]. When needing to pick a root `k` or decision index inside the segment, we usually run:

```text
for length = 1 .. n:
    for i = 1 .. n-length+1:
        j = i+length-1
        for k = i .. j:
            try cost if k is chosen as root
```

There are Θ(n²) intervals [i,j] and each has up to Θ(n) candidates k. Total:

```text
sum(length * (n-length+1), length=1..n)
= n(n+1)(n+2)/6
= Θ(n³)
```

If each candidate is evaluated in O(1) using stored subproblem results, total time is **O(n³)**; tables `dp` and `opt` take **O(n²)** memory.

**Goal of Knuth:** Do not alter the meaning of `dp[i][j]`, do not drop any states, and do not assume a fixed root position. Only change the **search range of k** from the entire segment to a small interval **proven to still contain an optimal root**.

Not every problem with three nested loops qualifies. The first step is always **writing the exact transition formula** and clarifying the mathematical conditions.

## 2. Canonical recurrence form of Knuth

The form used in Optimal Binary Search Trees:

```text
dp[i][j] = W(i,j)
         + min over k = i..j {
               dp[i][k-1] + dp[k+1][j]
           }

opt[i][j] = a k achieving the minimum value

Empty states dp[i][i-1] have appropriate base values.
```

Here:

- `i,j` are the two interval endpoints **in fixed order**.
- `k` is the position chosen as the **root** of the interval.
- `dp[i][k−1]` and `dp[k+1][j]` are the two smaller subproblems.
- `W(i,j)` is an **added cost depending on the interval [i,j]**, **not directly depending on k**.
- `opt[i][j]` stores the **optimal root index**, not the optimal cost; the cost is already in `dp`.

This is the **root-inclusive form**, where root k **does not belong to either the left or right subtree**. Other DP formulations partition between k and k+1:

```text
dp[i][j] = W(i,j)
         + min over k = i..j-1 {
               dp[i][k] + dp[k+1][j]
           }
```

The second form uses **different boundaries and formulas**, so **never copy the indices opt[i][j−1], opt[i+1][j] verbatim without adapting/verifying the exact theorem for that form**. This lesson focuses on **picking root k ∈ [i,j]** with empty intervals `[i,i−1]`.

### Why cannot W depend arbitrarily on k?

If the cost is `W(i,j,k)` or has a penalty depending on root position, the transition no longer matches the canonical form. Some problems still exhibit optimal-choice monotonicity via separate theorems, yet **Knuth cannot be assumed to apply by default**.

For example, if choosing root k incurs an extra penalty based on the left subtree height or the number of nodes deeper than a threshold, changing the root affects the cost in a way that cannot be summarized solely by W(i,j). Then a new state, a different proof, or another algorithm may be required.

## 3. Key result: monotonicity of the optimal position

For problem classes satisfying Knuth's theorem assumptions, optimal root positions satisfy:

```text
opt[i][j-1] <= opt[i][j] <= opt[i+1][j]
```

for intervals [i,j] of length at least 2. Both [i,j−1] and [i+1,j] are shorter by one element, so filling the DP table in **increasing interval length order** ensures both opt values are known before computing [i,j].

From this property, instead of:

```text
for k = i .. j:
    try k
```

we only need:

```text
left  = opt[i][j-1]
right = opt[i+1][j]

for k = left .. right:
    try k
```

**The interval [left,right] is closed**, inclusive of both endpoints. Using `k < right` instead of `k <= right` can skip an optimal root at the right boundary.

**For a single-key interval**, the unique root is that key itself:

```text
opt[i][i] = i
```

Do not access `opt[i][i−1]` or `opt[i+1][i]` and treat them as roots of empty intervals; those states contain no real keys.

### Why compare against the two intervals shifted by one position?

For interval [i,j], we already know the optima of two subintervals:

- [i,j−1]: drop the rightmost key.
- [i+1,j]: drop the leftmost key.

The theorem states that when extending an interval from either side under suitable cost structure, **the optimal root cannot jump outside those two landmarks**. This follows from properties of the segment cost and crossing of optimal choices; **it is not true for every rooted dynamic programming problem**.

### Multiple roots achieving the same minimum cost

Some intervals have multiple equally optimal choices of k. We must establish a **consistent tie-breaking rule**, such as **the smallest index among roots achieving the min**:

```java
if (chosen == 0 || candidate < best) {
    best = candidate;
    chosen = k;
}
```

When iterating k ascending and updating only on **strictly smaller** cost, the smallest-index root is kept on ties. For standard OBST, this rule is compatible with root monotonicity and convenient for comparing the O(n³) and Knuth implementations.

**Note:** If one arbitrarily alters tie-breaking per state without checking monotonicity for the chosen representatives, merely knowing "some optimal root exists in the interval" does not guarantee the stored `opt` table satisfies the theorem at all states. A simple approach is maintaining a consistent leftmost-root policy.

## 4. Two key sufficient conditions on interval weights

For a canonical interval DP with cost `W(i,j)` and proper base cases, Knuth's theorem can deduce optimal-position monotonicity from two prominent properties of the interval cost.

### 4.1. Monotonicity with respect to interval inclusion

If interval [b,c] lies inside [a,d], with `a ≤ b ≤ c ≤ d`, we require:

```text
W(b,c) <= W(a,d)
```

In other words, expanding an interval by adding **nonnegative** weighted elements/queries cannot decrease total weight.

For instance, W is the **sum of nonnegative weights** of elements/queries in the interval. Adding elements increases or preserves W, so the condition holds.

Conversely, if W is an arbitrary reward/penalty function of interval length, W of a larger interval **can be smaller** than W of a subinterval. Then monotonicity must not be assumed.

### 4.2. Quadrangle inequality (QI)

For all indices satisfying `a ≤ b ≤ c ≤ d` in the valid domain:

```text
W(a,c) + W(b,d) <= W(a,d) + W(b,c)
```

This is a **Monge-type** inequality for an interval cost function. It controls how costs change when shifting or expanding both endpoints.

Do not confuse it with the triangle inequality for geometric distances; this involves **four intervals with interleaved endpoints**, not saying shortest path ≤ sum of segments.

When W is a **sum of weights over an interval**, both sides are usually equal, because the overlapping region is counted twice on each side and the non-overlapping parts once. That is an especially favorable case for applying the theorem.

### 4.3. Both the **DP form** and the **theorem hypotheses** are needed

Checklist before applying Knuth:

- **Transition form:** Pick root k, split into two subintervals, and add interval cost W(i,j) **independent of root k**.
- **Choice domain:** Each k is tried over a **contiguous interval**; formula and base cases match the theorem's model.
- **Interval cost:** Prove **inclusion monotonicity** and **QI** on the index domain.
- **Nonnegativity/numeric domain:** If W is a sum of frequencies/probabilities, base weights are **nonnegative** and items are validly ordered.
- **Tie-breaking rule:** Store tied optimal root representatives by a consistent policy, e.g., **smallest index**.
- **Evaluation order:** Both boundary opt values must be computed first; typically iterate interval length from 1 up to n.
- **Inclusivity:** When Knuth applies, [opt[i][j−1],opt[i+1][j]] must be taken **inclusive of both endpoints**, still within i..j.
- **Do not confuse conclusions:** Having sufficient conditions to apply a theorem is one thing; claiming "every problem violating a condition definitely lacks monotonic roots" is false.

**Distinguish "sufficient conditions to use the standard theorem" from "absolute necessary conditions for every input":** W monotonicity and QI are **standard sufficient conditions used to prove** Knuth bounds for the canonical recurrence class, **not logical necessities for every individual dataset**. An input outside this class might happen to have monotonic optimal roots. Yet without a proof or structural guarantee, **never prune candidates** on a guess.

## 5. Main example: Optimal Binary Search Tree

There are n strictly increasing keys:

```text
k1 < k2 < ... < kn
```

Let:

- `p_i ≥ 0`: weight/frequency of **successful** searches for key ki, i=1..n.
- `q_j ≥ 0`: weight/frequency of **unsuccessful** searches in the gaps between keys, j=0..n.

A BST with n keys has n+1 empty child slots, represented by **dummy leaves** d0..dn.

Define:

```text
e[i][j] = minimum weighted depth cost
          of a BST on keys ki..kj and corresponding dummy leaves.

w[i][j] = total weight of:
          p_i, ..., p_j
          q_(i-1), ..., q_j

root[i][j] = root index of an optimal BST on [i,j]
```

The empty interval `[i,i−1]` contains only dummy d(i−1):

```text
e[i][i-1] = q_(i-1)
w[i][i-1] = q_(i-1)
```

Weight recurrence:

```text
w[i][j] = w[i][j-1] + p_j + q_j
```

Root-selection recurrence:

```text
e[i][j] = w[i][j] +
    min_{r=i..j} (
        e[i][r-1] + e[r+1][j]
    )
```

Thus OBST **matches the root-inclusive form exactly**. The added cost w[i][j] depends on the **whole interval**, not directly on the choice of r.

### Why is there a +w[i][j] term?

When choosing root r, all keys and dummies in both subtrees are pushed **one level deeper** than when standing alone in their subtrees; the new root itself also sits at depth 1. The total cost increase equals the **sum of weights of all queries in the interval**, which is w[i][j]. Therefore:

```text
cost if choosing r = e_left + e_right + w_whole
```

**Do not add p_r again**: it is already included inside w_whole.

### W of OBST satisfies interval monotonicity

Because all p_i, q_j are **nonnegative**, expanding [b,c] to [a,d] with a≤b≤c≤d only adds nonnegative weights. Hence:

```text
w[b][c] <= w[a][d]
```

### W of OBST satisfies the quadrangle inequality

For a≤b≤c≤d, since w is the sum of weights attached to an interval:

```text
w[a][c] + w[b][d]
= w[a][d] + w[b][c]
```

Both left and right sides count the exact same weights, with the overlapping region [b,c] counted twice. Thus QI not only holds, it **holds with equality** for the corresponding OBST intervals.

From the canonical DP form, dummy base cases, and the properties above, Knuth's theorem applies to bound the optimal root position.

## 6. Three-key example and root table calculation

Suppose:

```text
keys = [10, 20, 30]
p    = [ 3,  3,  1]
q    = [2, 1, 1, 1]
```

There are 3 keys, 4 miss intervals; total weight is 12. Use 1-based key indices 1..3 for the tables.

**Base cases:**

```text
e[1][0] = w[1][0] = q0 = 2
e[2][1] = w[2][1] = q1 = 1
e[3][2] = w[3][2] = q2 = 1
e[4][3] = w[4][3] = q3 = 1
```

**States after optimization:**

| Interval [i,j] | w[i][j] | e[i][j] | root[i][j] |
| --- | ---: | ---: | ---: |
| [1,1] | 6 | 9 | 1 |
| [2,2] | 5 | 7 | 2 |
| [3,3] | 3 | 5 | 3 |
| [1,2] | 10 | 19 | 1 |
| [2,3] | 7 | 13 | 2 |
| [1,3] | 12 | **26** | **2** |

For interval [1,3], the O(n³) version tries all r=1,2,3:

```text
r=1: e[1][0] + e[2][3] + w[1][3]
   = 2 + 13 + 12 = 27

r=2: e[1][1] + e[3][3] + w[1][3]
   = 9 + 5 + 12 = 26   <-- optimal

r=3: e[1][2] + e[4][3] + w[1][3]
   = 19 + 1 + 12 = 32
```

Knuth optimization uses:

```text
left  = root[1][2] = 1
right = root[2][3] = 2

Only try r=1 and r=2,
skipping r=3 while still not missing the optimal root r=2.
```

Optimal tree:

```text
       20
      /  \
    10    30
   / \    / \
  d0 d1  d2 d3

Prefix form: (20 (10 d0 d1) (30 d2 d3))
```

Weighted depth cost = **26**. If counting only comparisons with **real keys**, excluding the final step to a dummy leaf on misses, total weighted comparisons equal:

```text
26 - (2+1+1+1) = 21
```

Since total weight = 12, expected comparisons with real keys is 21/12 = 1.75.

**Note on candidate count:** For n=3, full DP tries 1+1+1+2+2+3 = **10** roots. Knuth tries **9** roots on this data, not just one root per interval. Asymptotic advantage emerges clearly as n grows.

## 7. When Knuth does not apply: counterexample with nonnegative interval weights

Do not infer that **merely having all W(i,j)≥0** suffices for Knuth. We can construct a DP with **the same root-selection form** and **nonnegative** costs W, yet W **violates inclusion monotonicity/QI**, causing the restricted search to miss the answer.

Let n=3, empty interval base = 0, and arbitrary W:

| Interval | W |
| --- | ---: |
| [1,1] | 0 |
| [2,2] | 1 |
| [3,3] | 2 |
| [1,2] | 2 |
| [2,3] | 0 |
| [1,3] | 0 |

The recurrence is still:

```text
dp[i][j] = W(i,j)
         + min_{r=i..j} (
               dp[i][r-1] + dp[r+1][j]
           )

dp[i][i-1] = 0
```

**Evaluating all candidates truly:**

```text
Interval [1,2]:
  r=1: dp[2,2] + W[1,2] = 1+2=3
  r=2: dp[1,1] + W[1,2] = 0+2=2
  opt[1,2]=2, dp[1,2]=2.

Interval [2,3]:
  r=2: dp[3,3] + W[2,3] = 2+0=2
  r=3: dp[2,2] + W[2,3] = 1+0=1
  opt[2,3]=3, dp[2,3]=1.

Interval [1,3]:
  r=1: dp[2,3] + W[1,3] = 1+0=1  <-- unique optimum
  r=2: dp[1,1]+dp[3,3]+W = 0+2=2
  r=3: dp[1,2] + W = 2+0=2
  opt[1,3]=1, dp[1,3]=1.
```

If applying Knuth **invalidly**:

```text
left  = opt[1,2] = 2
right = opt[2,3] = 3

Only try r=2,3:
  returns dp[1,3] = 2    <-- WRONG
Whereas the true optimum is 1 at r=1.
```

Root monotonicity is broken:

```text
opt[1,2] <= opt[1,3]  ?
   2     <=    1       FALSE.
```

The quadrangle inequality also fails at a=1,b=2,c=2,d=3:

```text
W(1,2)+W(2,3) = 2+0 = 2
W(1,3)+W(2,2) = 0+1 = 1

2 <= 1 ? FALSE.
```

Inclusion monotonicity fails too, e.g., W(2,3)=0 < W(3,3)=2 even though [3,3] lies inside [2,3].

This is a **direct mathematical counterexample**, independent of code bugs. It proves missing hypotheses can produce **wrong results**, not just slower runtimes. Still, a dataset violating QI does **not necessarily** fail on every test under Knuth bounds; the lesson is **there is no guarantee**, not "every violating case always fails."

## 8. Proof of why only O(n²) candidates remain

The subtlety of Knuth is not that [L,R] "looks short." In the worst case, a single specific interval can still have length O(n). To establish **O(n²) total time**, we must sum the interval widths across each length layer.

Consider interval [i,j] of length ℓ≥2, where `j=i+ℓ−1`.

Number of candidates evaluated for this interval:

```text
count(i,j)
  = opt[i+1][j] - opt[i][j-1] + 1
```

Summing as i runs from 1 to n−ℓ+1:

```text
Sum_count(ℓ)
  = sum_{i=1..n-ℓ+1}
       (opt[i+1][i+ℓ-1]
        - opt[i][i+ℓ-2]
        + 1)

  = opt[n-ℓ+2][n]
    - opt[1][ℓ-1]
    + (n-ℓ+1)
```

Intermediate terms **cancel out (telescope)** after shifting indices in the first sum. Because every opt is a root index in 1..n, the difference of the two boundary opt values is bounded by O(n). Therefore:

```text
Sum_count(ℓ) = O(n)
```

There are O(n) length layers, so total candidates:

```text
O(n) layers × O(n) candidates/layer = O(n²)
```

Adding O(1) cost to compute interval weight W and store e/root per state gives:

- **Time:** O(n²).
- **Space:** O(n²) for dp, W, opt.
- **Number of states:** still Θ(n²), unchanged.

**Key takeaway:** Never explain "Knuth is O(n²) because each state checks only O(1) roots"; that claim is **false per individual state**. It is the **sum of candidates across each layer** that is bounded by O(n).

## 9. Sketch of why the root-monotonicity theorem holds

There are two separate proof levels:

### 9.1. From assumptions on W to well-behaved cost structure

Inclusion monotonicity ensures expanding an interval does not anomalously shrink cost W. The quadrangle inequality controls how total cost changes when both endpoints shift.

In the canonical recurrence form, those properties propagate through addition and taking min over subintervals via a **specialized theorem** for Knuth-structured interval DP. Propagation is not obvious merely from "optimal subtrees"; it requires a **four-interval comparison and root-swapping argument**. The result is that optimal root representatives can be chosen **non-reversing** when extending an interval on either side.

### 9.2. Using monotonicity to bound the root

Once we have the theorem:

```text
opt[i][j-1] <= opt[i][j] <= opt[i+1][j]
```

we know for sure **an optimal root lies in the closed interval** between the two shorter opt values. Hence roots outside that interval need not be tried. Scanning all roots inside the interval and taking the min still computes the exact dp[i][j], and stores a matching opt[i][j].

The correctness proof of the Knuth implementation splits into:

1. **Bounding theorem:** An optimal root representative exists in the interval.
2. **Induction on length:** Both subtables and both opt boundaries are already correct; we check every root in the interval containing an optimum, thus obtaining the same min value as checking the entire segment.
3. **Termination:** Every subinterval in the transition is strictly shorter; all have been computed earlier in increasing length order.

This is a **theorem-application sketch**, not a substitute for a full formal proof of the Monge/Knuth theorem across all DP classes. In competitive programming and engineering, invoking an established theorem for the matching recurrence class is valid; never mislabel running a few tests and seeing monotonic roots as a "proof."

## 10. Verified workflow for applying Knuth

### Step 1: Write a meaningful state definition

For example: `e[i][j]` is the **minimum weighted depth cost** over key interval [i,j], including miss queries q. Avoid vague descriptions like "dp[i][j] is the answer"; unclear semantics make defining W accurately difficult.

### Step 2: Write the transition formula and base cases

Specify precisely:

- Whether k belongs to [i,j].
- Whether subproblems are [i,k−1] and [k+1,j], or [i,k] and [k+1,j].
- Whether cost W(i,j) is independent of k.
- Whether empty intervals are allowed and what they cost.

An off-by-one index can cause the binary-split optimization to search an entirely wrong interval.

### Step 3: Verify mathematical conditions

Prove W is monotonic by inclusion and satisfies QI. For OBST, it suffices to note W is a sum of nonnegative weights of keys and miss gaps; QI becomes an equality on overlapping intervals.

If W has negative weights, depends on k, depends on height, or varies with child roots, **re-examine from scratch**. Do not treat "interval DP" as a proof.

### Step 4: Implement the correct O(n³) baseline first

Try all k=i..j; check against several hand-worked examples, empty cases, n=1, equal weights, and tied roots. The baseline acts as a testing **oracle** on small inputs.

### Step 5: Add the opt table and narrow the root loop

For single-element intervals, set opt[i][i]=i. For length ≥2:

```text
for k = opt[i][j-1] .. opt[i+1][j]:
    candidate = dp[i][k-1]
              + dp[k+1][j]
              + W(i,j)
    update min and opt[i][j]
```

Always keep endpoints inclusive and maintain a clear tie-breaking policy.

### Step 6: Test to distinguish bugs from proofs

Compare against the O(n³) version across many nonnegative p/q arrays, including:

- All weights 0 (many tied optima).
- Heavily skewed frequencies.
- One key and zero keys.
- Large miss weights q_j.
- Large sums of p/q still fitting in the numeric type.
- Small random inputs.

Tests help **catch indexing/tie-break bugs**, yet **are not sufficient evidence to skip the theorem**. An arbitrary-W counterexample like section 7 shows the optimization can fail even when the DP formula looks identical.

## 11. Java 17+: two implementations and exact cross-checking

The program has two methods:

- `solveCubic` tries **all roots** r=i..j.
- `solveKnuth` tries roots in **[root[i][j−1],root[i+1][j]]** when interval length ≥2.

Both use the **exact same e/w/root definitions**, same interval weights, and same leftmost-root tie-breaking rule. Each result contains total weighted depth cost, total weighted real-key comparisons, total weight, root key, tree structure representation, and **number of root candidates evaluated**. The display helper verifies that both algorithms match in costs and tree shapes before printing.

Input contract:

- `keys` is strictly increasing `int[]`, **no duplicates**.
- `hits` is `long[]` containing n nonnegative weights for successful searches.
- `misses` is `long[]` containing n+1 nonnegative weights for miss intervals.
- Input arrays are read **without mutation**; frequencies need not sum to 1 since they can be raw counts.

**Save file `KnuthOptimizationDemo.java`:**

```java
import java.util.Objects;

public class KnuthOptimizationDemo {
    record Result(long depthCost,
                  long comparisonWeight,
                  long totalWeight,
                  String rootKey,
                  String tree,
                  long candidates) {}

    static Result solveCubic(
            int[] keys, long[] hits, long[] misses) {
        return solve(keys, hits, misses, false);
    }

    static Result solveKnuth(
            int[] keys, long[] hits, long[] misses) {
        return solve(keys, hits, misses, true);
    }

    private static Result solve(
            int[] keys, long[] hits, long[] misses,
            boolean optimized) {
        Objects.requireNonNull(keys, "keys must not be null");
        Objects.requireNonNull(hits, "hits must not be null");
        Objects.requireNonNull(misses, "misses must not be null");

        int n = keys.length;
        if (hits.length != n || misses.length != n + 1) {
            throw new IllegalArgumentException(
                    "hits must have n entries; misses n+1");
        }
        for (int i = 1; i < n; i++) {
            if (keys[i - 1] >= keys[i]) {
                throw new IllegalArgumentException(
                        "keys must be strictly increasing");
            }
        }

        long total = 0;
        long missTotal = 0;
        for (long weight : hits) {
            if (weight < 0) {
                throw new IllegalArgumentException(
                        "weights must be nonnegative");
            }
            total = Math.addExact(total, weight);
        }
        for (long weight : misses) {
            if (weight < 0) {
                throw new IllegalArgumentException(
                        "weights must be nonnegative");
            }
            total = Math.addExact(total, weight);
            missTotal = Math.addExact(missTotal, weight);
        }

        long[][] e = new long[n + 2][n + 1];
        long[][] w = new long[n + 2][n + 1];
        int[][] root = new int[n + 2][n + 1];

        // Empty interval [i, i-1] has only dummy d(i-1).
        for (int i = 1; i <= n + 1; i++) {
            e[i][i - 1] = misses[i - 1];
            w[i][i - 1] = misses[i - 1];
        }

        long candidates = 0;

        for (int length = 1; length <= n; length++) {
            for (int i = 1; i <= n - length + 1; i++) {
                int j = i + length - 1;
                w[i][j] = Math.addExact(
                        Math.addExact(w[i][j - 1], hits[j - 1]),
                        misses[j]);

                int from = i;
                int to = j;
                if (optimized && length >= 2) {
                    from = root[i][j - 1];
                    to = root[i + 1][j];
                }

                long best = Long.MAX_VALUE;
                int selected = 0; // 0: no root selected yet

                for (int r = from; r <= to; r++) {
                    candidates++;
                    long cost = Math.addExact(
                            Math.addExact(e[i][r - 1],
                                          e[r + 1][j]),
                            w[i][j]);

                    // Iterate r ascending; on ties keep leftmost root.
                    if (selected == 0 || cost < best) {
                        best = cost;
                        selected = r;
                    }
                }

                if (selected == 0) {
                    throw new AssertionError(
                            "empty candidate interval");
                }
                e[i][j] = best;
                root[i][j] = selected;
            }
        }

        long depthCost = e[1][n]; // n=0: q0
        long comparisons = Math.subtractExact(
                depthCost, missTotal);
        String rootKey = n == 0
                ? "none"
                : Integer.toString(keys[root[1][n] - 1]);
        String tree = buildTree(keys, root, 1, n);

        return new Result(depthCost, comparisons,
                          total, rootKey, tree, candidates);
    }

    private static String buildTree(
            int[] keys, int[][] root, int i, int j) {
        if (i > j) {
            return "d" + (i - 1);
        }
        int r = root[i][j];
        return "(" + keys[r - 1]
                + " " + buildTree(keys, root, i, r - 1)
                + " " + buildTree(keys, root, r + 1, j)
                + ")";
    }

    static void show(String title,
                     int[] keys, long[] hits, long[] misses) {
        Result cubic = solveCubic(keys, hits, misses);
        Result knuth = solveKnuth(keys, hits, misses);

        if (cubic.depthCost() != knuth.depthCost()
                || cubic.comparisonWeight()
                        != knuth.comparisonWeight()
                || cubic.totalWeight() != knuth.totalWeight()
                || !cubic.tree().equals(knuth.tree())) {
            throw new AssertionError(
                    "cubic/Knuth mismatch");
        }

        String average = knuth.totalWeight() == 0
                ? "undefined"
                : knuth.comparisonWeight()
                        + "/" + knuth.totalWeight();

        System.out.println(title
                + ": cost=" + knuth.depthCost()
                + ", comparisons=" + average
                + ", root=" + knuth.rootKey()
                + ", candidates=" + cubic.candidates()
                + "->" + knuth.candidates());
        System.out.println("  tree=" + knuth.tree());
    }

    public static void main(String[] args) {
        show("Sample",
                new int[]{10, 20, 30},
                new long[]{3, 3, 1},
                new long[]{2, 1, 1, 1});

        show("Classic",
                new int[]{10, 20, 30, 40, 50},
                new long[]{15, 10, 5, 10, 20},
                new long[]{5, 10, 5, 5, 10, 10});

        show("Greedy trap",
                new int[]{10, 20, 30},
                new long[]{2, 2, 3},
                new long[]{0, 0, 0, 0});

        show("Single",
                new int[]{10},
                new long[]{5},
                new long[]{1, 2});

        show("Empty",
                new int[0],
                new long[0],
                new long[]{9});

        show("All zero",
                new int[]{10, 20, 30},
                new long[]{0, 0, 0},
                new long[]{0, 0, 0, 0});

        show("Equal hits",
                new int[]{10, 20, 30, 40},
                new long[]{1, 1, 1, 1},
                new long[]{0, 0, 0, 0, 0});

        show("Large gaps",
                new int[]{10, 20, 30},
                new long[]{1, 2, 1},
                new long[]{9, 3, 5, 9});

        try {
            solveKnuth(new int[]{20, 10},
                    new long[]{1, 1},
                    new long[]{0, 0, 0});
        } catch (IllegalArgumentException ex) {
            System.out.println("Bad keys: " + ex.getMessage());
        }

        try {
            solveKnuth(new int[]{10},
                    new long[]{-1},
                    new long[]{0, 0});
        } catch (IllegalArgumentException ex) {
            System.out.println("Bad weights: " + ex.getMessage());
        }
    }
}
```

Run with JDK 17 or higher:

```bash
javac KnuthOptimizationDemo.java
java KnuthOptimizationDemo
```

**Exact stdout:**

```text
Sample: cost=26, comparisons=21/12, root=20, candidates=10->9
  tree=(20 (10 d0 d1) (30 d2 d3))
Classic: cost=290, comparisons=245/105, root=40, candidates=35->28
  tree=(40 (20 (10 d0 d1) (30 d2 d3)) (50 d4 d5))
Greedy trap: cost=12, comparisons=12/7, root=20, candidates=10->10
  tree=(20 (10 d0 d1) (30 d2 d3))
Single: cost=11, comparisons=8/8, root=10, candidates=1->1
  tree=(10 d0 d1)
Empty: cost=9, comparisons=0/9, root=none, candidates=0->0
  tree=d0
All zero: cost=0, comparisons=undefined, root=10, candidates=10->9
  tree=(10 d0 (20 d1 (30 d2 d3)))
Equal hits: cost=8, comparisons=8/4, root=20, candidates=20->16
  tree=(20 (10 d0 d1) (30 d2 (40 d3 d4)))
Large gaps: cost=84, comparisons=58/30, root=20, candidates=10->10
  tree=(20 (10 d0 d1) (30 d2 d3))
Bad keys: keys must be strictly increasing
Bad weights: weights must be nonnegative
```

### Reading and checking the output

- **Sample:** Both versions return cost 26 and root 20; candidate evaluations drop 10→9.
- **Classic:** Five keys, standard cost 290, optimal root key 40; candidates drop from 35 to 28. This example includes both hits and misses.
- **Greedy trap:** Key 30 has the largest hit weight 3, yet root 20 with total cost 12 beats root 30. Knuth still evaluates 10 candidates; **Knuth does not promise fewer candidates on every small input**.
- **Single:** One root and two dummy leaves. Both versions test exact one candidate.
- **Empty:** No keys, only dummy leaf d0. DP has depth cost q0=9 while real-key comparisons equal 0. Zero root candidates.
- **All zero:** Many tied optima and total query weight 0. The leftmost-root rule yields deterministic output; average comparisons are **undefined**, because division by 0 is impossible.
- **Equal hits:** Tests results with symmetric/tied roots and consistent root selection.
- **Large gaps:** Large miss weights also influence total cost; not only p_i matters.

### Which part does this code optimize?

In `solve`, the sole difference is the root range:

```java
int from = i;
int to = j;
if (optimized && length >= 2) {
    from = root[i][j - 1];
    to = root[i + 1][j];
}
```

Everything else is identical: both DP tables share the same base cases, same W, and same cost-addition recurrence; only **narrowing the r range** occurs once Knuth's assumptions are guaranteed by the OBST model and nonnegative weights.

Hence when comparing, any mismatch between the two versions is a **signal of an implementation bug or violated assumption**, not two different optimization objectives. The check in `show` compares both cost values and tree shapes under the fixed tie-breaking policy.

**Note on speed measurement:** Candidate count is a cleaner, reproducible metric than per-run execution time in demos. On small inputs, JVM overhead can mask the advantage. At large n, the gap between O(n³) and O(n²) is what matters. Do not take a single timing run on n=3 to conclude how many times faster Knuth is.

## 12. Why does the code also handle unsuccessful searches?

Standard OBST typically provides successful search frequencies p_i and miss frequencies q_j. An unsuccessful query traverses real keys down to a null link; the DP model counts the dummy leaf at one level past the final real node.

Therefore:

```text
weightedDepthCost  = sum(p_i * depth(key_i))
                   + sum(q_j * depth(dummy_j))

comparisonWeight   = weightedDepthCost - sum(q_j)
```

When total frequency T>0, expected comparisons with **real keys** = `comparisonWeight/T`. The difference `sum q_j` is a constant independent of tree shape, so **optimizing either metric gives the same tree structure**. Yet when printing numbers, specify clearly whether counting **depth including dummies** or **real-key comparisons**.

For **hit-only** problems, set all q_j=0. Then empty-interval base cases become 0 and the recurrence still works:

```text
dp[i][j] =
    sum(p_i..p_j)
    + min_r(dp[i][r-1] + dp[r+1][j])
```

If keys have negative weights to "reward" queries, they are no longer valid frequencies/probabilities and OBST's **nonnegative weight** argument cannot be applied.

## 13. How does Knuth differ from other common DP optimizations?

| Technique | Typical dependency form | Conditions to prove | Typical outcome |
| --- | --- | --- | --- |
| **Knuth optimization** | Root-selecting interval DP, two subintervals + interval fee W | Optimal-position monotonicity; often from inclusion-monotonic W + QI | O(n³) → O(n²) |
| **Divide and conquer DP optimization** | Layered DP `dp[t][j]=min_{k≤j}(dp[t−1][k]+C(k,j))` | Optimal decision index monotonic in j, problem-dependent | Reduces candidates across layers |
| **Convex hull trick / Li Chao tree** | Min/max of linear functions in query parameter | Linear form/query conditions and suitable structure | Faster min/max evaluation |
| **Monotone queue optimization** | Transition taking min/max over a sliding window | Window advances monotonically, valid deque key | O(n) on many window problems |

Do not confuse **Knuth** with every instance of "monotonic opt": the theorems and candidate ranges differ per technique. For example, a layered `dp[t][j]` over group count may fit **divide-and-conquer optimization** rather than copying root[i][j−1]..root[i+1][j].

On the other hand, a DP having the **quadrangle inequality** for C(k,j) does not automatically fall into Knuth's **root-inclusive** formula. One must verify the domain of k, state dimensions, base cases, and the specific theorem statement.

## 14. Signs NOT to apply Knuth immediately

### Root-dependent costs

Example:

```text
dp[i][j] = min_k(
    dp[i][k-1] + dp[k+1][j] + penalty(i,j,k)
)
```

If `penalty(i,j,k)` cannot be separated into a k-independent W(i,j) and valid subinterval parts, the canonical form does not apply. Another algorithm may exist, yet root monotonicity cannot be assumed automatically.

### Arbitrary interval weights violating QI

The counterexample in section 7 uses nonnegative W that push opt[1,3] **outside** Knuth's predicted interval. Using the same `e_left+e_right+W` recurrence **does not by itself protect** the algorithm.

### Constraints not encoded in the interval

If an interval [i,j] still depends on **nodes used, remaining height, number of groups, color state, or remaining resource**, `dp[i][j]` may **lack sufficient future information**. Before optimizing the root loop, construct the **correct state**. Knuth cannot fix a DP recurrence missing constraints.

### Recurrence has max instead of min

Theorems on **argmin** under QI do not automatically carry over to **argmax**. Using it for maximization requires checking whether sign-negation/cost conversion preserves the conditions. Never replace "min" with "max" while keeping the same bounded range without proof.

### Using median, equal split, or greedily picking maximum weight

Those heuristics inspect only a few intuitive roots and are unrelated to Knuth's theorem. Knuth can pick a root far from the median, as long as the root lies within the interval **guaranteed** by the two subintervals.

### Data without fixed order

OBST has sorted keys; that very order defines left and right key subsets when picking a root. If elements can be permuted arbitrarily per state, intervals [i,j] no longer represent valid subproblems of the original formula.

## 15. Common mistakes

1. **Seeing O(n³) and applying Knuth.** Three loops are not enough; the recurrence form and mathematical conditions must hold.
2. **Assuming nonnegative W is sufficient.** The nonnegative-W counterexample violating monotonicity/QI produces wrong answers.
3. **Failing to prove QI.** Many arbitrary segment costs violate the quadrangle inequality.
4. **Failing to prove inclusion monotonicity.** Negative weights or fees favoring long segments can break the condition.
5. **Confusing sufficient conditions with absolute necessary conditions.** Specific inputs may happen to be monotonic without meeting the hypotheses; without a proof, optimization is unsafe.
6. **Wrong indexing form.** Root selection r∈[i,j] differs from splitting into [i,k] and [k+1,j].
7. **Hiding r-dependent fees inside a fake W(i,j).** Never disguise root costs as k-independent expressions.
8. **Accessing root of empty intervals.** For length 1, root[i][i]=i; the bounding formula needs two **nonempty** shorter subintervals.
9. **Computing long intervals before short ones.** opt[i][j−1] and opt[i+1][j] must be ready, along with subtree costs when trying r.
10. **Dropping the right endpoint when scanning.** The k-interval from left to right is **closed**.
11. **Using `opt[i−1][j]` instead of `opt[i+1][j]`.** That is a **larger or wrong** interval, not the canonical bound.
12. **Storing only cost without opt.** Without the root table of shorter intervals, the bounds restricting k are unknown.
13. **Inconsistent tie updates for roots.** Leftmost or rightmost convention must stay consistent and match the theorem used.
14. **Claiming each state tries O(1) roots.** The runtime proof must rely on **telescoping total candidates per layer**.
15. **Calling runtime O(n²) while code still loops i..j.** Only restricting the k loop by proven opt gives the speedup.
16. **Wrong dummy base cases in OBST.** e[i][i−1]=q_(i−1), not 0 when misses exist.
17. **Wrong p/q indices in w.** With 1-based keys, w[i][j]=w[i][j−1]+p_j+q_j.
18. **Forgetting n+1 miss intervals.** n real keys have n+1 dummies.
19. **Adding p_root twice.** Interval fee W already includes the root key's weight.
20. **Confusing dummy depth cost with real-key comparisons.** E_compare=E_depth−sum q; do not label all numbers as "comparisons" interchangeably.
21. **Comparing floating-point equality blindly without error analysis.** With `double` probabilities, close mins can be affected by rounding; consider evaluation order and numerical stability.
22. **Comparing keys via int subtraction.** Extreme keys can overflow; use `<`, `>=` directly.
23. **Skipping negative-weight validation.** For OBST frequencies/probabilities, negatives are invalid.
24. **Using `Long.MAX_VALUE` as unselected min without a flag.** If a candidate costs exact `Long.MAX_VALUE`, `cost<best` fails to select any root; use a `selected==0` flag like the sample code.
25. **Ignoring overflow when summing costs.** `Math.addExact` catches overflow; never silently flip min ordering via `long` overflow.
26. **Not checking zero-total weight.** Expected comparisons are undefined when total frequency is 0, even though the tree remains valid.
27. **Assuming a unique solution.** Multiple roots tie in cost; a convention is needed to reproduce an exact tree.
28. **Skipping comparison against standard DP.** Boundary bugs in i,j or ties are easy; O(n³) is a great oracle for small n.
29. **Using Knuth on a DP missing state variables.** Optimizing a loop cannot make a wrong recurrence right.
30. **Forgetting space cost.** Dropping time to O(n²) still leaves all three tables e, w, root using O(n²) space.

## 16. Practice exercises with answers

**Exercise 1.** Given `dp[i][j]=W(i,j)+min_{k=i..j}(dp[i][k−1]+dp[k+1][j])`. Write Knuth's candidate range for an interval of length at least 2.

**Answer:** Provided theorem hypotheses hold and opt is stored consistently: try every `k∈[opt[i][j−1],opt[i+1][j]]`, **inclusive of both endpoints**.

**Exercise 2.** Why is `opt[i][i]=i`?

**Answer:** A one-key interval has only the single key ki available as root. With no other candidates, the optimal root is surely i, with no need to invoke the bounding formula on empty intervals.

**Exercise 3.** If W(i,j) is the sum of **nonnegative** weights of keys and query intervals over the segment, what properties hold?

**Answer:** W is inclusion-monotonic because expanding adds nonnegative weights; on overlapping intervals matching the sum structure, W also satisfies QI with equality. Hence Knuth's theorem applies in standard OBST.

**Exercise 4.** Compute e[1][3] and the optimal root for keys=[10,20,30], p=[3,3,1], q=[2,1,1,1].

**Answer:** e[1][3]=**26**, root 2 corresponding to key **20**. Candidates r=1,2,3 give costs 27,26,32 respectively.

**Exercise 5.** In exercise 4, root[1][2]=1 and root[2][3]=2. Which roots does Knuth try for [1,3]?

**Answer:** Only r=1,2. By the monotonicity theorem, optimal root r=2 lies inside the interval.

**Exercise 6.** With n=5 keys, how many root trials does full scanning perform?

**Answer:** `n(n+1)(n+2)/6=5×6×7/6=35`. On the Classic dataset in Java, Knuth evaluates 28 candidates.

**Exercise 7.** Why must we not say Knuth is O(n²) because "each interval tries at most 2 roots"?

**Answer:** The interval [opt[i][j−1],opt[i+1][j]] can be much wider than 2. O(n²) comes from the sum of interval widths **within the same length layer** telescoping to O(n).

**Exercise 8.** Give a counterexample to applying Knuth with arbitrary nonnegative W.

**Answer:** Take W11=0,W22=1,W33=2,W12=2,W23=0,W13=0 and empty base 0. We get opt[1,2]=2, opt[2,3]=3, yet opt[1,3]=1. Narrowing to [2,3] misses r=1 and returns cost 2 instead of true optimum 1.

**Exercise 9.** Check QI at a=1,b=2,c=2,d=3 in the counterexample of exercise 8.

**Answer:** W12+W23=2, while W13+W22=1. The condition 2≤1 fails, so Knuth's theorem gives no guarantee.

**Exercise 10.** Are W monotonicity/QI **absolute necessary** conditions for every dataset with monotonic roots, or standard **sufficient** conditions?

**Answer:** They are **standard sufficient conditions** for the canonical recurrence class. If violated, an individual input might still happen to have monotonic roots; yet Knuth must not be applied to an entire input class without another proof.

**Exercise 11.** If total miss weight equals 5 and standard depth cost is 26 over total weight 12, what is the average number of real-key comparisons?

**Answer:** `(26−5)/12=21/12=1.75`. Subtracting 5 adjusts for counting dummy leaves without altering the optimal tree.

**Exercise 12.** A DP picks k with cost `penalty(i,j,k)`, inseparable into W(i,j). Can Knuth's formula be applied right away?

**Answer:** No. One must prove a different theorem or valid transformation. Merely having two subtrees is not enough to conclude opt monotonicity.

**Exercise 13.** If p and q are nonnegative frequencies summing to 0, what are e and average comparisons?

**Answer:** Every tree has weighted cost 0; average is undefined due to zero denominator. Picking the leftmost root on ties still produces a valid BST.

**Exercise 14.** If the O(n³) and Knuth versions give the **same cost** yet different tree shapes, is there definitely a bug?

**Answer:** Not necessarily if the two versions use **different tie-breaking rules** or multiple optimal trees exist. In the demo program, both share the leftmost-root policy so tree shape can also be checked; in general applications, cost comparison and validity are primary, while shape depends on tie-breaking.

**Exercise 15.** Why must states be computed in length order from 1 to n?

**Answer:** When computing [i,j], all subintervals in the transition are shorter and both boundaries opt[i][j−1], opt[i+1][j] are already stored. Never read uncomputed data.

**Exercise 16.** If the BST constraint is "height at most H," can we keep e[i][j] and apply Knuth optimization?

**Answer:** Not by default. A height constraint can make an interval's optimal cost depend on **remaining allowed height**; one may need state e[i][j][h] and a new proof. Standard OBST's root table does not apply directly.

## Takeaways

**Knuth optimization** is not a "trick replacing three loops with two." It is a consequence of **monotonicity of optimal choice positions** in a **special class of interval DP**. For root-selecting recurrences k∈[i,j] with k-independent interval fee W(i,j), **inclusion monotonicity of W** and the **quadrangle inequality** are the canonical sufficient conditions to apply the theorem. When valid, we test k from **opt[i][j−1] to opt[i+1][j]**, instead of all i..j. Cost drops from **O(n³) to O(n²)** because **total candidates per layer are O(n)**, not because every interval tries one root.

**Before applying:** Define states, base cases, and recurrence accurately, verify W meets the conditions, unify tie-breaking, cross-check against O(n³) on small cases, and check counterexamples. Especially, **nonnegative W alone is insufficient**: arbitrary W can cause Knuth optimization to return wrong answers. In Optimal Binary Search Trees with nonnegative p_i,q_j, W is the interval weight sum and satisfies the standard hypotheses, making Knuth a solid choice.
