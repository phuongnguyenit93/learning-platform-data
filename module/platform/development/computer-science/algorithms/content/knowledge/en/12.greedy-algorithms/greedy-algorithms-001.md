# Local Choices and the Global Optimality Requirement

> **Topic:** Computer Science Algorithms → Greedy Algorithms.  
> **Goal:** Distinguish the **best decision at the current moment** from a **globally optimal** solution; understand the conditions that must be proved before using a greedy algorithm (*greedy*), know how to prove correctness using an *exchange argument* or *stays ahead*, recognize counterexamples, and implement several correct applications in Java 17+.

## 1. From Local Decisions to a Global Solution

An **optimization problem** typically has three components:

1. **Feasible solution set:** solutions that satisfy all constraints.
2. **Objective function:** a quantity to maximize or minimize, such as the number of completed jobs, total profit, path cost, or spanning tree weight.
3. **Global optimality requirement:** finding a feasible solution whose objective value is the best among **all** feasible solutions.

A **greedy algorithm** builds a solution step by step. At each step, it chooses an option that **appears best according to a local criterion** and typically **does not backtrack to change** decisions that have already been committed.

For example, to select as many non-overlapping meetings as possible, we can prioritize the meeting that **finishes earliest**. Intuition: a meeting that finishes early leaves more time for subsequent ones. However, **intuition is not a proof**; we must prove that this choice does not lose the ability to achieve the maximum number of meetings.

Key points to remember:

- **Local** refers to a decision based on the state and candidates at the current step.
- **Global** refers to the quality of the **entire complete solution**.
- "Every step is best according to a local criterion" does **not automatically** imply "the entire solution is the best".
- A greedy rule that is correct for **one objective** may be wrong for a similar objective—for example, selecting the most meetings differs from selecting the largest total **value** of meetings.

### 1.1. An Example Showing the Risk of Local Choices

Make change using denominations `{1,3,4}`, needing to form a total of `6` with the **fewest coins**.

Rule "always take the largest coin not exceeding the remaining amount":

```text
Amount: 6
Take 4 → 2 remaining
Take 1 → 1 remaining
Take 1 → 0 remaining

Greedy: 4 + 1 + 1 = 6, uses 3 coins.
```

However, a better solution is:

```text
3 + 3 = 6, uses only 2 coins.
```

Thus, the **local** greedy rule "choose the largest denomination first" produces a **feasible** solution that is **not globally optimal** for this coin system. This is a counterexample, not an implementation bug.

Conversely, in the **fractional knapsack** problem, the rule of picking the item with the **highest value per unit weight** first is optimal, because we are allowed to take a fraction of an item. If we switch to **0/1** knapsack (each item is either taken whole or not taken), the same rule can fail. It is the **specification of feasible solutions** that determines the correctness of greedy.

## 2. Design Pattern of a Greedy Algorithm

A greedy algorithm can be described by the following steps:

1. **Identify the selected state:** prefix of the solution, edge set, total weight, latest finish time.
2. **List candidates:** unused choices that can still be considered.
3. **Determine feasibility:** does adding a candidate violate a constraint?
4. **Define a local priority criterion:** earliest finish, lowest cost, highest value density, smallest distance, etc.
5. **Pick the best candidate by the criterion**, accepting it only if it remains feasible.
6. **Update the state** without modifying already confirmed choices (in basic greedy).
7. **Terminate** when no candidates remain or the requirement is met.

General pseudocode:

```text
greedy(candidates):
    solution = initial state
    sort/prioritize candidates if needed

    for candidate in priority order:
        if candidate can be added without breaking constraints:
            add candidate to solution
            update state

    return solution
```

This snippet is **not yet** an optimal algorithm for every problem: it is only an **implementation template**. A wrong priority criterion can yield a very poor result even when all add/reject operations are correct.

### 2.1. Three Mandatory Questions

Before trusting a greedy rule, ask:

- **Feasibility:** does every accepted step preserve the constraints?
- **Greedy-choice property:** is there guaranteed to **exist** an optimal solution containing the greedy choice at the current step?
- **Optimal substructure:** after fixing that right choice, can the remainder be solved optimally as **a subproblem of the same kind**?

The latter two properties are **proof obligations**, not labels that can be attached freely. Proving optimal substructure **alone** is not enough to conclude greedy is correct: many problems have DP and optimal substructure yet still cannot be solved by making local choices without considering the future.

### 2.2. What Must Be Proved?

A complete greedy solution generally requires:

1. **Feasibility:** every output set/sequence of decisions obeys the problem statement.
2. **Termination:** the algorithm finishes in a finite number of steps.
3. **Optimality:** the output objective value equals the global optimum.
4. **Complexity:** accounts for sorting/heap/search steps, not just the selection loop.
5. **Tie-breaking:** when two candidates are "equally good," does choosing one over the other affect the proof or output?

An implementation producing the right answer on many small examples still **does not replace** a proof for all valid inputs.

## 3. Scheduling the Maximum Number of Activities

Given `n` activities, activity `i` has start time `start_i` and finish time `end_i` with `start_i < end_i`.

Using the **half-open** convention `[start_i,end_i)`:

- Two activities `A=[1,4)` and `B=[4,7)` **do not conflict** because A finishes right when B starts.
- Two activities `A=[1,4)` and `B=[3,6)` **conflict** because they share a common time interval.
- Each activity has **unit** value: the goal is to **select the maximum number of activities**, not to maximize total money.

**Correct greedy rule:** among the activities available to pick next, prioritize the activity that **finishes earliest**.

Simple implementation: sort all activities by `end` ascending, then scan left to right and accept any activity with `start >= lastEnd` (the finish time of the most recently selected activity).

### 3.1. Why Not Prioritize Earliest Start or Shortest Duration?

Example:

```text
A = [1,10)
B = [2,3)
C = [3,4)
D = [4,5)
```

- Pick **earliest start**: takes A, cannot take B/C/D → **1** activity.
- Pick **earliest finish**: takes B, C, D → **3** activities.

Choosing the "shortest interval" also **has no general guarantee** because a short activity may sit in the middle and block two activities on either side. Example:

```text
L = [0,3)     duration 3
M = [2,4)     duration 2
R = [3,6)     duration 3
```

Picking M because it is shortest gives 1 activity; picking L then R gives 2 activities. Smallest length does not mean **most favorable finish point**.

### 3.2. Step-by-Step Trace

Using the list:

```text
A [1,4)    B [3,5)    C [0,6)    D [5,7)
E [3,9)    F [5,9)    G [6,10)   H [8,11)
I [8,12)   J [2,14)   K [12,16)
```

When sorted by finish time ascending and scanned:

| Candidate | Finish time | Decision | Last finish time |
|---|---:|---|---:|
| A `[1,4)` | 4 | Select | 4 |
| B `[3,5)` | 5 | Reject, `3<4` | 4 |
| C `[0,6)` | 6 | Reject, `0<4` | 4 |
| D `[5,7)` | 7 | Select, `5>=4` | 7 |
| E `[3,9)` | 9 | Reject | 7 |
| F `[5,9)` | 9 | Reject | 7 |
| G `[6,10)` | 10 | Reject | 7 |
| H `[8,11)` | 11 | Select | 11 |
| I `[8,12)` | 12 | Reject | 11 |
| J `[2,14)` | 14 | Reject | 11 |
| K `[12,16)` | 16 | Select | 16 |

The result A, D, H, K has **4** non-overlapping activities.

Note: for activities with the same finish time, a secondary criterion can enforce a deterministic order, such as ascending `start` then ID. When every activity has `start < end` and ties on `end`, picking any earliest-finishing activity in the tied group still holds under the exchange proof; if the problem has extra side conditions, they must be re-examined.

## 4. Java 17: Activity Selection by Earliest Finish Time

Save as **ActivitySelectionGreedy.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class ActivitySelectionGreedy {
    record Activity(String id, int start, int end) {
        @Override
        public String toString() {
            return id + "[" + start + "," + end + ")";
        }
    }

    static List<Activity> select(Activity[] input) {
        Objects.requireNonNull(input, "input");
        Activity[] sorted = input.clone(); // Do not mutate the source array.

        for (Activity a : sorted) {
            Objects.requireNonNull(a, "activity");
            if (a.start() >= a.end()) {
                throw new IllegalArgumentException("Require start < end");
            }
        }

        Arrays.sort(sorted,
                Comparator.comparingInt(Activity::end)
                          .thenComparingInt(Activity::start)
                          .thenComparing(Activity::id));

        List<Activity> result = new ArrayList<>();
        long lastEnd = Long.MIN_VALUE;

        for (Activity a : sorted) {
            if (a.start() >= lastEnd) {
                result.add(a);
                lastEnd = a.end();
            }
        }
        return result;
    }

    public static void main(String[] args) {
        Activity[] activities = {
            new Activity("A", 1, 4),
            new Activity("B", 3, 5),
            new Activity("C", 0, 6),
            new Activity("D", 5, 7),
            new Activity("E", 3, 9),
            new Activity("F", 5, 9),
            new Activity("G", 6, 10),
            new Activity("H", 8, 11),
            new Activity("I", 8, 12),
            new Activity("J", 2, 14),
            new Activity("K", 12, 16)
        };

        List<Activity> chosen = select(activities);
        System.out.println("Chosen: " + chosen);
        System.out.println("Count: " + chosen.size());
        System.out.println("Empty: " + select(new Activity[0]));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ActivitySelectionGreedy.java
java ActivitySelectionGreedy
```

Stdout:

```text
Chosen: [A[1,4), D[5,7), H[8,11), K[12,16)]
Count: 4
Empty: []
```

**Technical explanation:**

- `Arrays.sort` sorts a copy by `end` ascending, then by `start`, then by ID so the result is deterministic.
- `lastEnd` uses `long` initialized to `Long.MIN_VALUE`, so even a valid activity starting at `Integer.MIN_VALUE` is considered properly. Using `int lastEnd=0` would **wrongly reject** activities with negative times.
- The condition `start>=lastEnd` corresponds to half-open intervals; if the problem uses closed intervals where endpoints cannot touch, the condition may need to become `start>lastEnd`.
- `Activity` is a Java 17 `record` so fields are accessed via `a.start()`, `a.end()`; `id` in the example is assumed non-`null`, though a stricter API can validate the ID too.
- The method does not mutate the source data and returns a `List<Activity>` containing the **selected records**, not just the count.

**Complexity:** copying the array `O(n)`, sorting by `end` `O(n log n)`, selection scan `O(n)`, so total time is **`O(n log n)`**, and extra memory beyond input is `O(n)` for the copy and result list. If the input is **already sorted by `end`** and direct scanning is allowed, the selection step takes only `O(n)` time and can keep working memory `O(1)` excluding output storage.

## 5. Proving Optimality via the Exchange Argument

Consider the problem of selecting the **maximum number of non-conflicting activities** on half-open intervals. Let `g` be the activity with the **earliest finish time** among valid activities at the current step.

We prove: **there exists an optimal solution containing `g`**.

1. Take any optimal solution `OPT`, consisting of activities ordered by start or finish time.
2. Let `o` be the first activity in `OPT` (the earliest-finishing activity of that solution).
3. Since `g` finishes earliest among all candidates, `end(g) <= end(o)`.
4. Replace `o` with `g`: every subsequent activity in `OPT` starts **no earlier than** `end(o)` (due to non-overlap), so it also starts no earlier than `end(g)`. Hence they still do not conflict with `g`.
5. The number of activities remains equal to the original count. Therefore, the exchanged solution is still optimal and contains `g`.

Once `g` is selected, the remaining problem is to select the maximum number of activities among those with `start >= end(g)` — **a smaller subproblem with the same structure**. Applying the exchange argument repeatedly to the remaining steps, by induction, the entire schedule built by greedy is optimal.

**Two distinct parts of the proof:**

- **Greedy-choice property:** there is an optimal solution that **can start with** `g`.
- **Optimal substructure:** once `g` is fixed, the overall optimum equals `1 +` the optimum of the remaining non-conflicting activities.

The invariant "selected activities do not intersect" only proves **feasibility**, not **optimality**. The step replacing `o` with `g` is what ensures no optimal solution is lost.

### 5.1. Proof by "Stays Ahead"

An equivalent approach: let `g_1,g_2,...` be the sequence of activities chosen by greedy, and `o_1,o_2,...` be the activities of any other feasible solution in chronological order.

Prove by induction that for every `j` where both sequences have a `j`-th activity:

`end(g_j) <= end(o_j)`.

- `j=1`: greedy chooses the activity that finishes earliest.
- Step `j`: if `end(g_(j-1)) <= end(o_(j-1))`, activity `o_j` starts after `end(o_(j-1))` and is therefore **also feasible** after `g_(j-1)`. Greedy chooses the feasible activity that finishes earliest, so `end(g_j) <= end(o_j)`.

If another schedule were longer than the greedy schedule, after greedy's `k`-th activity there would still be a `(k+1)`-th activity in the other schedule. Since greedy finishes no later than the `k`-th activity in the other schedule, that next activity would still be feasible for greedy — contradicting that greedy stopped. Thus greedy achieves the maximum count.

Both proof styles are useful: **exchange** proves an optimal solution exists containing the choice; **stays ahead** proves greedy loses no state advantage for future steps.

## 6. When Changing the Objective, the Same Greedy Rule Can Fail

Now suppose each activity has a **weight/profit** `weight_i`, and the goal is to maximize the **total weight**, not the number of activities.

Example:

```text
A = [0,2), weight=2
B = [2,4), weight=2
C = [0,4), weight=10
```

- Picking earliest finish takes A then B → total weight `2+2=4`.
- The optimal solution by weight picks C → total weight `10`.

The maximum-count activity selection algorithm does not solve **weighted interval scheduling**. The weighted version typically uses **dynamic programming** after sorting by finish time:

`dp[i] = max(dp[i-1], weight[i] + dp[p(i)])`

where `p(i)` is the largest-indexed activity finishing no later than the start of activity `i` (among activities before `i`). Both taking and skipping activity `i` are considered, avoiding wrong local choices.

**A problem having "optimal substructure" does not make greedy automatically correct:** both the weighted and unweighted versions decompose into subproblems, yet the weighted version lacks the greedy-choice property under the earliest-finish criterion.

### 6.1. Greedy Fails in Coin Change with Arbitrary Denominations

Coin system `{1,3,4}`, target amount `6`: picking largest first gives `[4,1,1]` (3 coins), while the optimum is `[3,3]` (2 coins).

For **certain canonical coin systems**, picking the largest denomination first can be correct; however, one must never take an example on one coin system and generalize to **all** coin systems.

Crucially: the "take the largest coin" rule guarantees **feasibility** when a `1`-coin exists, but does not guarantee the **fewest coins**.

## 7. Java 17: Coin Change Counterexample and Dynamic Programming Comparison

Save as **GreedyCoinCounterexample.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class GreedyCoinCounterexample {
    // Preconditions: coins descending, positive; includes denomination 1.
    static List<Integer> greedy(int[] coins, int amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        List<Integer> chosen = new ArrayList<>();
        int remaining = amount;

        for (int coin : coins) {
            if (coin <= 0) {
                throw new IllegalArgumentException("Coin must be positive");
            }
            while (coin <= remaining) {
                chosen.add(coin);
                remaining -= coin;
            }
        }
        if (remaining != 0) {
            throw new IllegalArgumentException("Amount not representable");
        }
        return chosen;
    }

    // Finds minimum number of coins when each denomination can be used unlimited times.
    static int minCoinsDp(int[] coins, int amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        final int INF = amount + 1; // Small amount example, avoids int overflow.
        int[] dp = new int[amount + 1];
        Arrays.fill(dp, INF);
        dp[0] = 0;

        for (int total = 1; total <= amount; total++) {
            for (int coin : coins) {
                if (coin > 0 && coin <= total && dp[total - coin] < INF) {
                    dp[total] = Math.min(dp[total], dp[total - coin] + 1);
                }
            }
        }
        return dp[amount] == INF ? -1 : dp[amount];
    }

    public static void main(String[] args) {
        int[] coins = {4, 3, 1};
        int amount = 6;

        List<Integer> greedyChoice = greedy(coins, amount);
        System.out.println("Greedy coins: " + greedyChoice);
        System.out.println("Greedy count: " + greedyChoice.size());
        System.out.println("DP optimum count: " + minCoinsDp(coins, amount));
    }
}
```

Run:

```bash
javac -encoding UTF-8 GreedyCoinCounterexample.java
java GreedyCoinCounterexample
```

Stdout:

```text
Greedy coins: [4, 1, 1]
Greedy count: 3
DP optimum count: 2
```

The DP version computes `dp[total]` by trying **every valid choice of the last coin**; for total `6`, choosing 3 then 3 gives a minimum coin count of 2.

**Analysis:** greedy scans denominations and may loop to append each coin to output, so its cost depends on the number of coins emitted; DP takes `O(amount × numberOfDenominations)` time and `O(amount)` memory. This is **pseudo-polynomial** complexity in the numeric value of `amount`, not in the number of binary digits of `amount`.

**Example limitations:** `INF=amount+1` and an array of length `amount+1` are only suitable when `amount` is small enough not to overflow `int` or allocation limits; the program uses `amount=6`. A general API needs range checks before allocation, validation that all denominations are positive, and a defined policy when an amount cannot be represented.

## 8. Fractional Knapsack: When Greedy by Ratio Is Correct

Given items `i` with:

- Value `v_i >= 0`.
- Weight `w_i > 0`.
- Knapsack capacity `W >= 0`.
- Ability to take an **arbitrary fraction** of each item: `0 <= x_i <= 1`.

Objective to maximize:

`Σ v_i x_i`, subject to `Σ w_i x_i <= W`.

**Greedy rule:** sort items by **value density** `v_i/w_i` from highest to lowest. Take all of the highest-density items first, and if remaining capacity is less than the weight of the next item, **take just enough of a fraction**.

Example:

```text
Item A: value=60,  weight=10 → density 6
Item B: value=100, weight=20 → density 5
Item C: value=120, weight=30 → density 4
Capacity W=50
```

Selection:

```text
Take all of A: 10 weight, value 60
Take all of B: 20 weight, value 100
20 capacity left, take 20/30 of C: value 80
Total: 50 weight, value 240
```

The optimality proof relies on **weight-based exchange**. Suppose a feasible solution uses a positive amount of weight from a lower-density item `d_low`, while it is still possible to take more weight from a higher-density item `d_high>d_low`. Shifting `δ` units of weight from the lower-density item to the higher-density item (choosing `δ` small enough not to exceed bounds) keeps total weight unchanged while increasing value by:

`δ (d_high - d_low) > 0`.

Thus no optimal solution needs to hold weight in a lower-density item while a higher-density item is not yet taken to its maximum. Repeating this exchange yields an optimal solution following descending density order—which is precisely the greedy result.

**Decisive condition:** items can be **continuously divided**. If only `0` or `1` whole item can be taken, shifting `δ` is no longer valid and the proof collapses.

### 8.1. Java 17: Runnable Fractional Knapsack

Save as **FractionalKnapsackGreedy.java**:

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;

public class FractionalKnapsackGreedy {
    record Item(String id, int value, int weight) {}

    static double solve(Item[] items, int capacity) {
        Objects.requireNonNull(items, "items");
        if (capacity < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }

        Item[] sorted = items.clone();
        for (Item item : sorted) {
            Objects.requireNonNull(item, "item");
            if (item.weight() <= 0 || item.value() < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }

        Arrays.sort(sorted, (a, b) -> {
            double da = (double) a.value() / a.weight();
            double db = (double) b.value() / b.weight();
            int byDensity = Double.compare(db, da);
            return byDensity != 0 ? byDensity : a.id().compareTo(b.id());
        });

        double remaining = capacity;
        double totalValue = 0.0;

        for (Item item : sorted) {
            if (remaining <= 0.0) {
                break;
            }

            double usedWeight = Math.min(remaining, item.weight());
            totalValue += usedWeight * item.value() / item.weight();
            remaining -= usedWeight;

            System.out.printf(Locale.US, "Take %s: %.1f / %d%n",
                    item.id(), usedWeight, item.weight());
        }
        return totalValue;
    }

    public static void main(String[] args) {
        Item[] items = {
            new Item("A", 60, 10),
            new Item("B", 100, 20),
            new Item("C", 120, 30)
        };
        double optimum = solve(items, 50);
        System.out.printf(Locale.US, "Total value: %.1f%n", optimum);
    }
}
```

Run:

```bash
javac -encoding UTF-8 FractionalKnapsackGreedy.java
java FractionalKnapsackGreedy
```

Stdout:

```text
Take A: 10.0 / 10
Take B: 20.0 / 20
Take C: 20.0 / 30
Total value: 240.0
```

**Cost:** copying/sorting `n` items by density takes `O(n log n)`, scanning to pick items takes `O(n)`, and memory for the copy is `O(n)` plus library sort overhead. When input is already sorted by density, the selection step itself is `O(n)`.

**Technical and modeling notes:**

- Density is computed using `double` division, not integer division; the example is valid for non-negative `int` value and positive weight. For numerical data requiring exact precision, ratios should be compared using **overflow-free** cross-multiplication with an appropriate big-integer type; `double` can tie very close ratios due to rounding.
- In the demonstration record, `id` is assumed non-`null`. The condition `value>=0` avoids negative-value items; leaving capacity unused remains valid when useful items run out.
- `System.out.printf(Locale.US,...)` ensures a `.` decimal separator in stdout as shown in the example, regardless of the machine's locale.
- Input data is not modified because the algorithm sorts an array copy. For items with equal density, swapping two items does not change the total value under the fractional weight and constraint model above.

### 8.2. Same Data Fails in the 0/1 Problem

If each item must be taken **whole or not at all** with `W=50`:

- Picking highest density: A weight 10, B weight 20, leaving 20 so **cannot take C** weight 30 → total value `60+100=160`.
- Better option: B+C has weight `20+30=50`, value `100+120=220`.

This is a counterexample to applying the density rule directly to **0/1 knapsack**. The 0/1 problem typically uses dynamic programming, meet-in-the-middle, branch-and-bound, or other algorithms depending on constraint bounds.

**Do not confuse:** "greedy taking highest-value item first" is not proved correct for 0/1 either; changing the priority criterion does not automatically create the greedy-choice property.

## 9. Minimum Spanning Tree: Greedy via the Cut Property

On a **connected** undirected edge-weighted graph, a **minimum spanning tree** (*MST*) is a set of `V-1` edges connecting all `V` vertices, forming no cycles, with minimum total weight.

**Kruskal's** algorithm is a correct greedy example:

1. Sort all edges in **ascending** order of weight.
2. Iterate in order; if an edge connects **two different connected components** in the selected edge set, **add** it.
3. If adding it creates a cycle, **skip** it.
4. Stop once `V-1` edges have been chosen (assuming a connected graph).

**Why is optimality guaranteed?** By the **cut property**: for any cut crossed by no already-selected edges, a lightest edge crossing the cut is a **safe** choice, meaning there exists an MST containing the selected edges plus this new edge. In Kruskal's algorithm, when a lightest remaining edge connects two different components, this property or an exchange argument guarantees that adding it does not eliminate all optimal MSTs.

### 9.1. Exchange Proof Idea for Kruskal

Suppose `F` is the set of edges selected so far and there **exists** an MST `M` containing `F`. Pick the next smallest edge `e=(u,v)` whose endpoints lie in **two different components** of `F`.

- If `e` is already in `M`, the choice is safe.
- If `e` is not in `M`, adding `e` to tree `M` creates **a cycle**. On that cycle there is at least one edge `f` crossing the cut separating `F`'s component containing `u` from the remaining vertices.
- Since `e` is the lightest edge available connecting two components at this point, `w(e)<=w(f)` (the endpoints of `f` lie in different components of `F`).
- Replacing `f` with `e` keeps the graph a spanning tree, does not increase total weight, and still contains all edges in `F` because `f` crosses between components of `F` and thus cannot belong to `F`.
- The result is an MST containing `F ∪ {e}`. The invariant "there is an MST containing all edges selected by greedy" continues to hold.

When `F` has `V-1` edges, it is already a spanning tree; the invariant implies it is an MST. The conclusion holds even with **duplicate** or **negative** weights, provided the graph and algorithm assumptions are met.

**Important:** "just taking the cheapest edge" **without checking cycles** can produce an invalid edge set. Kruskal picks the cheapest edge that is **safe with respect to the forest being built**, not merely an edge with small weight.

### 9.2. Java 17: Kruskal Using Disjoint Set Union

Save as **KruskalGreedyDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class KruskalGreedyDemo {
    record Edge(int u, int v, int weight) {
        @Override
        public String toString() {
            return u + "-" + v + "(" + weight + ")";
        }
    }

    static final class DSU {
        private final int[] parent;
        private final int[] rank;

        DSU(int n) {
            parent = new int[n];
            rank = new int[n];
            for (int i = 0; i < n; i++) {
                parent[i] = i;
            }
        }

        int find(int x) {
            if (parent[x] != x) {
                parent[x] = find(parent[x]);
            }
            return parent[x];
        }

        boolean union(int a, int b) {
            int ra = find(a), rb = find(b);
            if (ra == rb) {
                return false; // Adding this edge would create a cycle.
            }
            if (rank[ra] < rank[rb]) {
                parent[ra] = rb;
            } else if (rank[ra] > rank[rb]) {
                parent[rb] = ra;
            } else {
                parent[rb] = ra;
                rank[ra]++;
            }
            return true;
        }
    }

    static List<Edge> minimumSpanningTree(int vertices, List<Edge> edges) {
        if (vertices < 1) {
            throw new IllegalArgumentException("Require at least one vertex");
        }

        List<Edge> sorted = new ArrayList<>(edges);
        sorted.sort(Comparator.comparingInt(Edge::weight)
                .thenComparingInt(Edge::u)
                .thenComparingInt(Edge::v));

        DSU dsu = new DSU(vertices);
        List<Edge> chosen = new ArrayList<>();

        for (Edge edge : sorted) {
            if (edge.u() < 0 || edge.u() >= vertices
                    || edge.v() < 0 || edge.v() >= vertices) {
                throw new IllegalArgumentException("Invalid endpoint");
            }
            if (dsu.union(edge.u(), edge.v())) {
                chosen.add(edge);
                if (chosen.size() == vertices - 1) {
                    break;
                }
            }
        }

        if (chosen.size() != vertices - 1) {
            throw new IllegalArgumentException("Disconnected graph");
        }
        return chosen;
    }

    public static void main(String[] args) {
        List<Edge> edges = Arrays.asList(
            new Edge(0, 1, 1),
            new Edge(1, 2, 2),
            new Edge(2, 3, 3),
            new Edge(0, 3, 4),
            new Edge(0, 2, 5)
        );

        List<Edge> mst = minimumSpanningTree(4, edges);
        long weight = 0L;
        for (Edge edge : mst) {
            weight += edge.weight();
        }

        System.out.println("MST edges: " + mst);
        System.out.println("MST weight: " + weight);
    }
}
```

Run:

```bash
javac -encoding UTF-8 KruskalGreedyDemo.java
java KruskalGreedyDemo
```

Stdout:

```text
MST edges: [0-1(1), 1-2(2), 2-3(3)]
MST weight: 6
```

**Complexity:** with `V` vertices and `E` edges, sorting edges takes `O(E log E)`, DSU with path compression and union-by-rank handles operations in near-constant amortized time denoted `O(E α(V))`, so the overall algorithm is commonly stated as **`O(E log E)`** time. Extra memory beyond input is `O(E+V)` because the code copies the edge list, holds the selected list, and allocates DSU arrays.

If the graph is **disconnected**, the code throws an exception; if the goal is a **minimum spanning forest** on an arbitrary graph, the output contract must be changed and the requirement of exactly `V-1` edges removed.

## 10. Shortest Paths: Dijkstra and the Limits of Greedy

Dijkstra is another greedy example: at each step, select the **unsettled** vertex with the smallest tentative distance from the source and **settle** its distance.

For graphs with **non-negative edge weights**, when vertex `u` has the smallest tentative distance, there cannot be a path going through unsettled vertices and returning to create a **smaller** distance for `u`: an extra detour across non-negative edges cannot decrease the total length below the minimum tentative distance under consideration. This is the intuition behind the invariant "distances of settled vertices are optimal."

**Why do non-negative weights matter?** Consider the directed edges:

```text
S → B:  2
S → C:  5
C → B: -10
```

- From S, the tentative distance to B is `2`, and to C is `5`.
- Standard Dijkstra will **settle B before C** because `2<5`.
- Yet the path S→C→B has total `5 + (-10) = -5`, which is **shorter than 2**.

Thus the safety reasoning when settling B **no longer holds**. Algorithms handling negative edges require different conditions and methods, such as Bellman–Ford when there is no reachable negative cycle causing negative infinity.

**Do not overgeneralize:** some priority-queue implementations may re-insert vertices or avoid marking vertices settled in the standard Dijkstra manner; that does not make Dijkstra's theorem true for negative edges. The algorithm, settling policy, and preconditions must be stated precisely.

In MST, negative edges cause no issue for Kruskal, whereas in shortest paths, negative edges break Dijkstra's label-settling proof. **Different greedy algorithms have different correctness conditions.**

## 11. Greedy Proof Frameworks: Exchange, Stays Ahead, and Feasible Structure

### 11.1. Exchange Argument

Used when any optimal solution can be transformed into an **equally good** optimal solution containing the greedy decision.

Template:

1. Pick an optimal solution `OPT`.
2. Identify greedy's first choice `g`.
3. If `OPT` already contains `g`, done.
4. Otherwise, find an element `o` in `OPT` that can be replaced by `g`.
5. Prove the post-replacement solution **remains feasible**.
6. Prove the objective value is **no worse**.
7. Conclude there is an optimal solution containing `g`, then analyze the remaining subproblem.

**Never skip the feasibility step**: a choice with a better score that breaks constraints renders the exchange meaningless.

### 11.2. "Stays Ahead" Under a Measure

Used when there is a **state measure** such that after every `j` decisions, greedy is no worse off than another solution.

Activity scheduling example: after `j` activities, greedy's last finish time is **no later than** the `j`-th finish time of any feasible schedule with at least `j` activities. That ensures any next step the other schedule can take also remains feasible for greedy.

**Do not pick an arbitrary measure:** "staying ahead" must directly relate to the ability to extend into a solution or the global objective.

### 11.3. Matroid-like Structure

In some problems, feasible subsets satisfy the **hereditary** (removing elements keeps feasibility) and **exchange** properties of a matroid. Then, with appropriate weights, scanning elements by weight and adding while independent yields an optimal solution by the matroid greedy theorem.

For example, **acyclic edge sets** in a graph form a graphic matroid independence system; this structural perspective explains Kruskal. However, not every selection constraint forms a matroid. Non-overlapping interval schedules in general cannot simply be sorted by **weight** and selected because they lack the required exchange property, as seen in the weighted scheduling counterexample.

Matroid theory is not required to solve basic problems, but knowing there are **theorems about feasible structure** helps avoid the misconception that "greedy works purely by intuition."

### 11.4. Proving Feasibility Invariants and Optimality Are Two Separate Tasks

An invariant like:

> "Each time an edge is added, no cycle is created."

only proves the current forest is valid. To conclude MST, the cut/exchange property is still needed. Likewise, "selected activities do not overlap" says nothing about whether **the maximum number** has been chosen.

**Verification pattern:** split the write-up into two columns: on the left, **why the result is valid**; on the right, **why no better result can exist**.

## 12. When Greedy Is Right for Local Selection but Not Other Output Requirements

Even when greedy optimizes an **objective value**, check specific output requirements:

- **Maximum activity count:** earliest-finish returns an optimal schedule, but not necessarily **the unique optimal schedule**.
- **Minimum spanning tree:** graphs with equal weights can have **multiple MSTs** of the same total weight; tie-breaking order can change the edge set without changing the optimal weight.
- **Fractional knapsack:** if multiple items share the same density, different allocations of item fractions can yield the same total value.
- **Coin change:** if the **list of coins** is required rather than just the count, DP needs reconstruction info; `dp[amount]` alone stores only the optimal value.
- **Shortest path:** multiple paths may share the same length; problems requiring the fewest edges on ties need a secondary criterion or explicit lexicographic optimization.

The problem specification must clarify whether it requires **any optimal solution**, a **deterministic solution by tie-breaker**, or **enumerating all optimal solutions**. The three requirements can have very different costs.

## 13. Greedy vs. Dynamic Programming: Practical Differences

| Aspect | Greedy | Dynamic Programming (DP) |
|---|---|---|
| Decision making | Picks one local decision and continues | Evaluates/compares multiple decisions across states |
| Condition for optimality | Needs greedy-choice property and sound proof | Needs accurate state/transition and substructure |
| Ability to backtrack | Typically does not revise committed decisions | Optimal values are stored and compared across branches |
| Resources | Can be very compact, often sort + scan/heap | Depends on number of states and transitions |
| Typical examples | Unweighted scheduling, fractional knapsack, MST | Arbitrary coin change, weighted scheduling, 0/1 knapsack |

Be careful: DP is not "automatically right" if the state or transition is chosen wrongly; greedy can also use auxiliary structures, heaps, DSU, and sorting and still be greedy because **how decisions are locked in** is local.

### 13.1. When Should You Try Greedy First?

Greedy is worth trying when:

- A decision reduces the remaining problem without **harming optimal quality**, provable via exchange.
- Feasible choices have structure akin to activity selection, safe forest edge selection, or continuous value-ratio selection.
- Inputs are large, an `O(n log n)` or post-sort `O(n)` algorithm is desired, and the selection criterion can be proved right.

However, if **no proof can be found**, try hard to construct a **small counterexample** before deploying or submitting a conclusion. A greedy rule with a counterexample is only a heuristic, unless an approximate solution is acceptable.

### 13.2. Approximation Greedy vs. Optimal Greedy

Some hard problems have no greedy algorithm that is always optimal, yet a greedy rule still has an **approximation guarantee**. For instance, certain versions of *set cover* use the strategy of picking the set covering the most uncovered elements per unit cost to achieve a logarithmic approximation guarantee in the universe size.

In such cases, state explicitly: the algorithm is **feasible** and has a **proved approximation ratio**, **not** an exact optimal solution. Never call an arbitrary heuristic "optimal" just because it looks good on a few test suites.

## 14. Complexity of Greedy Problems in This Lesson

| Problem | Rule | Typical cost | Typical extra memory |
|---|---|---|---|
| Max activity selection | Earliest finish, then scan | `O(n log n)` from sort; `O(n)` if input is already sorted by end | `O(n)` when copying data and storing output |
| Fractional knapsack | Descending value density | `O(n log n)` from sort | `O(n)` when copying order |
| Kruskal MST | Lightest edge not forming cycle | `O(E log E + E α(V))` | `O(E+V)` in the sample code |
| Dijkstra with binary heap | Settle vertex with smallest label | Typically `O((V+E) log V)` with proper heap implementation | Typically `O(V+E)` including graph/heap structures |
| Greedy coin change | Largest coin first | Depends on number of denominations and coins emitted | Depends on number of output coins |
| DP coin change by amount | Try every denomination at each sum | `O(amount × m)` with `m` denominations | `O(amount)` |

This table shows algorithmic bounds/characteristics under appropriate implementations and assumptions, **not** guarantees for every library coding style. For Dijkstra, there are multiple priority-queue variants and duplicate-entry approaches; when pushing multiple copies into a heap without `decrease-key`, a safe bound often accounts for push/pop counts and actual heap size, such as `O((V+E) log(V+E))`. Specify the exact version when giving a tight analysis.

In Java, `Arrays.sort` and `Comparator` process records differently from primitive integers; with a consistent comparator on small or large data, the examples here use an asymptotic **`O(n log n)`** sort. Avoid evaluating the whole algorithm based solely on the candidate-selection `for` loop while omitting sort cost.

## 15. Testing Greedy with Counterexamples and Oracles

Testing does not replace proof, but it is extremely effective for **refuting** a flawed greedy criterion.

### 15.1. Exhaustive Enumeration on Small Inputs

For small `n` activities (`n<=20` for demonstration), one can inspect all `2^n` subsets, discard conflicting subsets, and find the maximum cardinality. Compare greedy's output against a **brute-force oracle** on many small datasets.

- If a dataset is found where greedy performs worse than the oracle, the criterion is **wrong**.
- If none is found, you only have **testing evidence**, not a proof for all inputs.
- Generated data must satisfy the contract: activities have `start<end`, clear overlap rules, and proper handling of ties and bounds.

Similarly, for small coin systems and small amounts, use DP to cross-check greedy's coin count; for small 0/1 knapsack, enumerate subsets to find density-selection counterexamples.

### 15.2. Targeted Counterexample Design

Input patterns worth testing:

1. **Local choice consuming large resources:** a long activity starting early blocks multiple short activities.
2. **Multiple items with tied scores:** check whether tie-breaking alters achieving an optimal solution.
3. **High-ratio item with large weight:** in 0/1 knapsack, it can block a better combination.
4. **Non-canonical coin denominations:** largest coin first can cost more coins.
5. **Boundary values:** empty array, single element, negative numbers where allowed or disallowed, capacity 0.
6. **Slight constraint changes:** adding weights, forbidding splitting, negative edges, closed intervals instead of half-open; one change can break an old proof.

### 15.3. Checking Three Result Layers

For any greedy solution, verify:

- **Feasibility:** no constraint violations (no overlapping activities, no exceeded capacity, no cycles).
- **Value:** total activity count, total profit, total MST weight, or distance meets the target.
- **Optimality:** given a small oracle or proof, greedy's value is no worse than any feasible solution.

For instance, a valid activity schedule with 4 meetings can only be called **optimal** once there is a proof that 5 valid meetings cannot be chosen; the number 4 alone is insufficient.

## 16. Common Pitfalls When Reasoning About Greedy

### 16.1. "Just Pick Largest or Smallest" Without Knowing the Right Criterion

Picking the largest element may fit one objective and fail another. For instance, coin change `{1,3,4}` for amount 6 immediately proves picking the largest denomination does not always minimize coin count.

### 16.2. Proving Only Feasibility

A non-overlapping schedule is not necessarily one with the **most activities**; an acyclic forest does not necessarily have the **minimum weight**. Optimality must be proved, typically via exchange or an optimality invariant.

### 16.3. Using "Optimal Substructure" as the Sole Proof

0/1 knapsack and weighted interval scheduling admit DP over subproblems yet simple greedy fails. You must prove that **greedy's specific choice** can belong to an optimal solution.

### 16.4. Exchanges That Break Feasibility

Replacing one activity with another must ensure no conflict with remaining activities. Replacing an edge in an MST must keep the tree connected and acyclic. Skipping this step invalidates the exchange argument.

### 16.5. Changing Assumptions While Keeping the Old Proof

Fractional knapsack greedy relies on shifting **a fraction of weight**. In 0/1 knapsack, shifting arbitrary `δ` is disallowed. Dijkstra relies on non-negative edges; negative edges can create cheaper paths after a vertex is settled.

### 16.6. Confusing Maximizing Count with Maximizing Total Value

Picking activities by earliest `end` solves the **unweighted** problem. Adding `weight_i` while keeping the same code can return a schedule with far less profit than optimal.

### 16.7. Leaving Interval Boundaries Ambiguous

With `[start,end)`, the continuation condition is `next.start>=previous.end`. If the problem specifies that touching endpoints still conflict, the condition must change. Different overlap rules change the feasible set.

### 16.8. Omitting Sort/Heap/DSU Costs

A greedy algorithm may scan only once after sorting, yet the sort step is still `O(n log n)`. Kruskal also uses DSU to check edge safety; one cannot report only the cost of iterating over `E` edges.

### 16.9. Integer Subtraction Overflow in Comparators

Do not write `(a,b)->a.end()-b.end()` for arbitrary `int` values; it can overflow and invert comparator order. Use `Integer.compare`, `Comparator.comparingInt`, or validated comparisons.

### 16.10. Ignoring Tie-Breaking and Deterministic Output

When multiple choices tie in score, different optimal solutions may differ. If the system requires reproducible results, add consistent secondary keys (timestamp, ID) and verify whether the tie-breaking policy still satisfies optimality.

### 16.11. Confusing Directed and Undirected Graphs

Kruskal/MST is defined for **undirected graphs** in the standard model. Do not apply that code directly to find an optimal "directed spanning tree"; directed branching problems have different algorithms and constraints.

### 16.12. Calling an Approximation Algorithm "Optimal"

A heuristic can be fast and return good answers on many tests without guaranteeing optimality. When an approximation ratio or error tolerance applies, state the **guarantee** rather than claiming "always optimal."

## 17. Self-Practice Exercises with Solutions

### Exercise 1 — Activity Selection

Half-open intervals:

```text
A [0,2)
B [1,3)
C [2,4)
D [3,5)
E [4,6)
```

Use the earliest-finish rule to select the maximum number of activities.

**Answer:** A `[0,2)`, C `[2,4)`, E `[4,6)` → 3 activities. Touching endpoints do not conflict under the half-open convention.

### Exercise 2 — Counterexample to Earliest Start

Given A `[1,10)`, B `[2,3)`, C `[3,4)`, D `[4,5)`. Why is earliest start wrong?

**Answer:** picking A yields only 1 activity; B, C, D yields 3. A single counterexample suffices to refute the "always optimal" rule.

### Exercise 3 — Exchange in Activity Selection

Suppose `g` is the earliest-finishing activity in the entire list; `o` is the first activity of an optimal schedule. Which inequality guarantees replacing `o` with `g` does not break subsequent activities?

**Answer:** `end(g)<=end(o)`. Since subsequent activities start no earlier than `end(o)`, they also start no earlier than `end(g)`, so no conflict occurs upon replacement.

### Exercise 4 — Weighted Scheduling

With A `[0,2)` profit 2, B `[2,4)` profit 2, C `[0,4)` profit 10, is earliest finish optimal?

**Answer:** no. A+B gives total 4, whereas picking C gives 10. Changing the objective breaks the unweighted proof.

### Exercise 5 — Coin Change

Denominations `{1,3,4}`, amount 6. How many coins do greedy and optimal use?

**Answer:** greedy chooses `[4,1,1]` (3), optimal is `[3,3]` (2). Greedy cannot be claimed correct for all coin systems.

### Exercise 6 — Fractional and 0/1 Knapsack

With items A `(value=60,weight=10)`, B `(100,20)`, C `(120,30)`, `W=50`:

- If fractions are allowed, what is the optimal value under greedy?
- If only whole items are allowed, does picking by descending density reach the optimum?

**Answer:** fractional achieves `240` (A+B+`2/3` C). For 0/1, density greedy picks A+B for `160`, whereas B+C gives `220`, so it is not optimal.

### Exercise 7 — Kruskal

An undirected graph has edges `(0,1,1)`, `(1,2,2)`, `(2,3,3)`, `(0,3,4)`, `(0,2,5)`. Which edges does Kruskal pick, and what is the total weight?

**Answer:** `(0,1,1)`, `(1,2,2)`, `(2,3,3)`; total `1+2+3=6`. Once 3 edges are chosen for 4 vertices, the spanning tree is complete.

### Exercise 8 — Dijkstra with Negative Edges

With `S→B=2`, `S→C=5`, `C→B=-10`, why can B not be settled at distance 2 in standard Dijkstra?

**Answer:** path `S→C→B` has total `-5`, smaller than 2. The negative edge breaks the safety property of choosing the smallest tentative distance.

### Exercise 9 — Identifying Proof Types

A student only proves "every edge Kruskal adds connects two different components." Has the student proved MST optimality?

**Answer:** no. That condition only guarantees **acyclicity**; one must still prove **total weight cannot be reduced**, typically using the cut property or an exchange with an MST.

### Exercise 10 — Problems with Multiple Optimal Solutions

If two activities share the same finish time and the same continuation possibilities, picking either can yield two different schedules of the same count. Is a single unique answer required?

**Answer:** no, unless the problem specifies tie-breaking rules or requires a deterministic list. The algorithm can still achieve the optimal objective value with multiple solutions.

## 18. Pre-Submission Checklist for a Greedy Algorithm

1. **State the global objective accurately:** maximize count, total value, minimize cost, or distance?
2. **Define feasibility:** half-open/closed intervals, splittable items, acyclic edges, weight sign constraints?
3. **Propose a concrete local choice:** earliest finish, highest density, lightest safe edge, smallest distance label.
4. **Choose appropriate sorting/priority structures:** consistent comparator, overflow-safe, and clear tie-breaking rules.
5. **Prove feasibility:** after every decision, the state still satisfies constraints.
6. **Prove safety of the choice:** an optimal solution can contain that decision, typically via **exchange argument** or **stays ahead**.
7. **Prove the remaining subproblem:** after fixing the choice, does the remainder have the right structure to continue greedily?
8. **Check counterexamples:** test weighted variants, 0/1 variants, unusual coin systems, negative edges, boundary inputs, and ties.
9. **Specify output requirements:** any optimal solution, tie-breaker deterministic solution, or all solutions?
10. **Analyze all costs:** sort, heap, DSU, scan, copy/output memory.
11. **Small-scale oracle testing:** brute force/DP on small sets to catch bugs, without treating tests as a proof.
12. **State the exact guarantee:** exact optimal, expected optimal, approximation with ratio, or merely heuristic.

**Takeaway:** a greedy algorithm makes **local choices**, whereas the problem demands **global optimality**. The gap between the two is bridged only by a **proof tailored to the specific constraints**. Selecting the earliest-finishing activity, taking items by density in fractional knapsack, or adding the lightest safe edge in Kruskal are rules backed by exchange arguments; taking the largest coin for arbitrary coin systems or selecting items by density in 0/1 knapsack are not.
