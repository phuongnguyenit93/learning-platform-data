# Impact of Traversal Order and Bound Tightness

## 1. One Optimization Problem, Many Different Search Trees

**Branch and bound (B&B)** is a method for finding optimal solutions by branching over choices and using **proven bounds** to discard branches that cannot improve upon the best solution currently known. Unlike backtracking, which prunes only by feasibility, B&B also exploits **objective values**.

Two factors usually govern practical efficiency:

1. **Branch traversal order:** which choice to try first in order to quickly find a **good feasible solution** (incumbent); this solution helps prune remaining branches.
2. **Bound tightness:** how close the **best achievable limit** computed from each state is; the tighter the bound remains while still valid, the easier it is to prove a branch cannot beat the incumbent.

Distinguish clearly: traversal order is a **search strategy**, whereas a bound is **evidence for discarding branches**. Changing either can make visited node counts differ hugely, yet if the bound is valid and the algorithm executes properly, **the final optimal value never changes**.

This lesson uses **0/1 knapsack** as a complete example, then draws general principles for other optimization problems.

## 2. Essential Terminology

Suppose the objective is **maximizing** a function F.

- **Feasible solution:** satisfies all constraints. Only feasible solutions may update the best value.
- **Incumbent / best:** value of the best feasible solution found up to the current point. For maximization, this is a **global lower bound** on the true optimum.
- **Node upper bound (UB):** a value that **no complete solution from that node can exceed**. UB can be higher than what is actually achievable.
- **Branch:** generate child states via choices such as "take" or "skip" an item.
- **Prune:** discard an entire subtree once it is proven unnecessary to explore further.
- **Tightness:** how close UB is to the true best value achievable in the subtree. Smaller UB is usually **tighter** for maximization, provided it remains a valid upper bound.
- **Traversal order (branch/node order):** rule choosing which child branch or open node is processed first.

For **maximization when only one optimal solution is needed**:

\[
\boxed{UB(node)\le best\quad\Longrightarrow\quad \text{prune entire subtree}.}
\]

Because no solution in the subtree exceeds `best`, discarding this subtree cannot lose **a solution with a better value**.

If the problem requires **all tied optimal solutions**, the equality pruning condition must be revisited: `UB=best` can still contain other solutions achieving `best`. In that case, prune strictly only when `UB<best` (or when stronger evidence rules out new solutions to output).

**No useful incumbent yet?** In a maximization problem where the empty solution with value 0 is valid, we can initialize `best=0`. For problems lacking an obvious initial feasible solution, never arbitrarily initialize `best` as if a solution existed; use a "no incumbent yet" state or initialize from an actual feasible solution.

## 3. 0/1 Knapsack Specification

There are n items, each item i having:
- Integer weight **`w[i]>0`**.
- Integer value **`v[i]≥0`**.
- Can be taken **at most once**.

The knapsack has integer capacity **`W≥0`**. Find an index set S satisfying:

\[
\sum_{i\in S}w_i\le W
\]

to maximize:

\[
\sum_{i\in S}v_i.
\]

**The empty set is always valid**, weight 0, value 0. This is why `best=0` can be initialized in the demo program.

Running example (original 0-based item indices):

| ID | Weight w | Value v | Density v/w |
|---:|---:|---:|---:|
| 0 | 2 | 3 | 1.500 |
| 1 | 3 | 4 | 1.333 |
| 2 | 4 | 5 | 1.250 |
| 3 | 5 | 8 | 1.600 |
| 4 | 9 | 10 | 1.111 |
| 5 | 7 | 9 | 1.286 |
| 6 | 6 | 11 | 1.833 |
| 7 | 3 | 3 | 1.000 |

Capacity `W=15`, sum of all item values is **53**. An optimal solution is items **[2,3,6]**, weight `4+5+6=15` and value `5+8+11=24`.

The optimal value 24 will be found across all four configurations below. **Traversal order does not change the problem**, only the order in which solutions are encountered and how much pruning occurs.

## 4. Decision Tree and Search State

In knapsack, at each level we decide on one item:
- **TAKE:** choose that item if remaining weight suffices.
- **SKIP:** do not choose that item.

To make fractional bound computation convenient, items are **sorted by descending value/weight density `v/w`**. In our example, the sorted ID order is:

~~~text
[6, 3, 0, 1, 5, 2, 4, 7]
~~~

This is the **item consideration** order, not the original-ID answer order. When outputting the item set, original indices can be sorted ascending for easy inspection.

A DFS state comprises:
- **`index`:** about to decide the item at position `index` in the sorted array; items before `index` are already decided.
- **`usedWeight`:** total weight of items marked TAKE.
- **`currentValue`:** total value of items marked TAKE.
- **`chosen`:** items marked TAKE so the solution can be reconstructed.
- **`bestValue`:** best value of an item set **definitely known to be feasible**.

Invariant on entering every `dfs(index,usedWeight,currentValue)` call: `selected` accurately represents items taken among the **first `index` items**, total weight does not exceed W, and `currentValue` is their exact value sum.

Even while later items remain undecided, **the current `selected` set is already a feasible solution**: simply SKIP everything remaining. Therefore the program may update `bestValue` **right at an internal node** without waiting for a leaf. This often yields a stronger incumbent earlier.

A TAKE branch is generated only when:

\[
usedWeight+w[index]\le W.
\]

The SKIP branch is always valid. Since each item is decided exactly once, the tree never permits taking the same item twice.

## 5. Upper Bounds Must Be Safe Before Discussing Tightness

An upper bound `U(s)` of state `s` is called **valid/admissible** if:

\[
\forall x\in Completions(s),\quad F(x)\le U(s).
\]

If a bound is computed **too low** relative to an achievable complete solution, the algorithm can prune the branch holding the optimum and return the **wrong answer**. Conversely, an overly high bound stays right, yet usually prunes less.

Two opposite errors:
- **Weak yet valid bound:** lowers efficiency, **never breaks** correctness.
- **"Tight" bound via underestimation:** can run faster yet **loses optimality guarantees**.

Tightness only matters while the bound still obeys the safety inequality. Estimating quickly via a heuristic/greedy and taking the **greedy solution's value** as a maximization upper bound is usually **wrong**: a greedy solution is feasible, so its value is only a **lower bound** on the optimum, not an upper bound.

Simple example: knapsack `W=10` with items `(w=9,v=19)`, `(w=5,v=10)`, `(w=5,v=10)`. Taking the highest-density item first achieves 19, yet taking the two items of weight 5 achieves **20**. You cannot prune every branch "at most 19" if 19 is merely a greedy solution's value rather than a proven upper bound.

## 6. Bound A: Sum of All Remaining Values — Easy to Compute Yet Loose

In a state with `currentValue` already taken and considering item `index`, let `suffixValue[index]` be the **sum of values of all undecided items**:

\[
suffixValue[index]=\sum_{j=index}^{n-1}v_j.
\]

A simple upper bound:

\[
\boxed{UB_{\text{suffix}}=currentValue+suffixValue[index].}
\]

This bound is valid when **all values satisfy `v≥0`**: even if capacity prevents taking everything, the extra value of any subset never exceeds the sum of all remaining items.

**Advantage:** `O(1)` per node once `suffixValue` is precomputed, very cheap; needs no weight inspection at bound time.

**Disadvantage:** ignores remaining capacity. When most items are too heavy, this bound still pretends all of them can be taken, making it **very loose**.

At the root of our sample data:

\[
UB_{\text{suffix}}=0+(3+4+5+8+10+9+11+3)=\boxed{53}.
\]

Whereas the true optimum is only 24. Even if `incumbent=24` has been found, bound 53 at the root fails to prune; at child nodes, suffix can stay overly high.

**Scope limit:** this formula relies on `v≥0`. If inputs allow negative values and you sum **all** remaining values, the sum can drop below a solution that skips negative items, invalidating the bound. With negative values, adjust the formula (e.g., sum only positive parts) and re-analyze; the simple demo chooses to **reject negative values**.

## 7. Bound B: Relaxing Knapsack to Allow Fractional Items

### 7.1. Why Does Fractional Knapsack Yield a Valid Upper Bound?

In real 0/1 knapsack, each item is either taken whole or skipped. To compute the bound, we temporarily **relax**: among undecided items, allow taking a **fraction** of the last item to fill remaining room.

With items before `index` fixed, the "fractional knapsack" over later items has a **broader choice set** than the 0/1 problem. Therefore:

\[
OPT_{\text{remaining 0/1}}\le OPT_{\text{remaining fractional}}.
\]

When items are sorted by descending `v/w` ratio, the greedy algorithm taking highest-density items until full and then a **fraction** of the next item achieves the exact optimum of the non-negative-value fractional problem.

Hence:

\[
UB_{\text{fractional}}
=currentValue+OPT_{\text{remaining fractional}}
\]

is a **valid upper bound** on every 0/1 solution in the current subtree.

**Crucial note:** taking a fraction **occurs only inside bound calculation**, never as a real choice. DFS's TAKE branch still takes **the entire item or nothing**.

### 7.2. Computing from a Node

Let remaining capacity be:

\[
remaining=W-usedWeight.
\]

Start with `bound=currentValue`, then scan undecided items in descending density order:
- If item `j` fits `remaining`, add all of `v[j]` and decrease `remaining` by `w[j]`.
- If item `j` is heavier than `remaining`, add **`remaining·v[j]/w[j]`** and stop.
- If `remaining=0`, add nothing more.

The fractional value can be non-integer. Since every 0/1 solution has an **integer value**, we can safely take the **floor** of the fractional bound:

\[
OPT_{\text{0/1}}\le UB_{\text{real fractional}}
\Rightarrow
OPT_{\text{0/1}}\le
\left\lfloor UB_{\text{real fractional}}\right\rfloor.
\]

Because whole-item parts are integers, code can use integer division **`floor(remaining·v[j]/w[j])`** on the fractional item without `double`. This prevents floating-point rounding from unexpectedly dropping the bound by one unit.

On our sample data right at the root `W=15`, density order is `[6,3,0,1,5,2,4,7]`. The relaxation takes:
- Item 6: `w=6, v=11`; 9 left.
- Item 3: `w=5, v=8`; 4 left.
- Item 0: `w=2, v=3`; 2 left.
- Only 2 units left; take 2/3 of item 1 (`w=3,v=4`), adding 8/3.

Hence:

\[
UB_{\text{real fractional}}
=11+8+3+\frac{2\cdot4}{3}
=24+\frac23.
\]

Since real solutions have integer values:

\[
\boxed{UB_{\text{integer fractional}}=24.}
\]

Compared to suffix bound **53**, fractional bound **24** is very tight — equal to the true optimum in this example.

### 7.3. Proving Fractional Is No Looser Than Suffix

With non-negative values, fractional knapsack still takes at most 100% of each remaining item. Added value never exceeds the sum of all those items' values. Thus at every node:

\[
UB_{\text{fractional}}\le UB_{\text{suffix}}.
\]

A valid fractional bound can prune more strongly than suffix for the same incumbent. However, it **costs more computation**: scanning remaining items on each call takes `O(n)` instead of suffix's `O(1)`.

Therefore **a tighter bound does not automatically make the program faster** on all inputs. It usually reduces nodes, yet you must weigh **bound computation cost**. When trees are small or a cheap bound already prunes heavily, an expensive bound may not pay off.

## 8. Traversal Order: TAKE-First vs. SKIP-First

At each item position `index`, there are two child branches:
- **TAKE-first:** try taking the item first (if capacity allows), then skipping it.
- **SKIP-first:** try skipping the item first, then taking it.

Both modes **leave the solution set** and pruning condition unchanged, altering only the **order in which feasible solutions are encountered** and `bestValue` at node visit times.

### TAKE-First

When prioritized items have high value/density, TAKE-first tends to build high-value solutions early, raising the incumbent fast. Once the incumbent is high, many other nodes satisfy `UB≤best` and get pruned.

However, this is a **heuristic**: taking high-density items early does not guarantee the 0/1 optimum because item sizes may mismatch capacity. One large item can block a combination of smaller items yielding higher total value.

### SKIP-First

SKIP-first initially explores sparse subsets or the empty set; the incumbent can rise more slowly. While `best` stays low, `UB≤best` rarely holds, so many nodes get visited before a strong solution appears.

Yet SKIP-first is **not always worse**. Depending on the input, skipping an ill-fitting item early can lead to the optimal solution sooner than TAKE-first. Performance depends on **item sort order**, **branch order**, **bounds**, **initial solution**, and input characteristics.

### Item Ordering and Branch Selection Are Two Distinct Control Axes

- Sorting items by density changes **which item is decided at which level**. It also makes fractional bound calculation cheaper because density order is already prepared.
- TAKE-first / SKIP-first determines **which child branch runs first** once that level's item is chosen.
- Finding a greedy solution before DFS as an initial incumbent is **a third option**. If used, verify the greedy solution is genuinely feasible before placing its value into `best`.

Never equate "greedy" with "B&B": greedy can help find an incumbent, whereas B&B proves optimality by **exploring enough branches or pruning with valid bounds**.

## 9. Comparing Four Configurations on the Same Dataset

Using `W=15`, `w=[2,3,4,5,9,7,6,3]`, `v=[3,4,5,8,10,9,11,3]`, and **the same density-sorted item order**.

Hold fixed:
- Initial solution is the empty set, `best=0`.
- DFS proceeds through sorted items.
- Update incumbent immediately when **`currentValue>best`** at any feasible node.
- Prune when **`UB≤best`**, since only **one** optimal solution is needed.
- Record result in ascending original ID order.
- An over-capacity TAKE branch **does not spawn a `dfs` call**, and `visited` increments only upon actually entering `dfs`.

| Bound | Priority branch | Visited DFS nodes | Pruned nodes | Complete leaves | Best improvements | Result |
|---|---|---:|---:|---:|---:|---|
| Sum of remaining values (suffix) | TAKE first | **122** | 32 | 5 | 5 | 24 |
| Sum of remaining values (suffix) | SKIP first | **167** | 23 | 29 | 12 | 24 |
| Fractional relaxation | TAKE first | **21** | 4 | 2 | 5 | 24 |
| Fractional relaxation | SKIP first | **93** | 20 | 17 | 12 | 24 |

**How to read the table:**
- Holding suffix bound fixed, switching **SKIP→TAKE** drops visited nodes from 167 to 122 on this dataset.
- Holding TAKE-first fixed, switching **suffix→fractional** drops visited nodes from 122 to 21.
- Holding SKIP-first fixed, switching suffix→fractional drops nodes from 167 to 93.
- **All four return value 24**, with optimal item set `[2,3,6]`.

**Do not compare "pruned nodes" in isolation.** Fractional TAKE-first reports only 4 pruned nodes, fewer than 32 for suffix TAKE-first, because its total visited nodes are **much smaller**: many branches were pruned high up in the tree, so nodes underneath **were never visited** and could not be counted as "pruned nodes."

**Do not confuse `visited` with actual runtime:** each node with suffix bound takes `O(1)` for bound, while fractional can take `O(n)`. The table measures **nodes**, not milliseconds; to draw absolute speed conclusions, benchmark wall-clock time on specific datasets and environments.

**Do not confuse `leaves` with valid solutions:** the program can update the incumbent at **internal nodes**, and prune branches when `UB==best` before reaching leaves. Thus "leaves reached" is not the number of solutions examined and can even be 0 in a problem whose optimum is already known.

## 10. DFS Algorithm Combining Incumbent and Bound

Pseudocode for maximization:

~~~text
search(index, usedWeight, currentValue):
    visited++

    // Selected item set is already a feasible solution.
    if currentValue > bestValue:
        bestValue = currentValue
        bestChoice = snapshot(selected)

    if index == n:
        leaves++
        return

    upper = computeUpperBound(index, usedWeight, currentValue)
    if upper <= bestValue:
        pruned++
        return

    if order == TAKE_FIRST:
        tryTake(index)
        trySkip(index)
    else:
        trySkip(index)
        tryTake(index)
~~~

In `tryTake`, descend only when the item fits remaining capacity; when descending, mark `selected[index]=true`, call `search(index+1,...)`, and then **undo**. In `trySkip`, `selected[index]` stays false and call `search(index+1,...)`.

**Invariant:** at the start of every call, `bestValue` is the value of a feasible solution already found; hence `bestValue` **never decreases**. When pruning due to `UB≤bestValue`, no unexplored solution in the subtree can increase `bestValue`. Therefore pruning is safe for finding **one optimal solution**.

### Why Isn't Updating at Internal Nodes Wrong?

The set selected from items before `index` can always be completed into a solution by **skipping all undecided items**. Thus `currentValue` is the value of a solution **complete in terms of feasible item sets**, even though the remaining skip choices have not been expanded into separate calls. If another problem requires **choosing exactly k items** or satisfying leaf-only constraints, do not update the incumbent at every internal node this way.

### Equivalent Pruning Condition in Minimization

If the goal is **minimization**, incumbent `best` is a **global upper bound** on the optimal value, and at each node we must compute a **lower bound LB** for all complete solutions:

\[
LB(node)\ge best\ \Longrightarrow\ \text{prune}.
\]

Never mechanically apply maximization's `UB≤best` to minimization. "Tighter bound" here typically means **a higher LB that still never exceeds what is achievable in the subtree**.

## 11. Complete Java 17+: Changing Two Choices While Preserving Correctness

The program below uses:
- **Enum `Order`:** `TAKE_FIRST` and `SKIP_FIRST`.
- **Enum `Bound`:** `SUFFIX` and `FRACTIONAL`.
- **`Item`** with original integer ID, weight, and value.
- **`Stats`** recording best value, item indices, visited, pruned, leaves, and `best` improvements.
- One shared **`Solver`** across all four configurations, so counts share identical definitions for fair comparison.

Input arrays are **never mutated**. The code sorts `Item` copies by descending density using **`long` integer cross-multiplication**, avoiding misordering from `double` division. Multiplying two non-negative `int`s up to ~2.147 billion fits in `long` when cast before multiplying.

For the fractional bound, the code uses \(\lfloor remaining\cdot value/weight\rfloor\) on the partial item; since values are non-negative integers, this is a safe integer bound as proved, **not a fractional item choice in a real solution**.

Save as **`BranchBoundOrderAndBoundsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class BranchBoundOrderAndBoundsDemo {
    private BranchBoundOrderAndBoundsDemo() {
    }

    enum Order {
        TAKE_FIRST, SKIP_FIRST
    }

    enum Bound {
        SUFFIX, FRACTIONAL
    }

    record Item(int id, int weight, int value) {
    }

    record Stats(long best, List<Integer> items,
                 long visited, long pruned,
                 long leaves, long updates) {
    }

    static final class Solver {
        private final Item[] items;
        private final int capacity;
        private final Order order;
        private final Bound boundKind;
        private final long[] suffix;
        private final boolean[] selected;

        private long best = 0;
        private List<Integer> bestItems = List.of();
        private long visited = 0;
        private long pruned = 0;
        private long leaves = 0;
        private long updates = 0;

        Solver(int[] weights, int[] values, int capacity,
               Order order, Bound boundKind) {
            if (weights == null || values == null
                    || weights.length != values.length
                    || capacity < 0 || order == null
                    || boundKind == null) {
                throw new IllegalArgumentException("Invalid input");
            }

            this.capacity = capacity;
            this.order = order;
            this.boundKind = boundKind;

            items = new Item[weights.length];
            for (int i = 0; i < weights.length; i++) {
                if (weights[i] <= 0 || values[i] < 0) {
                    throw new IllegalArgumentException(
                            "Weights must be positive, values nonnegative");
                }
                items[i] = new Item(i, weights[i], values[i]);
            }

            // Higher a.v/a.w ratio first, without using double.
            Arrays.sort(items, (a, b) -> {
                long av = (long) a.value() * b.weight();
                long bv = (long) b.value() * a.weight();
                int cmp = Long.compare(bv, av);
                return cmp != 0
                        ? cmp : Integer.compare(a.id(), b.id());
            });

            selected = new boolean[items.length];
            suffix = new long[items.length + 1];
            for (int i = items.length - 1; i >= 0; i--) {
                suffix[i] = Math.addExact(suffix[i + 1],
                                           (long) items[i].value());
            }
        }

        private void rememberIfBetter(long currentValue) {
            if (currentValue <= best) {
                return;
            }
            best = currentValue;
            updates++;

            List<Integer> ids = new ArrayList<>();
            for (int j = 0; j < items.length; j++) {
                if (selected[j]) {
                    ids.add(items[j].id());
                }
            }
            ids.sort(Integer::compareTo);
            bestItems = List.copyOf(ids);
        }

        // Loose bound: pretend all remaining values can be taken.
        private long suffixUpper(int index, long currentValue) {
            return Math.addExact(currentValue, suffix[index]);
        }

        // Tighter bound: solve fractional relaxation on remaining items.
        // Costs and values are integers, so floor(real bound) is safe.
        private long fractionalUpper(int index, int usedWeight,
                                     long currentValue) {
            int remaining = capacity - usedWeight;
            long upper = currentValue;

            for (int j = index; j < items.length && remaining > 0; j++) {
                Item item = items[j];

                if (item.weight() <= remaining) {
                    upper = Math.addExact(upper,
                                           (long) item.value());
                    remaining -= item.weight();
                } else {
                    long numerator = (long) remaining * item.value();
                    upper = Math.addExact(upper,
                                         numerator / item.weight());
                    break;
                }
            }
            return upper;
        }

        private void tryTake(int index, int usedWeight,
                             long currentValue) {
            Item item = items[index];
            if (item.weight() > capacity - usedWeight) {
                return;
            }

            selected[index] = true;
            dfs(index + 1, usedWeight + item.weight(),
                Math.addExact(currentValue, (long) item.value()));
            selected[index] = false;
        }

        private void trySkip(int index, int usedWeight,
                             long currentValue) {
            dfs(index + 1, usedWeight, currentValue);
        }

        private void dfs(int index, int usedWeight, long currentValue) {
            visited++;
            rememberIfBetter(currentValue);

            if (index == items.length) {
                leaves++;
                return;
            }

            long upper = (boundKind == Bound.SUFFIX)
                    ? suffixUpper(index, currentValue)
                    : fractionalUpper(index, usedWeight, currentValue);

            // Need only one optimal solution; no need for ties.
            if (upper <= best) {
                pruned++;
                return;
            }

            if (order == Order.TAKE_FIRST) {
                tryTake(index, usedWeight, currentValue);
                trySkip(index, usedWeight, currentValue);
            } else {
                trySkip(index, usedWeight, currentValue);
                tryTake(index, usedWeight, currentValue);
            }
        }

        Stats solve() {
            dfs(0, 0, 0L);
            return new Stats(best, bestItems,
                             visited, pruned, leaves, updates);
        }
    }

    private static Stats solve(int[] weights, int[] values,
                               int capacity, Order order, Bound bound) {
        return new Solver(weights, values, capacity, order, bound)
                .solve();
    }

    private static void show(String label, Stats s) {
        System.out.println(label
                + ": best=" + s.best()
                + ", items=" + s.items()
                + ", visited=" + s.visited()
                + ", pruned=" + s.pruned()
                + ", leaves=" + s.leaves()
                + ", updates=" + s.updates());
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4, 5, 9, 7, 6, 3};
        int[] values = {3, 4, 5, 8, 10, 9, 11, 3};
        int capacity = 15;

        show("Suffix + TAKE", solve(weights, values, capacity,
                Order.TAKE_FIRST, Bound.SUFFIX));
        show("Suffix + SKIP", solve(weights, values, capacity,
                Order.SKIP_FIRST, Bound.SUFFIX));
        show("Fractional + TAKE", solve(weights, values, capacity,
                Order.TAKE_FIRST, Bound.FRACTIONAL));
        show("Fractional + SKIP", solve(weights, values, capacity,
                Order.SKIP_FIRST, Bound.FRACTIONAL));

        show("Empty", solve(new int[] {}, new int[] {}, 0,
                Order.TAKE_FIRST, Bound.FRACTIONAL));
        show("Zero capacity", solve(new int[] {5},
                new int[] {10}, 0,
                Order.TAKE_FIRST, Bound.FRACTIONAL));
    }
}
~~~

Compile/run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 BranchBoundOrderAndBoundsDemo.java
java BranchBoundOrderAndBoundsDemo
~~~

Stdout (exact statistics depend on the order/counting definitions in the code):

~~~text
Suffix + TAKE: best=24, items=[2, 3, 6], visited=122, pruned=32, leaves=5, updates=5
Suffix + SKIP: best=24, items=[2, 3, 6], visited=167, pruned=23, leaves=29, updates=12
Fractional + TAKE: best=24, items=[2, 3, 6], visited=21, pruned=4, leaves=2, updates=5
Fractional + SKIP: best=24, items=[2, 3, 6], visited=93, pruned=20, leaves=17, updates=12
Empty: best=0, items=[], visited=1, pruned=0, leaves=1, updates=0
Zero capacity: best=0, items=[], visited=1, pruned=1, leaves=0, updates=0
~~~

### Explaining the Statistics

- **`visited`:** increments at the **start of a `dfs` call**. An overweight TAKE branch does not create a call, so it does not count toward `visited`.
- **`pruned`:** increments at `dfs` calls whose upper bound does not exceed `best`; **no** children are generated afterward.
- **`leaves`:** increments when `index==n`. This leaf count is **not** necessarily the number of feasible solutions used as incumbents.
- **`updates`:** increments each time `currentValue` is **strictly greater than** `best` and recorded. Tied solutions do not change `best`.
- **`items`:** original IDs, sorted ascending for display; items are actually examined in descending density order, so the output index sequence is not the trial order.
- **`Empty`:** no items; the root `dfs` is simultaneously a leaf, `best=0` and the single solution is the empty set.
- **`Zero capacity`:** one item weighing 5 yet `W=0`; fractional bound is 0 right at the root, so the root is pruned. The empty set remains the optimal solution of value 0, even though the program never reaches a leaf.

### Distinguishing Educational Limits from Production Systems

The code uses recursive DFS and in-memory arrays. For very large n, node count can grow exponentially and stack depth `O(n)` can cause high runtime or stack overflow; production systems may need iterative representations or search-budget management.

`Math.addExact` detects `long` overflow in value sums. Meanwhile, products of two positive `int`s in density comparisons and fractional terms are cast to `long` **before multiplying**, preventing `int` overflow. For arithmetic beyond `long` or real-valued variants, use different numeric types/bounds and re-prove safety.

The program guarantees one optimal solution under contract `w>0, v≥0, W≥0`; it **does not** list all tied optimal solutions, reject/handle negative values differently, or provide mid-search cancellation.

## 12. Why Does the Code Above Still Find the Exact Optimum?

This can be proved via invariants and safe pruning.

### 12.1. Incumbent Validity

Initially `best=0` represents the empty set, valid when `W≥0`. Every `dfs` call is created only from:
- SKIP without increasing weight.
- TAKE only when `w[index]≤W−usedWeight`.

Hence every `selected` set at a node is valid, with `currentValue` equal to the exact sum of values of taken items. `rememberIfBetter` updates `best` only with `currentValue` of a valid set. Therefore `best` is always **the value of a feasible solution**, never exceeding the true optimum.

### 12.2. Suffix Bound Validity

With non-negative item values, any selection of remaining items adds value at most the sum of all remaining items' values. Thus `UB_suffix` is an upper bound on all complete solutions from the node.

### 12.3. Fractional Bound Validity

Any remaining 0/1 subset is a valid plan for the fractional problem allowing fractions in `[0,1]`. The fractional optimum computed by prioritizing high density is no lower than the 0/1 optimum. Flooring a real bound preserves the inequality for **integer objectives**, because if an integer optimum does not exceed a real number, it does not exceed the floor of that number.

### 12.4. Never Missing an Improving Solution

If a node is **not pruned**, the algorithm tries TAKE (if capacity fits) and SKIP in one of the two orders. Both branches cover all subsets of remaining items. Thus every valid choice is either visited or belongs to a pruned subtree.

If a subtree is pruned, every solution inside it has value at most `UB≤best`. They cannot improve `best`. When DFS completes, no unexplored solution can beat the incumbent, so `best` is the **global optimal value**.

**Why doesn't order affect correctness?** TAKE-first and SKIP-first merely swap the order of checking two branches, never discarding a branch without `UB≤best` proof. Once traversal finishes, both preserve full coverage of the solution space.

### 12.5. Correctness of the Item List

Whenever `best` improves, the program snapshots original IDs of `selected`, rather than keeping a mutable reference to the backtracking array. IDs never duplicate because each item is decided once, and their total weight never exceeds W. Because every update saves the list matching the new `currentValue`, the final `bestItems` list has exact value `best`.

On the sample dataset, `best=24` and `items=[2,3,6]` give total weight `4+5+6=15` and total value `5+8+11=24` — both within capacity and optimal.

## 13. When Is the Fractional Bound Truly Worth It?

A bound is worthwhile when the **benefit of reduced node visits** outweighs **bound computation and preprocessing costs**.

### Favorable Cases

- **Tight capacity** relative to total weight of many items: suffix bound pretends all items can be taken, becoming very loose.
- **Clear density differences:** fractional relaxation quickly sees only a few items can fill capacity with maximum value.
- **Deep branches with similar configurations:** early pruning at one node eliminates a huge subtree.
- **Strong incumbent already known:** tight bounds more easily produce `UB≤best`.

### Low-Benefit Cases

- **W large enough to fit all items:** both bounds often equal total value, and the problem can be solved directly by taking all non-negative-value items.
- **Very small n:** scanning `O(n)` items for fractional at every node may cost more than saving a few nodes.
- **Suffix bound already tight:** e.g., very few items remain or remaining items all fit; fractional and suffix hardly differ.
- **Extra constraints absent from the relaxation:** fractional bound remains valid if the relaxation truly relaxes all constraints, yet can be loose because it ignores those other conditions.

Benchmark across diverse real input classes, not just a single sample case. When reporting measurements, specify **node counts, bound calls, runtime, dataset, branch order, and initial incumbent**, because metrics are incomparable when measurement conditions differ.

## 14. DFS, Best-First, and Open-Node Selection Policies

The Java example uses **DFS**, so active state depth is `O(n)`. Queue selection policies can be swapped:
- **DFS:** processes one branch deeply then backtracks; uses recursion stack or explicit stack. Can find a complete solution early with low search memory.
- **Best-first:** prioritizes the node with the **largest upper bound** in maximization, usually via a priority queue. The idea is exploring the highest-potential node first to raise `best` and reduce expansions.
- **Breadth-first:** processes by depth; easy to describe yet can hold very many unprocessed nodes in RAM.

**Best-first is not a magic guarantee:** it may hold many open nodes in the priority queue and pays `O(log M)` per heap operation for M open nodes. A loose bound also misleads the priority queue into prioritizing branches that only look promising. Reordering nodes with heuristics never replaces the requirement for a **valid bound**.

With best-first, a strong termination rule applies: if `incumbent ≥ largest upper bound of all open nodes`, no branch can improve the incumbent. Still, all open nodes must be tracked, proven bounds used, and ties handled per output rules.

In minimization, best-first usually prioritizes the **node with the smallest lower bound**; inequality signs flip accordingly.

## 15. Mistakes That Break Correctness or Skew Measurements

1. **Using a greedy solution's value as the upper bound in maximization.** A greedy solution is only a lower bound; using it as UB can prune better solutions.
2. **Computing fractional bounds on items not properly sorted by density**, while still applying the "take in order" loop and assuming it is the fractional optimum. An arbitrary fractional solution is **not** a safe upper bound for 0/1.
3. **Using floating-point and rounding in the wrong direction**, making UB lower than achievable optima. With non-negative integer values, the code's integer floor division has its own proof.
4. **Forgetting to add `currentValue`** to UB, counting only remaining possible profit. The bound becomes too low and prunes wrongly.
5. **Forgetting to subtract `usedWeight`** when finding remaining capacity. The bound miscalculates remaining space, becoming too high or too low depending on the formula.
6. **Computing `suffixValue` over the wrong item set** (e.g., original array indices while DFS traverses the sorted array).
7. **Not checking incumbent feasibility:** an inflated `best` from an overweight subset can falsely prune all valid branches.
8. **Updating incumbent at internal nodes when the current subset is not yet feasible** for a problem requiring k items or global constraints.
9. **Pruning when `UB≥best`** in maximization — reversing the inequality and discarding promising branches.
10. **Stopping DFS at the first solution found** in optimization; that is find-first, not branch-and-bound proving optimality.
11. **Assuming `UB==best` proves no other tied optimum exists.** Valid for discarding branches when one solution suffices, insufficient when all must be listed.
12. **Failing to undo `selected` after TAKE**, leaking items from an earlier branch into the SKIP branch.
13. **Not snapshotting `bestItems` when `best` increases** or aliasing the mutable `selected` array, making the final solution mismatch `best`.
14. **Failing to handle `n=0` or `W=0`:** the empty set is valid; the bound can prune right at the root and still be right.
15. **Using negative values with suffix/fractional bounds not designed for negatives.** Definitions and relaxations must be adjusted; the example rejects `v<0`.
16. **Using `int` for density cross-multiplication** and overflowing; cast to `long` before multiplying.
17. **Confusing a large `pruned` count with a better algorithm** while ignoring indirectly skipped subtrees and actual `visited` counts.
18. **Comparing runtimes between versions with different sort orders or initial incumbents** and attributing the difference solely to one factor.
19. **Thinking `visited` counts leaves/solutions:** `visited` counts every call, including internal and pruned nodes.
20. **Thinking fewer nodes always means faster:** a tight bound can be too expensive to compute, especially at small n.
21. **Confusing "tight bound" with "aggressive pruning regardless of correctness."** A bound may discard branches only when it is a proven limit.
22. **Claiming optimality when timed out or cancelled before finishing/pruning the tree.** Without a termination certificate, you only have the best current incumbent, not proven optimality.

## 16. Testing and Independent Cross-Checking

For small n, enumerate all \(2^n\) subsets via bitmask, compute total weight and value, and take the max value among subsets with `weight≤W`. This is a **testing oracle** for B&B.

A test suite should verify:
1. All four combinations **SUFFIX/FRACTIONAL × TAKE_FIRST/SKIP_FIRST** return the same optimal value.
2. `bestItems` has no duplicate IDs, every ID lies in `[0,n)`, total weight `≤W`, and total value equals `best`.
3. With `n=0` or `W=0`, answer is 0 with the empty set.
4. When W holds all items, optimal value equals the sum of all values (`v≥0`).
5. When every item is heavier than W, the empty set is optimal; root fractional bound can be 0 if `W=0`.
6. With many equal-density items, deterministic ID tie-breaking works; optimal value never depends on sort stability.
7. When only 0-value items exist, `best=0` is optimal; no need to list all 0-value sets.
8. On small random cases, compare B&B against brute force to catch invalid bound pruning.
9. Node statistics follow consistent definitions, never mixing "nodes generated" with "calls entering `dfs`."
10. If large inputs could overflow, detect it or use wider types, never accepting weird negative outputs.

**A tiny sanity check showing why valid bounds matter:** with `W=10` and items `(9,19)`, `(5,10)`, `(5,10)`, greedy picks 19, yet brute force confirms 20. If a wrong "bound" makes DFS prune the branch with both weight-5 items, returning 19 is **wrong**, no matter how fast it runs.

**Checking empirical counts:** the table in Section 9 measures **this exact Java program** under its stated inputs and policies. Changing a detail such as updating `best` at leaves vs. internal nodes changes `visited`/`pruned`/`leaves`/`updates`; that does not mean the new version is wrong as long as the optimal solution and bound validity hold.

## 17. Self-Check Questions

**Question 1.** In maximization, how do incumbent and upper bound differ?

**Answer:** The incumbent is the value of **a known feasible solution**, so it never exceeds the global optimum. A node's upper bound is an **upper limit** on every complete solution from that node. Pruning is allowed when `UB≤incumbent` if only one optimal solution is needed.

**Question 2.** Why can trying TAKE first reduce DFS node counts?

**Answer:** It can produce a high-value solution early, raising the incumbent. Later branches more often satisfy `UB≤incumbent` and get pruned. Still, TAKE-first is not guaranteed to beat SKIP-first on every dataset.

**Question 3.** Is the root suffix bound 53 in the running example valid?

**Answer:** Yes, because all `v≥0` so no subset can exceed the sum of all item values 53. It is **very loose**, since most combinations exceed `W=15`.

**Question 4.** Why does fractional relaxation give a valid UB for 0/1 knapsack?

**Answer:** The fractional problem allows partial items, having a wider solution set than 0/1. Thus the fractional optimum is no smaller than the remaining 0/1 optimum. After density sorting, taking the best whole items plus a fraction of the next yields the fractional optimum.

**Question 5.** At the root of the running example, what is the integer fractional bound?

**Answer:** Taking items `[6,3,0]` gives value 22, leaving 2 weight units and taking 2/3 of item 1 for 8/3 more. Exact bound `24+2/3`; since 0/1 values are integers, the integer bound is **24**.

**Question 6.** Does a fractional bound smaller than suffix guarantee faster execution?

**Answer:** Not strictly. It generally reduces expanded nodes, yet costs `O(n)` per bound calculation in the simple version compared to `O(1)` for suffix.

**Question 7.** Why is `pruned` for fractional TAKE smaller than suffix TAKE in the statistics table even though it is better?

**Answer:** Fractional prunes earlier at higher nodes, so many lower nodes **are never visited** and cannot be counted as pruned. Evaluate `visited` and runtime instead of `pruned` alone.

**Question 8.** If all solutions achieving the optimal value must be listed, can we prune when `UB==best`?

**Answer:** Not by default, because the subtree might contain another solution achieving `best`. Pruning conditions must be adjusted so required tied optima are not lost.

**Question 9.** What must item-list reconstruction in DFS store?

**Answer:** The current `selected` state and a **copy of item IDs** whenever `best` improves. Storing only a mutable reference before backtracking causes the recorded list to mutate.

**Question 10.** For minimization, what is the equivalent pruning condition?

**Answer:** Compute a **lower bound** for all solutions in the subtree and prune when `LB≥best`, where `best` is the cost of a known feasible solution.

**Question 11.** Does sorting by density and TAKE-first prove the first solution found is optimal?

**Answer:** No. 0/1 knapsack may have another subset fitting capacity better; density is only a fast search heuristic and the basis of the fractional bound, not a proof of 0/1 optimality.

**Question 12.** If search exceeds a time limit, can the current `best` be reported as optimal?

**Answer:** Only if there is proof that no unexplored node can improve `best`, e.g., all `UB≤best`. If open branches remain with `UB>best`, `best` is only the **best known solution**, not necessarily optimal.

**Key takeaway:** Branch and bound wins through **finding a good feasible solution early** plus **valid, tight bounds**. Branch order decides when the incumbent rises; bound tightness decides which branches can be provably discarded. The same valid algorithm can visit vastly different numbers of nodes, yet you must never trade **bound safety** for speed and still claim optimality.
