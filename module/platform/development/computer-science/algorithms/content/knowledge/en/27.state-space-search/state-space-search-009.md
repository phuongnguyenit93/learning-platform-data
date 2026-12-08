# IDA* and the Memory-vs-Recomputation Trade-off

**IDA* (Iterative Deepening A*)** is a state-space search algorithm that runs **DFS bounded by f=g+h** and repeats with successively larger limits. It combines **A*'s heuristic evaluation** with **iterative deepening's low memory footprint**. Rather than storing a priority queue and a large set of explored states, IDA* mainly keeps the **current DFS path**, at the trade-off of potentially re-exploring many states across later passes.

This is an important topic in **State-Space Search**. IDA* is particularly useful for problems like the 8-puzzle, 15-puzzle, or combinatorial state spaces where a strong heuristic is available yet RAM cannot hold A*'s frontier.

This lesson covers definitions of g/h/f, the contour mechanism, threshold updates, optimality, cycle handling, heuristic selection and memory cost, an 8-puzzle walkthrough, a standalone **Java 17+ program**, BFS cross-testing, and notable variants.

**Takeaway:** A* typically pays with RAM to avoid re-expanding states; IDA* typically pays with **repeated recomputation** to save RAM.

## 1. The state-space search problem

A deterministic state-space search problem specifies:

- **Start state** s.
- **Goal predicate** `isGoal(state)`.
- **Valid actions** generating successor states.
- **Cost** `c(state,action)` of each action.
- **Optimization objective**, typically minimum total cost from s to any goal.

8-puzzle example: a 3×3 board with 8 numbered tiles and a blank space 0; each step moves the blank to an adjacent cell in four valid directions. Every step has cost=1.

~~~text
Start (illustration):
1 2 3
4 5 6
0 7 8

Goal:
1 2 3
4 5 6
7 8 0
~~~

This start state needs two moves R, R to bring the blank to the goal.

If only **any solution** is needed, plain DFS may suffice. Yet ordinary DFS can find a very long path before finding a short one. Here we ask for an **optimal** solution path, so bound ordering and heuristics must be used properly.

## 2. The three quantities g, h, and f

At search node n:

- **g(n)**: cost from s to n along the current path.
- **h(n)**: estimated minimum remaining cost from n to a goal state.
- **f(n)=g(n)+h(n)**: lower bound on the total cost of any solution passing through n, **assuming h is admissible**.

A heuristic is **admissible** when it **never overestimates the optimal remaining cost**:

**0 ≤ h(n) ≤ h*(n)**, where h*(n) is the true optimal cost from n to the goal.

Usually h(goal)=0 is required. In the 8-puzzle, h is the **sum of Manhattan distances of tiles 1..8**, excluding the blank.

For example: after g=5 steps and with at least 7 steps remaining by Manhattan h=7, we have f=12. If the current limit bound=10, that branch **cannot** yield a solution of total cost≤10, so it can be pruned.

### Consistency is stronger than admissibility

A heuristic is **consistent** if every transition n→n' of cost c≥0 satisfies:

**h(n) ≤ c+h(n')**.

This ensures **f never decreases along a path**, because g increases by c. Manhattan on the 8-puzzle with step cost 1 is consistent: sliding one tile by one cell changes total Manhattan by at most 1.

IDA* with an admissible heuristic has tree-search-style optimality foundations; consistency simplifies pruning analysis. If h overestimates, optimal solutions can no longer be guaranteed.

## 3. IDDFS, A*, and IDA*: three ways to manage the frontier

**BFS** on unweighted graphs expands by step count. It easily guarantees a shortest solution, yet the frontier can grow very wide.

**IDDFS** repeats DFS by depth:

~~~text
depthLimit = 0, 1, 2, 3, ...
DFS only expands nodes if depth <= depthLimit
~~~

IDDFS keeps the search stack small, yet lacks heuristic guidance to prioritize branches closer to the goal.

**A\*** typically picks the node with the **smallest f** from a priority queue (open set), using bestG/closed data to manage duplicate paths. It can be fast by reusing results, yet often stores vast numbers of states.

**IDA\*** uses the same f=g+h without maintaining the entire open set. Instead, each pass uses DFS to explore only nodes with **f≤bound**, then restarts with a higher bound.

| Criterion | A* | IDDFS | IDA* |
| --- | --- | --- | --- |
| Priority criterion | Smallest f in open set | Depth limit | f-bound |
| Heuristic | Yes | Not required | Yes |
| Frontier | Priority queue | DFS stack | DFS stack |
| Stores many nodes | Usually yes | Few | Few, without transposition table |
| Re-searches from start | Not contour-based | Yes | Yes |
| Search memory | Can be huge | O(d) | O(d) in DFS/onPath version |
| Optimal | If A* conditions hold | By step count, cost 1 | If heuristic/cost/pruning conditions hold |

**IDA* is not simply A* run as a single DFS pass.** One DFS pass may not find a solution in the first contour; the loop increasing the bound is an essential part.

## 4. How does one contour of IDA* work?

Call a **contour** one DFS pass from start using a single threshold `bound`.

Inside each DFS call:

1. Compute f=g+h.
2. If **f>bound**, do not expand; **return f** to contribute to finding the next threshold.
3. If state is a goal and f≤bound, return **FOUND**.
4. Otherwise, try valid actions and recurse deeper.
5. Backtrack after each failed branch.
6. Return the **smallest f exceeding bound** seen across all branches.

The outer loop starts with:

**bound=h(start)**, since g(start)=0.

If a contour fails to find the goal, the next bound is not an arbitrary number; it is the **minimum f that exceeded the limit**.

Pseudocode:

~~~text
IDA_STAR(start):
    bound = h(start)

    repeat:
        result = SEARCH(start, g=0, bound)

        if result == FOUND:
            return solutionPath

        if result == NO_NEXT_BOUND:
            return NO_SOLUTION

        bound = result

SEARCH(node, g, bound):
    f = g + h(node)

    if f > bound:
        return f

    if isGoal(node):
        return FOUND

    nextBound = +INFINITY

    for each legal successor child with cost c:
        if child is already on current DFS path:
            continue

        append move to current path
        result = SEARCH(child, g+c, bound)

        if result == FOUND:
            return FOUND

        undo move and state change
        nextBound = min(nextBound, result)

    return nextBound
~~~

This is the general model; the Java version below solves the 8-puzzle with every step costing 1.

## 5. Why must the next threshold be the minimum pruned f?

Suppose bound=10 and DFS branches return exceeded f values 13, 17, 12, 20, 15.

The new threshold should be:

**nextBound=min(13,17,12,20,15)=12**.

There is no point trying bound=11 if no pruned node had f=11. Nor should we jump to max=20, as jumping too far can expand more branches than necessary.

With non-uniform action weights or real-valued costs, stepping by **bound+1** can be very wasteful or even miss valid cost milestones.

### The threshold must strictly increase

A node returns an f value only when **f>bound**, so a finite valid nextBound must be **strictly greater than bound**. If buggy code produces nextBound≤bound, the outer loop can spin forever.

### It does not always increase by 1 or 2

In the 8-puzzle with Manhattan, parity structure causes thresholds to typically increase by 2. Yet in other problems, thresholds can be 4, 5, 9, 12.5, ... IDA* follows **actual f values**, not a fixed increment.

## 6. Concrete contour example with the 8-puzzle

Consider state:

~~~text
1 6 2
4 5 3
7 8 0

Encoding: 162453780
Goal:     123456780
~~~

Initial Manhattan is **h(start)=4**, yet the optimal solution requires **8 steps**.

IDA* trace:

~~~text
Contour 1: bound=4, goal not found
Contour 2: bound=6, goal not found
Contour 3: bound=8, goal found

Blank moves: L U U R D L D R
~~~

The compact sequence **LUURDLDR** transforms the start state into the goal in 8 steps.

Illustrative output line:

~~~text
Iterative contours: steps=8, path=LUURDLDR, bounds=[4, 6, 8]
~~~

Even though branches are re-explored at bound=6 and bound=8, the algorithm does not keep all states expanded at bound=4 in memory.

This is the **RAM-vs-time trade-off**: more re-traversal in exchange for avoiding A*'s wide frontier.

## 7. Manhattan distance for the 8-puzzle

Represent the board as a 9-character string, with `'0'` as the blank. The goal is:

~~~text
0-based indices:
0 1 2
3 4 5
6 7 8

Goal:
1 2 3
4 5 6
7 8 0
~~~

Each numbered tile t in 1..8 has target position **target=t−1**.

If the tile is at index i:

- Current row: i/3.
- Current column: i%3.
- Target row: (t−1)/3.
- Target column: (t−1)%3.

Distance of tile t:

**|i/3−(t−1)/3| + |i%3−(t−1)%3|**, using integer division for row/col.

Board heuristic:

**h(board)=Σ Manhattan(t)**, summed over t=1..8.

### Proof of admissibility

Each blank move shifts **a single numbered tile by one cell**. For every tile to reach its target position, the actual step count cannot be less than the sum of Manhattan shifts across tiles. Hence:

**h(board)≤optimal remaining steps**.

### Proof of consistency

A cost-1 move changes the position of only one numbered tile by one cell; that tile's Manhattan distance changes by exactly 1, and all other tiles are unchanged.

Thus h(current)≤1+h(next). This keeps f non-decreasing along paths.

### Why exclude tile 0?

Every move simultaneously swaps 0 and a numbered tile. Including 0's Manhattan distance could double-count the same move and overestimate remaining steps. The standard 8-puzzle formula **excludes the blank**.

## 8. Cycle pruning and storing the current path

Moves R, L and D, U are inverse pairs. Doing R then L when valid returns to the exact same board, wasting 2 steps.

IDA* can prune:

- **Immediate inverse moves**: if the last move was R, skip L; if D, skip U.
- **Any state already present on the current DFS path**: tracked via a HashSet **onPath**.

Because all actions in the 8-puzzle have positive cost, an optimal path never needs to repeat a state. Eliminating loops back to the same board is safe.

### Distinguishing onPath from global visited

**onPath** holds only states from the root to the current node. When a branch finishes, its state must be removed from onPath so other branches can still visit it.

A **global visited** retaining states across contours and blocking them unconditionally is wrong: new contours allow parts of the tree cut off in earlier contours, and the same state may be reached along a shorter path.

If using a transposition table to save time, best g, thresholds, and pruning conditions must be managed with a proof. The simple version uses only `onPath`, preserving the low-memory goal.

### Practical memory

The DFS version stores:

- Current board.
- Recursion stack up to depth d.
- Current move sequence.
- `onPath` with at most O(d) states.
- A few direction arrays and the bound list.

Because the 8-puzzle board has fixed size, search memory is **O(d)** in depth, not O(total expanded states).

## 9. When does IDA* yield an optimal solution?

Assume:

1. Finite state space or appropriate termination condition.
2. **Positive** action costs, or cost-0 cycles handled safely.
3. Admissible heuristic and h(goal)=0.
4. DFS explores all valid actions without invalid pruning.
5. Bound increases from h(start) by the **minimum f exceeding the threshold**.
6. Cycle elimination never discards an optimal path.

When f(n)>bound, every solution through n costs at least f(n)>bound; hence pruning is safe.

Let C* be the optimal cost. On an optimal path, at every node n, g(n)+h(n)≤C*. Thus when bound=C*, the entire optimal path is permitted to be explored.

For bound<C*, no goal with cost ≤bound can exist, since h(goal)=0. Advancing thresholds in order never skips over C*; the first contour finding a goal returns an optimal solution.

In the 8-puzzle, each step costs 1, Manhattan is admissible/consistent, and states are finite. Hence the sample code returns the **minimum step count** for every solvable board.

### Cases where the same cannot be claimed

With negative costs and negative cycles, the optimum may not be finite. If the heuristic overestimates, the best path may be pruned wrongly. With infinite graphs or cost-0 cycles, termination requires separate analysis.

**IDA* does not replace Bellman–Ford** for shortest paths with negative cycles.

## 10. Complexity: time can be high, RAM is relatively small

Let b be the effective branching factor and d be the optimal solution depth with cost 1.

In one contour, DFS can examine many nodes at depths up to d or as permitted by the bound. With high branching, node counts can **grow exponentially**.

Total IDA* time is:

**T = Σ N(boundᵢ)**,

where N(boundᵢ) is the number of nodes processed in contour i.

Never claim IDA* runs in O(d) time just because its memory is O(d). Multiple contours and **re-visiting the same branches** can make runtime very large when the heuristic is weak.

### Memory

DFS without global visited uses memory proportional to the current stack of states: **O(d)** states, plus per-state storage and fixed heuristic tables.

A* with open/closed may need to store vast numbers of states, growing exponentially in the worst case. That is why IDA* is attractive when **RAM is scarce**.

### Java and object overhead

`HashSet<String>` allocates String objects and hash entries. O(d) does not mean literally d bytes. On extremely deep problems, the recursion stack can overflow the JVM limit. The 3×3 8-puzzle demo suits recursion; on large problems consider iterative DFS with an explicit stack.

### When is A* faster in practice?

When RAM is sufficient, A* uses bestG to avoid re-expanding states and can outperform IDA*. Problems with high branching and weak heuristics often force IDA* through many repeated contours.

No algorithm wins on all inputs: **state-space structure, heuristic, RAM, and objective** dictate the choice.

## 11. Choosing stronger heuristics

The closer a heuristic gets to true cost without overestimating, the more nodes it can prune.

### h=0

IDA* with h=0 behaves close to IDDFS by g/depth on cost-1 problems. Memory stays low, yet DFS gets no direction toward the goal.

### Misplaced tiles

Counts tiles 1..8 out of place. Admissible yet fairly weak: a tile 3 cells from its target still contributes only 1.

### Manhattan

Sum of minimum row/column shifts across tiles. Admissible, consistent, and cheap to compute. Usually outperforms misplaced tiles.

### Linear conflict and pattern databases

Linear conflict accounts for relative position conflicts among tiles in the same row/column. Pattern databases precompute exact distances for tile subsets for stronger heuristics.

Note:

- **max(h1,h2)** of two admissible heuristics remains admissible.
- **h1+h2** is not automatically admissible because costs may be double-counted.
- Pattern databases can be summed when pattern/cost partitioning guarantees disjointness.
- A larger heuristic can reduce expanded nodes yet **cost computation time** or **table RAM**.

An overly large pattern database can erode IDA*'s memory advantage.

## 12. Checking whether an 8-puzzle board is solvable

Not every permutation of 0..8 on a 3×3 board can be transformed into the goal.

For **odd width 3**, omit the blank 0 from the sequence and count **inversions**:

**inversions = number of pairs i<j with tile[i]>tile[j], both nonzero**.

A board is solvable to goal 123456780 if and only if **inversions is even**.

Example:

~~~text
Goal:
1 2 3
4 5 6
7 8 0
Inversions = 0, solvable.

Bad board:
1 2 3
4 5 6
8 7 0
Inversions = 1, UNSOLVABLE.
~~~

The second board encodes **123456870**. Do not run IDA* indefinitely trying to prove unsolvability when a simple parity invariant already settles it.

**Warning:** on the 4×4 15-puzzle, parity also depends on the **blank's row from the bottom**. Do not apply the 3×3 "even inversions" rule unchanged to every board size.

### Valid input vs. solvable input

A string with duplicate digits, missing tiles, or length ≠ 9 is **invalid input** and should throw IllegalArgumentException. A string with all 9 distinct tiles yet odd parity is a **valid but unsolvable state**.

These two cases should not produce the same error type.

## 13. Standalone Java 17+: IDA* solving the 8-puzzle

The program accepts a board as a 9-character string `'0'..'8'`, each tile appearing once. Blank is 0, fixed goal **123456780**.

It uses:

- Manhattan distance.
- f-bounded DFS.
- Next threshold as min f exceeding bound.
- In-place swap and reverse swap on `char[]`.
- Skipping immediate inverse move plus `onPath` HashSet.
- String of **R,D,L,U** representing directions the **blank** moves.
- Printing the sequence of bounds per pass to observe iterative deepening.

**Save as file: IdaStarEightPuzzleDemo.java**

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class IdaStarEightPuzzleDemo {

    static final char[] MOVES = {'R', 'D', 'L', 'U'};
    static final int[] DR = {0, 1, 0, -1};
    static final int[] DC = {1, 0, -1, 0};
    static final int FOUND = -1;

    record Answer(boolean solvable,
                  String moves,
                  List<Integer> bounds) {
        String describe() {
            if (!solvable) return "UNSOLVABLE";
            String path = moves.isEmpty() ? "(empty)" : moves;
            return "steps=" + moves.length()
                    + ", path=" + path
                    + ", bounds=" + bounds;
        }
    }

    static final class Solver {
        final char[] board;
        final int startBlank;
        final StringBuilder moves = new StringBuilder();
        final Set<String> onPath = new HashSet<>();

        Solver(String input) {
            if (input == null || input.length() != 9) {
                throw new IllegalArgumentException(
                        "Board needs exactly 9 characters");
            }

            board = input.toCharArray();
            boolean[] seen = new boolean[9];
            int blank = -1;

            for (int i = 0; i < board.length; i++) {
                char c = board[i];
                if (c < '0' || c > '8' || seen[c - '0']) {
                    throw new IllegalArgumentException(
                            "Every tile 0..8 must appear once");
                }
                seen[c - '0'] = true;
                if (c == '0') blank = i;
            }

            startBlank = blank;
        }

        boolean solvable() {
            int inversions = 0;
            for (int i = 0; i < board.length; i++) {
                if (board[i] == '0') continue;
                for (int j = i + 1; j < board.length; j++) {
                    if (board[j] != '0' && board[i] > board[j]) {
                        inversions++;
                    }
                }
            }
            return (inversions & 1) == 0;
        }

        int manhattan() {
            int sum = 0;
            for (int i = 0; i < board.length; i++) {
                int tile = board[i] - '0';
                if (tile == 0) continue;

                int target = tile - 1;
                sum += Math.abs(i / 3 - target / 3);
                sum += Math.abs(i % 3 - target % 3);
            }
            return sum;
        }

        void swap(int i, int j) {
            char temp = board[i];
            board[i] = board[j];
            board[j] = temp;
        }

        int search(int blank, int g, int bound, int prev) {
            int h = manhattan();
            int f = g + h;
            if (f > bound) return f;
            if (h == 0) return FOUND;

            int nextBound = Integer.MAX_VALUE;
            int row = blank / 3;
            int col = blank % 3;

            for (int k = 0; k < 4; k++) {
                // R and L, D and U are inverse directions.
                if (prev != -1 && k == (prev + 2) % 4) {
                    continue;
                }

                int nr = row + DR[k];
                int nc = col + DC[k];
                if (nr < 0 || nr >= 3 || nc < 0 || nc >= 3) {
                    continue;
                }

                int nextBlank = nr * 3 + nc;
                swap(blank, nextBlank);
                String state = new String(board);

                if (onPath.add(state)) {
                    moves.append(MOVES[k]);
                    int result = search(
                            nextBlank, g + 1, bound, k);

                    if (result == FOUND) {
                        onPath.remove(state);
                        swap(blank, nextBlank);
                        return FOUND;
                    }

                    moves.setLength(moves.length() - 1);
                    onPath.remove(state);
                    nextBound = Math.min(nextBound, result);
                }

                swap(blank, nextBlank);
            }
            return nextBound;
        }

        Answer solve() {
            if (!solvable()) {
                return new Answer(false, "", List.of());
            }

            int bound = manhattan();
            List<Integer> bounds = new ArrayList<>();
            onPath.add(new String(board));

            while (true) {
                bounds.add(bound);
                int result = search(startBlank, 0, bound, -1);

                if (result == FOUND) {
                    return new Answer(true, moves.toString(),
                            List.copyOf(bounds));
                }
                if (result == Integer.MAX_VALUE) {
                    throw new IllegalStateException(
                            "No further contour for solvable board");
                }

                bound = result;
            }
        }
    }

    static void show(String label, String board) {
        Answer a = new Solver(board).solve();
        System.out.println(label + ": " + a.describe());
    }

    public static void main(String[] args) {
        show("Solved", "123456780");
        show("One step", "123456708");
        show("Two steps", "123456078");
        show("Four steps", "123468750");
        show("Six steps", "123568470");
        show("Iterative contours", "162453780");
        show("Another four", "123485760");
        show("Parity impossible", "123456870");
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 IdaStarEightPuzzleDemo.java
java IdaStarEightPuzzleDemo
~~~

**Exact expected output:**

~~~text
Solved: steps=0, path=(empty), bounds=[0]
One step: steps=1, path=R, bounds=[1]
Two steps: steps=2, path=RR, bounds=[2]
Four steps: steps=4, path=ULDR, bounds=[4]
Six steps: steps=6, path=ULLDRR, bounds=[6]
Iterative contours: steps=8, path=LUURDLDR, bounds=[4, 6, 8]
Another four: steps=4, path=LURD, bounds=[4]
Parity impossible: UNSOLVABLE
~~~

### What does each part of the code do?

**Validation:** checks length and that every digit 0..8 appears once. Prevents malformed boards from being misclassified as ordinary unsolvable states.

**Manhattan:** for tile=t, target=t−1; skips tile 0. Manhattan equals 0 if and only if the board matches the goal.

**search:** if f exceeds bound, returns f. If h=0, returns FOUND. Otherwise tries up to four valid slides and computes the minimum pruned f.

**Swap and restore:** from the current board, swaps blank with an adjacent cell to expand. After a failed branch, swaps back. Even when a solution is found, the code swaps back while unwinding **while preserving the winning moves string**.

**onPath:** if a successor is already on the current path, skips recursing on it. On backtrack, must remove the branch's state, or other contours/branches will be wrongly blocked.

**Do not erase moves on FOUND:** winning path characters must remain in `StringBuilder` after recursive calls unwind.

**Threshold sequence:** `solve` starts bound=h(start), calls `search`, and sets the new threshold from the minimum pruned f if the goal was not found. The `bounds` list is printed purely for illustration.

### Limitations of the program

- Applies only to the **3×3 8-puzzle**; does not generalize parity logic to the 15-puzzle.
- Every move costs 1.
- DFS uses recursion; for very deep problems consider JVM stack limits.
- `onPath` stores Strings, incurring overhead; bit-packed/long state encodings can be faster when optimizing.
- The program is an algorithmic demo and provides no stdin UI or visualizer for arbitrary inputs.

## 14. Independent testing with BFS

Do not just run examples and conclude IDA* is optimal. For small 8-puzzle instances, **BFS from the goal** can act as an independent oracle.

BFS builds step-count distances:

~~~text
queue = [GOAL]
dist[GOAL] = 0

while queue not empty:
    state = pop_front(queue)
    for each legal nextState:
        if nextState not in dist:
            dist[nextState] = dist[state] + 1
            push_back(queue, nextState)
~~~

Because all slide actions cost 1 and are reversible, BFS from the goal gives the **optimal solution length** of reachable states.

Running BFS only up to depth 14 generates **several thousand states** sufficient for verification without enumerating all 9! configurations.

For each tested state:

1. Run IDA* and verify **solvable=true**.
2. Compare **moves.length = dist_BFS(state)**.
3. Apply each letter R,D,L,U following blank movement rules, verifying no step leaves the board.
4. Verify the final board **equals goal**.
5. Verify the first threshold equals start's Manhattan distance.
6. Verify thresholds **strictly increase** and the last threshold equals optimal cost.
7. For odd-parity boards, must return **UNSOLVABLE**.

### Why is BFS a good oracle?

BFS uses no heuristic, no f-bound, and no next-threshold calculation. If IDA* code has bugs in swapping, path tracking, thresholds, or pruning, BFS can expose them via solution length or final board state.

### Scramble count is not the optimal answer

If 20 random slides are applied from the goal, the resulting board may be only 4 steps away due to backtracking moves. Never treat scramble length as ground truth for shortest path length. Use BFS or a proper reference algorithm.

### Checking unseen states in depth-limited BFS

If a state does not appear in the BFS table up to depth 14, one can only conclude **depth-limited BFS does not know the distance**, never that it is UNSOLVABLE. Run deeper BFS, use another oracle, or use the parity invariant to prove unsolvability.

## 15. Possible optimizations

### Move ordering

Trying successors with smaller h first can find the goal sooner once the contour is large enough, especially with high branching. Yet computing h and sorting successors also costs time, so benchmark it.

**Traversal order does not change the valid solution set** as long as all allowed actions are checked and pruning remains safe. The winning path may differ when multiple optimal solutions tie in length.

### Incremental Manhattan

Instead of recomputing Manhattan from scratch for every state, update delta h when a single tile slides one cell:

**h(next)=h(current)−oldDistance(tile)+newDistance(tile)**.

With only 9 cells in the 8-puzzle the gain is minor; in larger puzzles, incremental updates save substantial work.

### Pattern databases

Precompute optimal distances for subsets of tiles; combine with proofs to form stronger admissible heuristics. This can sharply reduce expanded nodes at the expense of table RAM.

### Bounded transposition table

A small cache can store processed states by g and bound info, reducing duplicates within a contour. However, proper rules on **paths, thresholds, and states** are required. Never store a permanent visited flag that blocks all future revisits.

### Avoiding deep recursion

Use an explicit stack with state/blank/g/next-action fields and undo info when solutions can be very deep. An explicit stack still uses O(d) memory while avoiding Java recursion limits.

## 16. Extending to non-uniform costs

General IDA* is not restricted to cost-1 steps.

If the cost between n and n' is c(n,n')≥0:

**g(n')=g(n)+c(n,n')**.

Heuristic h must lower-bound **total remaining cost**, not merely action count by default.

For example, a robot crosses regular cells at cost 1 and rough cells at cost 4. Manhattan multiplied by the **minimum valid move cost** can be an admissible heuristic if every move pays at least cost 1. However, turning costs, long slides, or teleporters can invalidate that formula; check the actual model.

If costs are floating-point/real numbers, nextBound can take non-integer values. Never step blindly by `bound+1`.

### Zero-cost cycles and negative-cost cycles

Cost-0 cycles do not increase g, so they can cause infinite loops without state control. On finite graphs, `onPath` eliminates cycles on the current path, though completeness still needs careful analysis.

Negative cycles can decrease total cost without lower bound; standard IDA* assuming non-negative costs is unsuitable. If negative cycles can reach a goal, sometimes no finite optimal solution exists.

## 17. When to choose IDA* over A*?

**Consider IDA\*** when:

- RAM is too tight to hold open/closed.
- Successors can be generated quickly in the state space.
- The heuristic is admissible and fairly strong.
- Solution depth fits within stack/memory limits.
- Re-expanding states across contours is acceptable.

**Consider A\*** when:

- Sufficient RAM is available and runtime speed is prioritized.
- Many paths reach the same state, where storing bestG reduces duplication.
- The heuristic is effective and the frontier stays manageable.

**Consider BFS** when states are small and all actions cost 1. **Dijkstra** fits non-negative graphs without a suitable heuristic. **IDDFS** fits when minimizing steps without a useful heuristic.

### Comparing complexity properly

IDA*'s O(d) space bound refers to the **DFS path and auxiliary data**. Time depends on total nodes examined across all contours. A* can require memory proportional to the number of states in open/closed.

Do not write a table claiming "IDA* is always O(b^d) time, A* is always O(b^d) space" without stating assumptions; real cost depends on branching, heuristic quality, duplicate states, data structures, and stopping criteria.

## 18. Common mistakes

1. **Pruning by g without h** while still calling it IDA*.
2. **Not repeating DFS** after the first contour finds no solution.
3. **Increasing bound arbitrarily**, ignoring the minimum exceeded f.
4. **Taking max f instead of min f** as the new threshold.
5. **Failing to return f when pruned**, making the next contour undeterminable.
6. **Using an overestimating heuristic** while still claiming optimality.
7. **Including tile 0 in Manhattan**, double-counting moves.
8. **Using target index equal to tile instead of tile−1** for goal 123456780.
9. **Failing to check out-of-bounds moves**, generating invalid states.
10. **Failing to restore the board after a failed DFS branch**, corrupting subsequent branches' start state.
11. **Forgetting to remove characters from moves on backtrack**, leaving extra steps in the winning string.
12. **Erasing moves of the winning path**, losing the solution.
13. **Forgetting to remove the onPath key on backtrack**, wrongly blocking other branches.
14. **Keeping a global visited set across all contours**, preventing needed re-exploration.
15. **Not checking 8-puzzle parity**, wasting time on unsolvable boards.
16. **Applying 3×3 parity to 4×4**, misclassifying solvability.
17. **Counting scramble moves as the optimal answer**, even though scrambles can backtrack.
18. **Checking only that moves reach the goal without comparing optimal length**.
19. **Claiming IDA* is always faster than A\*** due to lower RAM.
20. **Ignoring HashSet/String overhead** when assessing Java memory.
21. **Using very deep recursive DFS without considering stack limits**.
22. **Adding two admissible heuristics without a proof**, risking overestimation.
23. **Using a step-count heuristic when optimizing differing costs**, mismatching units of g and h.
24. **Applying standard IDA* to graphs with negative cycles**, where no optimum may exist.
25. **Confusing onPath with a global closed set**, causing wrong pruning.
26. **Not handling start already equal to goal**, missing 0-length solutions.
27. **Treating valid odd-parity boards as syntax errors**, conflating two conditions.
28. **Assuming any state unvisited by depth-14 BFS is unsolvable**, confusing unexplored with unreachable.

## 19. Self-check questions

**Question 1.** Which f does IDA* use?  
**Answer:** f(n)=g(n)+h(n), where g is spent cost and h is a lower bound on remaining cost.

**Question 2.** How does IDA*'s limit differ from IDDFS?  
**Answer:** IDDFS bounds by depth/g, whereas IDA* bounds by f=g+h.

**Question 3.** Within a contour with bound=10, how is a node with f=12 handled?  
**Answer:** Prune the branch and return 12 as a candidate for the next threshold.

**Question 4.** Values exceeding bound are 14, 11, 17. What is the next threshold?  
**Answer:** 11.

**Question 5.** What is an admissible heuristic?  
**Answer:** One that never overestimates optimal remaining cost.

**Question 6.** Why is 8-puzzle Manhattan admissible?  
**Answer:** Each move shifts one numbered tile by one cell; total shifts cannot be less than the sum of Manhattan distances across tiles.

**Question 7.** How do IDA* and A* trade off memory?  
**Answer:** IDA* keeps mainly the DFS path; A* usually holds a larger frontier/bestG to reduce re-traversal.

**Question 8.** When is onPath cleared?  
**Answer:** When backtracking from a failed branch, allowing other branches to visit that state legitimately.

**Question 9.** For state 162453780, what is its initial h and optimal solution length?  
**Answer:** h=4, optimal solution length 8 steps, bounds 4, 6, 8.

**Question 10.** Setting h=0 makes IDA* resemble which algorithm?  
**Answer:** IDDFS when every step costs 1.

**Question 11.** Is board 123456870 solvable?  
**Answer:** No, odd inversion count on the 3×3 puzzle with fixed goal.

**Question 12.** Can two admissible heuristics be summed arbitrarily?  
**Answer:** No, that can double-count; max of two admissible heuristics remains admissible.

**Question 13.** Why is BFS a good oracle on the 8-puzzle?  
**Answer:** Every step costs 1; BFS gives optimal step counts independent of h and contours.

**Question 14.** Can IDA* handle non-uniform costs?  
**Answer:** Yes, if g sums true costs, the heuristic matches, and the next bound follows f rather than simply bound+1.

**Question 15.** When should recursion be avoided in IDA*?  
**Answer:** When paths can be very deep, exceeding the JVM stack capacity.

## 20. Summary

**IDA* = repeated DFS bounded by f=g+h, not DFS with a single depth limit.**

A correct implementation should:

1. Define state, goal, operations, and costs.
2. Choose an admissible heuristic, preferably consistent.
3. Initialize bound=h(start) when g(start)=0.
4. Run DFS and **prune when f>bound**.
5. Find **min f exceeding bound** as the next threshold.
6. Restore board/path accurately on backtrack.
7. Block cycles on the current path, avoiding faulty global visited sets.
8. Return the first solution when the contour meets optimality conditions.
9. For the 8-puzzle, use Manhattan excluding blank and check parity to detect unsolvability.
10. QA with an independent BFS oracle, checking both **optimal length and action sequence**.
11. Choose IDA* when **RAM matters more than recomputation**; compare with A* if RAM is ample.

**Key takeaway:** IDA* saves memory by *not holding a global frontier*, yet must *revisit many states* across increasing f thresholds. A strong heuristic determines how effective that trade-off becomes.
