# Monotonic Queue for Optimizing Transition Windows in Dynamic Programming

## 1. Problem: state transitions looking back over a window

In many **Dynamic Programming (DP)** problems, when computing state `dp[i]`, we do not need to consider all states `j<i` and are only allowed to transition from a few closest states, such as the **immediately preceding `k` states**.

Consider a concrete problem: there are `n` positions numbered `0,1,\ldots,n-1`, where position `i` has cost `cost[i]` (which can be negative). Starting at position `0`, each jump moves **forward** from position `j` to `i` when:

\[
1\le i-j\le k.
\]

Every position stepped onto incurs its cost, **including the starting position `0`**. We want to find the **minimum total cost** to reach position `n-1`; we may also need to reconstruct **an optimal path**.

Definition:

> `dp[i]` is the minimum total cost of a valid path from `0` to exact position `i`, including `cost[i]`.

For `n>=1`, `k>=1`:

\[
dp[0]=cost[0],
\]

\[
dp[i]=cost[i]+\min_{\max(0,i-k)\le j<i}dp[j]
\quad (1\le i<n).
\]

This recurrence is the core of the lesson. To reach `i`, the last step must come from one of the positions `i-k,\ldots,i-1` (lower-bounded by `0`). Since the cost paid at `i` is fixed, we only need to find the **smallest `dp[j]` value in the sliding window**.

If each `i` scans all `k` prior states for the min, runtime reaches **`O(nk)`**. When `n` is large and `k` is close to `n`, this approaches `O(n²)`. Using a **monotonic double-ended queue (monotonic deque)**, we maintain the exact window minimum in **`O(n)` total time**.

**Distinction:** the deque does not "greedily pick the smallest local position cost." It chooses the **DP state with the most optimal accumulated cost**, and correctness still comes from the DP recurrence. The deque is merely a data structure answering sliding-window min/max queries quickly.

## 2. Example and comparison with direct scanning

Given:

```text
Index:     0  1  2  3  4  5  6
cost:     [6, 4, 7, 2, 3, 5, 1]
k = 3
```

We are allowed to jump forward at most three positions. According to the recurrence:

| i | Allowed predecessor indices | Min `dp[j]` | `cost[i]` | `dp[i]` | Chosen parent |
|---:|---|---:|---:|---:|---:|
| 0 | Start | — | 6 | 6 | -1 |
| 1 | `[0]` | 6 | 4 | 10 | 0 |
| 2 | `[0,1]` | 6 | 7 | 13 | 0 |
| 3 | `[0,1,2]` | 6 | 2 | 8 | 0 |
| 4 | `[1,2,3]` | 8 | 3 | 11 | 3 |
| 5 | `[2,3,4]` | 8 | 5 | 13 | 3 |
| 6 | `[3,4,5]` | 8 | 1 | 9 | 3 |

The result is **`dp[6]=9`**, with an optimal path:

```text
Position: 0 ─────→ 3 ─────→ 6
Cost:     6        2        1

Total = 6 + 2 + 1 = 9.
Each jump has length 3, valid since k=3.
```

The DP sequence is `[6,10,13,8,11,13,9]`. To compute `dp[6]`, we take the min of `dp[3]=8`, `dp[4]=11`, and `dp[5]=13`; we **must not** consider `dp[0]=6` because position `0` has already left the transition window for `i=6`.

The slow approach always runs the loop:

```text
for i = 1..n-1:
    best = +infinity
    for j = max(0, i-k)..i-1:
        best = min(best, dp[j])
    dp[i] = cost[i] + best
```

The inner loop repeats up to `k` times for each `i`. We want to replace it by reading the min from the **front of a deque**, while ensuring elements in the deque remain **valid in index** and **ordered in DP value**.

## 3. What is a monotonic queue?

A **deque** (*double-ended queue*) supports insertion and deletion at both the front and back in amortized constant time depending on the implementation. In Java, `ArrayDeque<Integer>` is a common choice to store **indices** of candidate DP states.

For a **min** problem, we maintain a deque holding indices `j` satisfying these invariants:

1. **Indices increase from front to back.** States are appended in chronological/index order.
2. **`dp[j]` values increase strictly from front to back** if we pop back elements having `dp[back]>=dp[new]`. The front holds the smallest `dp`.
3. **Expired indices have been removed from the front before querying:** when computing `dp[i]`, all remaining indices lie in `[max(0,i-k),i-1]`.
4. **Candidates discarded as worse can never become a better choice later**, because the window moves strictly left to right.

The fourth point explains why we do not need to keep all states. An old index `j` can be discarded when a newer index `p>j` has `dp[p]<=dp[j]`: later on, whenever `j` is still inside the window, `p` is also inside the window and has a value no larger. Thus `j` never needs to serve as the best candidate again.

### Intuition about the two ends of the deque

- **Front:** where the current min candidate is read, and where **expired** indices are removed.
- **Back:** where old candidates whose `dp` is **no better** than the new candidate are removed, before appending the new index.

For a **max** problem, we reverse the monotonicity condition: keep `dp` values **decreasing** from front to back, popping from the back when `dp[back]<=dp[new]`; the front of the deque is then the max.

Comparison table:

| Window objective | Value order from front to back | Pop back when adding `i` | Query |
|---|---|---|---|
| **Min** | Strictly increasing | `dp[back] >= dp[i]` | `dp[front]` |
| **Max** | Strictly decreasing | `dp[back] <= dp[i]` | `dp[front]` |

In both cases, the **index expiration** condition is the same; only the **value** condition at the back changes.

## 4. Deque update procedure for each state

Suppose `dp[0],\ldots,dp[i-1]` are computed and we are about to compute `dp[i]`. The deque currently holds candidates kept from earlier steps.

**Step A — Remove expired predecessors from the front.**

The window for `i` is:

\[
L_i=\max(0,i-k),\qquad R_i=i-1.
\]

Any index **`<i-k`** is not allowed to transition to `i`, so it must be removed from the front:

```java
while (!deque.isEmpty() && deque.peekFirst() < i - k) {
    deque.removeFirst();
}
```

Note the **`<`** sign, not `<=`. If `j=i-k`, then `i-j=k`, a jump of exact length `k` is still valid and must not be deleted.

**Step B — Read the best state and compute `dp[i]`.**

After removing expired elements, the front of the deque is the index with the smallest `dp` in the window:

```java
int bestPrevious = deque.peekFirst();
dp[i] = Math.addExact(dp[bestPrevious], cost[i]);
parent[i] = bestPrevious;
```

`Math.addExact` detects `long` overflow and throws an exception instead of silently returning a wrong answer. If the problem guarantees all sums fit in `long`, direct addition can be used, provided it relies on real input bounds.

**Step C — Remove back elements dominated by the new candidate.**

The newly computed state `i` will become a candidate for **future** states. We remove from the back any indices with DP greater than or equal to `dp[i]`:

```java
while (!deque.isEmpty()
        && dp[deque.peekLast()] >= dp[i]) {
    deque.removeLast();
}
deque.addLast(i);
```

At this point `i` **has not yet** served as a predecessor for itself; append `i` **only after `dp[i]` is computed**. Adding before querying could create an invalid self-transition `i→i`.

**Standard order for one iteration:**

1. Remove expired indices at the front.
2. Read min at the front, compute `dp[i]` and `parent[i]`.
3. Remove worse values at the back.
4. Append `i` to the back for subsequent iterations.

With `n>=1` and `k>=1`, the deque is non-empty when read: at least position `i-1` is a valid predecessor. Popping at the back always leaves a newer candidate no worse than the removed one; we can never lose all valid candidates without a replacement.

## 5. Tracing the deque on an example

We use the notation `j:v` meaning index `j` has value `dp[j]=v`. The deque is listed from **front to back**.

Data: `cost=[6,4,7,2,3,5,1]`, `k=3`.

| Step | Action | Deque after adding `i` | `dp[i]` |
|---:|---|---|---:|
| Init 0 | `dp[0]=6` | `[0:6]` | 6 |
| 1 | Front is `0:6`, compute `10`, add `1` | `[0:6, 1:10]` | 10 |
| 2 | Front still `0:6`, compute `13` | `[0:6, 1:10, 2:13]` | 13 |
| 3 | Front `0:6`, compute `8`; pop back `2:13`, `1:10` | `[0:6, 3:8]` | 8 |
| 4 | Pop front `0:6` since `0<4-3`, take `3:8`, compute `11` | `[3:8, 4:11]` | 11 |
| 5 | Take `3:8`, compute `13` | `[3:8, 4:11, 5:13]` | 13 |
| 6 | Take `3:8`, compute `9`; pop back `5:13`, `4:11` | `[3:8, 6:9]` | 9 |

Notable point at `i=3`: indices `1` and `2` are removed because the new index `3` is both **newer** and has `dp[3]=8` **smaller** than `dp[1]=10` and `dp[2]=13`. They will never be needed in the future.

At `i=4`, index `0` has the numerically smallest `dp[0]=6`, but has **expired** because the jump `0→4` has length `4>k`. Keeping `0` would produce an invalid minimum.

At `i=6`, element `3` is still valid because `6-3=3=k`. Hence we must use the removal condition **`index < i-k`**, not `index <= i-k`.

### Why is re-sorting the deque unnecessary?

The new candidate always has an index larger than every previous candidate. After popping back elements with `dp` no smaller than the new value, simply appending to the back keeps DP values in the deque strictly increasing. Operations only insert/delete at the **two ends**, requiring no binary search or sorting.

## 6. Complete Java 17+, with path traceback

The following program accurately solves jumping forward by at most `k` with per-position costs (negatives allowed):

- `solve`: uses **`ArrayDeque<Integer>`**, returning minimum cost and a list of path indices.
- `solveQuadratic`: implements the DP formula by scanning all predecessors in the window, serving as an **oracle** for small inputs.
- Each step adds exactly **one** index to the deque and deletes old indices only when necessary.
- When multiple candidates tie in DP value, the `>=` condition at the back **keeps the newer candidate**. Thus the returned path is deterministic under this rule, though it does **not promise** minimizing the number of jumps among equal-cost paths.

API contract:

- Array `cost` is non-`null` and **non-empty**.
- `maxJump>=1`, not required to be smaller than array length. If `maxJump` exceeds remaining positions, the window is naturally bounded by `0`.
- Costs are `long`, which can be negative, `0`, or positive; sums must fit in `long`. `Math.addExact` is used to detect overflow.
- With a single position, the path is just `[0]` and the answer is `cost[0]`.
- Uses **0-based** index lists. The path must start at `0`, end at `n-1`, with each jump at most `maxJump`.

Name the file **`MonotonicQueueDpDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public final class MonotonicQueueDpDemo {
    private MonotonicQueueDpDemo() {
    }

    public record Answer(long minCost, List<Integer> path) {
        public Answer {
            path = List.copyOf(path);
        }
    }

    private static void checkInput(long[] cost, int maxJump) {
        Objects.requireNonNull(cost, "cost");
        if (cost.length == 0) {
            throw new IllegalArgumentException("cost must not be empty");
        }
        if (maxJump < 1) {
            throw new IllegalArgumentException("maxJump must be positive");
        }
    }

    // O(n) time; dp and parent store O(n) elements.
    public static Answer solve(long[] cost, int maxJump) {
        checkInput(cost, maxJump);
        int n = cost.length;

        long[] dp = new long[n];
        int[] parent = new int[n];
        Deque<Integer> deque = new ArrayDeque<>();

        dp[0] = cost[0];
        parent[0] = -1;
        deque.addLast(0);

        for (int i = 1; i < n; i++) {
            // Only indices j >= i - maxJump are allowed.
            while (!deque.isEmpty()
                    && deque.peekFirst() < i - maxJump) {
                deque.removeFirst();
            }

            // A predecessor always exists since maxJump >= 1.
            int bestPrevious = deque.peekFirst();
            dp[i] = Math.addExact(dp[bestPrevious], cost[i]);
            parent[i] = bestPrevious;

            // Min deque: drop old candidates that are >= new value.
            while (!deque.isEmpty()
                    && dp[deque.peekLast()] >= dp[i]) {
                deque.removeLast();
            }
            deque.addLast(i);
        }

        List<Integer> reversed = new ArrayList<>();
        for (int at = n - 1; at != -1; at = parent[at]) {
            reversed.add(at);
        }
        Collections.reverse(reversed);
        return new Answer(dp[n - 1], reversed);
    }

    // O(n*k) DP for verifying correctness on small data.
    public static long solveQuadratic(long[] cost, int maxJump) {
        checkInput(cost, maxJump);
        long[] dp = new long[cost.length];
        dp[0] = cost[0];

        for (int i = 1; i < cost.length; i++) {
            int left = Math.max(0, i - maxJump);
            long best = dp[left];

            for (int j = left + 1; j < i; j++) {
                if (dp[j] < best) {
                    best = dp[j];
                }
            }
            dp[i] = Math.addExact(best, cost[i]);
        }
        return dp[cost.length - 1];
    }

    public static void main(String[] args) {
        long[] sample = {6, 4, 7, 2, 3, 5, 1};

        Answer example = solve(sample, 3);
        System.out.println("Example min: " + example.minCost());
        System.out.println("Example path: " + example.path());
        System.out.println("Slow check: "
            + solveQuadratic(sample, 3));

        Answer oneStep = solve(sample, 1);
        System.out.println("Jump 1 min: " + oneStep.minCost());
        System.out.println("Jump 1 path: " + oneStep.path());

        Answer largeJump = solve(sample, 100);
        System.out.println("Jump 100 min: " + largeJump.minCost());
        System.out.println("Jump 100 path: " + largeJump.path());

        Answer negative = solve(
            new long[] {5, -2, 8, -4, 3, 1}, 2
        );
        System.out.println("Negative costs min: "
            + negative.minCost());
        System.out.println("Negative costs path: "
            + negative.path());

        Answer tied = solve(new long[] {0, 0, 0, 0}, 2);
        System.out.println("Ties min: " + tied.minCost());
        System.out.println("Ties path: " + tied.path());

        Answer single = solve(new long[] {-7}, 2);
        System.out.println("Single min: " + single.minCost());
        System.out.println("Single path: " + single.path());

        boolean rejected = false;
        try {
            solve(new long[] {1, 2}, 0);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Zero jump rejected: " + rejected);
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 MonotonicQueueDpDemo.java
java MonotonicQueueDpDemo
```

**Expected output:**

```text
Example min: 9
Example path: [0, 3, 6]
Slow check: 9
Jump 1 min: 28
Jump 1 path: [0, 1, 2, 3, 4, 5, 6]
Jump 100 min: 7
Jump 100 path: [0, 6]
Negative costs min: 0
Negative costs path: [0, 1, 3, 5]
Ties min: 0
Ties path: [0, 1, 2, 3]
Single min: -7
Single path: [0]
Zero jump rejected: true
```

### Interpreting special results

- `k=3`: path `0→3→6` has sum `6+2+1=9`, optimal.
- `k=1`: can only jump to the next position, forced to visit **every position**, total `28`.
- `k=100` larger than array length: can jump `0→6` and return `7`; the number of positions in the window is naturally bounded by existing indices.
- With `[5,-2,8,-4,3,1]`, **negative** costs are still valid; path `0→1→3→5` has sum `5-2-4+1=0`. The deque compares **accumulated DP values**, so individual position costs need not be nonnegative.
- When all costs are `0`, multiple paths achieve `0`. The `>=` removal rule at the back keeps newer indices, giving path `[0,1,2,3]` in the example. Other paths with the same cost are also valid.
- `n=1` makes no jumps; returns the starting position's cost. `maxJump=0` is rejected per contract.
- `Math.addExact` prevents silent `long` overflow. If data is so large that the true sum exceeds `long`, the program throws `ArithmeticException` instead of returning a wrong value.

### Why saving `parent[]` stays correct even when candidates are popped from the deque?

When computing `dp[i]`, `parent[i]` is assigned **before** pushing `i` onto the deque. Deleting an index from the deque only means it is no longer needed as a candidate **for future states**; it **does not erase** the stored `dp` value or parent index of older states. Thus we can trace back from `n-1` via `parent[]` to `0` independently of which candidates remain in the deque at the end of the loop.

## 7. Proof of correctness of the monotonic deque

We split into two parts: the DP formula is correct, and the deque returns the exact window minimum.

### 7.1. Proof of the DP formula by induction

**Base case `i=0`:** there is only the path starting and ending at `0`, paying cost `cost[0]`. Thus `dp[0]=cost[0]`.

**Inductive step:** assume `dp[j]` is correct for all `j<i`. Every valid path to `i>0` must have a last step from some `j` with `1<=i-j<=k`. The total cost of such a path equals the total cost to `j` plus `cost[i]`. The best path to `j` has cost `dp[j]` by hypothesis, so the optimal choice to `i` equals:

\[
cost[i]+\min_{\max(0,i-k)\le j<i}dp[j].
\]

Since `k>=1`, the predecessor set is non-empty. The formula holds for all `i`.

### 7.2. When is it safe to pop a candidate from the back?

Suppose `j<p` and `dp[j]>=dp[p]`. Consider a future state `t>p`:

- If `j` is still valid in the window, i.e., `j>=t-k`, then since `p>j`, we also have `p>=t-k`.
- Since `p<t`, `p` is a valid predecessor.
- `dp[p]<=dp[j]`, so choosing `p` is no worse than choosing `j` for the minimum value.

Thus `j` is **dominated** by `p`: once `p` exists, `j` never needs to be kept as the best candidate in any future window.

This is why popping from the back when `dp[back]>=dp[i]` is safe. When two values are equal, the newer candidate is retained: it **expires later**, so it is at least as good for finding the optimal value. If the problem additionally requires tie-breaking by **earliest index** or lexicographically smallest path, the equality-popping policy must be re-examined.

### 7.3. Why is the front of the deque always the valid minimum?

Indices are added in strictly increasing order. Any indices smaller than `i-k` can only sit at the **front**, so removing from the front evicts all expired elements.

Remaining elements have `dp` increasing from front to back. Every candidate popped at the back was replaced by a **newer and no-larger** candidate. If that replacement was later popped, the dominance relation carries through the chain of replacements. Hence dropping worse candidates never loses the ability to find the window minimum.

The front of the deque is the candidate with the smallest value among all still-valid candidates. Replacing the min in the DP transition with `dp[deque.peekFirst()]` is exact. Combined with the proof of the DP formula, `solve` returns the exact optimal cost.

### Invariants to remember

Immediately before computing `dp[i]`:

1. The deque holds indices in increasing order, all smaller than `i`.
2. After removing expired ones, every index in the deque lies in `[max(0,i-k),i-1]`.
3. The `dp[j]` values of indices in the deque are strictly increasing.
4. Every valid predecessor index no longer in the deque has been dominated by a newer, no-worse index.

These four conditions suffice to guarantee that **the front of the deque is the window minimum**.

## 8. Why is the total time `O(n)`?

Looking at a single iteration, the `while` loop popping from the back may execute many times. If one merely multiplies loop counts, one might mistakenly think the total time is still `O(n²)`. The correct analysis is **amortized analysis**:

- Each index `i` is **pushed onto the deque exactly once**.
- Each index can be removed **at most once**, either from the front due to expiration **or** from the back due to dominance. Once removed, that index is never added back.
- Therefore there are at most `n` insertions and `n` deletions across the entire execution.
- Peeking front/back, checking conditions, and updating `dp[i]` take `O(1)` time each.

The total cost of deque operations is **`O(n)`**, plus `O(n)` for computation and traceback, giving:

\[
\boxed{\text{Time }O(n)}.
\]

In the code, arrays `dp[]` and `parent[]` of length `n` are used for traceback: total space is **`O(n)`**. The deque itself holds indices still relevant to the window, plus the newly added index, so it holds at most **`O(\min(n,k+1))`** elements.

If **only the final value is needed** and candidates can be stored as `(index,value)` pairs, we can avoid storing full `dp[]` or `parent[]`, using **`O(\min(n,k+1))` space** for the deque and a few variables. However, when **path reconstruction** is required, `O(n)` parent information or an equivalent structure must be stored.

| Method | Time | Auxiliary space | Notes |
|---|---|---|---|
| Scan all valid predecessors | `O(nk)`, upper-bounded by `O(n²)` | `O(n)` if storing full `dp` | Easy to understand, good as an oracle |
| Monotonic deque, final min only | `O(n)` | `O(\min(n,k+1))` | Store index–value pairs in deque |
| Monotonic deque with traceback as coded | **`O(n)`** | **`O(n)`** | Stores `dp[]` and `parent[]` |
| Segment tree | `O(n\log n)` typical | `O(n)` | More flexible for certain update/query patterns |
| Min-heap with lazy deletion | `O(n\log n)` typical | Can be `O(n)` | Must discard expired elements on query |

The deque excels when **the window slides by increasing index**, **candidates enter once in order**, and we only need the **min or max of a fixed key**.

## 9. Applicability conditions and limitations

Not every windowed DP recurrence can use a monotonic deque.

### 9.1. Direct applicability

Standard form:

\[
dp[i]=g(i)+\min_{j\in[L_i,R_i]}key(j),
\]

where:

- `key(j)` is **fixed once state `j` is created**, not changing as `i` increases.
- Candidates arrive in increasing index order.
- Left boundary `L_i` only moves **right or stays still**, so expired candidates never return.
- Right boundary `R_i` also advances in forward order, never suddenly jumping backward to reintroduce old candidates.
- `g(i)` does not depend on `j`, so it can be factored out of the min.

In our jumping problem:

```text
g(i) = cost[i]
key(j) = dp[j]
L_i = max(0, i-k)
R_i = i-1
```

The window shifts right by exact 1 position per iteration, making the algorithm simplest.

### 9.2. Algebraic transformation before using a deque

A formula may look complicated yet separate the `i`-dependent and `j`-dependent parts. For example:

\[
dp[i]=base[i]+
\min_{j\in[i-k,i-1]}\bigl(dp[j]+P[i]-P[j]\bigr).
\]

Because `P[i]` does not depend on `j`:

\[
dp[i]=base[i]+P[i]+
\min_{j\in[i-k,i-1]}\bigl(dp[j]-P[j]\bigr).
\]

Then use a deque keyed by **`key(j)=dp[j]-P[j]`**, not by `dp[j]`. This is a vital skill in **DP transition optimization**: rewriting each candidate as a **fixed key upon insertion**.

Similarly, if there is a fixed predecessor surcharge `fee[j]`:

\[
dp[i]=base[i]+\min_j(dp[j]+fee[j]),
\]

maintain the deque by `dp[j]+fee[j]`. Do not take a min deque over `dp[j]` and add `fee[j]` afterward: the relative ordering between candidates can change.

### 9.3. When a monotonic deque is not enough

If a candidate's value depends on the current state in an **inseparable** way:

\[
dp[i]=\min_j\bigl(dp[j]+(i-j)^2\bigr),
\]

the better–worse ordering between two candidates can flip as `i` increases. A candidate judged worse right now might become better later. In that case, popping from the back based solely on `dp[j]` would be wrong. Algebraic transformation and other tools such as **Convex Hull Trick**, **Li Chao Tree**, or methods suited to the problem structure may be needed.

If the transition window can **shift backward** so an expired index becomes valid again, a one-way sliding deque also cannot handle it directly. For min/max queries over arbitrary segments with dynamic updates, a segment tree or another structure is usually more appropriate.

If the problem asks for the **sum** of the window, a min/max deque is not the natural tool; **prefix sums** or an additive sliding window is simpler. For **median**, **k-th smallest**, or other order statistics, different data structures are needed.

## 10. Handling ties, negative values, and unreachable states

### 10.1. Two candidates with equal DP values

In the code:

```java
while (!deque.isEmpty()
        && dp[deque.peekLast()] >= dp[i]) {
    deque.removeLast();
}
```

Using `>=` keeps the **newer candidate** on ties. This is valid for the objective of **optimizing total cost alone**, because the newer candidate is no more expensive and survives longer in future windows.

If a secondary objective is **fewest jumps**, **smallest predecessor index**, or **lexicographically smallest path**, the tie-breaking policy must be reconsidered. One may need to compare key pairs `(cost, secondaryCriterion)` or store extra information. Do **not** assume `>=` deletion optimizes every secondary criterion.

If the condition is changed to `>` (popping only strictly larger candidates), the deque can hold multiple tied candidates; the front of the deque is typically the older candidate. The **min** value remains correct, but the returned path and the number of retained candidates may differ.

### 10.2. Position costs can be negative

An easy misconception: this algorithm **does not require `cost[i]>=0`**. Values `dp[i]` can also be negative or non-monotonic as `i` increases. We only require:

- All transitions go forward from smaller index to larger index, so predecessors are already computed.
- A candidate's key `dp[j]` **does not change after being added**.
- The window slides to the right.

For example, `cost=[5,-2,8,-4,3,1]`, `k=2` has path `0→1→3→5` with total `0`. Do not invoke **Dijkstra** or arguments about nonnegative edge lengths here. This is a DP over index order, **with no cycles**.

### 10.3. Blocked and unreachable states

The main example guarantees every position is reachable when `k>=1` because we can always step forward by one. But in variants with **forbidden positions**, the set of valid candidates can be empty. In that case:

- Do not push **unreachable** states `j` onto the deque.
- After removing expired elements, if the deque is empty, mark `dp[i]` as **unreachable**; never call `peekFirst()` as if a candidate exists.
- Do not add a sentinel `INF` to `cost[i]` without checking; it can produce bogus values or overflow.
- If the current position itself is forbidden, do not create a state there.
- When reconstructing a path, trace back only if the destination is actually reachable.

Do not use `dp[i]=0` to indicate unreachability in minimization if valid path costs can equal `0`. One can use a separate `boolean[] reachable` array or a sentinel with a proven value range.

### 10.4. Indices and expiration timing

At `i`, predecessor index `j` is valid if and only if:

\[
i-k\le j\le i-1.
\]

This interval is **inclusive at both ends** in indices. Therefore:

- Remove indices `j<i-k`.
- Keep `j=i-k`.
- Add `i` **only after** `dp[i]` is computed.
- `k=1` makes the window contain only `i-1`.
- `k>=n` allows considering all earlier states, and the deque remains correct.

If phrasing the problem with a half-open window `[i-k,i)`, it corresponds to predecessors `i-k,\ldots,i-1`. Do not mix `<` and `<=` between the two notations.

## 11. Common implementation bugs

| Bug | Consequence | Fix |
|---|---|---|
| Not removing expired indices | Takes min from states jumping farther than `k` | Pop front while `front < i-k` |
| Popping while `front <= i-k` | Mistakenly deletes jumps of exact length **`k`** | Use strict `<` |
| Pushing `i` before computing `dp[i]` | State `i` can use itself as predecessor | Compute first, push after |
| Storing only `dp` values without indices | Cannot tell when a candidate expires | Store indices or `(index,value)` pairs |
| For min, popping back on `dp[back] <= dp[i]` | Keeps worse candidates and drops better ones | Min: pop while **`dp[back]>=dp[i]`** |
| For max, still using min's condition | Front is no longer the max | Max: pop while **`dp[back]<=dp[i]`** |
| Neglecting tie handling | Returned path may differ from expectation | Decide clearly between `>=` and `>` |
| Using `cost[j]` instead of `dp[j]` as key | Forgets accumulated cost before position `j` | Maintain the **exact key in the transition formula** |
| Using a fixed deque when candidate value depends on `i` | May delete a candidate that becomes better later | Transform the key or pick another structure |
| Seeing `while` inside `for` and concluding `O(n²)` | Overlooks that each index is removed at most once | Amortized `O(n)` analysis |
| Starting with an empty deque at `i=1` | No predecessor for the first state | Push index `0` before the loop |
| Using `int` for large accumulated costs | Can overflow | Use `long`, check bounds/`Math.addExact` |
| Forgetting `parent[]` when path is needed | Have optimal value but cannot reconstruct solution | Record parent when computing `dp[i]` |
| Calling `peekFirst()` when blocked/no predecessors | `NullPointerException` or wrong value | Check empty deque in variants with unreachable states |
| Claiming the code uses `O(k)` space | Wrong because `dp[]` and `parent[]` are stored | Traceback version is **`O(n)`** |
| Using `LinkedList` just for the name "queue" | Unnecessary node allocation overhead | Prefer `ArrayDeque` for double-ended access |
| Mixing closed and half-open interval rules | Off-by-one bug at window boundaries | Explicitly define `[max(0,i-k),i-1]` |

## 12. Testing and verification

A reliable check is keeping a simple **`O(nk)`** version and comparing it against the deque across many small inputs. The `solveQuadratic` method in the main program serves as an oracle for the same transition formula.

### Essential test cases

1. **Single position:** `n=1`, returns `cost[0]`, path `[0]`.
2. **`k=1`:** must visit every position; sum equals sum of the whole array.
3. **`k>=n`:** can jump far, window expands without negative indexing.
4. **Many equal costs:** check optimal value and tie-breaking policy.
5. **Negative costs:** min over `dp` stays valid; never assume nonnegative values.
6. **Window expiring exactly at `i-k`:** catches `<`/`<=` bugs.
7. **A new DP value smaller than many candidates:** the back-popping loop deletes multiple elements in one step while total cost stays linear.
8. **Very large costs:** use `long` and ensure real inputs stay in range. Separately test overflow to see `Math.addExact` throw.
9. **Empty, `null`, or `k=0` input:** exceptions per contract, never meaningless results.
10. **Path validity:** starts at `0`, ends at `n-1`, strictly increasing indices, every jump in `1..k`, sum of chosen position costs equals `Answer.minCost`.

### Small-input generation

We can generate thousands of cost arrays with both negative/positive numbers and random `k` from `1` to `n+3`. On each array:

- Compute `fast=solve(cost,k).minCost()`.
- Compute `slow=solveQuadratic(cost,k)`.
- Assert `fast==slow`.
- Walk the path from the fast result, checking jump bounds and total cost.
- Also test arrays with all equal values to catch tie-breaking bugs.

When results differ, print the full `cost`, `k`, path, and `dp` table to diagnose the bug. The `O(nk)` reference test is fast enough for small `n` and independent of the deque structure, making it effective at catching boundary bugs.

### Brute-force testing for very small n

If `n<=15`, one can also enumerate all increasing index paths from `0` to `n-1` where each step does not exceed `k`, sum the costs, and take the min. Comparing all three results (**brute force, scanning DP, and deque DP**) verifies both the recurrence and the data structure.

However, **testing does not replace proof**: general correctness still rests on the DP recurrence, the candidate-dominance rule, and the deque's index/value invariants.

## 13. Practice exercises

**Exercise 1 — Build the table yourself.** With `cost=[6,4,7,2,3,5,1]`, `k=3`, compute the full `dp[]` and an optimal path.

*Answer:* `dp=[6,10,13,8,11,13,9]`; path `[0,3,6]`, total `9`.

**Exercise 2 — Why pop the front?** At `i=4` in the example above, why cannot we use `dp[0]=6` even though it is the smallest value in `dp[0..3]`?

*Answer:* step `0→4` has length `4` exceeding `k=3`. The window at `i=4` only contains `j=1,2,3`.

**Exercise 3 — Comparison operator.** With `k=3` and `i=6`, is `j=3` valid? If the removal condition were `j<=i-k`, what bug occurs?

*Answer:* `6-3=3` so it is valid. Using `<=` mistakenly deletes predecessor `3`, potentially losing the optimal path.

**Exercise 4 — Dominated candidate.** Suppose `j=2,p=5` and `dp[2]=11`, `dp[5]=7`. Why can `2` be removed when `5` is added in a sliding-window min problem?

*Answer:* `5` is newer, has a lower value, and any future window still containing `2` also contains `5` when the query time is greater than `5`. `2` can never beat `5` again.

**Exercise 5 — Negative data.** With `cost=[5,-2,8,-4,3,1]`, `k=2`, find a minimum-cost path.

*Answer:* `0→1→3→5`, total `5-2-4+1=0`. The deque remains valid despite negative costs.

**Exercise 6 — Switching to max.** If the problem asks for **maximum total reward** instead of minimum cost, how should the back-popping condition change?

*Answer:* keep candidate values in **decreasing** order; pop back while `dp[back]<=dp[i]`, so the front gives the max.

**Exercise 7 — Key transformation.** Given:

\[
dp[i]=base[i]+
\min_{j\in[i-k,i-1]}\bigl(dp[j]+P[i]-P[j]\bigr).
\]

Factor out the `i`-dependent part and identify the key to store in the deque.

*Answer:* `dp[i]=base[i]+P[i]+\min_j(dp[j]-P[j])`; maintain **`key(j)=dp[j]-P[j]`**.

**Exercise 8 — Tied values.** If `dp[old]=dp[new]` with `old<new`, why is keeping the new candidate safe for the **min value**, yet may alter the reconstructed path?

*Answer:* the new candidate expires no earlier and has a value no larger; however, the two indices may lead to different `parent[]` chains even though total optimal cost is identical.

**Exercise 9 — Amortized analysis.** Why can a `while` loop pop many elements in one step while the whole algorithm stays `O(n)`?

*Answer:* each index is added once and can be removed at most once. The total number of additions/removals across the whole program is `O(n)`.

**Exercise 10 — Recognizing unsuitable recurrences.** If the transition is `dp[i]=min_j(dp[j]+(i-j)^2)`, why cannot we by default use a min deque on `dp[j]`?

*Answer:* the quality of `j` also depends on `i` through the `(i-j)^2` term; candidate ordering can change as `i` grows. Separate transformation and proof or a suitable structure is required.

## Summary

**A monotonic queue optimizes DP transitions where each state needs the min or max over a sliding window of candidates in index order.** With:

\[
dp[i]=cost[i]+\min_{\max(0,i-k)\le j<i}dp[j],
\]

we store candidate **indices** in a deque. At each `i`: **evict expired indices at the front**, **read the min**, **compute `dp[i]` and record parent**, **pop worse candidates at the back**, and **append `i`**.

A min window keeps `dp` increasing from front to back; a max window keeps `dp` decreasing. Each index enters once and is removed at most once, so total time is **`O(n)`** instead of `O(nk)` for scanning. When path reconstruction is needed, store `parent[]`; when only the final value is needed, space can be reduced to the window size.

To apply it correctly, check **expiration bound `j<i-k`, candidate key fixed in `j`, min/max direction, tie-breaking policy, unreachable states, and integer overflow**. The deque is the tool optimizing the query; **the DP definition and proof of candidate dominance determine correctness**.
