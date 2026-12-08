# Eliminating Equivalent States and Dominated States

In **dynamic programming (DP)**, a problem can generate a great many intermediate states. Sometimes two different histories lead to **the same information sufficient to decide the remaining work**; sometimes a state, though different, **cannot produce a better result** than another state. If we keep everything, the algorithm can waste a huge amount of time and memory. If we delete wrongly, the algorithm will lose the optimal answer.

Two techniques belonging to the **dynamic programming optimization** group are:

- **Merging equivalent states:** keeping one representative when states have the same extension capability and the same outcome relative to the objective.
- **Dominance pruning:** discarding a state when another state consumes no more resources, has an objective value no worse, and **every future decision of the discarded state can be simulated**.

This lesson uses the **0/1 knapsack** problem to present the dominance relation and the **Pareto frontier (skyline)**. It then extends to resource-constrained paths, scheduling, bitmask DP, counting solutions, and solution reconstruction. The Java 17+ program at the end of the lesson fully implements the filter, prints the states after each round, cross-checks the results against standard DP, and runs a reproducible test suite.

## 1. Model problem: 0/1 knapsack

There are `n` items. Item `i` has a positive integer weight `w[i]` and a nonnegative value `v[i]`. An item can be chosen **at most once**. The knapsack has a nonnegative integer capacity `C`. We need to choose a set of items such that:

~~~text
sum(weight of chosen items) <= C
maximize sum(value of chosen items)
~~~

The empty set is always allowed, having weight 0 and value 0. This problem is **different** from requiring the entire capacity to be used, different from unbounded knapsack, and different from counting all valid item sets.

After considering the first `i` items, each partial plan is described by:

~~~text
(i, usedWeight, totalValue, history)
~~~

- `i`: items with indices from 0 to `i-1` have been processed. Items `i..n-1` are the remaining choices.
- `usedWeight`: resource used, which must not exceed `C`.
- `totalValue`: current value.
- `history`: the set of chosen items or a pointer for reconstructing the solution. If only the **optimal value** is asked, keeping history may not be necessary.

The condition of being in the **same layer i** is very important. Two states in two different layers, even with the same `usedWeight` and `totalValue`, may have **different sets of items still allowed to be chosen**, so they must not be merged automatically.

### Generating the next layer

From each state in layer `i`, there are two choices for item i:

1. **Skip:** keep the weight and value unchanged.
2. **Take:** if `usedWeight+w[i] <= C`, increase weight by `w[i]` and increase value by `v[i]`.

All states of layer `i+1` must be generated from the **old layer i**. If we create a new state and immediately use it to pick item i again, we have turned 0/1 knapsack into a problem that allows using an item multiple times.

## 2. Equivalence by future, not merely by appearance

Two histories in the same layer `i` can be considered **equivalent for optimization** when they provide the same continuation possibilities and the same initial contribution to the objective function.

For example, suppose there are two identical items:

~~~text
item 0: weight=2, value=5
item 1: weight=2, value=5
capacity=2

Take item 0, skip item 1 -> (i=2, weight=2, value=5)
Skip item 0, take item 1 -> (i=2, weight=2, value=5)
~~~

If only the **optimal value** is needed, both histories share the same future items, the same used weight, and the same value. Keeping one representative is enough.

But if the requirement is to **count the number of ways to choose an optimal set of items**, the two solutions `{0}` and `{1}` are **two different sets**. Merging and keeping only "1 way" would be wrong; the counting state must **sum the counts** of the corresponding histories. If all solutions need to be enumerated, distinct histories cannot be discarded.

| Required output | Merging two histories with the same state |
| --- | --- |
| Optimal value only | Keep one representative. |
| Any optimal set of items | Keep one representative **along with a valid traceback path**. |
| Number of optimal solutions | Merge the value, but must **aggregate the number of ways**. |
| All optimal solutions | Must not discard histories that need to be listed. |
| A solution with a special tie-break | The representative must preserve the secondary tie-break condition. |

**Memoization** also uses states with sufficient information to avoid redundant computation, but focuses on **avoiding solving the same subproblem again**. State merging and dominance pruning concern **reducing the set of partial plans that need to be stored**. The two concepts should not be treated as completely identical.

## 3. Definition of a dominated state

In the **same layer i** of the 0/1 knapsack problem, consider two states:

~~~text
A = (weightA, valueA)
B = (weightB, valueB)

A dominates B if:
    weightA <= weightB
    valueA >= valueB
and at least one inequality is strict.
~~~

If both weight and value are **equal**, we merge the two equivalent representatives. If A uses **no more weight** while already obtaining **no less value**, B can be discarded when the goal is to maximize value under the constraint that weight **does not exceed C**.

Example:

~~~text
A = (2, 5)
B = (3, 4)

2 <= 3 and 5 >= 4
=> A dominates B; discarding B is safe.
~~~

However, `P=(0,0)` and `Q=(2,5)` are **incomparable**: P has less weight but less value. P can reserve capacity to take a heavy and high-value item in the next layer. Therefore, we must not delete P based solely on current `totalValue`.

### Proof that discarding B does not lose the optimal solution

Suppose A dominates B and both states have the **same set of future items**. Consider **any set X** of items still allowed to be chosen, such that extending B with X is valid:

~~~text
weightB + weight(X) <= C
~~~

Since `weightA <= weightB`, it follows that:

~~~text
weightA + weight(X)
    <= weightB + weight(X)
    <= C
~~~

Hence **the same choice X is also valid when starting from A**. On the other hand, since `valueA >= valueB`:

~~~text
valueA + value(X) >= valueB + value(X)
~~~

Thus, for **every completion from B**, there is a completion from A **no worse in value**. Deleting B cannot lose the global optimal value.

The proof above uses four assumptions: **same future**, smaller resource does not cause disadvantage, resources/scores **add by the same rule**, and the objective allows **not using all the capacity**. If one of those assumptions changes, the dominance relation must be re-proven.

## 4. Pareto frontier: the set of nondominated states

The **Pareto frontier** consists of states that are not dominated by any other state. With weight desired **small** and value desired **large**, points on the frontier represent trade-offs that cannot yet be safely eliminated.

Given the states:

~~~text
(0,0), (2,5), (3,4), (4,7), (5,9), (6,12)
~~~

State `(3,4)` is dominated by `(2,5)`. The remaining points all have increasing weight accompanied by increasing value, so they cannot dominate one another:

~~~text
Frontier = (0,0), (2,5), (4,7), (5,9), (6,12)
~~~

We must not automatically delete `(0,0)`: it has the **most remaining resource**, even though its current value is 0.

### Fast filtering when there are only weight and value

The Pareto filter for these two quantities can be performed in two phases:

1. **Same weight:** keep the state with the **highest** value; if two states have the same weight and value, keep one representative according to a tie-breaking rule.
2. **Increasing weight:** scan the merged states in increasing `weight` order; keep only points whose `value` is **strictly greater than every lighter point seen so far**.

At a weight being considered, if value `<=bestValueSeen`, then a point with **no greater** weight has already achieved **no lower** value; the current state is dominated. Conversely, a point achieving a new value record is **not dominated by any lighter point**.

After filtering, as weight increases, **value increases strictly**. That is a useful invariant to check an implementation.

## 5. Simulating DP layers on a concrete example

Consider four items:

| Index | Weight | Value |
| ---: | ---: | ---: |
| 0 | 2 | 5 |
| 1 | 3 | 4 |
| 2 | 4 | 7 |
| 3 | 5 | 8 |

Capacity `C=7`, each item chosen at most once.

**Initially:**

~~~text
S0: [(0,0)]
~~~

**After item 0 (2,5):**

~~~text
Candidates: (0,0), (2,5)
S1:         (0,0), (2,5)
State count: 2
~~~

**After item 1 (3,4):**

~~~text
Candidates: (0,0), (2,5), (3,4), (5,9)
Pruned:     (3,4), because it is dominated by (2,5)
S2:         (0,0), (2,5), (5,9)
State count: 3
~~~

**After item 2 (4,7):** we can generate `(4,7)` from empty and `(6,12)` from `(2,5)`. We cannot also take this item from `(5,9)` because total weight becomes 9 > 7.

~~~text
S3: (0,0), (2,5), (4,7), (5,9), (6,12)
State count: 5
~~~

**After item 3 (5,8):** the new state `(5,8)` is dominated by the existing state `(5,9)`. State `(7,13)` from `(2,5)` is kept.

~~~text
S4: (0,0), (2,5), (4,7), (5,9), (6,12), (7,13)
State count: 6
~~~

The optimal result is **13**, by choosing **item 0 and item 3**: weight `2+5=7`, value `5+8=13`. The numbers of surviving states after each item are **[2,3,5,6]**, though that is not the number of optimal solutions or the number of item choices.

In particular, in S2 the state `(5,9)` must be kept even though it is heavier than `(2,5)`, because it **has a larger value**. Keeping only a single "temporarily best" state would lose trade-offs that can lead to good solutions in the future.

## 6. Pseudocode for state generation and dominance pruning

~~~text
ALGORITHM KNAPSACK_FRONTIER_01(weights, values, C)
    REQUIRE C >= 0
    REQUIRE weights[i] > 0, values[i] >= 0
    frontier <- [(weight=0, value=0)]

    FOR i FROM 0 TO n-1 DO
        candidates <- COPY(frontier)  // Skip item i.

        FOR EACH state s IN frontier DO
            IF s.weight + weights[i] <= C THEN
                APPEND (
                    weight = s.weight + weights[i],
                    value = s.value + values[i]
                ) TO candidates
            END IF
        END FOR

        bestByWeight <- EMPTY MAP

        FOR EACH s IN candidates DO
            IF s.weight NOT IN bestByWeight OR
               s.value > bestByWeight[s.weight].value THEN
                bestByWeight[s.weight] <- s
            END IF
        END FOR

        SORT bestByWeight STATES BY weight ASCENDING

        nextFrontier <- EMPTY LIST
        bestValueSeen <- NEGATIVE_INFINITY

        FOR EACH s IN sorted states DO
            IF s.value > bestValueSeen THEN
                APPEND s TO nextFrontier
                bestValueSeen <- s.value
            END IF
        END FOR

        frontier <- nextFrontier
    END FOR

    RETURN max value in frontier
END ALGORITHM
~~~

**Invariant after each layer i:** for every feasible state formed from i items, there exists a state in the frontier with weight **no greater** and value **no lower**. Thus, any future plan from a discarded state can be replaced by a retained representative without reducing the score.

**Base case:** layer 0 has exactly `(0,0)`.

**Inductive step:** assume the invariant holds at layer i. When considering item i, each state has two choices: skip/take. If state X was dominated by a state Y in layer i, skipping the same item i or taking the same item i from Y preserves the weight/value inequalities and the capacity condition; hence X never needs to be restored. Generating all candidates from the retained states and applying dominance pruning at layer i+1 continues to preserve the property. Once all n items are processed, the frontier is guaranteed to still contain a state achieving the **optimal value**.

This argument also shows **why we must not generate from a frontier that is being appended to directly**: layer i+1 would accidentally use an item multiple times, no longer corresponding to a valid extension in the proof.

## 7. Runnable Java 17+: Pareto frontier and reference DP

The program uses an immutable `record State` storing weight, value, a pointer to the previous state, and the index of the item just chosen. When skipping an item, it keeps the old state itself. When taking an item, it creates a new node pointing only to a **state from the previous layer**, so it never uses an item twice.

`TreeMap` keeps the best state at each weight in increasing weight order. Then the filter keeps only points achieving **a new record in value**. `referenceKnapsack` is standard 0/1 DP scanning capacity from high to low. `verifyChosen` checks that the traceback path has valid total weight, exact value, and no duplicate item indices. The test suite uses a fixed seed, generates 200 small inputs, and compares the results against the reference DP.

Create the file **`DominancePruningDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.TreeMap;

public class DominancePruningDemo {
    record State(int weight, long value, State previous, int pickedItem) {}
    record Result(long bestValue, List<Integer> items,
                  List<Integer> frontierSizes) {}

    private static void validate(int[] weights, long[] values,
                                 int capacity) {
        Objects.requireNonNull(weights, "weights");
        Objects.requireNonNull(values, "values");

        if (capacity < 0 || weights.length != values.length) {
            throw new IllegalArgumentException("Invalid dimensions");
        }

        for (int i = 0; i < weights.length; i++) {
            if (weights[i] <= 0 || values[i] < 0) {
                throw new IllegalArgumentException(
                        "Weights positive, values nonnegative");
            }
        }
    }

    private static List<State> prune(List<State> candidates) {
        TreeMap<Integer, State> bestByWeight = new TreeMap<>();

        // Same weight: keep the largest value.
        // Exact tie: keep the representative encountered first.
        for (State s : candidates) {
            State old = bestByWeight.get(s.weight());
            if (old == null || s.value() > old.value()) {
                bestByWeight.put(s.weight(), s);
            }
        }

        List<State> kept = new ArrayList<>();
        long bestValueSeen = Long.MIN_VALUE;

        // Iterate weights ascending and discard non-record values.
        for (Map.Entry<Integer, State> entry :
                bestByWeight.entrySet()) {
            State s = entry.getValue();
            if (s.value() > bestValueSeen) {
                kept.add(s);
                bestValueSeen = s.value();
            }
        }
        return kept;
    }

    public static Result frontierKnapsack(int[] weights, long[] values,
                                          int capacity) {
        validate(weights, values, capacity);
        List<State> frontier = new ArrayList<>();
        frontier.add(new State(0, 0L, null, -1));
        List<Integer> sizes = new ArrayList<>();

        for (int item = 0; item < weights.length; item++) {
            // Copy states that SKIP the current item.
            List<State> candidates = new ArrayList<>(frontier);

            // Only iterate the old layer's frontier when TAKING the current item.
            for (State s : frontier) {
                if (s.weight() <= capacity - weights[item]) {
                    candidates.add(new State(
                            s.weight() + weights[item],
                            Math.addExact(s.value(), values[item]),
                            s, item));
                }
            }

            frontier = prune(candidates);
            sizes.add(frontier.size());
        }

        State best = frontier.get(0);
        for (State s : frontier) {
            if (s.value() > best.value()) {
                best = s;
            }
        }

        List<Integer> selected = new ArrayList<>();
        for (State cursor = best;
                cursor != null && cursor.pickedItem() >= 0;
                cursor = cursor.previous()) {
            selected.add(cursor.pickedItem());
        }
        Collections.reverse(selected);
        return new Result(best.value(), List.copyOf(selected),
                List.copyOf(sizes));
    }

    public static long referenceKnapsack(int[] weights, long[] values,
                                         int capacity) {
        validate(weights, values, capacity);
        if (capacity == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Capacity too large");
        }

        long[] dp = new long[capacity + 1];

        for (int item = 0; item < weights.length; item++) {
            for (int c = capacity; c >= weights[item]; c--) {
                dp[c] = Math.max(dp[c],
                        Math.addExact(dp[c - weights[item]],
                                      values[item]));
            }
        }
        return dp[capacity];
    }

    private static void verifyChosen(Result result, int[] weights,
                                     long[] values, int capacity) {
        boolean[] seen = new boolean[weights.length];
        long usedWeight = 0L;
        long totalValue = 0L;

        for (int i : result.items()) {
            if (i < 0 || i >= weights.length || seen[i]) {
                throw new AssertionError("Invalid reconstruction");
            }
            seen[i] = true;
            usedWeight += weights[i];
            totalValue = Math.addExact(totalValue, values[i]);
        }

        if (usedWeight > capacity ||
                totalValue != result.bestValue()) {
            throw new AssertionError("Invalid result");
        }
    }

    private static void printCase(String name, int[] weights,
                                  long[] values, int capacity) {
        Result r = frontierKnapsack(weights, values, capacity);
        verifyChosen(r, weights, values, capacity);
        System.out.println(name + "=" + r.bestValue()
                + " items=" + r.items()
                + " sizes=" + r.frontierSizes());
    }

    private static void crossCheck() {
        Random random = new Random(2026L);

        for (int test = 0; test < 200; test++) {
            int n = random.nextInt(8);
            int capacity = random.nextInt(16);
            int[] weights = new int[n];
            long[] values = new long[n];

            for (int i = 0; i < n; i++) {
                weights[i] = 1 + random.nextInt(8);
                values[i] = random.nextInt(16);
            }

            Result r = frontierKnapsack(weights, values, capacity);
            verifyChosen(r, weights, values, capacity);

            if (r.bestValue() !=
                    referenceKnapsack(weights, values, capacity)) {
                throw new AssertionError("Mismatch at test " + test);
            }
        }
        System.out.println("crossCheck=PASS (200 cases)");
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4, 5};
        long[] values = {5, 4, 7, 8};

        printCase("main", weights, values, 7);
        System.out.println("reference=" +
                referenceKnapsack(weights, values, 7));

        printCase("sameWeight", new int[]{2, 2},
                new long[]{3, 5}, 2);
        printCase("equivalent", new int[]{2, 2},
                new long[]{5, 5}, 2);
        printCase("dominated", new int[]{2, 3},
                new long[]{5, 4}, 3);
        printCase("zeroCapacity", new int[]{2, 3},
                new long[]{5, 4}, 0);
        printCase("empty", new int[0], new long[0], 7);

        crossCheck();
    }
}
~~~

Compile and run with **JDK 17 or higher**:

~~~bash
javac DominancePruningDemo.java
java DominancePruningDemo
~~~

**Exact output:**

~~~text
main=13 items=[0, 3] sizes=[2, 3, 5, 6]
reference=13
sameWeight=5 items=[1] sizes=[2, 2]
equivalent=5 items=[0] sizes=[2, 2]
dominated=5 items=[0] sizes=[2, 2]
zeroCapacity=0 items=[] sizes=[1, 1]
empty=0 items=[] sizes=[]
crossCheck=PASS (200 cases)
~~~

**Explanation of each result:**

- `main`: choosing items 0 and 3 yields total value 13, using exact weight 7; the frontier sizes after the four rounds are 2, 3, 5, 6.
- `reference`: array-based 0/1 DP gives the same result 13.
- `sameWeight`: two items of weight 2 have values 3 and 5, capacity 2; keeps item index 1 because it has higher value.
- `equivalent`: two items with identical weight/value, capacity only enough for one item. Two histories are merged; the current tie-breaker picks item 0.
- `dominated`: state `(weight=3,value=4)` is dominated by `(weight=2,value=5)`; the result keeps item 0.
- `zeroCapacity`: every item weighs more than 0, so the frontier always contains only the empty state.
- `empty`: no items, optimal value 0, both the chosen list and the list of frontier sizes after each item are empty.
- `crossCheck`: 200 cases with a deterministic seed; the program prints PASS only after all match the reference DP and the traceback path selects no duplicate items.

The filter uses `TreeMap` by weight, avoiding integer subtraction in a comparator that can overflow. `Math.addExact` reports `long` overflow instead of silently altering the optimal value. The methods do not modify the original `weights` or `values` arrays.

## 8. Time, memory, and worst-case analysis

Let `F_i` be the number of Pareto states after i items, and `F_max=max(F_i)`. In each round, the number of candidates is at most `2F_i`.

- Generating candidates from the old frontier: **O(F_i)**.
- Merging by weight using `TreeMap`: **O(F_i log(F_i+1))**.
- Scanning to remove dominated states: **O(F_i)**.
- Total time: **O(sum_i F_i log(F_i+1))**, upper-bounded by **O(n·F_max·log(F_max+1))**.
- Memory for just the frontier and candidate list of one round: **O(F_max)**.

If weights are integers and `0≤usedWeight≤C`, after merging there cannot be more than **C+1 distinct weights**. However, if C is very large, that does not guarantee few states.

**Pareto pruning is not always fast.** Choose n items with weights and values respectively `1,2,4,...,2^(n-1)`, and set `C=2^n-1`. Each subset produces a distinct total weight, and the value **equals the weight itself**. A lighter state always has a lower value, so **no state dominates another**. There can exist **2^n Pareto states**.

Comparison with capacity-based knapsack DP:

| Method | Time | Main DP memory | When suitable |
| --- | --- | --- | --- |
| 1D array DP | **O(nC)** | **O(C)** | C is small enough to allocate the array and scan all capacities. |
| Storing Pareto frontier | **O(n·F_max·log(F_max+1))** upper bound | **O(F_max)** if keeping only number pairs | C is large while the number of nondominated states is small. |
| Brute-forcing all subsets | **O(2^n)** plans | Depends on traversal | As a reference solution for small n. |

**Reconstruction has its own cost:** the Java code stores `previous` for immutable nodes. A node pruned from the frontier may still be indirectly referenced by a surviving node, so the number of existing history objects can exceed the current frontier; an upper bound can reach **O(n·F_max)** objects across multiple rounds. If only the optimal value is needed, omitting history pointers saves memory.

Both array DP and this frontier process each item once, but efficiency depends on resource representation and state distribution; no single method wins in every case.

## 9. Situations where the above dominance MUST NOT be applied

### 9.1. Requiring exact weight C

The relation `weightA<=weightB` is safe when using **at most C**. If forced to **use exactly C**, being lighter can be a disadvantage because the remaining items may not be able to fill the difference.

A very concrete counterexample:

~~~text
Capacity must be used exactly: C=6
Item 0 = (weight=2, value=10)
Item 1 = (weight=3, value=9)
Item 2 = (weight=3, value=0), not yet considered
~~~

After considering the first two items, the states are `(0,0),(2,10),(3,9),(5,19)`. If we apply the rule from the **≤C** problem, state `(3,9)` will be dominated by `(2,10)` and deleted.

But with the requirement of **exact weight 6**, one valid way is choosing **item 1 and item 2**: weight `3+3=6`, value 9. If `(3,9)` is deleted, state `(2,10)` when adding item 2 only reaches weight 5; state `(5,19)` when adding item 2 exceeds 6; no state remains that hits 6 exactly. Dominance pruning deleted the feasible solution. Therefore we must **change the dominance relation**, not use the `≤C` rule for the `=C` problem.

### 9.2. Counting all plans or optimal solutions

In `{(2,5),(2,5)}` with capacity 2, choosing only item 0 or only item 1 are **two separate sets**. If the problem asks for the number of optimal sets, the answer is 2, not 1. Merging two identical-state histories without keeping the count of ways will be wrong.

### 9.3. Different future decision sets

Suppose two states have the same `weight=2` and `value=5`, but one state **has not yet considered** a very profitable item `(weight=1,value=100)`, while the other state has already considered and skipped it. They are **not equivalent**, because their extension capabilities differ. Similarly, in a path problem where vertices cannot be revisited, a state may have to retain the **set of visited vertices**, not just cost and position.

### 9.4. Heuristic keeping of K states

Keeping only the K highest-value states or deleting points with weight above an arbitrary threshold is **not** proven dominance pruning. That may be heuristic/beam search and can **lose optimality**. If approximation is accepted, the algorithm's guarantee, error, or limitation must be stated clearly.

**Branch-and-bound** is yet another technique: pruning a branch when a **proven upper bound** cannot beat the best known answer. Do not call every pruning method "dominance pruning."

## 10. Applications beyond knapsack

### Resource-constrained paths

In finding a path from source to destination with a fuel limit, at **the same vertex u**, consider labels `A=(fuelUsedA,costA)` and `B=(fuelUsedB,costB)`. If we want to **minimize cost**, and A uses no more fuel and has no higher cost, then A can dominate B **provided** all continuing paths from u are equally available and fuel/cost add independently. Any continuation from B can be applied from A without exceeding the limit and without costing more.

If two labels are at **two different vertices**, they must not be merged just because their cost and fuel match. Outgoing edges may differ.

### Scheduling

In a model where waiting is allowed, a state `(finishTime,profit)` can be dominated by a state that **finishes earlier or at the same time** and has **higher or equal profit**, provided all remaining jobs are the same and finishing earlier incurs no penalty. If the problem requires starting at an exact time, forbids waiting, or charges waiting costs, it must be re-examined.

### Bitmask DP and position

In TSP, the state `dp[mask][last]` depends on the **visited set** and the **current vertex**. Two paths reaching the same `mask,last` can be merged by keeping the lowest cost. But two states with the same cost and **different last** are not equivalent: edge costs to the next vertex may differ. Nor can one automatically conclude that a smaller mask dominates a larger mask.

### Multiple resources

If **weight**, **volume**, and **energy** must all be tracked, one state dominates another only when it is no worse on **every relevant criterion** (and has the same future choices). This relation is a **partial order**, often having many incomparable points. With three or more dimensions, filtering by increasing weight + running maximum of value is **no longer sufficient**.

## 11. Solution reconstruction and tie-breaking

When only the optimal number is needed, a state can be a pair `(weight,value)`. If **an item set** is needed, origin information of the choices must be retained. In Java:

~~~text
State(weight, value, previous, pickedItem)
~~~

When taking item i, the new state points to a **previous-layer** state. When skipping item i, keep the old state. Following the `previous` chain from the optimal solution yields item indices in decreasing order; reversing the sequence gives the increasing selection order.

States need to be **immutable** so a saved node does not have its history altered while filtering subsequent layers. If a mutable object is shared across layers and `previous` is modified, a traceback path can accidentally re-select an item or mismatch the value.

If a problem requires a solution with **fewest items on ties**, or the **lexicographically smallest** solution, dominance pruning must account for this tie-breaking criterion. Keeping an arbitrary representative still finds the correct **optimal value**, but may not return a solution satisfying the secondary rule.

A state with the same weight and strictly larger value dominates one with lower value for the **objective of maximizing total value alone**. But if there is a secondary objective such as minimizing item count, a **multi-criteria priority order** must be modeled consistently.

## 12. Workflow for proving and testing pruning rules

Before discarding states in a new DP problem, perform:

1. **Define sufficient state:** specify layer/progress, position, mask, budget, time, and constraints affecting the future.
2. **Define the dominance relation:** for every attribute, specify whether smaller or larger is needed.
3. **Prove extendability:** for **every** completion X from B, exhibit a completion from A that is no worse.
4. **Check output requirements:** optimal value, one solution, or counting/tie-break specification.
5. **Compare against reference solution:** use unpruned DP or brute force on small cases, including edge cases.
6. **Monitor frontier size:** detect inputs that cause state counts to grow very large.
7. **Account for full memory:** both active states and retained history/traceback.

Important test cases:

| Case | What to verify |
| --- | --- |
| No items | Answer 0, frontier has only the initial state. |
| Capacity 0 | No positive-weight item is chosen. |
| Two items same weight, different value | Keep the higher-value representative. |
| Two items same weight and value | Can merge for value optimization; counting ways must keep multiplicity. |
| Heavier item with lower value | Discard if same layer and same future. |
| Lighter item with lower value | Must not be automatically discarded. |
| All values 0 | Empty state suffices for optimal value. |
| Many incomparable Pareto points | Do not delete points merely because value is lower. |
| Requiring exact C | Must have a different filter relation; `≤C` rule can be wrong. |

Fixed-seed random testing only helps detect implementation bugs. **General correctness proof** still comes from showing that every discarded state is simulated no worse by a retained representative across all extensions.

## 13. Common mistakes

1. **Comparing states in two different layers** without accounting for remaining items.
2. **Using only current score** to pick a single state, failing to keep resource trade-offs.
3. **Confusing equivalence with dominance:** same weight but different value is dominance, not two representatives with the same outcome.
4. **Merging states when counting ways** while losing the number of histories.
5. **Using the lighter-weight rule for exact-weight problems**, losing valid completions.
6. **Using the `candidates` array being appended to as the source for the same item**, allowing a 0/1 item to be picked multiple times.
7. **Forgetting capacity bounds** before generating a take-item state.
8. **Not merging same-weight states** before the skyline scan, retaining many redundant states.
9. **Filtering by running maximum before sorting by weight**, mistakenly deleting Pareto points.
10. **Using the wrong min/max direction** for maximizing value vs minimizing cost.
11. **Assuming the frontier is always small**, forgetting cases with `2^n` nondominated states.
12. **Not accounting for history pointer memory**, even when the frontier stores few points.
13. **Not checking integer overflow**, corrupting value comparisons and dominance order.
14. **Merging labels at two different positions** in resource-constrained paths.
15. **Ignoring secondary tie-break conditions**, returning a solution with the right value that violates the ordering requirement.
16. **Equating heuristic top-K pruning with safe dominance pruning**, then claiming guaranteed optimality.
17. **Failing to distinguish one optimal solution from the number of optimal solutions**, especially with duplicate items.
18. **Assuming 200 tests replace a proof**, whereas testing only catches some bugs.

## 14. Exercises with solutions

**Exercise 1.** In the same layer i, A=(weight 4,value 10), B=(weight 6,value 8). Does A dominate B in the `weight≤C` knapsack problem? **Solution:** yes, because 4≤6 and 10≥8; any set of remaining items feasible from B is also feasible from A and has no lower total value.

**Exercise 2.** A=(0,0), B=(2,5). Can we delete A because B has more value? **Solution:** no; A has more remaining capacity, so it can pick a very heavy and high-value item in the future.

**Exercise 3.** With two items (2,5) and (3,4), C=7, what is the frontier after two rounds? **Solution:** `[(0,0),(2,5),(5,9)]`; state `(3,4)` is dominated by `(2,5)`.

**Exercise 4.** With four items (2,5),(3,4),(4,7),(5,8) and C=7, what is the optimum? **Solution:** 13, picking items 0 and 3; the frontier after four items has 6 points.

**Exercise 5.** Two identical items (2,5), C=2. If asked for the number of optimal item sets, what is the answer? **Solution:** 2 sets, choosing only item 0 or only item 1. Merging two histories without adding counts would be wrong.

**Exercise 6.** Why can a state with the same weight and strictly greater value replace a lower-value state? **Solution:** both have the exact same remaining resource and same set of future decisions; any extension from the worse state can be applied to the better state with higher total value.

**Exercise 7.** Why, after sorting by increasing weight, can we discard values no greater than `bestValueSeen`? **Solution:** there is already a state with lighter or equal weight achieving no lower value; the new state is dominated.

**Exercise 8.** With n items having weight=value respectively 1,2,4,...,2^(n-1), C=2^n-1, how large can the frontier become? **Solution:** `2^n` points, because every subset has a distinct total weight and value equal to total weight; no pair dominates another.

**Exercise 9.** For a problem requiring exact C=6, items (2,10),(3,9),(3,0), can we discard (3,9) because (2,10) is lighter? **Solution:** no; only (3,9)+(3,0) creates exact weight 6, whereas (2,10) plus the last item only reaches 5.

**Exercise 10.** Two path labels have the same fuel and cost, but are at two different vertices; can they be merged? **Solution:** not by default; outgoing edges and paths to the destination may differ.

**Exercise 11.** If only the optimal value is needed, do we need to keep `previous`? **Solution:** no. Use a frontier holding only weight and value to avoid retaining many history nodes.

**Exercise 12.** An algorithm keeps the 100 highest-value states at each step regardless of weight. Is it guaranteed to find the optimum? **Solution:** no; this is heuristic pruning and can lose lighter points with resource advantages.

**Exercise 13.** Why do we only generate labels taking item i from the previous layer's frontier? **Solution:** because in 0/1 knapsack, each item is chosen at most once; using labels just created in the same round could pick item i twice.

**Exercise 14.** Does a state using less resource but having higher cost dominate another state in a cost-minimization problem? **Solution:** not necessarily; that is an incomparable resource–cost trade-off.

## 15. Checklist when optimizing DP states

1. **What is the output?** Optimal value, one solution, count of solutions, or all solutions?
2. **Does the state hold enough information about the future?** Same layer i, position, remaining set, and all important constraints?
3. **Is the dominance direction right?** Resource wanted small, profit wanted large or cost wanted small.
4. **Is replacement proven for all extensions?** If not, do not delete states.
5. **Is the constraint ≤C or exact =C?** The dominance relation can change completely.
6. **Are equal weights merged properly?** Keep the best value, or add counts if required by the problem.
7. **Are incomparable trade-off states retained?** That is the essence of the Pareto frontier.
8. **Is reusing a 0/1 item in the same round avoided?** Generate only from the previous layer's frontier.
9. **Are the O(F log F) cost and large-F case controlled?** Pareto pruning is not always faster than array DP.
10. **Is reconstruction needed?** If yes, store immutable history and account for total memory.
11. **Tested against reference DP or brute force on small data?** Watch out for duplicate states, zero items, zero capacity.
12. **Distinguished proven pruning from approximate heuristics?** Never claim guaranteed optimality for unproven rules.

**Remember:** a state is safely discarded not because it "looks weak," but because **every completion of it can be simulated no worse by a surviving state**. Two histories can be merged only when they are **equivalent with respect to future information and output requirements**. Proving this is the core of dynamic programming optimization.
