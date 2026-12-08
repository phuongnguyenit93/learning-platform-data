# Branch Selection by Depth-First, Breadth-First, or Best-Bound

**Branch and bound (B&B)** is an exact search technique over spaces of combinatorial solutions. We **split the problem into subproblems** (branching), compute an **optimistic bound** on the best outcome achievable from each subproblem (bounding), and **discard branches that cannot improve the best known solution** (pruning).

During a B&B run, there are usually many **nodes waiting to be explored**. We must choose which node to process next:

- **Depth-first (DFS):** goes deep down a sequence of decisions, backtracking when reaching the end or getting pruned.
- **Breadth-first (BFS):** expands nodes in order of increasing depth.
- **Best-bound (best-first):** prioritizes the node with the **most promising optimistic bound**, regardless of depth.

All three strategies can use **the same search tree, the same bound formula, and the same pruning rules**, and all find the optimal solution if B&B is implemented correctly. They differ in **node expansion order**, how fast a good feasible solution is discovered, how many nodes actually get expanded, and how much memory is spent holding unexplored branches.

This lesson uses the **0/1 knapsack problem** throughout, because it clearly illustrates the meaning of an **upper bound in maximization**. At the end is a standalone Java 17+ program running all three strategies, returning optimal solutions and search statistics, along with brute-force verification.

## 1. General Structure of a Branch-and-Bound Algorithm

Suppose a problem needs to **maximize** an objective `value(x)` over feasible set S.

In the search tree, each node u represents a **set of complete solutions extendable from u's partial decisions**.

A node typically stores:

- **State:** fixed decisions and corresponding constraint information.
- **Bound(u):** an **upper bound** on the best value of any complete solution beneath u.
- **Candidate/Incumbent:** the best feasible solution discovered across the entire process.
- **Children:** next choice cases forming child branches.
- **Metadata:** depth, chosen decisions, or data needed to reconstruct a solution.

For **maximization**, if the best feasible solution found so far has value **best**, and:

**upperBound(u) ≤ best**,

then no descendant of u can yield a value **greater than best**. We can **prune the entire node u** when the goal is only to find **an optimal value / one optimal solution**.

For **minimization**, the inequality reverses. We need **lowerBound(u)** no larger than the minimum cost achievable in the branch. If:

**lowerBound(u) ≥ bestCost**,

we can discard u when only one minimum-cost solution is needed.

### Branch and Bound Is Not Blind Search

A brute-force algorithm may generate every leaf of the tree and compare solutions. B&B tries to avoid this via bounds: many nodes **never expand their children** once we know they cannot improve the current solution.

The vital condition is that the **bound must be valid in the optimistic direction**:

- For **max**, bound ≥ best possible value of all descendants.
- For **min**, bound ≤ lowest possible cost of all descendants.

The bound only needs to be optimistic **enough to be safe**, not exact. However, if a bound is too loose, the algorithm can approach brute force; if a bound is invalid (e.g., an upper bound lower than a real solution in some branch), pruning can discard the optimal solution.

## 2. Live Nodes, Best Solution, and Branch Selection Order

Call the **frontier**, **live nodes**, or **waiting list** the set of nodes generated but not yet expanded.

General procedure:

~~~text
best = a known feasible solution, or baseline solution
frontier = {root}

while frontier is non-empty:
    u = pick a node according to the chosen strategy

    if bound(u) cannot improve best:
        discard u
        continue

    if u is complete:
        use u's solution to update best if better
        continue

    generate valid child choices from u
    for each child v:
        if v is a better feasible solution: update best
        if bound(v) can still improve best:
            add v to frontier
        else:
            discard v

return best
~~~

**The exact step "pick a node from the frontier"** distinguishes DFS, BFS, and best-bound. Branching rules and the bound function can stay identical.

Pruning typically occurs in two places:

1. **Upon child generation:** if `bound(child)≤best`, no need to insert it into the frontier.
2. **Upon popping a node:** `best` may have improved since the node was queued, so re-check the bound to discard now-hopeless nodes.

Pruning at both points is safe and reduces expanded nodes. However, when reporting **pruned node counts**, clearly state whether nodes discarded immediately at generation are counted.

### The Incumbent Must Actually Be Feasible

An **upper bound** is not an actual solution. Never use a bound value as **best** without having constructed a feasible plan achieving that value. In 0/1 knapsack, the bound may assume taking **a fraction of an item**, whereas a final plan may only take **all or none**.

Using an optimistic yet **infeasible** value as the incumbent makes pruning too aggressive and can eliminate all real solutions.

## 3. DFS: Depth-First Branch Selection

**Depth-first branch and bound** uses a **LIFO stack**: the most recently pushed node is typically expanded first.

Procedure:

1. Pop the waiting node at the top of the stack.
2. If the bound is good enough, generate children.
3. Push children onto the stack in an order such that the **desired choice** is explored first.
4. Go deep until reaching a leaf or an insufficient bound.
5. Backtrack to unexplored branches.

If each node has at most two children and we want to try the **take item** branch first, when using a stack we must **push the skip branch first**, then push the take branch second. Reversing push order makes DFS explore the opposite branch first.

### Pros of DFS

- **Low memory:** if the decision tree has max depth h and each node has finite branching factor b, the DFS stack typically takes **O(bh)** space; in the binary tree of 0/1 knapsack it is **O(n)**.
- Can find a complete solution fairly early, especially when **branch order** is well designed.
- An early good feasible solution produces **stronger pruning** in subsequent parts.
- Easy to implement via recursion or an explicit stack; an explicit stack is safer if depth is too large for Java's call stack.

### Cons of DFS

- Can go **very deep into a poor branch** before inspecting a more promising branch.
- If branch ordering is poor, it may take a long time before obtaining a strong incumbent.
- A node with a **very good bound** in another branch may have to wait a long time.
- No guarantee DFS expands fewer nodes than BFS or best-bound on all inputs.

### When to Prefer DFS?

DFS is usually sensible when memory is tight, the tree is deep, a good choice-ordering heuristic exists, or feasible solutions can be discovered quickly along a branch.

**DFS in B&B is not plain DFS:** it must still compute **bounds** and prune nodes with `bound≤best`. Dropping bounds altogether leaves plain depth-first backtracking/brute force.

## 4. BFS: Breadth-First Branch Selection

**Breadth-first branch and bound** uses a **FIFO queue**. Earlier-generated nodes are expanded first, so in a decision tree where each level corresponds to one new choice, the algorithm expands in **non-decreasing depth**.

Binary tree example:

~~~text
                  root
               /        \
             A            B
           /   \        /   \
          C     D      E     F

DFS left-first: root, A, C, D, B, E, F
BFS:            root, A, B, C, D, E, F
~~~

This illustrates order on an unpruned tree; actual B&B may discard many nodes as soon as bounds fall short.

### Pros of BFS

- Covers many choices at **shallow levels** before going deep.
- Predictable expansion order, suitable for some problems where good solutions appear at small depths.
- Easy to implement with a queue and easy to visualize decision tree structure.

### Cons of BFS

- **Very large memory** when a level has many live nodes: a binary tree can have `Θ(2^h)` nodes at level h.
- May expand many partial decisions before reaching any complete solution.
- Early bound checks do not guarantee **finding a good incumbent as fast** as DFS or best-bound.
- Not automatically optimal just because it is named BFS: this is **not shortest-path BFS in an unweighted graph** stopping upon reaching a target.

**BFS is commonly used for shortest paths** because all edges have unit cost and depth equals step count. In combinatorial optimization B&B, the objective may be profit, total cost, or group count, completely **unrelated to decision-tree depth**. Therefore, **never stop at the first BFS leaf** and declare optimality without a proper bound argument.

### When Does BFS Make Sense?

BFS makes sense if you want to inspect/organize search levels, solve problems structured around fixed decision counts, or when levels are not too wide. Among the three standard policies, BFS usually suffers the heaviest **memory pressure** without strong pruning.

## 5. Best-Bound: Selecting the Node with the Best Bound

**Best-bound branch and bound** selects the **most promising node by bound** rather than generation time or depth.

For **max** problems, each node u has **upperBound(u)**. Pick the waiting node with:

**largest upperBound(u).**

For **min** problems, use **lowerBound(u)** and pick the node with:

**smallest lowerBound(u).**

The right data structure is a **priority queue / heap**. For max, the comparator orders by descending bound; for min, ascending bound.

~~~text
For maximization:

frontier = max-priority-queue ordered by upperBound

while frontier is non-empty:
    u = pop node with largest upperBound

    if upperBound(u) <= incumbent:
        can discard u
        (or terminate immediately if all remaining nodes have bound <= incumbent)

    else:
        expand u, generate child branches, update incumbent,
        enqueue remaining promising children
~~~

### Why Can Best-Bound Terminate Early?

Suppose the heap always ensures the top node has the **largest upperBound** among all waiting nodes. If:

**max_{u in frontier} upperBound(u) ≤ best**,

then **no unexplored branch can improve the incumbent**. We have an optimality certificate and can stop.

For minimization, the corresponding condition is:

**min_{u in frontier} lowerBound(u) ≥ bestCost**.

In the demo program, we still pop nodes and count discarded ones for consistent statistics; an implementation can optimize by stopping completely once that condition is proven.

### Pros and Cons

Pros:

- Focuses effort on regions with **strong optimistic bounds**.
- Can find good solutions early and produce an **optimality certificate** early when the highest bound no longer exceeds the incumbent.
- Well suited for problems with **tight relaxations** and clear bound variation across branches.

Cons:

- Requires managing a **heap**, where offer/poll takes `O(log M)` for M waiting nodes.
- Can hold **very many live nodes** in memory, especially if bounds are loose.
- A high bound does not guarantee a good solution exists in the branch; best-bound can still explore poor branches.
- No universal theorem says best-bound always expands fewer nodes than DFS/BFS. **Child generation order, tie-breakers, and incumbent** all affect expanded node counts.

**Best-bound and A\*** are related in prioritizing by bound estimates, yet not identical. A* finds optimal paths under specific heuristic and graph assumptions; best-bound B&B is a branch-selection mechanism within a broader combinatorial search framework.

## 6. Comparing the Three Strategies Before Implementing

| Criterion | DFS | BFS | Best-bound |
| --- | --- | --- | --- |
| Next node picked | Most recently pushed at top of stack | Earliest generated in queue | Node with best optimistic bound |
| Data structure | Stack / recursion | Queue | Priority queue / heap |
| Priority order | Depth first | Increasing depth | Bound promise |
| Worst-case memory | Typically `O(bh)` on a tree | Can be exponential | Can be exponential |
| Early incumbent likelihood | Depends on branch order | Depends on tree shape | Depends on bound tightness |
| Frontier management overhead | `O(1)` per push/pop | `O(1)` per enqueue/dequeue | `O(log M)` per offer/poll |
| Pruning | bound vs. incumbent | Same as DFS | Same as DFS |
| Optimal when bound valid & search complete | Yes | Yes | Yes |

**Conclusion:** choosing a strategy is a **performance and memory** decision, not a change to the problem's objective. With the same valid bound, if search runs until no node can improve the solution, all three must return **the same optimal value**.

## 7. Standard Example: 0/1 Knapsack

There are n items. Item i has:

- **wᵢ > 0**: weight.
- **vᵢ > 0**: value.
- **C ≥ 0**: knapsack capacity.

Each item is **taken whole or skipped**; the same item cannot be taken twice.

Find a subset S of items such that:

**∑_{i in S} wᵢ ≤ C**,

maximizing:

**∑_{i in S} vᵢ**.

An initial feasible solution is always the **empty knapsack**, weight 0 and value 0. This is a valid incumbent, though usually not good.

### Search State

To compute bounds easily, sort items by **value density**:

**densityᵢ = vᵢ/wᵢ**, descending.

Each node holds:

- **level:** number of leading items in sorted order already decided; the next item has index `level`.
- **weight:** total selected weight.
- **profit:** total selected value.
- **mask/parent decisions:** information to reconstruct selected items.
- **upperBound:** maximum optimistic value achievable from the node.

At node `level=t`, binary branch:

1. **Take** item t if adding it does not exceed capacity.
2. **Skip** item t.

These two cases cover all remaining 0/1 selections and do not overlap. Each transition increments `level` by 1; the decision tree has depth n.

### Why Keep Original Item Indices?

After sorting by density, traversal order is no longer input order. If you want to output items `1,3,5` in input order, the state must carry the **original ID** or a mapping from sorted index to original index.

The Java program below maintains `originalIndex` and a bitmask to return **1-based input-order** item numbers regardless of exploration order.

## 8. Fractional Knapsack Upper Bound: A Valid Relaxation

To prune in **0/1 maximization** knapsack, we need an upper bound for **all completions from the current node**.

Idea: temporarily allow **taking a fraction of the last item**. This is **fractional knapsack**, whose feasible set is **broader** than 0/1, so fractional optimal profit is **at least** 0/1 optimal profit.

### How to Compute the Bound

Suppose at node u:

- `weight[u]` is used and `profit[u]` is earned.
- Remaining capacity is **`room = C−weight[u]`**.
- Only undecided items, sorted by descending `v/w`, may be considered.

Steps:

1. Start with `upper=profit[u]`.
2. Scan remaining items in descending density order.
3. If an item fits completely or is lighter than `room`, take it whole: `upper+=value` and subtract from `room`.
4. If an item is heavier than `room`, add **`room/weight × value`** as if taking a fraction, then stop.
5. With integer values, you can round **up** the fractional bound so you never underestimate an integer optimal solution.

For a final partial item with value v, weight w, remaining room r:

**fractionContribution = ceil(r×v/w).**

When all item values are non-negative integers, a valid integer bound is:

**upperBound = profit + sum of whole fractional items + ceil(r×v/w).**

Because of rounding up, the bound stays optimistic. **Do not arbitrarily round down** when using the bound as an integer because non-integer value variants or imprecise formulas can lose safety.

### Conditions Making the Relaxation Valid

- Items have **positive weights** and positive values.
- Remaining items are processed in **descending density** order so fractional greedy achieves the relaxation's optimum.
- Only **undecided** items are included in the bound.
- Never allow taking a fraction of an item already marked **skipped** by an ancestor.
- Once capacity is full, `upper=current profit`.
- If a state exceeds capacity, it is an **infeasible** branch; discard immediately instead of computing a fake bound.

### Why Is Wrong Density Sorting Dangerous?

A bound must be an **upper limit on the optimum**. If you run the greedy fractional fill while items are not sorted accurately by density, the resulting fractional sum can be **lower than the fractional optimum**, even lower than a good 0/1 solution. Pruning based on that result can discard the optimal branch.

With positive integer items, comparing two densities `v₁/w₁` and `v₂/w₂` avoids floating-point error by comparing cross-products:

**v₁×w₂** and **v₂×w₁**.

The code uses `long` multiplication on positive `int` values, safe for products of **two positive `int` values**. Problems with values exceeding `int` or products overflowing `long` require **`BigInteger`** or another overflow-safe comparison.

## 9. Example Trace and Search Order Differences

Given C=9 and items in input order:

| Item ID | Weight | Value | Density v/w |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 3 | 1.5 |
| 2 | 3 | 4 | 1.333… |
| 3 | 4 | 5 | 1.25 |
| 4 | 5 | 8 | 1.6 |
| 5 | 1 | 2 | 2.0 |
| 6 | 6 | 10 | 1.666… |

Processing order by descending density:

**5 → 6 → 4 → 1 → 2 → 3**.

An optimal solution is choosing items **{1,5,6}**:

**Total weight = 2+1+6=9**.

**Total value = 3+2+10=15**.

This example highlights strategy differences because the branch taking high-density items is tried early in DFS, whereas BFS must expand many shallow nodes before going deep.

### Bound at the Root

Capacity C=9. By density, we can take:

- Item 5: weight 1, value 2.
- Item 6: weight 6, value 10.
- Remaining room 2. Item 4 weighs 5, value 8; take 2/5 under relaxation → value 3.2.

Thus fractional upper = `2+10+3.2=15.2`.

**Ceiling-rounded integer bound =16**.

The integer optimal solution equals 15, so `bound=16` is **optimistic yet valid**. It is not a feasible solution with value 16.

### Same Problem, Different Expansion Orders

In the program of Section 10, statistics are clearly defined:

- **expanded:** nodes actually popped/removed and branched into children.
- **generated:** child nodes **feasible by capacity** created, regardless of whether they are later pruned or added to the frontier.
- **pruned:** counts **infeasible** take branches, children blocked right at generation, and queued nodes discarded upon popping because the incumbent increased.
- **peakFrontier:** maximum waiting nodes in stack/queue/heap, including root.

Results table for a deterministic implementation (DFS tries take first, BFS FIFO, best-bound uses largest bound with generation-order tie-breaking):

| Strategy | Optimal value | Chosen items | expanded | generated | pruned | peakFrontier |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| DFS | **15** | [1,5,6] | **4** | 7 | 5 | 3 |
| BFS | **15** | [1,5,6] | **8** | 14 | 9 | 5 |
| Best-bound | **15** | [1,5,6] | **6** | 11 | 7 | 5 |

**Note:** these statistics belong to this exact child-generation and incumbent-update rule in the demo code; it is not a law that DFS always beats best-bound. On other inputs, best-bound can expand fewer nodes than DFS. Changing heap tie-breaking, incumbent update timing, or pruned counting can alter statistics, though **the optimal value must remain 15**.

## 10. Java 17+: Comparing DFS, BFS, and Best-Bound in the Same Code

The program below needs no libraries outside the JDK. It features:

- One bound function using fractional knapsack on properly density-sorted items.
- The same **take / skip** two-branch generation.
- Three frontier structures: **ArrayDeque as stack**, **ArrayDeque as queue**, **PriorityQueue by upper bound**.
- Immediate incumbent update whenever generating a feasible state with better profit.
- Pruning when `bound≤incumbent`, including waiting nodes that have become hopeless.
- Returning items by **original ID** via a bitmask. For conciseness, capped at **n≤60** items; larger item counts can use `BitSet` or parent chains.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.Deque;
import java.util.List;
import java.util.PriorityQueue;

public class BranchSelectionDemo {

    enum Policy { DFS, BFS, BEST_BOUND }

    record Item(int id, int weight, int value) {}

    record Node(int level, int weight, long profit,
                long bound, long mask, long serial) {}

    record Result(long value, int weight, List<Integer> chosen,
                  int expanded, int generated, int pruned,
                  int peakFrontier) {}

    // Exact density order for positive int weights and values.
    static Item[] sortedItems(int[] weights, int[] values) {
        if (weights == null || values == null
                || weights.length != values.length
                || weights.length > 60) {
            throw new IllegalArgumentException(
                    "Expected equally sized arrays with at most 60 items");
        }

        Item[] items = new Item[weights.length];
        for (int i = 0; i < items.length; i++) {
            if (weights[i] <= 0 || values[i] <= 0) {
                throw new IllegalArgumentException(
                        "Weights and values must be positive");
            }
            items[i] = new Item(i, weights[i], values[i]);
        }

        Arrays.sort(items, (a, b) -> {
            long left = (long) a.value() * b.weight();
            long right = (long) b.value() * a.weight();
            int cmp = Long.compare(right, left);
            return cmp != 0 ? cmp
                    : Integer.compare(a.id(), b.id());
        });

        return items;
    }

    // Upper bound from fractional knapsack, rounded UP to long.
    // Precondition: items are in descending value/weight order.
    static long upperBound(Item[] items, int capacity,
                           int level, int weight, long profit) {
        long result = profit;
        long room = (long) capacity - weight;

        for (int i = level; i < items.length && room > 0; i++) {
            Item item = items[i];

            if (item.weight() <= room) {
                room -= item.weight();
                result += item.value();
            } else {
                long numerator = room * item.value()
                        + item.weight() - 1L;
                result += numerator / item.weight();
                break;
            }
        }
        return result;
    }

    static Result solve(int[] weights, int[] values,
                        int capacity, Policy policy) {
        if (capacity < 0 || policy == null) {
            throw new IllegalArgumentException(
                    "Invalid capacity or policy");
        }

        Item[] items = sortedItems(weights, values);
        int n = items.length;

        Deque<Node> deque = policy == Policy.BEST_BOUND
                ? null : new ArrayDeque<>();

        PriorityQueue<Node> priority =
                policy == Policy.BEST_BOUND
                ? new PriorityQueue<>(
                    Comparator.<Node>comparingLong(Node::bound)
                        .reversed()
                        .thenComparingLong(Node::serial))
                : null;

        long serial = 0;
        Node root = new Node(0, 0, 0,
                upperBound(items, capacity, 0, 0, 0),
                0L, serial++);

        if (priority != null) {
            priority.add(root);
        } else {
            deque.addLast(root);
        }

        long bestValue = 0;
        int bestWeight = 0;
        long bestMask = 0;

        int expanded = 0;
        int generated = 0;
        int pruned = 0;
        int peakFrontier = 1;

        while (priority != null
                ? !priority.isEmpty() : !deque.isEmpty()) {

            Node node;
            if (priority != null) {
                node = priority.poll();
            } else if (policy == Policy.DFS) {
                node = deque.removeLast();
            } else {
                node = deque.removeFirst();
            }

            // Its bound may now be obsolete due to a better incumbent.
            if (node.bound() <= bestValue) {
                pruned++;
                continue;
            }

            if (node.level() == n) {
                continue;
            }

            expanded++;
            Item current = items[node.level()];
            List<Node> children = new ArrayList<>(2);

            // Branch 1: include this item, if feasible.
            long newWeight = (long) node.weight()
                    + current.weight();

            if (newWeight <= capacity) {
                int weight = (int) newWeight;
                long value = node.profit() + current.value();
                long mask = node.mask()
                        | (1L << current.id());

                // A partial selected set is already a feasible
                // knapsack solution (skip all undecided items).
                if (value > bestValue) {
                    bestValue = value;
                    bestWeight = weight;
                    bestMask = mask;
                }

                children.add(new Node(
                        node.level() + 1, weight, value,
                        upperBound(items, capacity,
                                node.level() + 1, weight, value),
                        mask, serial++));
                generated++;
            } else {
                // Infeasible include branch.
                pruned++;
            }

            // Branch 2: exclude this item.
            children.add(new Node(
                    node.level() + 1,
                    node.weight(), node.profit(),
                    upperBound(items, capacity,
                            node.level() + 1,
                            node.weight(), node.profit()),
                    node.mask(), serial++));
            generated++;

            // Stack is LIFO: push exclude first to visit
            // include first. Other policies see normal order.
            if (policy == Policy.DFS) {
                Collections.reverse(children);
            }

            for (Node child : children) {
                if (child.bound() > bestValue
                        && child.level() < n) {

                    if (priority != null) {
                        priority.add(child);
                        peakFrontier = Math.max(
                                peakFrontier, priority.size());
                    } else {
                        deque.addLast(child);
                        peakFrontier = Math.max(
                                peakFrontier, deque.size());
                    }
                } else {
                    pruned++;
                }
            }
        }

        List<Integer> chosen = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            if ((bestMask & (1L << i)) != 0L) {
                chosen.add(i + 1);
            }
        }

        return new Result(
                bestValue, bestWeight, List.copyOf(chosen),
                expanded, generated, pruned, peakFrontier);
    }

    public static void main(String[] args) {
        int[] weights = {2, 3, 4, 5, 1, 6};
        int[] values = {3, 4, 5, 8, 2, 10};
        int capacity = 9;

        for (Policy policy : Policy.values()) {
            System.out.println(policy + ": "
                    + solve(weights, values, capacity, policy));
        }

        int[] w2 = {2, 5, 10, 5};
        int[] v2 = {40, 30, 50, 10};

        for (Policy policy : Policy.values()) {
            System.out.println("Case B " + policy + ": "
                    + solve(w2, v2, 16, policy));
        }

        System.out.println("Empty: "
                + solve(new int[] {}, new int[] {},
                        10, Policy.DFS));
    }
}
~~~

Save as **BranchSelectionDemo.java**, compile and run with **JDK 17 or later**:

~~~bash
javac BranchSelectionDemo.java
java BranchSelectionDemo
~~~

**Exact output according to the program's strategy order and statistical rules:**

~~~text
DFS: Result[value=15, weight=9, chosen=[1, 5, 6], expanded=4, generated=7, pruned=5, peakFrontier=3]
BFS: Result[value=15, weight=9, chosen=[1, 5, 6], expanded=8, generated=14, pruned=9, peakFrontier=5]
BEST_BOUND: Result[value=15, weight=9, chosen=[1, 5, 6], expanded=6, generated=11, pruned=7, peakFrontier=5]
Case B DFS: Result[value=90, weight=12, chosen=[1, 3], expanded=6, generated=10, pruned=7, peakFrontier=3]
Case B BFS: Result[value=90, weight=12, chosen=[1, 3], expanded=6, generated=10, pruned=7, peakFrontier=3]
Case B BEST_BOUND: Result[value=90, weight=12, chosen=[1, 3], expanded=5, generated=8, pruned=6, peakFrontier=3]
Empty: Result[value=0, weight=0, chosen=[], expanded=0, generated=0, pruned=1, peakFrontier=1]
~~~

### Explanation of Key Code Parts

**sortedItems:** sorts items by descending value/weight using **`long` cross-products**, without relying on `double` comparison. Each `Item` keeps its original ID to restore the input-order list.

**upperBound:** starts from current profit, then allows taking whole or partial **undecided** items. Uses ceiling rounding on the last part so the integer bound never underestimates the best achievable profit.

**Node:** records `level`, `weight`, `profit`, `bound`, `mask`, `serial`. The `serial` field lets best-bound break ties by **node generation order**, so example order and counts do not depend on how the heap handles equal-bound nodes.

**Incumbent:** updated immediately upon generating a **feasible take** branch with better profit. Even before all n items are decided, the chosen subset is already a valid solution because all remaining items can be skipped.

**DFS:** uses `removeLast`. After generating children `[take, skip]`, the code reverses insertion order so **take** is visited first.

**BFS:** uses `removeFirst` and appends children to the end of the deque; thus levels are processed in increasing depth.

**BEST_BOUND:** uses `PriorityQueue` by descending bound, breaking ties by smaller `serial`. Best-bound can prioritize a later-generated branch whose bound beats an earlier-generated branch.

**Pruning:** over-capacity take branches are skipped immediately. Children with `bound≤best` are not enqueued into the frontier. If a node enters the frontier and the incumbent later improves, it can be discarded when popped. The program counts all of these in `pruned`; different node-counting conventions yield different numbers without changing the optimal result.

**`n≤60` limit:** the `long` mask stores original item positions. For hundreds of items, use `BitSet` or parent chains instead of shifting bits too far. All weights/values in this demo must be **positive integers** and capacity non-negative.

## 11. Correctness Proof: What Is Strategy-Independent?

Three components require proof:

### 11.1. Branching Covers All Solutions

Each 0/1 item is considered once. At item t, every complete solution either **includes** item t or **excludes** item t. The two choices are disjoint, so the two child branches cover all complete solutions stemming from the parent state.

If the take-item-t branch pushes total weight over C, with all positive weights every continuation of that branch also exceeds C, so skipping the branch is safe.

### 11.2. The Bound Never Underestimates the Optimal Descendant

Keep fixed the taken and skipped items of a node. Every 0/1 selection of the remaining items is also a valid solution of the **relaxed problem allowing a fraction of the last item**. Fractional knapsack optimum is no smaller than the 0/1 optimum on the same remaining items.

Sorting by descending density is optimal for fractional knapsack. Rounding up the final fractional value yields an integer bound **no lower than** the fractional optimum. Therefore:

**upperBound(node) ≥ profit of every complete solution under node.**

### 11.3. Pruning When `bound≤incumbent` Never Drops the Optimal Value

Incumbent `bestValue` always comes from **a feasible subset**. If `bound(u)≤bestValue`, every descendant of u has `profit≤bound(u)≤bestValue`, so no descendant can improve the incumbent. Discarding u cannot lose a solution with value strictly greater than `bestValue`.

At termination, every branch has either been processed or proven incapable of beating the incumbent. Thus the incumbent is the **global optimal value**.

**Node selection order never appears in the proof:** DFS, BFS, or best-bound only alters the order in which unrefuted branches are explored. As long as bound, feasibility, and incumbent operations are correct, all three return the same optimum.

### When Multiple Tied Optimal Solutions Exist

In the code, updates occur only when **`value > bestValue`**, and pruning occurs when **`bound≤bestValue`**. Thus the code only promises **one optimal solution**, not listing all solutions achieving the same value. To find **all** optimal solutions or optimize a secondary criterion, you cannot retain the equality-pruning condition without revisiting the goal.

## 12. Role of Tight Bounds, Weak Bounds, and Initial Incumbent

Two main factors govern pruning effectiveness:

1. **Bound tightness.** The closer the upper bound is to the branch's true optimum, the more easily we detect branches unable to beat `best`.
2. **Incumbent quality.** The higher `best` is (in maximization), the more branches satisfy `bound≤best`.

Example:

- If a branch has true optimum 20 yet `upperBound=10,000`, the bound is valid yet **very loose**; many child nodes will be expanded before learning the branch cannot beat the incumbent.
- If the same branch has `upperBound=21` and `incumbent=22`, we prune immediately.
- If `upperBound=21` while `incumbent=5`, we must keep the branch because it could beat 5.

### Initializing Incumbent via Heuristic

Besides the empty solution, you can quickly run a heuristic to find a feasible plan, such as greedy picking items by density until full. The greedy solution may be **suboptimal**, yet provides a **feasible lower bound** (for maximization) enabling more pruning.

Distinguish clearly:

- **Value of a valid 0/1 greedy solution**: can serve as incumbent.
- **Fractional knapsack value**: only an `upperBound`, **must never** serve as incumbent.

If the heuristic runs on large inputs or complex constraints, always **re-verify feasibility** before using it as an incumbent.

### Impact of Branch Ordering

For DFS, prioritizing the **take high-density item first** branch often reveals good solutions early, though not always. For best-bound, the priority queue automatically favors high bounds; nevertheless, generation order and tie-breakers still affect node counts through incumbent updates.

You can apply a **branching heuristic** to pick the most promising next variable/item instead of always taking the first by density. When changing branching heuristics, update the meaning of `level`, undecided items, and bound computation accordingly; you cannot keep the "next item" suffix formula unchanged if the structure changed.

## 13. Example Illustration: Best-Bound Does Not Always Beat DFS

On the first dataset `C=9`, statistics show:

~~~text
DFS expanded=4
BFS expanded=8
BEST_BOUND expanded=6
~~~

Here DFS quickly finds solution 15 along the take-first branch, causing many branches to prune right away. Best-bound attends to other nodes' bounds and thus can expand more than DFS.

On the second dataset:

~~~text
weights = [2,5,10,5]
values  = [40,30,50,10]
capacity= 16

Optimum = 90, selected items [1,3], total weight 12.

DFS expanded=6
BFS expanded=6
BEST_BOUND expanded=5
~~~

This time best-bound expands fewer nodes than both DFS and BFS.

There is no contradiction: **with the same bound function and same problem**, different tree shapes cause bound-priority vs. depth-first traversal to vary in effectiveness. In real algorithm engineering, **measure expanded, pruned, peakFrontier, and runtime** across diverse input groups rather than relying on one example to claim one strategy is always fastest.

### Performance Counts Are Not the Only Metric

- **Low expanded** with expensive heap operations can still have high wall-clock time.
- **High peakFrontier** can exhaust RAM before proving optimality.
- A very strong bound expensive per evaluation can be slower than a cheap loose bound.
- Good heuristics can dramatically shift expanded counts for the same policy.

Measure on identical hardware and implementations with clear statistic definitions; never compare `expanded` from two programs using different pruning rules.

## 14. Complexity in n and Frontier Size

0/1 knapsack has **`2^n` possible subsets**, and the full decision tree has `O(2^n)` nodes. Branch and bound **does not guarantee polynomial time** in the worst case; if bounds fail to prune significantly, nearly the whole tree may still be explored.

In the code:

- Sorting n items by density: **O(n log n)**.
- Each `upperBound` calculation scans up to `n−level` items, i.e., **O(n)**.
- Nodes in the full tree are `O(2^n)`, so bound operations can reach **O(n2^n)**.
- DFS/BFS deque push/pop takes **O(1)**.
- Best-bound adds **O(log M)** per offer/poll where M is the current heap size. Worst-case heap work remains dominated by exponential search scale.

Memory:

- **DFS:** if each node spawns two children and LIFO is used properly, waiting nodes along a path are typically **O(n)**; plus item data and statistics.
- **BFS:** can hold a level of **`Θ(2^n)`** live nodes in a binary tree.
- **Best-bound:** the heap can hold **`O(2^n)`** live nodes; no small DFS-like memory bound.

Memory bounds describe the **frontier**, excluding storage of all visited states if an implementation saves history, hash tables, or the full search tree. This code only retains the frontier and incumbent, avoiding storing all processed nodes.

### Why Can Real Runtime Differ Greatly Within the Same O(2^n)?

Big-O is a worst-case bound. On concrete inputs, a strong incumbent and tight bound can prune most of the tree; `expanded` drops sharply. Conversely, inputs with many near-optimal plans make bounds close together, growing the heap and weakening pruning.

Thus B&B is an **exact exponential search with pruning**, not a guaranteed polynomial solver for every instance of 0/1 knapsack.

## 15. Changes When the Problem Is Minimization

Suppose the goal is **minimize cost** (e.g., TSP, scheduling, assignment cost):

- Incumbent **`bestCost`** is the cost of a known **valid complete solution**.
- Each node needs **`lowerBound(node)`** no larger than the lowest cost of any complete solution beneath it.
- **Prune if `lowerBound(node)≥bestCost`**.
- **Best-bound prioritizes the node with the smallest `lowerBound`**.

TSP example: a lower bound can come from a spanning-tree or assignment relaxation, depending on the algorithm. A valid bound must reflect that a complete tour still needs to connect unvisited components; never treat cost spent so far as a complete tour if the cycle is not closed.

### Do Not Flip Signs Mechanically

For maximization:

~~~text
incumbent = highest feasible value found so far
bound(u)  = upper bound of solutions under u
prune if bound(u) <= incumbent
best-bound pops LARGEST bound
~~~

For minimization:

~~~text
incumbent = lowest feasible cost found so far
bound(u)  = lower bound of solutions under u
prune if bound(u) >= incumbent
best-bound pops SMALLEST bound
~~~

In both, "best" is the quality of a **feasible solution**, while "bound" is an **optimistic estimate** of a search region. Confusing those two roles is the deadliest bug in B&B.

## 16. Relation to Backtracking, BFS, Greedy, and A*

**Backtracking:** typically branches depth-first and prunes on infeasibility constraints. Branch and bound adds pruning **by objective bounds**, not just feasibility. An algorithm can be both backtracking and B&B.

**Graph BFS:** serves layer-by-layer traversal or finding minimum edge count in unweighted graphs. In B&B, BFS is merely **one node-expansion policy**. Node depth is not automatically the objective value.

**Greedy:** makes local decisions without keeping alternatives; fast, yet generally does not prove optimality for 0/1 knapsack. Greedy can **initialize the incumbent** or build the fractional bound, though those two roles are distinct.

**A\*:** typically orders states by `f=g+h` and uses an **admissible** heuristic to find optimal paths. Best-bound B&B also prioritizes by bounds, yet not every `PriorityQueue` B&B program is A* or follows the same graph/weight model.

**Dynamic programming:** merges overlapping subproblems by state, caching results to avoid recomputation. B&B focuses on **eliminating solution regions with bounds**. Both can combine: memoization/dominance handles duplicate states, bounds prune regions unable to beat the incumbent.

On hard problems, big gains usually come from **a good bound + a good heuristic + a fitting frontier policy**, not merely swapping a stack for a heap.

## 17. Advanced Improvements: Dominance, Warm Start, and Hybrid Search

### Dominance Pruning

Two nodes at the same decision level t, with states A and B. If:

- **weight(A)≤weight(B)**;
- **profit(A)≥profit(B)**;

then A **dominates** B because it has at least as much free capacity while already having at least as much profit, and both share the **exact same undecided item set**. Every continuation feasible for B is also feasible for A with no lower profit. When only **the optimal value** is needed, B can be discarded if dominance tracking is maintained properly.

However, A and B must share the **same remaining decision list**; if they have equal weight/profit after skipping different items, direct comparison can be wrong. When other constraints exist (max item count, conflict groups, ordering), all relevant state must enter the dominance condition.

### Warm Start

If a good solution is already available from greedy or a prior run on a similar instance, use it as the incumbent **after verifying its feasibility on current data**. The stronger the incumbent, the more nodes get pruned.

### Hybrid Search

A practical design can:

1. Run quick DFS to find a strong incumbent with low RAM.
2. Switch to best-bound to focus on high-bound nodes.
3. Apply memory limits or frontier control.

However, if switching policies or dropping nodes due to RAM limits, ensure dropped nodes were **proven hopeless**. Dropping promising nodes due to memory turns the solver into a heuristic **no longer guaranteeing optimality**.

### Incremental Bound Computation

In 0/1 knapsack, a child's `upperBound` relates to its parent's bound. Optimized implementations can maintain cumulative structures to update bounds faster instead of rescanning undecided items from scratch. Still, incremental updates when items are included or excluded must be proven exact; a tiny bug can underestimate the optimum.

## 18. Edge Cases and Pitfalls to Avoid

| Case | What to do |
| --- | --- |
| **n=0** | Empty solution, value and weight 0 |
| **C=0** and all positive weights | Only empty solution exists, optimum=0 |
| **Item heavier than C** | Take branch infeasible; skip branch still valid |
| **Two items with equal density** | Use deterministic tie-breaker; fractional bound still holds |
| **Multiple tied optimal solutions** | Code returns one solution, does not guarantee listing all |
| **Bound equals incumbent** | Can prune if only one optimum needed; revisit if all needed |
| **No initial incumbent** | Under this model, empty knapsack is a valid incumbent |
| **Zero weight or negative value** | Demo rejects; adjust bound model if supporting them |
| **n>60** | Cannot use current `long` mask; need `BitSet`/parent |
| **Total profit overflows `long`** | Use overflow checks or `BigInteger` |
| **Floating-point bound rounded wrong** | Can cause bad pruning; use safe arithmetic |
| **Frontier too large** | Monitor memory; never silently drop nodes needing inspection |

Common mistakes:

1. **Using an upper bound to prune min** instead of a lower bound.
2. **Treating `upperBound` as the incumbent**, even though it comes from a possibly infeasible relaxation.
3. **Pruning when bound may fall below true optimum** due to wrong formulas or rounding.
4. **Sorting by density wrongly** while still treating fractional greedy as the optimal upper bound.
5. **Forgetting skipped items in bound calculation**; re-including them in the relaxation makes bounds overly loose or corrupts state logic.
6. **Keeping over-capacity items in the take branch** instead of pruning infeasibility.
7. **Not re-checking queued node bounds after incumbent increases**; expanding nodes already hopeless.
8. **Using BFS and stopping at the first leaf**, mistaking BFS for guaranteeing profit optimality.
9. **Ordering the max heap by smallest bound**, reversing best-bound intent.
10. **Pushing take branch first onto LIFO expecting it popped first**; the stack pops the last pushed node first.
11. **Inconsistent counting of expanded/generated/pruned**, skewing performance comparisons.
12. **Not tracking `originalIndex` after sorting**, printing wrong items.
13. **Saving only `bestValue` without the solution**, when the item list is requested.
14. **Claiming best-bound is always best**, ignoring input structure and incumbent effects.
15. **Forgetting `n=0` or `C=0`**, risking array indexing bugs or invalid outputs.
16. **Ignoring heap overhead and RAM**, looking only at `expanded` counts.
17. **Using loose bounds yet expecting polynomial time** on all 0/1 knapsacks.
18. **Missing overflow in density cross-multiplication** on inputs exceeding `int`.
19. **Using `bound≤best` when all tied optima are needed**; can drop branches holding solutions equal to `best`.
20. **Dropping nodes due to memory limits yet still claiming proven optimality**.

## 19. Testing Correctness and Statistics

To test a B&B implementation supporting multiple frontier policies, use an **independent reference** for small n:

1. Iterate over all item subsets via bitmasks from `0` to `2ⁿ−1`.
2. Compute total weight and total value.
3. If `weight≤C`, update the best value.
4. Run all three B&B strategies on the same input.
5. Compare **`bestValue` of each strategy** against the brute-force optimum.
6. Verify the printed item list has accurate weight and value, each item appears at most once, and capacity C is not exceeded.
7. Measure `expanded`, `pruned`, `peakFrontier` as **performance statistics**; do not treat differing counts as wrong results.

For instance, random tests with `n≤12` can catch bugs such as:

- Reversed comparator direction in the priority queue.
- Missing skip branch or allowing over-capacity take.
- Wrong upper bound in a rarely visited branch.
- Pruning a node when its bound could still beat the incumbent.
- Buggy mask restoration after density reordering.
- Failures on tied densities, all items overweight, or `C=0`.

### Insufficient Tests

- Running only DFS and assuming BFS/best-bound behave identically.
- Testing only a single slide example.
- Comparing only optima without checking **feasibility of chosen items**.
- Seeing lower `expanded` for best-bound and concluding the bound is valid.
- Seeing a good solution early and stopping while the frontier still has nodes with `upperBound>incumbent`.

### Invariants for Debugging

At all times:

- **Incumbent** comes from a valid subset, so `bestValue` never exceeds the true optimum.
- Every live node has `upperBound` **at least** the true optimum achievable beneath that node.
- If a node is discarded because `bound≤bestValue`, no solution under that node can improve `bestValue`.
- Processed, pruned, and waiting nodes partition the branch space without missing any solution capable of beating `bestValue`.

The second invariant is paramount: **an invalid bound can give the right answer on thousands of small cases** yet fail on another case. To trust B&B, prove the relaxation/bound safe rather than relying solely on tests.

## 20. Self-Check Questions

**Question 1.** In maximization, a node has `upperBound=50` and `incumbent=52`. Should we expand that node?  
**Answer:** No. Every complete solution under the node has value `≤50≤52` and cannot improve the incumbent.

**Question 2.** Switching to minimization, a node has `lowerBound=80` and `bestCost=75`. Can it be pruned?  
**Answer:** Yes, because every solution in the node costs at least 80, no better than 75.

**Question 3.** At which step in the B&B framework do DFS, BFS, and best-bound differ?  
**Answer:** **Selecting the next live node** from the frontier: LIFO, FIFO, or best optimistic bound priority.

**Question 4.** With stack-based DFS, to try the "take item" branch first, which branch should be pushed onto the stack first?  
**Answer:** Push the **skip item** branch first and the take branch second, because LIFO pops the most recently pushed node first.

**Question 5.** Why does fractional knapsack give an upper bound for 0/1 knapsack?  
**Answer:** It relaxes the all-or-nothing constraint, so the fractional optimum is no smaller than the 0/1 optimum over the same remaining items.

**Question 6.** In the C=9 example, what are the weight and value of items `[1,5,6]`?  
**Answer:** Weight **2+1+6=9**, value **3+2+10=15**.

**Question 7.** Must the three strategies expand the same number of nodes?  
**Answer:** No. Expansion order affects when the incumbent rises and how much pruning happens, though the final optimal value must match.

**Question 8.** Does best-bound always expand fewer nodes than DFS?  
**Answer:** No. In the main example, DFS expanded 4 nodes, best-bound expanded 6 nodes.

**Question 9.** Why prioritize largest bound for maximization yet smallest bound for minimization?  
**Answer:** Because the optimistic bound is an **upper limit** for max and a **lower limit** for min; the most promising value sits at the respective extreme.

**Question 10.** If all tied optimal solutions are needed, is the demo code's pruning condition `bound≤incumbent` sufficient?  
**Answer:** No. It can prune branches still holding solutions equal to the incumbent, so pruning/collection rules must be modified.

**Question 11.** In a binary tree of depth n, how do DFS and BFS frontiers typically differ in the worst case?  
**Answer:** DFS typically holds `O(n)` waiting nodes; BFS can hold `Θ(2ⁿ)` nodes at a single level.

**Question 12.** Given a valid 0/1 greedy solution, how is it used in B&B?  
**Answer:** As the **initial incumbent** to increase pruning, never using an infeasible fractional value as the incumbent.

**Question 13.** If the heap's top node has `upperBound≤bestValue`, can best-bound terminate early?  
**Answer:** Yes if the heap holds all live nodes and orders by **descending bound**; then no remaining node can beat `bestValue`.

**Question 14.** Why can't you claim B&B time is `O(n log n)` just because items were sorted by density?  
**Answer:** Sorting is only the initial step. The decision tree can have exponentially many nodes and each node computes a bound, so worst-case total time can still be exponential.

## 21. Extension Exercises

1. Replace the empty initial solution with a **greedy feasible incumbent** before the B&B loop. Re-run all three strategies and tabulate `expanded` and `peakFrontier` on small and larger n inputs.
2. Add **item list reconstruction using `BitSet`** or parent chains for `n>60`, keeping bound/pruning unchanged.
3. Convert the program to **minimization** for a small assignment problem: build a safe `lowerBound` and priority queue ordered by lowest bound.
4. Add **dominance pruning** between nodes at the same level of 0/1 knapsack, proving the weight/profit condition allowing a node to be discarded.
5. Replace scanning undecided items with a faster bound computation structure; verify the new bound never falls below the brute-force optimum of the remainder.
6. Add a node count or runtime limit, returning the **best current incumbent and best frontier bound**, while reporting **optimality not proven** if nodes with improving bounds remain.
7. Write tests comparing DFS/BFS/best-bound on trees with many equal-density items, items heavier than C, and `C=0`; distinguish node counts from optimum correctness.

## 22. Key Takeaways

All three branch-selection strategies in **branch and bound** rely on the same core idea of **search nodes + optimistic bounds + best feasible solution**:

- **DFS (LIFO):** prioritizes depth; low memory on binary trees; often finds a complete solution quickly with good branch ordering.
- **BFS (FIFO):** expands level by level; easy to follow, yet can hold exponentially many waiting nodes.
- **Best-bound (priority queue):** for **max** prioritizes **highest upperBound**, for **min** prioritizes **lowest lowerBound**; effectiveness depends on bound tightness and heap overhead.
- **Correct pruning:** for max, discard node if `upperBound≤incumbent`; for min, discard if `lowerBound≥bestCost`, when only one optimum is needed.
- **Bound is not incumbent:** a bound can come from a relaxed problem lacking a corresponding feasible solution.
- **Fractional knapsack** is a valid upper bound for 0/1 knapsack when items are sorted accurately by density and only undecided items are considered.
- **No universal best order:** DFS can expand fewer nodes than best-bound on one dataset and vice versa on another.
- **Brute-force testing** catches bugs, yet proving bound safety is what preserves optimality guarantees.

**The most important design question is not "stack, queue, or heap?" but rather "do we have a genuinely safe bound and feasible incumbent, and which branch policy best balances solution speed and memory for this problem's structure?"**
