# Optimal Binary Search Trees

**Optimal Binary Search Tree** (*OBST*) is a classic **structural dynamic programming** problem: given a sorted set of keys and their corresponding search frequencies or probabilities, construct a **binary search tree (BST)** that **minimizes the expected search cost**.

A functionally valid BST is not necessarily cheap to search. Keys near the root are checked early; keys deep in the tree traverse many nodes before being found. If frequently queried keys sit deep down, total cost rises. Yet simply placing the single most frequent key at the root **is not always optimal either**, because choosing a root also affects the depths of **all other keys and unsuccessful-search intervals** on both sides.

OBST showcases all core ideas of structural DP:

1. **Defining subproblems over contiguous sorted key intervals**.
2. **Trying every key in the interval as the root**.
3. **Splitting into left and right subtrees constrained to their respective key ranges**.
4. **Adding the cost of pushing every element down by one level**.
5. **Recording the optimal root per interval to reconstruct the tree**, not just computing the optimal value.
6. Clearly distinguishing **successful searches** from **unsuccessful searches**.

This lesson uses the classic OBST model weighted for both hits and misses, covering the `e/w/root` recurrences, a worked table example, correctness proofs, **O(n³)** complexity analysis, Knuth's **O(n²)** optimization when preconditions hold, and a Java 17+ program that computes all tables, builds tree representations, and handles edge cases.

## 1. BST Review and Search Cost

A **binary search tree** satisfies the ordering invariant at every node:

- Every key in the left subtree is **smaller than** the node's key.
- Every key in the right subtree is **greater than** the node's key.
- Both subtrees are themselves BSTs.

In OBST, keys are assumed **distinct** and sorted in ascending order:

```text
k1 < k2 < ... < kn
```

Therefore, any tree rooted at `kr` must contain:

```text
Left:  k1, k2, ..., k(r-1)
Root:  kr
Right: k(r+1), ..., kn
```

You cannot arbitrarily place a key larger than the root into the left subtree to cut costs, because that breaks the BST invariant.

If the root has **depth 1**, a key at depth `d` requires `d` comparisons against node keys along its path, including the node holding the key itself.

Example with the same three keys 10, 20, 30:

```text
Right-skewed tree:      Balanced tree:

      10                       20
        \                     /  \
         20                  10  30
           \
            30

Comparisons for keys 10, 20, 30:
Right-skewed: 1, 2, 3
Balanced:     2, 1, 2
```

When keys are queried at different frequencies, the goal is not "equal depth for all keys" or "minimum tree height", but **minimizing weighted depth sum**. A slightly skewed tree can yield lower expected cost than a balanced tree when query frequencies are heavily skewed.

## 2. Probability/Weight Model: Hits and Misses

Let:

- `p_i >= 0`: frequency or probability of a **successful** search for key `k_i`, for `i=1..n`.
- `q_j >= 0`: frequency or probability of an **unsuccessful** search falling into **gap `d_j`**, for `j=0..n`.

The gaps between keys:

```text
d0:          x < k1
d1: k1 < x < k2
d2: k2 < x < k3
...
d(n-1): k(n-1) < x < kn
dn:          x > kn
```

A BST with `n` keys has `n+1` **empty child slots**. In the standard OBST model, each empty slot is a **dummy leaf** `d_j` representing unsuccessful searches in that interval.

**Example:**

```text
Keys:        10       20       30
            /  \     /  \     /  \
Gaps:    d0     d1  d1  d2  d2     d3

Sample weights:
p = [3, 3, 1]
q = [2, 1, 1, 1]
```

The sketch above merely illustrates the conceptual intervals; **in any concrete BST, each `d_j` appears exactly once** at an empty child slot. Do not treat the two adjacent `d1` labels above as two real leaves. An exact drawing of the balanced tree appears later.

When `p` and `q` are **integer frequencies**, total observations are:

```text
T = sum(p_i) + sum(q_j)
```

When `T>0`, each query type's true probability is its weight divided by `T`. If `p, q` are already probabilities, they usually sum to 1. **Scaling all weights by the same positive constant does not change the optimal tree**, as it scales total cost by that same factor.

### Depth Model vs. Comparison Count

In the standard OBST formulation, we count:

- Successful key `k_i` at depth `d(k_i)`, with root at depth 1.
- Dummy leaf `d_j` at depth `d(d_j)`, **treating dummy leaves as sitting one level below real nodes**.

**Weighted depth** cost:

```text
E_depth =
    sum_i p_i * depth(k_i)
  + sum_j q_j * depth(d_j)
```

**Important:** an unsuccessful search traverses **real key nodes** before reaching a null link. When counting **only comparisons against real keys**, a miss `d_j` takes `depth(d_j)-1` comparisons, because a dummy leaf holds no real key to compare against.

Hence the weighted total number of comparisons against **real keys** is:

```text
E_compare = E_depth - sum_j q_j
```

The difference `sum q_j` is **constant across all trees** with the same `p, q`, so minimizing `E_depth` also minimizes `E_compare`. Both objectives yield the **same optimal tree**, yet **must not be reported as the same number**.

If `T>0`:

```text
E[depth]            = E_depth / T
E[real comparisons] = E_compare / T
```

If `T=0` (all frequencies are zero), **there is no query distribution to average over**. Every tree has weighted cost 0; we can still construct a valid tree via tie-breaking, but must report **expected average as undefined**, never divide by 0.

## 3. Why Structural Optimization Is Needed Instead of Picking the Most Frequent Key as Root

A natural greedy guess is: "Pick the key with the largest `p_i` as the root." That seems sensible because the root key is checked on the very first comparison.

However, choosing a root also shifts the depths of **every other key**. Because the root partitions a sorted sequence, picking an extreme key as root forces all other keys to one side, sometimes creating deep, expensive subtrees.

**Success-only counterexample** (set all `q=0`):

```text
Keys:       10   20   30
p:           2    2    3
```

Key 30 has the highest frequency `p3=3`, yet:

| Forced root | Best weighted depth sum with that root |
| --- | ---: |
| 10 | 14 |
| 20 | **12** |
| 30 | 13 |

Picking **20** as root yields `(20, 10, 30)` with cost:

```text
k20 at depth 1: 2*1 = 2
k10 at depth 2: 2*2 = 4
k30 at depth 2: 3*2 = 6
Total = 12
```

Forcing 30 to the root puts 10 and 20 in the left subtree, achieving at best **13**. Thus **the optimal root need not be the key with highest frequency**. This is why we must compare **both subtrees** and **resulting depths**, rather than relying on an unproven greedy rule.

Similarly, "always picking the median for height balance" **does not guarantee minimum expected cost** when `p` and `q` are skewed.

## 4. Subproblems Are Contiguous Key Intervals

Any BST subtree containing keys:

```text
ki, k(i+1), ..., kj
```

must form a **contiguous interval in sorted key order**, because comparisons against ancestors carve out a value range. Thus the natural DP state is **two boundary indices** `(i,j)`, rather than an arbitrary subset.

Define three tables:

- **`e[i][j]`:** **minimum** weighted depth cost of a subtree containing keys `ki..kj`, treating the subtree root as local depth 1 and including its associated dummy leaves.
- **`w[i][j]`:** total weight of all keys and miss intervals in that subtree.
- **`root[i][j]`:** index `r` of key `kr` chosen as root for **an** optimal subtree on interval `[i,j]`.

For interval `[i,j]` with `i≤j`, the included queries are:

```text
Successful keys:  pi, p(i+1), ..., pj
Miss intervals:   q(i-1), qi, ..., qj
```

Thus:

```text
w[i][j] = (pi + ... + pj) + (q(i-1) + ... + qj)
```

Storing `w` avoids recomputing the interval weight sum every time we test a root. We can compute `w` incrementally via DP or prefix sums instead of scanning the interval inside the root loop.

### Empty Intervals Are Also Subproblems

When `i=j+1`, the interval has **no real keys** but contains **one dummy leaf `d(j)`** representing that gap.

Convention:

```text
e[i][i-1] = q(i-1)
w[i][i-1] = q(i-1)
```

This is vital. Under the dummy-leaf depth model, an empty subtree still has **one dummy leaf at local depth 1** with weight `q`, giving local cost `q`, not 0.

If a problem considers **successful searches only**, set **all `q_j=0`**. Empty states then evaluate to 0 automatically, reducing to the familiar `p_i`-only recurrence.

## 5. Deriving the OBST Dynamic Programming Recurrence

Suppose interval `[i,j]` is nonempty and we test key `kr` (`i≤r≤j`) as root.

- Left subtree must contain `ki..k(r-1)`.
- Right subtree must contain `k(r+1)..kj`.
- Key `kr` at the root has depth 1.
- Every key and dummy leaf inside both subtrees gains **+1 depth** compared to its local depth before attaching under the new root.

Because placing a new root increases **every query in the interval** by one unit of depth over the local subtree costs, we obtain:

```text
COST(i,j,r) =
      e[i][r-1]
    + e[r+1][j]
    + w[i][j]
```

Here `w[i][j]` already includes `kr`'s weight `p_r` plus all keys and dummy leaves on both sides. Do not add `p_r` again, as that would double-count it.

**Core recurrence:**

```text
e[i][i-1] = q(i-1)

e[i][j] =
    min over r=i..j {
        e[i][r-1] + e[r+1][j] + w[i][j]
    }                          for i <= j

root[i][j] = an index r achieving this minimum
```

**Incremental weight update:**

```text
w[i][i-1] = q(i-1)
w[i][j] = w[i][j-1] + pj + qj
```

This reuses the weights already summed for `[i,j−1]`, avoiding an inner scan over `[i,j]` per root candidate.

**Return value:** `e[1][n]` is the minimum weighted depth cost for the whole tree; `root[1][n]` gives the root key. When `n=0`, the entire tree is just `d0` and `e[1][0]=q0`.

## 6. Testing the Formula on a Single Key

Suppose key `k1` has hit weight `p1=5` and two miss weights `q0=1, q1=2`.

The tree is:

```text
      k1
     /  \
    d0   d1
```

Key `k1` sits at depth 1, and both dummy leaves sit at depth 2.

```text
w[1][1] = q0 + p1 + q1 = 1 + 5 + 2 = 8

e[1][0] = q0 = 1
e[2][1] = q1 = 2

e[1][1] = 1 + 2 + 8 = 11
```

Direct depth calculation:

```text
E_depth = 5*1 + 1*2 + 2*2 = 11
E_compare = 11 - (1+2) = 8
T = 5 + 1 + 2 = 8

Average real-key comparisons = 8/8 = 1.
```

As expected: whether hit or miss, with one real key we inspect that key **once** before hitting it or following a null branch.

This example prevents confusing `e[i][i−1]=q` with "comparisons made". In the standard recurrence, `e` measures **weighted depth including dummy leaves**, while real-key comparisons subtract the sum of `q`.

## 7. Complete Three-Key Example: Filling `e`, `w`, and `root`

Suppose:

```text
keys = [10, 20, 30]
p    = [ 3,  3,  1]
q    = [2, 1, 1, 1]
T    = 3+3+1+2+1+1+1 = 12
```

Index keys `1..3`. First, initialize empty intervals:

```text
e[1][0]=w[1][0]=q0=2
e[2][1]=w[2][1]=q1=1
e[3][2]=w[3][2]=q2=1
e[4][3]=w[4][3]=q3=1
```

Next evaluate all intervals in **increasing length order**:

| Interval `[i,j]` | `w[i][j]` | Optimal `e[i][j]` | `root[i][j]` |
| --- | ---: | ---: | ---: |
| `[1,1]` | 6 | 9 | 1 (key 10) |
| `[2,2]` | 5 | 7 | 2 (key 20) |
| `[3,3]` | 3 | 5 | 3 (key 30) |
| `[1,2]` | 10 | 19 | 1 (key 10) |
| `[2,3]` | 7 | 13 | 2 (key 20) |
| **`[1,3]`** | **12** | **26** | **2 (key 20)** |

**Testing all three roots for `[1,3]`:**

```text
Pick r=1 (key 10):
  e[1][0] + e[2][3] + w[1][3]
= 2 + 13 + 12 = 27

Pick r=2 (key 20):
  e[1][1] + e[3][3] + w[1][3]
= 9 + 5 + 12 = 26        <-- minimum

Pick r=3 (key 30):
  e[1][2] + e[4][3] + w[1][3]
= 19 + 1 + 12 = 32
```

So we pick **key 20 as root**, left subtree containing key 10, right subtree containing key 30. Drawing with dummy leaves:

```text
                20
               /  \
             10    30
            / \    / \
           d0 d1  d2 d3
```

Direct cost check:

```text
Successful keys:
  p1*depth(10)=3*2=6
  p2*depth(20)=3*1=3
  p3*depth(30)=1*2=2
  Sum = 11

Unsuccessful searches:
  all dummy leaves at depth 3
  (q0+q1+q2+q3)*3 = 5*3 = 15

E_depth = 11+15 = 26.
E_compare = 26 - sum(q)=26-5=21.
Average real-key comparisons = 21/12 = 1.75.
```

Saying "average cost is 26/12 real-key comparisons" under this model is **inaccurate**: 26/12 is weighted depth counting dummy-leaf steps, whereas 21/12 is the average number of **real-key** comparisons.

## 8. Bottom-Up Tabulation in Dependency Order

State `[i,j]` depends only on **shorter** intervals:

- Left interval `[i,r−1]` has length `r−i`.
- Right interval `[r+1,j]` has length `j−r`.

Hence we start from empty intervals and iterate lengths `1, 2, ..., n`.

Standard pseudocode:

```text
OPTIMAL-BST(p[1..n], q[0..n]):
    for i = 1..n+1:
        e[i][i-1] = q[i-1]
        w[i][i-1] = q[i-1]

    for length = 1..n:
        for i = 1..n-length+1:
            j = i + length - 1
            w[i][j] = w[i][j-1] + p[j] + q[j]

            best = +infinity
            for r = i..j:
                candidate = e[i][r-1]
                          + e[r+1][j]
                          + w[i][j]
                if candidate < best:
                    best = candidate
                    root[i][j] = r

            e[i][j] = best

    return e[1][n], root
```

**Indexing convention:** the pseudocode uses `1..n` for `p`/`keys` and `0..n` for `q`. Java arrays are 0-based, so `p[j]` in pseudocode becomes `hits[j-1]` in code. Never mix the two conventions: index mismatch is one of the most common OBST bugs.

**Infinity sentinel:** you can initialize `best` to `Long.MAX_VALUE` when minimizing, provided you never add to an unreachable sentinel. In standard OBST, every empty interval has a valid `q` cost and every root `r` forms a valid tree, so we can initialize `best` from the first candidate or use an "unselected root" flag. The Java code below uses an **unselected-root flag** so valid optimal costs equal to `Long.MAX_VALUE` are never dropped.

## 9. Reconstructing the Optimal Tree from `root`

Computing `e[i][j]` gives only the **optimal cost**; if the problem asks for the **tree structure**, save `root[i][j]`.

Tree-building algorithm:

1. For an empty interval `[i,j]` (`i>j`), return **dummy leaf `d(i−1)`**.
2. Otherwise, let `r=root[i][j]` and create node `kr`.
3. Recursively build left subtree from `[i,r−1]`.
4. Recursively build right subtree from `[r+1,j]`.
5. Attach both subtrees under `kr`.

A convenient **preorder** string representation:

```text
TREE(i,j):
    if i > j: return "d" + (i-1)
    r = root[i][j]
    return "(" + key[r] + " "
               + TREE(i,r-1) + " "
               + TREE(r+1,j) + ")"
```

For the three-key example:

```text
(20 (10 d0 d1) (30 d2 d3))
```

This representation captures **root, left subtree, right subtree**, and dummy-leaf placement. If you only need a BST of real keys, null pointers can replace dummy nodes; however, when analyzing `q_j` you still must know which **miss interval** each null link corresponds to.

**Multiple optimal trees:** different roots `r` can tie for minimum cost. The program picks the **smallest-index root** among tied optima, scanning `r` upward and updating only when `candidate < best`. This tie-breaking gives reproducible output without implying the optimal tree is unique.

## 10. Proof of Correctness

### 10.1. BST Ordering Invariant

Any BST over sorted keys `ki..kj` must choose one key `kr` (`i≤r≤j`) as root. Keys smaller than `kr` **must** go into the left subtree, and keys larger than `kr` **must** go into the right subtree. This is partitioned by **key value**, not arbitrarily halved by count.

Because dummy leaves `d(i−1)..dj` represent miss intervals between keys, choosing `r` cleanly partitions the dummy leaves into:

- Left: `d(i−1), d(i), ..., d(r−1)`.
- Right: `dr, d(r+1), ..., dj`.

No dummy leaf is duplicated or omitted.

### 10.2. Optimal Substructure

Suppose an optimal BST for `[i,j]` with root `kr` has a left subtree `[i,r−1]` that is **not optimal** for that subinterval. We could replace it with an optimal BST over **the exact same keys and miss intervals**, achieving a strictly lower local cost. The swap leaves the root, right subtree, and BST ordering invariant intact, thereby reducing total cost—contradicting optimality.

The same holds for the right subtree. Hence in any optimal tree rooted at `r`, **both subtrees must also be optimal for their respective intervals**.

### 10.3. Why Must We Add `w[i][j]`?

Inside each subtree, keys and dummy leaves have local depths. Attaching a subtree beneath a new root raises every depth by **one unit**, increasing the subtree's total cost by exactly **the sum of its weights**. The new root `kr` sits at depth 1 and contributes `p_r`. Adding all these terms equals `w[i][j]`.

Therefore, for any chosen root `r`, the best achievable cost is:

```text
e[i][r-1] + e[r+1][j] + w[i][j]
```

This neither omits the root's contribution nor double-counts the subtrees.

### 10.4. Induction on Interval Length

**Base case:** empty interval `[i,i−1]` contains only dummy leaf `d(i−1)` at local depth 1, so its cost is `q(i−1)`.

**Inductive hypothesis:** all intervals shorter than length `L` have exact optimal costs and optimal roots computed.

**Inductive step:** interval `[i,j]` of length `L` has some root `r` in `i..j`. By optimal substructure, both subtrees must be optimal solutions of shorter intervals. By hypothesis, their costs are `e[i][r−1]` and `e[r+1][j]`. Total cost with root `r` is their sum plus `w[i][j]`. Trying **all** `r` and taking the minimum misses no valid optimal BST, and every evaluated candidate corresponds to a valid BST. Hence `e[i][j]` is exact.

By induction, `e[1][n]` is exact for the entire key set. Tracing `root[i][j]` constructs a valid tree achieving that cost.

### 10.5. Termination

Loops over `length`, `i`, and `r` have finite bounds; tree reconstruction always splits `[i,j]` into strictly shorter intervals down to empty intervals. There are no cyclic dependencies, and filling by increasing length guarantees all dependencies are ready before use.

## 11. Time and Space Complexity

There are:

```text
n(n+1)/2 = Θ(n²)
```

nonempty key intervals `[i,j]`.

Each interval of length `L` tests **L different roots**. Total candidate checks:

```text
sum_{L=1..n} (n-L+1) * L
= n(n+1)(n+2) / 6
= Θ(n³)
```

Updating `w[i][j]` incrementally takes O(1) per interval, O(n²) overall; the root search dominates.

| Component | Time | Space |
| --- | --- | --- |
| Validate n keys and weights | O(n) | O(1) auxiliary if scanning |
| Initialize empty intervals | O(n) | Existing tables |
| Compute `w` for all intervals | O(n²) | O(n²) for `w` |
| Try all roots, compute `e/root` | **O(n³)** | O(n²) for `e` and `root` |
| Build tree string from `root` | O(n) nodes, plus string-building cost depending on implementation | O(h) stack, at most O(n) |
| **Basic DP** | **O(n³)** | **O(n²)** |

In Java, use `StringBuilder` or explicit tree node objects for very large outputs, since recursive `+` concatenation allocates intermediate copies. The demo focuses on optimizing **DP** rather than string allocation for massive `n`.

**When `p, q` are probabilities:** knowing they sum to 1 does not reduce the number of states. Trying interval roots is still needed unless special structure or an optimization theorem applies.

## 12. Knuth's Optimization: From O(n³) Down to O(n²)

For standard OBST with **nonnegative** weights and the cost structure above, we can exploit **monotonicity of optimal roots** (*Knuth optimization*). With consistent tie-breaking:

```text
root[i][j-1] <= root[i][j] <= root[i+1][j]
```

for intervals with at least two keys, once optimal roots of smaller intervals are known. Instead of checking all:

```text
r = i, i+1, ..., j
```

we only need to check:

```text
r = root[i][j-1], ... , root[i+1][j]
```

For example, a 20-key interval may only test a handful of roots if the roots of its two neighboring subintervals are close together.

**Preconditions:** this relies on a mathematical property of a class of interval DPs satisfying **monotonicity / Monge / quadrangle inequality** conditions, of which OBST with nonnegative weights is a classic instance. Never apply it blindly to **arbitrary** root-selection recurrences or after adding custom penalties that break the inequality.

### Safe Steps for Implementing Knuth's Optimization

1. Initialize single-key intervals: `root[i][i]=i`.
2. Fill the table in increasing length order as before.
3. For `L≥2`, bound `r` from `root[i][j−1]` to `root[i+1][j]`.
4. Take the minimum within that restricted range and save `e` and `root`.
5. Keep the `w` recurrence and empty-interval base cases unchanged.

The search widths telescope across each length layer, yielding **O(n²)** total DP time while keeping **O(n²)** space.

**No contradiction with the O(n³) analysis:** O(n³) is the complexity of **the exhaustive root-loop version**. Knuth's optimization is an advanced improvement with its **own proof**; never report O(n²) for code that still runs `r` from `i` to `j`.

**Lesson scope:** the Java 17 program below intentionally uses **O(n³)** to mirror the core recurrence transparently and stay easy to verify. When `n` is large and `p, q` meet the preconditions, you can upgrade the `r` loop to Knuth's bounds after checking tie-breaking carefully.

## 13. Complete Java 17+ Program

The program accepts:

- `int[] keys`: distinct keys in **strictly increasing** order.
- `long[] hits`: `n` hit frequencies corresponding to each key.
- `long[] misses`: `n+1` miss frequencies corresponding to gaps `d0..dn`.

All frequencies must be **nonnegative**. The code uses `Math.addExact` to detect `long` overflow in total frequency or weighted cost rather than silently wrapping negative. Tables `e, w, root` use 1-based key indexing matching the recurrence, even though Java's `keys` and `hits` arrays are 0-based.

Output fields:

- `weightedDepthCost`: standard weighted depth cost `e[1][n]`.
- `comparisonWeight`: weighted real-key comparisons, equal to `weightedDepthCost − sum(misses)`.
- `totalFrequency`: sum of `p` and `q`.
- `rootLabel`: root key or `"none"` when there are no keys.
- `shape`: preorder tree representation including dummy leaves `d0..dn`.

**Internal tables do not leak** outside the API, and input arrays are never modified. When all frequencies are 0, `comparisons=undefined` is printed because averaging over zero denominator is undefined; a valid tree is still constructed by choosing the leftmost root on ties.

Save as **`OptimalBSTDemo.java`**:

```java
import java.util.Objects;

public class OptimalBSTDemo {
    record Answer(long weightedDepthCost,
                  long comparisonWeight,
                  long totalFrequency,
                  String rootLabel,
                  String shape) {}

    static Answer solve(
            int[] keys, long[] hits, long[] misses) {
        Objects.requireNonNull(keys, "keys must not be null");
        Objects.requireNonNull(hits, "hits must not be null");
        Objects.requireNonNull(misses, "misses must not be null");

        int n = keys.length;
        if (hits.length != n || misses.length != n + 1) {
            throw new IllegalArgumentException(
                    "hits length must be n, misses length n+1");
        }

        for (int i = 1; i < n; i++) {
            if (keys[i - 1] >= keys[i]) {
                throw new IllegalArgumentException(
                        "keys must be strictly increasing");
            }
        }

        long total = 0;
        long missTotal = 0;
        for (long frequency : hits) {
            if (frequency < 0) {
                throw new IllegalArgumentException(
                        "frequencies must be nonnegative");
            }
            total = Math.addExact(total, frequency);
        }
        for (long frequency : misses) {
            if (frequency < 0) {
                throw new IllegalArgumentException(
                        "frequencies must be nonnegative");
            }
            missTotal = Math.addExact(missTotal, frequency);
            total = Math.addExact(total, frequency);
        }

        // e[i][j], w[i][j], root[i][j], for keys i..j
        // using 1-based indexing from the recurrence.
        long[][] e = new long[n + 2][n + 1];
        long[][] w = new long[n + 2][n + 1];
        int[][] root = new int[n + 2][n + 1];

        // Empty interval [i, i-1] holds only dummy d(i-1).
        for (int i = 1; i <= n + 1; i++) {
            e[i][i - 1] = misses[i - 1];
            w[i][i - 1] = misses[i - 1];
        }

        for (int length = 1; length <= n; length++) {
            for (int i = 1; i <= n - length + 1; i++) {
                int j = i + length - 1;
                w[i][j] = Math.addExact(
                        Math.addExact(w[i][j - 1], hits[j - 1]),
                        misses[j]);

                long bestCost = Long.MAX_VALUE;
                int bestRoot = 0; // 0: no root chosen yet

                for (int r = i; r <= j; r++) {
                    long candidate = Math.addExact(
                            Math.addExact(e[i][r - 1],
                                          e[r + 1][j]),
                            w[i][j]);

                    // On ties, keep smallest r (ascending scan).
                    if (bestRoot == 0 || candidate < bestCost) {
                        bestCost = candidate;
                        bestRoot = r;
                    }
                }

                e[i][j] = bestCost;
                root[i][j] = bestRoot;
            }
        }

        long depthCost = e[1][n]; // n=0: e[1][0] = q0
        long comparisonCost = Math.subtractExact(
                depthCost, missTotal);
        String rootLabel = n == 0
                ? "none"
                : Integer.toString(keys[root[1][n] - 1]);
        String shape = buildTree(keys, root, 1, n);

        return new Answer(
                depthCost, comparisonCost, total,
                rootLabel, shape);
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

    private static void show(
            String label,
            int[] keys, long[] hits, long[] misses) {
        Answer a = solve(keys, hits, misses);
        String averageComparisons =
                a.totalFrequency() == 0
                ? "undefined"
                : a.comparisonWeight() + "/"
                        + a.totalFrequency();

        System.out.println(label
                + ": depthCost=" + a.weightedDepthCost()
                + ", comparisons=" + averageComparisons
                + ", root=" + a.rootLabel());
        System.out.println("  tree=" + a.shape());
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

        show("Zero frequencies",
                new int[]{10, 20},
                new long[]{0, 0},
                new long[]{0, 0, 0});

        try {
            solve(new int[]{20, 10},
                    new long[]{1, 1},
                    new long[]{0, 0, 0});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Invalid keys: " + ex.getMessage());
        }

        try {
            solve(new int[]{10},
                    new long[]{-1},
                    new long[]{0, 0});
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Invalid weight: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac OptimalBSTDemo.java
java OptimalBSTDemo
```

**Exact stdout:**

```text
Sample: depthCost=26, comparisons=21/12, root=20
  tree=(20 (10 d0 d1) (30 d2 d3))
Classic: depthCost=290, comparisons=245/105, root=40
  tree=(40 (20 (10 d0 d1) (30 d2 d3)) (50 d4 d5))
Greedy trap: depthCost=12, comparisons=12/7, root=20
  tree=(20 (10 d0 d1) (30 d2 d3))
Single: depthCost=11, comparisons=8/8, root=10
  tree=(10 d0 d1)
Empty: depthCost=9, comparisons=0/9, root=none
  tree=d0
Zero frequencies: depthCost=0, comparisons=undefined, root=10
  tree=(10 d0 (20 d1 d2))
Invalid keys: keys must be strictly increasing
Invalid weight: frequencies must be nonnegative
```

### Reading Each Output Case

**Sample:** three keys 10, 20, 30 and four miss gaps. Root 20 yields weighted depth cost 26, and 21 real-key comparisons across 12 total queries, i.e., `21/12`.

**Classic:** five-key example with hits `[15,10,5,10,20]` and misses `[5,10,5,5,10,10]`, an integer-scaled version of the classic OBST dataset. Weighted depth cost is 290; subtracting total miss weight 45 gives 245 weighted real-key comparisons. Optimal root is key 40, not the key with highest `p` (key 50 has `p=20`).

**Greedy trap:** `p=[2,2,3], q=0`. Key 30 has the largest frequency, yet rooting at 30 costs at best 13; rooting at 20 costs 12. Picking the largest `p` blindly misses the optimum.

**Single:** one real key and two gaps. Every query compares once with the real key; average comparisons = `8/8=1`. Standard depth cost includes both dummy leaves, giving 11.

**Empty:** zero real keys, one miss interval `d0` with weight 9. Under the dummy-leaf model, `e[1][0]=9`; real-key comparisons equal 0. Thus 9 and `0/9` do not contradict each other.

**Zero frequencies:** all `p` and `q` are 0, so every valid BST has weighted cost 0. The code's tie-breaker picks the smallest root per interval, producing a right-skewed tree. Average `0/0` is undefined, printing `"undefined"`.

**Invalid keys/weight:** rejects non-strictly-increasing keys and negative frequencies. Null inputs or mismatched `p`/`q` lengths are also caught by `solve`'s validation.

### Notes on Numeric Types and Complexity

The code uses `long` for frequencies and costs, with `Math.addExact` to catch overflow. If sample counts or weighted costs exceed `long`, the program throws `ArithmeticException` rather than silently returning corrupt values; handling larger magnitudes requires an arbitrary-precision type like `BigInteger`.

The code runs the **full loop `r=i..j`**, so its complexity remains **O(n³)**. Do not cite the Knuth optimization section and assume this code automatically runs in O(n²).

## 14. Successful-Search-Only Variant

Some problems supply only hit frequencies `p1..pn` without miss probabilities. Set **all `q_j=0`** in the general recurrence, simplifying to:

```text
F(i,i-1) = 0

F(i,j) =
    sum(p_i..p_j)
    + min_{r=i..j} (F(i,r-1) + F(r+1,j))
```

Intuition: every key in the interval is pushed one level deeper beneath the chosen root; total hit weight equals the sum of `p` on the interval.

Example `p=[2,2,3]` for keys 10, 20, 30:

```text
Root 10: optimal cost 14
Root 20: optimal cost 12
Root 30: optimal cost 13

Choose root 20.
```

**No separate solver needed:** call `solve(keys,p,qZeros)` with an all-zero `qZeros` array of length `n+1`. Dummy leaves still appear in the structural string to show empty slots, but their zero weights contribute nothing to the cost.

However, if a real application has frequent misses, **ignoring `q` simply because it was omitted** can produce a suboptimal tree for actual query traffic. Distinguish "a hit-only problem" from "missing miss statistics".

## 15. Edge Cases and Practical Considerations

| Case | Proper handling / model |
| --- | --- |
| `n=0`, `q` has 1 element | Tree has no keys; only `d0`, `e[1][0]=q0` |
| `n=1` | Root must be the sole key; two dummy leaves `d0, d1` |
| Unsorted keys | Sort keys together with `p` **before** solving, or reject as in demo |
| Duplicate keys | Distinct-key BST invariant and gap definitions for `q` do not apply unchanged; define duplicate handling |
| Negative `p` or `q` | Invalid for frequencies/probabilities |
| All weights zero | Every tree costs 0; average undefined |
| Some zero weights | Valid; may yield tied optimal roots |
| Hits only | Set `q=0`, use hit-only recurrence |
| Miss frequencies present | Maintain **n+1 intervals `q0..qn`** in order |
| `p, q` are probabilities rather than counts | Use floating-point with rounding awareness; same recurrence, usually summing to 1 |
| Huge integer counts | Use `long` with overflow checks; may need `BigInteger` |
| Need actual `Node` tree with left/right links | Trace `root` to allocate `Node` objects; do not compute only `e[1][n]` |
| Bounded maximum height | Changes the problem; states may need a height-limit dimension |
| Unequal key comparison costs | Update objective and transition accordingly |
| Frequent insertions/deletions | Static optimal tree becomes stale; consider balanced/self-adjusting structures |

### If Keys Are Unsorted

OBST assumes `k1<...<kn`. If given `(key,frequency)` pairs, sorting first is valid **only if hit frequencies `p` move with their keys** and miss frequencies `q` are **redefined for the post-sort intervals**.

Never sort `keys` while leaving `p` in its original order: that pairs keys with the wrong frequencies. Nor can you blindly permute `q`, because `q` belongs to **intervals along the key axis**, not one-to-one with keys.

### If the Query Distribution Changes

OBST is a **static** optimum for a fixed `p, q` distribution. If query statistics shift over time, a once-optimal tree can become suboptimal. Rebuilding a BST incurs pointer and data movement costs; never optimize search cost alone while ignoring update costs.

**Comparison with AVL/Red-Black Trees:** balanced trees like AVL or Red-Black Trees guarantee O(log n) height and O(log n) worst-case search, ideal when the query distribution is unknown or updates are frequent. OBST minimizes **weighted average search cost** for a known static distribution, yet the optimal tree can be unbalanced and lacks the same height guarantee. These are **two distinct optimization criteria**.

## 16. Common Mistakes and How to Avoid Them

1. **Always choosing the key with largest `p` as root.** Counterexample `p=[2,2,3]` shows the best root need not be the most frequent key.
2. **Always choosing the median.** A height-balanced tree need not minimize weighted average cost.
3. **Forgetting the `n+1` miss intervals.** `n` keys leave `n+1` null slots; `q` has length `n+1`.
4. **Setting empty intervals to 0 when `q>0`.** Under the depth model, an empty interval holds a dummy leaf of cost `q`.
5. **Adding `p_r` twice.** `eLeft+eRight+w` already includes the root in `w`.
6. **Confusing dummy-leaf depth with real-key comparisons.** A miss performs `depth(dummy)−1` real comparisons; `E_compare=E_depth−sum q`.
7. **Confusing counts with probabilities.** For frequency counts, divide by `T>0` to report expected average.
8. **Dividing by 0 when all frequencies are 0.** Expected average is undefined even though optimal total cost is 0.
9. **Assigning `q_i` to the wrong gap.** `q0` is below `k1`, `qn` above `kn`, `q_i` between `ki` and `k(i+1)`.
10. **0-based vs. 1-based index bugs in Java.** `keys`/`hits` are 0-based while `e/w/root` are 1-based; hit for key `kj` is `hits[j−1]`.
11. **Mixing `[i,j)` in one place and `[i,j]` in another.** The code uses 1-based closed intervals `[i,j]` and empty intervals `[i,i−1]`.
12. **Looping `i` ascending without ensuring subintervals are ready.** Iterate by increasing length.
13. **Not storing `root` when the tree structure is requested.** `e` alone only gives the optimal cost.
14. **Indexing `root[i][j]` on empty intervals.** When `i>j`, return dummy `d(i−1)` immediately without reading `root[i][j]`.
15. **Assuming the optimal tree is unique.** Ties can occur; specify a deterministic root-selection rule.
16. **Initializing `best=Long.MAX_VALUE` and dropping candidates equal to `Long.MAX_VALUE`.** Track an unselected-root flag or initialize from the first valid candidate.
17. **Summing `long`s without overflow checks.** A wrapped sum corrupts `min`; use `Math.addExact` or wider types.
18. **Forgetting to validate distinct `keys`.** Duplicate keys break strict-left/strict-right BST invariants and gap definitions.
19. **Claiming O(n²) for code that loops all `r=i..j`.** Only proven Knuth-bounded implementations achieve O(n²).
20. **Applying Knuth optimization to arbitrary interval DPs.** It requires monotonicity and cost-structure assumptions, not merely having two indices `i, j`.
21. **Assuming static OBST stays optimal under insertions/deletions.** The standard OBST model is static.
22. **Optimizing hits only when misses are frequent.** `q` strongly affects root placement.
23. **Confusing average cost with maximum depth.** An expected-cost-optimal tree can have deep paths for rare queries.
24. **Sorting `keys` without carrying `p` along.** Standalone sorting scrambles frequency alignment.
25. **Omitting `q` from `w`.** Leaving miss weights out of `w` breaks the standard recurrence.
26. **Miscomputing `w[i][j]` when extending an interval.** Correct formula is `w[i][j−1]+p_j+q_j`, because `q(j−1)` is already included in `[i,j−1]`.
27. **False test failures from mismatched cost conventions.** Two solvers may report dummy-depth cost vs. real-comparison cost; align conventions before comparing numbers.

## 17. Self-Check Exercises with Answers

**Exercise 1.** Keys 10, 20, 30 have frequencies `p=[2,2,3]` and no misses. Should key 30 be picked as root?

**Answer:** No, if minimizing cost. Rooting at 30 costs at best 13; rooting at 20 gives 12. "Largest `p` at root" is not guaranteed optimal.

**Exercise 2.** With `n=4` keys, how many `p` and `q` weights are needed in the standard model?

**Answer:** 4 hit weights `p1..p4` and **5 miss weights** `q0..q4`, covering gaps before, between, and after the keys.

**Exercise 3.** Why does the empty interval `[i,i−1]` have `e[i][i−1]=q(i−1)` in the standard recurrence instead of 0?

**Answer:** An empty interval still contains one dummy leaf representing unsuccessful search in that gap, at local depth 1. Its weighted depth is `q(i−1)`. In a hit-only model, `q=0` makes it 0.

**Exercise 4.** Write the cost formula when picking `kr` as the root of interval `[i,j]`.

**Answer:** `e[i][r−1]+e[r+1][j]+w[i][j]`, where `w[i][j]=Σ_{t=i}^j p_t + Σ_{t=i-1}^j q_t`. Try all `r` in `i..j` and take the minimum.

**Exercise 5.** Given `p=[3,3,1], q=[2,1,1,1]`, compute `e[1][3]` and the optimal root.

**Answer:** The three root candidates yield 27, 26, and 32; pick `r=2` (key 20), giving `e[1][3]=26`.

**Exercise 6.** In Exercise 5, total frequency is `T=12` and total miss weight is 5. What is the expected number of real-key comparisons?

**Answer:** `(26−5)/12=21/12=1.75`. The ratio `26/12` is expected depth including dummy leaves, not real-key comparisons alone.

**Exercise 7.** If `n=0` and `q0=9`, what are the weighted depth cost and real-key comparison cost?

**Answer:** Standard depth cost `e[1][0]=9` due to dummy `d0`; real-key comparisons = `9−9=0`. There are no real keys to compare against.

**Exercise 8.** With `n` keys, how many nonempty subproblems `[i,j]` exist? Why is the basic algorithm O(n³)?

**Answer:** There are `n(n+1)/2=Θ(n²)` intervals. Each interval of length `L` tries `L` roots, totaling `n(n+1)(n+2)/6=Θ(n³)` trials.

**Exercise 9.** Given an interval DP with O(n²) states and a `root` table, how do you reconstruct the tree?

**Answer:** At `[i,j]`, look up `r=root[i][j]`, recursively build `[i,r−1]` and `[r+1,j]`, and attach them beneath key `kr`. For empty intervals, return dummy `d(i−1)`. Every key and dummy leaf appears once.

**Exercise 10.** If two valid trees achieve the same minimum cost with different roots, which is correct?

**Answer:** **Both**, as long as each satisfies the BST property and achieves the optimal cost. The Java code picks the smallest-index root on ties for deterministic output, not as an OBST requirement.

**Exercise 11.** When does Knuth's optimization apply, and which part of the algorithm does it change?

**Answer:** For standard OBST with nonnegative weights and root-monotonicity structure, restrict `r` to `[root[i][j−1], root[i+1][j]]` instead of `i..j`, reducing O(n³) to O(n²). The recurrence for `e` and tree reconstruction remain unchanged.

**Exercise 12.** If only hit frequencies are given with no miss probabilities, how do you model a simple OBST?

**Answer:** Set all `q_j=0`, use the hit-only recurrence `F(i,j)=Σp + min(Fleft+Fright)`, and store `root`. Note this is an assumption about the query distribution, not a claim that misses do not occur in practice.

**Exercise 13.** Why can't you sort `keys` alone while leaving `p` and `q` in their original array positions?

**Answer:** `p` must stay aligned with each specific key, and `q` corresponds to value intervals between sorted keys. Sorting `keys` alone breaks the frequency mapping and optimizes for the **wrong distribution**.

**Exercise 14.** Must an optimal OBST for a set of keys be an AVL or Red-Black Tree?

**Answer:** No. OBST minimizes expected weighted cost for a static distribution; AVL/Red-Black Trees guarantee logarithmic height for worst-case query time. Those are different objectives.

**Exercise 15.** All `p` and `q` equal 0. Which root is chosen, and what is the expected comparison count?

**Answer:** Every tree has total cost 0, so the root is not unique; the code picks the smallest root on ties. Because `T=0`, dividing by total frequency is undefined; the program prints `"undefined"`.

**Exercise 16.** If we add a constraint that tree depth cannot exceed `H`, is the standard `e[i][j]` recurrence still sufficient?

**Answer:** Not necessarily. Under a height cap, subtree choices depend on the **remaining allowed height**, potentially requiring states like `e[i][j][h]` or another formulation. Do not reuse the 2D recurrence without verifying the new constraint.

## Key Takeaways

**Optimal Binary Search Tree** is an **interval DP over tree structures**. Given sorted keys `k1<...<kn`, hit weights `p1..pn`, and `n+1` miss weights `q0..qn`, each subproblem `[i,j]` tries every key `kr` as root. The core recurrence is:

```text
e[i][i-1] = q(i-1)
w[i][i-1] = q(i-1)
w[i][j] = w[i][j-1] + pj + qj

e[i][j] = min_r(
    e[i][r-1] + e[r+1][j] + w[i][j]
),  i <= r <= j
```

Store `root[i][j]` to reconstruct the tree, not just the cost. Basic DP runs in **O(n³) time and O(n²) space**; under standard assumptions and root monotonicity, Knuth's optimization cuts runtime to **O(n²)**. In the dummy-leaf model, real-key comparisons equal weighted depth cost **minus total `q`**. Above all: **do not confuse the most frequent key or a height-balanced tree with the distribution-optimal search tree**.
