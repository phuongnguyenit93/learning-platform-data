# Grid Pathfinding with Obstacles and Movement Rules

A map of square cells looks simple, yet **grid pathfinding** can completely change its answer when you alter **movement rules**, **step prices**, **resource states**, or **obstacle handling**. A wall cell may be impassable, breakable exactly k times, or blocked only at certain times. Diagonal moves may be allowed, forbidden, or valid only when not "cutting a corner" past two walls. Therefore, before picking BFS, Dijkstra, or A*, you must **accurately model a state and every valid transition**.

This lesson belongs to **State-Space Search** and focuses on **Grid Pathfinding with Obstacles and Movement Rules**. We will learn how to turn a map into an **implicit graph**, prove when **BFS** finds the fewest steps, distinguish 4-directional and 8-directional grids, check **diagonal corner-cutting**, use **Dijkstra** when cells have varying costs, use **A\*** with compatible heuristics, augment states when up to k walls may be broken, reconstruct paths, and recognize "no path." The practical section includes a standalone **Java 17+ program** with four modes: 4-directional BFS, 8-directional BFS with/without corner cutting, Dijkstra by destination cell cost, and BFS with a wall-break budget. The lesson concludes with concrete examples, complexity analysis, independent testing, and common mistakes.

**Objectives:** given a problem description, define the exact state key, determine valid transition edges, pick the algorithm matching weight type, handle corners as required, use corresponding visited/dist/parent arrays, and explain why a returned path is **shortest under the problem's objective function**, not merely any path.

## 1. From grid cells to a state graph

Given a grid with R rows and C columns. A cell has **0-based** coordinates **`(r,c)`** with `0≤r<R` and `0≤c<C`. In the basic setup:

- `S`: start cell.
- `G`: goal cell.
- `.`: walkable empty cell.
- `#`: impassable wall/obstacle.
- Digits `1..9`: cells with **entry cost** equal to that digit in the weighted terrain variant.

If each state only needs position, set **`state=(r,c)`**. An **edge of the implicit graph** from (r,c) to (nr,nc) exists when that move:

1. Belongs to the **allowed set of movement directions**.
2. Does not leave the grid.
3. Has a valid target cell under wall/resource rules.
4. Satisfies all **additional conditions**, such as no corner cutting, one-way rules, keys/locks, or timing.

**Implicit graph** means no upfront edge list is built for all cells: when processing a state, we generate at most four or eight adjacent cells by the rules. This saves memory and operates directly on the matrix.

### Choose the optimization objective before choosing the algorithm

Many different questions exist:

- **Fewest steps:** every valid step costs **1**, regardless of which cell is entered.
- **Minimum total cost:** entering cells costs more or less depending on terrain weights.
- **Fewest wall breaks:** cost prioritizes number of breaks, not necessarily fewest steps.
- **Fewest steps within a budget of k breaks:** optimizes step count, yet state must track breaks used.
- **Minimum time with turn/traffic-light rules:** cost depends on direction or time.
- **Multi-objective optimization:** e.g., least danger first, then fewest steps among least-dangerous paths.

Never assume "shortest path" always means **fewest edges**. The chosen algorithm must optimize the exact quantity requested.

## 2. Four directions: grids of maximum degree 4

For axis-aligned movement, the direction set is:

~~~text
up:    (-1,  0)
right: ( 0, +1)
down:  (+1,  0)
left:  ( 0, -1)
~~~

From cell (r,c), a candidate step goes to `(r+dr,c+dc)`. Before enqueuing, check:

**`0≤nr<R ∧ 0≤nc<C ∧ grid[nr][nc]≠'#'`.**

If every step costs 1, path distance is simply step count; **BFS** returns a fewest-step path. No "diagonal corner-cutting" check is needed because diagonal moves do not exist.

Open grid example:

~~~text
S..
...
..G
~~~

S=(0,0), G=(2,2), needing at least two steps right and two steps down ⇒ at least **4** steps. BFS finds a path such as:

**`(0,0)→(0,1)→(0,2)→(1,2)→(2,2)`**,

length 4. Other optimal paths exist; the order of directions decides **which specific path** is printed without changing optimal distance.

### Why is BFS right?

The FIFO queue visits states in **non-decreasing step count** from S. States at distance d only generate new neighbors at distance d+1. When a cell is visited **for the first time** in unit-cost BFS, a fewest-step path to it has already been found. Hence marking visited immediately **upon enqueuing** is safe and prevents duplicate pushes.

When goal cell G is **popped from the queue**, dist[G] is the minimum step count; search can stop early. In valid unit-cost BFS, stopping on **first discovery** of G after assigning dist also works; the sample program uses the pop rule so expanded counts are easy to follow.

## 3. Eight directions: diagonals allowed, corners must be defined

The 8-direction set consists of the four cardinal directions plus four diagonals:

~~~text
(-1, 0)   (0,+1)   (+1, 0)   (0,-1)
(-1,+1)   (+1,+1)  (+1,-1)   (-1,-1)
~~~

A diagonal step to `(r+dr,c+dc)` has `|dr|=|dc|=1`.

**Two different rules** must be kept separate:

1. **Corner cutting allowed:** only the target cell must not be a wall; a diagonal step can squeeze through the "corner gap" between two side obstacles.
2. **Corner cutting strictly forbidden:** when moving diagonally, **both axis-adjacent cells** `(r+dr,c)` and `(r,c+dc)` must be open. If **either** is a wall, that diagonal step is invalid.

Both rules appear in problem specs and game engines; neither is universally assumed by default. Read the exact wording of the rules. The Java program lets you toggle both for comparison.

### Decisive example: one step or unreachable?

~~~text
S#
#G
~~~

S=(0,0), G=(1,1), both side cells are walls.

- If **corner cutting is allowed**, diagonal S→G is valid ⇒ distance **1**.
- If **corner cutting is forbidden**, both side cells are blocked ⇒ S has no exit at all ⇒ **no path**.

This is not a BFS bug: **the state graph changed because the transition rule changed**.

### 4 directions, 8 directions, and geometric metrics

On an **empty grid** with step cost 1:

- 4 directions: **Manhattan** distance `d₄=|Δr|+|Δc|`.
- 8 directions, diagonal cost 1: **Chebyshev** distance `d₈=max(|Δr|,|Δc|)`.
- 8 directions, cardinal cost 1 and diagonal cost √2: **octile** distance on an empty grid is `max(dx,dy)+(√2−1)min(dx,dy)`.

**With walls:** empty-grid formulas generally reduce to **lower bounds** on true distance because obstacles restrict options. When corner cutting is forbidden, true distance can exceed Chebyshev or become unreachable.

**Important:** if diagonal steps cost **√2**, the problem is **weighted pathfinding**: BFS no longer optimizes total cost. Use Dijkstra/A* with real weights and a suitable heuristic. Eight-directional BFS in this code explicitly defines **every step, including diagonals, to cost exactly 1**.

## 4. Walls and detours: a heuristic is not the answer

Consider:

~~~text
S..#G
...#.
.....
~~~

Moving in 4 directions from S=(0,0) to G=(0,4), Manhattan distance is 4. Yet walls at column 3 in rows 0 and 1 force a detour down to row 2:

~~~text
(0,0) -> (0,1) -> (0,2) -> (1,2)
      -> (2,2) -> (2,3) -> (2,4)
      -> (1,4) -> (0,4)
~~~

This path takes **8** steps, and BFS confirms no shorter path exists. Manhattan **4 is not** the true distance 8; it is a lower bound usable in A*.

A heuristic like Manhattan is valuable for **priority ordering**, never a substitute for checking obstacles and generating walkable edges.

## 5. 4/8-directional BFS: standard implementation

Core data:

- `dist[r][c]`: fewest steps found to cell; initially **−1** meaning unvisited.
- `parentR[r][c], parentC[r][c]`: coordinates of the predecessor cell on the discovered path.
- FIFO queue holding newly discovered coordinates.
- `dirs` array holding 4 or 8 coordinate offsets.

Pseudocode:

~~~text
dist[start] = 0
queue.add(start)

while queue is not empty:
    u = queue.removeFirst()
    if u == goal:
        reconstruct path from parent
        return dist[u]

    for direction in selected movement rules:
        v = u + direction
        if v outside grid or blocked:
            continue
        if diagonal and forbidCornerCut:
            if either adjacent side-cell is blocked:
                continue
        if dist[v] != -1:
            continue

        dist[v] = dist[u] + 1
        parent[v] = u
        queue.addLast(v)

return unreachable
~~~

When **no path exists**, the queue empties without seeing G. Return a clear marker such as **distance = −1** and an empty path, never Manhattan or temporary steps to a nearest cell.

### Why is parent enough to reconstruct a path?

Each cell v is first added to the queue by a cell u that already has a dist. Store `parent[v]=u`; if v≠S, loop from G to parent until S and reverse the order. Each parent step decreases dist by 1, so parent pointers form no cycles and path edge count equals dist[G].

**Only one optimal path** is chosen when multiple routes exist; counting all shortest paths requires DP/counting over the BFS layer DAG rather than reading a single parent pointer.

## 6. Varying terrain cell costs: must use Dijkstra

In many games/maps, stepping onto sand costs 5 while flat ground costs 1. The problem now minimizes **total cost**, not step count. Using a FIFO queue and visited-on-first-sight BFS can pick a path with fewer steps that is **more expensive** than a longer route.

Example:

~~~text
S91G
1111
~~~

Convention:

- `S` has initial cost **0** (no charge for starting at source).
- Stepping **into** a digit cell 1..9 costs that digit.
- Stepping into `.` or `G` costs 1.
- `#` is impassable.
- Only **4-directional** moves.

The top-row path takes three steps:

`S→9→1→G`, cost **9+1+1=11**.

Yet the five-step detour:

**`(0,0)→(1,0)→(1,1)→(1,2)→(0,2)→(0,3)`**,

costs **1+1+1+1+1=5**.

Hence the right answer is **min total cost=5**, even though the optimal path takes **more steps** than the straight route.

### Dijkstra on a grid

When all edge costs are **non-negative**, Dijkstra uses a priority queue prioritizing **smallest `dist`**:

1. Initialize `dist[S]=0`, others +∞.
2. Pop cell with smallest tentative cost, skipping stale entries.
3. When a cell is first popped at its best cost, mark it **settled/closed**.
4. For each valid step to v, try `newCost=dist[u]+enterCost(v)`.
5. If smaller than dist[v], update, save parent, and push a new entry onto the queue.
6. Stop when G is popped at optimal cost.

Because costs 1..9 are all positive, Dijkstra guarantees the first settled path to G has minimum total cost. On an R×C grid, each cell has at most four neighbors ⇒ `O(RC log(RC))` time and `O(RC)` space for a standard priority-queue implementation.

### When to choose a different algorithm?

- All edges cost **1**: BFS achieves `O(V+E)`.
- All edges cost **0 or 1**: **0–1 BFS** with a deque, pushing 0-edges to front and 1-edges to back, typically achieves `O(V+E)`.
- Arbitrary non-negative edge costs: **Dijkstra**, or A* if an admissible/consistent heuristic exists and is handled properly.
- Negative costs exist: Dijkstra is **no longer** guaranteed right; analyze problem type and negative cycles and choose an appropriate method.
- Multi-criteria optimization: must define priority order and weights, potentially using augmented states or a multi-objective algorithm.

**Do not add geometric path length instead of the enterCost rule.** If the spec charges on leaving a cell or charges per edge rather than destination cell, adjust the addition formula accordingly.

## 7. A* on a grid: optimal with a valid heuristic

A* maintains:

**`g(s)` = known cost from start to s**,  
**`h(s)` = estimated lower bound on remaining cost to goal**,  
**`f(s)=g(s)+h(s)`**.

The priority queue prefers smallest f; like Dijkstra, yet exploits goal information. When **h=0**, A* reduces to Dijkstra in standard models.

### Heuristics by movement rule

| Movement rule | Common lower-bound heuristic |
|---|---|
| 4 directions, every step costs 1 | `Manhattan=|Δr|+|Δc|` |
| 8 directions, every step costs 1 | `Chebyshev=max(|Δr|,|Δc|)` |
| 8 directions, cardinal 1, diagonal √2 | `Octile=max(dx,dy)+(√2−1)min(dx,dy)` |
| 4 directions, every entered cell costs at least m≥0 | `m·Manhattan` |
| 8 directions, every step costs at least m | `m·Chebyshev` |
| Cheap teleports or special rules | Needs separate bound proof; `h=0` is always safe if remaining costs are non-negative |

Formulas must be re-evaluated if rules change: cost-1 diagonals make Manhattan **overestimate** (0,0) to (1,1) as 2 when only 1 step is needed. An overestimating heuristic cannot serve as an A* optimality certificate.

### Admissible and consistent

**Admissible:** `h(s)≤h*(s)`, never exceeding true optimal remaining cost.

**Consistent:** for every transition u→v with cost c, **`h(u)≤c(u,v)+h(v)`**, and `h(goal)=0`.

A consistent heuristic ensures f never decreases along a path; when a state is popped at its best g, it can be permanently **closed**. Manhattan on 4-directional unit-cost grids is both admissible and consistent; blocking some steps with walls cannot break the inequality on edges **remaining valid**.

If a heuristic is admissible yet **inconsistent**, graph-search A* must allow **reopening** when a new path achieves a better g to a closed state. Java's Dijkstra here uses h=0, avoiding this issue.

### When breaking up to k walls, which heuristic?

If moves are still 4-directional and cost 1 each, even with wall-breaking privileges **Manhattan remains a lower bound**: every path must still change coordinates by the full difference. A heuristic of "BFS distance on the grid without wall breaking" can be an **upper bound or infinite** relative to paths allowed to break walls, so never use it as a lower bound without proof.

## 8. Breaking up to k walls: the state must be augmented

Allow an agent to pass through at most k wall cells over the entire journey, spending **one resource unit** each time it **steps into a `#` cell**. Every 4-directional step consumes **1 time unit**, whether entering a wall or an empty cell.

A state of `(r,c)` alone is no longer enough: two paths reaching cell (r,c) having spent different numbers of wall breaks have **different future capabilities**.

We need:

**`state=(r,c,used)`**,

where `used` is the number of wall breaks spent so far, `0≤used≤k`.

When stepping from (r,c,used) to (nr,nc):

- If next cell is `.`, `S`, `G`, or a digit: `newUsed=used`.
- If next cell is `#`: `newUsed=used+1`.
- Skip step if `newUsed>k`.
- Every step still costs 1, so **BFS on the augmented state space** finds the fewest steps.

### Obvious examples

~~~text
S#G
~~~

- `k=0`: cannot cross the wall cell, result **−1**.
- `k=1`: go S→#→G, **2 steps**, 1 break used.

With:

~~~text
S##G
~~~

- `k=1`: cannot cross both walls on a single-row grid.
- `k=2`: path S→#→#→G, **3 steps**, 2 breaks used.

### Why must visited have a third dimension?

Suppose cell x is reached via:

- `state₁=(x,used=0)` in 6 steps.
- `state₂=(x,used=1)` in 4 steps.

State₂ arrives earlier yet has less resource left. We cannot skip state₁ merely because coordinate x was visited: if a wall needs crossing later, state₁ can complete the trip while state₂ cannot.

Thus the right array is:

**`visited[r][c][used]`**, and parent must store the **full previous state**, not just (r,c).

BFS marks each triple on enqueue. Maximum space is **`R·C·(k+1)` states**, giving **`O(RC(k+1))`** time and memory for 4 directions. On large maps, k can sharply increase RAM usage.

### Capping k at the wall count

If there are W wall cells and only **one shortest path** is needed, one can set `effectiveK=min(k,W)`. A shortest path by step count **never needs to repeat a coordinate** (if it does, removing the cycle shortens the path), so it cannot enter more than W distinct wall cells on an optimal path. Capping k this way preserves the answer.

**Exact semantics of the code:** one resource unit is deducted **each time a wall cell is entered**, not modeling a wall becoming **permanently broken for all future passes**. For cycle-free shortest paths, this distinction usually does not alter the answer; yet if a problem specifies permanently demolished walls reusable later or multiple agents passing through, you must model the **set of broken walls**, never equating the two problems.

### Can we prefer fewer wall breaks among fewest-step paths?

FIFO BFS guarantees **minimum step count**. For a secondary objective "among fewest-step paths, break the fewest walls," you must add a tie-breaker or optimize the pair **(steps,breaks)**. Do not assume the first popped goal state always breaks the fewest walls among all equal-step paths; that depends on traversal order.

## 9. When states must hold even more information

State augmentation is a general principle, not limited to k walls.

| Transition rule | Appropriate state | Why position alone fails |
|---|---|---|
| Walk fixed empty cells | `(r,c)` | Future costs depend only on position |
| Break at most k walls | `(r,c,used)` | Remaining budget affects later paths |
| Keys / unlocking doors | `(r,c,keyMask)` | Door passage depends on held keys |
| Left/right turn penalties | `(r,c,direction)` | Turn cost depends on arrival direction |
| Map changing with period p | `(r,c,time mod p)` | Same cell at different phases allows different moves |
| One-time teleport ability | `(r,c,usedTeleport)` | Remaining ability affects future states |
| At most b fuel uses | `(r,c,fuel)` | Resource depends on history |
| Two characters moving together | `(r1,c1,r2,c2,...)` | Collision / second agent's position matters |

A **valid state** must hold enough information so that **future transitions and costs depend solely on the current state**, not on unencoded history. This is the practical condition for visited/bestDistance to remain meaningful.

### Example: turn penalties

If continuing straight costs 1 while turning costs an extra 5, two paths arriving at the same cell from different directions have different continuation costs. Dijkstra storing only `dist[r][c]` can discard a better future orientation. Use `dist[r][c][direction]` and initialize an "unset" direction at S or add a special initial state.

### Example: moving obstacles

If cells are blocked at varying times, stepping from (r,c) to a neighbor may be valid at t=2 yet invalid at t=3. With period p, wrap state by `t mod p`; if **waiting in place** is allowed, add a wait edge `(r,c,t)→(r,c,t+1)` with its time cost. Avoid modeling unbounded integer t if periodicity can be proven and folded.

## 10. Distinguishing BFS, 0–1 BFS, Dijkstra, and A* in one table

| Problem characteristic | Typical algorithm | Why |
|---|---|---|
| All steps cost 1, no resources | **BFS** | Queue by step count, O(V+E) |
| All steps cost 1, finite resource state | **BFS on augmented state** | Every transition still costs 1 |
| Every transition costs 0 or 1 | **0–1 BFS** | Deque prioritizes 0-cost edges |
| Every transition has non-negative cost | **Dijkstra** | Pops by smallest true cost |
| Valid admissible heuristic exists | **A\*** | Prioritizes g+h, can expand fewer states |
| Need nearest targets from multiple sources | **Multi-source BFS/Dijkstra** | Seed multiple sources into initial queue/PQ |
| Negative edges exist | Analyze Bellman–Ford / suitable variant | Dijkstra no longer guaranteed right |
| Only asking reachability, no optimization | BFS/DFS | Reachability doesn't require PQ |
| Map/rules change continuously | Recompute or use dynamic path planning | Prior precomputation may expire |

**Do not choose an algorithm mechanically by "grid" vs. "graph"**: a grid is simply a state encoding. What decides the algorithm is **transition rules, costs, and constraints**.

## 11. Complete Java 17+: four pathfinding modes

The demo uses a **static map**. It checks:

- Non-empty, **rectangular** grid, all rows equal length.
- Exactly one `S` and one `G`; the two symbols occupy distinct cells.
- Accepts only `S`, `G`, `.`, `#`, and digits `1..9`.
- 0-based coordinates.
- Never steps out of bounds.
- Map is static; algorithms **never mutate wall cells**.
- In unit-cost BFS, digits are **walkable cells costing one step**.
- In Dijkstra, entering a digit cell costs that digit; entering `.` or `G` costs 1; starting cost at S is 0.
- In wall-break BFS, **stepping into a `#` cell** spends one break and **one unit of time**. Given budget k≥0, returns fewest steps among all paths using at most k breaks.
- When unreachable, `distance/cost=-1` and `path=[]`. In wall-break BFS, `broken=-1` when no solution exists.

Each result prints `expanded`, the number of states actually popped from the queue/PQ and processed; it is **not** total grid vertices nor path length. This number depends on direction order and priority-queue tie-breaking.

### Source code: `GridPathRulesDemo.java`

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public final class GridPathRulesDemo {
    // Four cardinal directions first; four diagonals afterward.
    private static final int[][] DIRS = {
        {-1, 0}, {0, 1}, {1, 0}, {0, -1},
        {-1, 1}, {1, 1}, {1, -1}, {-1, -1}
    };

    private record Grid(
            char[][] cells, int rows, int cols,
            int startRow, int startCol,
            int goalRow, int goalCol, int wallCount) {

        static Grid parse(String... lines) {
            if (lines == null || lines.length == 0
                    || lines[0] == null || lines[0].isEmpty()) {
                throw new IllegalArgumentException("Invalid grid");
            }
            int rows = lines.length;
            int cols = lines[0].length();
            char[][] cells = new char[rows][cols];
            int starts = 0, goals = 0, walls = 0;
            int sr = -1, sc = -1, gr = -1, gc = -1;

            for (int r = 0; r < rows; r++) {
                if (lines[r] == null
                        || lines[r].length() != cols) {
                    throw new IllegalArgumentException(
                            "Grid must be rectangular");
                }
                for (int c = 0; c < cols; c++) {
                    char ch = lines[r].charAt(c);
                    if (ch != 'S' && ch != 'G'
                            && ch != '.' && ch != '#'
                            && !(ch >= '1' && ch <= '9')) {
                        throw new IllegalArgumentException(
                                "Unknown tile symbol");
                    }
                    cells[r][c] = ch;
                    if (ch == 'S') {
                        starts++;
                        sr = r;
                        sc = c;
                    } else if (ch == 'G') {
                        goals++;
                        gr = r;
                        gc = c;
                    } else if (ch == '#') {
                        walls++;
                    }
                }
            }

            if (starts != 1 || goals != 1) {
                throw new IllegalArgumentException(
                        "Exactly one S and G required");
            }
            return new Grid(
                    cells, rows, cols, sr, sc, gr, gc, walls);
        }
    }

    private record PathResult(
            long distance, List<String> path, int expanded) {}

    private record BreakResult(
            long distance, int broken,
            List<String> path, int expanded) {}

    private record Node(int row, int col, long cost) {}

    private record Walk(int row, int col, int used, int steps) {}

    private static boolean inside(Grid grid, int r, int c) {
        return r >= 0 && r < grid.rows()
                && c >= 0 && c < grid.cols();
    }

    private static boolean open(Grid grid, int r, int c) {
        return inside(grid, r, c)
                && grid.cells()[r][c] != '#';
    }

    // Forbid a diagonal if EITHER orthogonal side tile
    // is blocked; destination must also be open.
    private static boolean stepAllowed(
            Grid grid, int r, int c,
            int dr, int dc, boolean forbidCornerCut) {
        int nr = r + dr;
        int nc = c + dc;
        if (!open(grid, nr, nc)) {
            return false;
        }
        if (forbidCornerCut && dr != 0 && dc != 0) {
            return open(grid, r + dr, c)
                    && open(grid, r, c + dc);
        }
        return true;
    }

    private static List<String> reconstruct(
            Grid grid, int[][] prevRow, int[][] prevCol,
            int r, int c) {
        List<String> result = new ArrayList<>();
        while (true) {
            result.add("(" + r + "," + c + ")");
            if (r == grid.startRow()
                    && c == grid.startCol()) {
                break;
            }
            int pr = prevRow[r][c];
            int pc = prevCol[r][c];
            if (pr < 0 || pc < 0) {
                throw new IllegalStateException(
                        "Broken parent chain");
            }
            r = pr;
            c = pc;
        }
        Collections.reverse(result);
        return List.copyOf(result);
    }

    // Every move, including diagonal, costs exactly 1.
    static PathResult bfs(
            Grid grid, boolean allowDiagonal,
            boolean forbidCornerCut) {
        int rows = grid.rows(), cols = grid.cols();
        int[][] dist = new int[rows][cols];
        int[][] prevRow = new int[rows][cols];
        int[][] prevCol = new int[rows][cols];

        for (int r = 0; r < rows; r++) {
            Arrays.fill(dist[r], -1);
            Arrays.fill(prevRow[r], -1);
            Arrays.fill(prevCol[r], -1);
        }
        ArrayDeque<int[]> queue = new ArrayDeque<>();
        int sr = grid.startRow(), sc = grid.startCol();
        dist[sr][sc] = 0;
        queue.addLast(new int[] {sr, sc});
        int expanded = 0;
        int directions = allowDiagonal ? 8 : 4;

        while (!queue.isEmpty()) {
            int[] current = queue.removeFirst();
            int r = current[0], c = current[1];
            expanded++;

            if (r == grid.goalRow() && c == grid.goalCol()) {
                return new PathResult(dist[r][c],
                        reconstruct(
                                grid, prevRow, prevCol, r, c),
                        expanded);
            }

            for (int d = 0; d < directions; d++) {
                int dr = DIRS[d][0], dc = DIRS[d][1];
                if (!stepAllowed(
                        grid, r, c, dr, dc, forbidCornerCut)) {
                    continue;
                }
                int nr = r + dr, nc = c + dc;
                if (dist[nr][nc] != -1) {
                    continue; // First discovery is optimal in BFS.
                }
                dist[nr][nc] = dist[r][c] + 1;
                prevRow[nr][nc] = r;
                prevCol[nr][nc] = c;
                queue.addLast(new int[] {nr, nc});
            }
        }
        return new PathResult(-1, List.of(), expanded);
    }

    // Dijkstra: four directions, pay upon ENTERING a tile.
    static PathResult weighted(Grid grid) {
        int rows = grid.rows(), cols = grid.cols();
        long[][] best = new long[rows][cols];
        int[][] prevRow = new int[rows][cols];
        int[][] prevCol = new int[rows][cols];
        boolean[][] settled = new boolean[rows][cols];

        for (int r = 0; r < rows; r++) {
            Arrays.fill(best[r], Long.MAX_VALUE);
            Arrays.fill(prevRow[r], -1);
            Arrays.fill(prevCol[r], -1);
        }

        Comparator<Node> order = Comparator
                .comparingLong(Node::cost)
                .thenComparingInt(Node::row)
                .thenComparingInt(Node::col);
        PriorityQueue<Node> queue = new PriorityQueue<>(order);

        int sr = grid.startRow(), sc = grid.startCol();
        best[sr][sc] = 0;
        queue.add(new Node(sr, sc, 0));
        int expanded = 0;

        while (!queue.isEmpty()) {
            Node node = queue.remove();
            int r = node.row(), c = node.col();
            if (node.cost() != best[r][c] || settled[r][c]) {
                continue; // Skip stale heap entries.
            }
            settled[r][c] = true;
            expanded++;

            if (r == grid.goalRow() && c == grid.goalCol()) {
                return new PathResult(node.cost(),
                        reconstruct(
                                grid, prevRow, prevCol, r, c),
                        expanded);
            }

            for (int d = 0; d < 4; d++) {
                int dr = DIRS[d][0], dc = DIRS[d][1];
                if (!stepAllowed(grid, r, c, dr, dc, true)) {
                    continue;
                }
                int nr = r + dr, nc = c + dc;
                if (settled[nr][nc]) {
                    continue;
                }
                char tile = grid.cells()[nr][nc];
                int entering = tile >= '1' && tile <= '9'
                        ? tile - '0' : 1;
                long next = Math.addExact(node.cost(), entering);

                if (next < best[nr][nc]) {
                    best[nr][nc] = next;
                    prevRow[nr][nc] = r;
                    prevCol[nr][nc] = c;
                    queue.add(new Node(nr, nc, next));
                }
            }
        }
        return new PathResult(-1, List.of(), expanded);
    }

    // BFS over (row, col, number of walls entered).
    // Every move costs 1; entering '#' consumes one break.
    static BreakResult breakWalls(Grid grid, int maxBreaks) {
        if (maxBreaks < 0) {
            throw new IllegalArgumentException(
                    "Negative wall-break budget");
        }

        int rows = grid.rows(), cols = grid.cols();
        int limit = Math.min(maxBreaks, grid.wallCount());

        boolean[][][] seen =
                new boolean[rows][cols][limit + 1];
        Walk[][][] previous =
                new Walk[rows][cols][limit + 1];
        ArrayDeque<Walk> queue = new ArrayDeque<>();
        Walk start = new Walk(
                grid.startRow(), grid.startCol(), 0, 0);

        seen[start.row()][start.col()][0] = true;
        queue.addLast(start);
        int expanded = 0;

        while (!queue.isEmpty()) {
            Walk cur = queue.removeFirst();
            expanded++;

            if (cur.row() == grid.goalRow()
                    && cur.col() == grid.goalCol()) {
                List<String> path = new ArrayList<>();
                Walk w = cur;
                while (w != null) {
                    path.add("(" + w.row()
                            + "," + w.col() + ")");
                    w = previous[w.row()][w.col()][w.used()];
                }
                Collections.reverse(path);
                return new BreakResult(
                        cur.steps(), cur.used(),
                        List.copyOf(path), expanded);
            }

            for (int d = 0; d < 4; d++) {
                int nr = cur.row() + DIRS[d][0];
                int nc = cur.col() + DIRS[d][1];
                if (!inside(grid, nr, nc)) {
                    continue;
                }

                int nextUsed = cur.used()
                        + (grid.cells()[nr][nc] == '#' ? 1 : 0);
                if (nextUsed > limit
                        || seen[nr][nc][nextUsed]) {
                    continue;
                }

                Walk next = new Walk(
                        nr, nc, nextUsed, cur.steps() + 1);
                seen[nr][nc][nextUsed] = true;
                previous[nr][nc][nextUsed] = cur;
                queue.addLast(next);
            }
        }
        return new BreakResult(-1, -1, List.of(), expanded);
    }

    private static void showBfs(
            String name, Grid grid,
            boolean diagonal, boolean forbidCorners) {
        PathResult p = bfs(grid, diagonal, forbidCorners);
        System.out.println(name + ": distance=" + p.distance()
                + ", path=" + p.path()
                + ", expanded=" + p.expanded());
    }

    private static void showTerrain(String name, Grid grid) {
        PathResult p = weighted(grid);
        System.out.println(name + ": cost=" + p.distance()
                + ", path=" + p.path()
                + ", expanded=" + p.expanded());
    }

    private static void showBreaks(
            String name, Grid grid, int limit) {
        BreakResult p = breakWalls(grid, limit);
        System.out.println(name + ": distance=" + p.distance()
                + ", broken=" + p.broken()
                + ", path=" + p.path()
                + ", expanded=" + p.expanded());
    }

    public static void main(String[] args) {
        Grid open = Grid.parse("S..", "...", "..G");
        showBfs("Open 4", open, false, true);
        showBfs("Open 8", open, true, true);

        Grid corner = Grid.parse("S#", "#G");
        showBfs("Corner allowed", corner, true, false);
        showBfs("Corner forbidden", corner, true, true);

        Grid detour = Grid.parse("S..#G", "...#.", ".....");
        showBfs("Detour 4", detour, false, true);

        Grid blocked = Grid.parse("S#G", "###", "...");
        showBfs("Blocked 4", blocked, false, true);

        Grid terrain = Grid.parse("S91G", "1111");
        showTerrain("Terrain Dijkstra", terrain);

        Grid oneWall = Grid.parse("S#G");
        showBreaks("Break K=0", oneWall, 0);
        showBreaks("Break K=1", oneWall, 1);

        Grid twoWalls = Grid.parse("S##G");
        showBreaks("Break K=2", twoWalls, 2);
    }
}
~~~

Compile/run with **JDK 17 or newer**:

~~~bash
javac GridPathRulesDemo.java
java GridPathRulesDemo
~~~

**Exact stdout** with the direction ordering and tie-breaking in the code:

~~~text
Open 4: distance=4, path=[(0,0), (0,1), (0,2), (1,2), (2,2)], expanded=9
Open 8: distance=2, path=[(0,0), (1,1), (2,2)], expanded=9
Corner allowed: distance=1, path=[(0,0), (1,1)], expanded=2
Corner forbidden: distance=-1, path=[], expanded=1
Detour 4: distance=8, path=[(0,0), (0,1), (0,2), (1,2), (2,2), (2,3), (2,4), (1,4), (0,4)], expanded=13
Blocked 4: distance=-1, path=[], expanded=1
Terrain Dijkstra: cost=5, path=[(0,0), (1,0), (1,1), (1,2), (0,2), (0,3)], expanded=7
Break K=0: distance=-1, broken=-1, path=[], expanded=1
Break K=1: distance=2, broken=1, path=[(0,0), (0,1), (0,2)], expanded=3
Break K=2: distance=3, broken=2, path=[(0,0), (0,1), (0,2), (0,3)], expanded=5
~~~

### Explaining each output group

**Open 4 vs Open 8.** On the same 3×3 open grid, 4 directions need 4 steps; 8 directions with diagonal cost 1 need only 2 diagonal steps. In 8-directional BFS, `expanded=9` can still equal the total number of cells due to FIFO exploration order/ties despite the short optimal path; do not equate "path length" with "expanded state count."

**Corner allowed vs Corner forbidden.** Two setups with identical S and G yet **different state transition graphs**. With corner cutting allowed, stepping diagonally across the corner takes one step. Under the strict rule, both side cells are walls so no move is possible: −1.

**Detour 4.** Walls force a detour down to row 2, giving an 8-step printed path. Manhattan S→G is only 4 and is not the answer when walls exist.

**Blocked 4.** G is walled off in 4-directional movement, unreachable; path is empty rather than inventing a path "close to the goal."

**Terrain Dijkstra.** Stepping straight from S across cost-9 gives a 3-step path costing 11; the code finds a 5-step path costing 5, avoiding the high-cost cell. Dijkstra's parent records the path with **minimum total cost**, not necessarily fewest steps.

**Break K=0/K=1/K=2.** Wall-breaking privilege must live in the **state**. With one wall between S and G, k=0 finds no path, while k=1 finds a 2-step path using one break. With two consecutive walls in one row, k=2 finds a 3-step path using 2 breaks.

### Why can wall-breaking BFS expand more states than cells?

A coordinate (r,c) can appear in the queue multiple times with **different `used` values**. Each triple is a distinct valid state. Hence in `Break K=2`, expanded=5 even though the map has only 4 cells: a cell can be explored at different resource levels before the goal is popped. This is not a visited bug; it shows the extra state dimension truly exists.

### Why not use one shared `diagonalCost` parameter for everything?

In the code, `bfs` commits to **every step costing 1**. To make diagonals cost √2, or give cells individual weights, you must replace the **entire optimization mechanism** from BFS to Dijkstra/A* and redefine transition edge weights. Simply adding a `diagonalCost` variable while keeping visited-on-first-discovery does not work.

## 12. Correctness proofs for the four modes

### 12.1. Unit-cost BFS

BFS traverses in non-decreasing step count. Since every edge costs 1, the first time a state x is discovered we have already found a fewest-step path to x. Saving dist and parent on first discovery is safe. When G is popped, dist[G] is optimal. If the queue empties, no unexplored reachable states remain, so G is unreachable under the modeled rules.

### 12.2. 8-directional BFS and corner cutting

Each step's validity is checked in `stepAllowed`. When corner cutting is forbidden, a diagonal step is included in the graph only if **both orthogonal side cells are also passable**. Once the exact edge set is constructed, the unit-cost BFS proof is identical to 4 directions. **Correctness relies on modeling the rules accurately**, not on BFS alone.

### 12.3. Dijkstra with cell-entry costs

Every cell entry in this variant costs 1..9, hence non-negative. Dijkstra always pops the smallest non-stale distance entry. Suppose a cell u were settled at a cost higher than some better path; along that better path there must be an edge from a settled cell to an unsettled cell with tentative cost no greater than the better true cost, contradicting u being popped at the smallest distance. Thus when G is settled, cost is optimal.

**Do not use dist==-1 as a general sentinel for Dijkstra** if large costs exist; the code uses `Long.MAX_VALUE` for infinity and `Math.addExact` to prevent silent overflow on addition.

### 12.4. Augmented-state BFS with wall budget

Each move is encoded as an edge from **(r,c,used)** to **(nr,nc,newUsed)** provided newUsed≤k. Every edge costs 1. Since future resource rules depend solely on the triple, the augmented grid is a **complete state graph**. BFS finds the fewest steps on that graph, where goal states are **any `(goalR,goalC,used≤k)`**. The first goal state popped has the fewest steps across all `used` values.

This explains why visited by `(r,c)` alone is **wrong**, and visited by `(r,c,used)` is **right**.

## 13. Complexity by map and rules

Let **N=R·C** be the number of grid cells.

| Algorithm / rule | Max states | Time | Space |
|---|---:|---:|---:|
| 4-dir BFS, unit cost | N | **O(N)** | **O(N)** |
| 8-dir BFS, unit cost | N | **O(N)** | **O(N)** |
| 4-dir Dijkstra, non-negative terrain | N | **O(N log N)** | **O(N)** |
| PQ A*, same finite grid and valid heuristic | N | Implicit graph bound typically **O(N log N)** in this model | **O(N)** |
| BFS with up to k wall breaks | N·(k+1) | **O(N(k+1))** | **O(N(k+1))** |

For 4 or 8 directions, edge count `E` is O(N), so general BFS `O(V+E)` becomes O(N). Similarly, heap Dijkstra with O(E) stale entries keeps an O(N log N) bound on bounded-degree grids.

**Parent cost:** predecessor arrays of BFS/Dijkstra take O(N), and `previous[r][c][used]` for resource BFS takes O(N(k+1)). Path output can have length O(N) on a simple grid path, so building the output still takes O(length) time.

**With time, direction, and keyMask sequences**: replace V with the **actual augmented state count**, e.g., O(RC·2^p) for p binary keys. Never keep writing O(RC) after adding a large bitmask.

### Memory limits in Java

`boolean[R][C][k+1]` and `Walk[R][C][k+1]` do not allocate one slot per cell: they hold the **3D product** of elements plus Java array overhead. When R, C, k are large, `OutOfMemoryError` can occur. Estimate `R·C·(k+1)` using **`long`** first and set realistic memory caps; when states are sparse, consider `HashSet<Long>` or reachable-state parent maps or proven pruning techniques.

**The example's search space is moderate**; the demo assumes the grid and K fit in RAM, aside from checking k≥0 and capping K at the wall count.

## 14. Harder variants

### 14.1. Counting shortest paths

When every step costs 1, alongside BFS dist one can maintain `ways[state]`:

- `ways[start]=1`.
- When first discovering v at dist[u]+1, set ways[v]=ways[u].
- If `dist[v]=dist[u]+1` is already known, add `ways[v]+=ways[u]`.

Count shortest paths by state sequence; if counts grow large, apply modulo per spec or use `BigInteger`. **Never add path counts into a cell from states at a different distance layer**, and never infer counts from a single parent pointer.

In Dijkstra with **positive** weights, shortest paths can also be counted in dist order with proper ordering. With cost-0 edges, equal-distance edges can form cycles; counting paths requires defining **simple paths** vs. **walks**, since infinitely many optimal walks exist when cost-0 cycles appear.

### 14.2. Multiple sources or multiple goals

With unit steps asking for distance to the **nearest source**, enqueue **all valid sources** initially at dist=0. Multi-source BFS computes distances to the nearest source in one traversal. Likewise Dijkstra can initialize multiple sources at cost 0.

With multiple goals needing **any single goal**, stop when popping the first goal in BFS/Dijkstra. If **all goals** must be visited, augment the state with visited goals or use another problem model.

### 14.3. Bidirectional BFS

On a unit-cost grid with one S and G, running BFS from both ends to meet in the middle can cut expanded states on some maps. Intersection detection and stopping must ensure **two-sided total distance** is minimized, especially with unbalanced frontiers. With resource states or **directed** rules, backward search from G must define **valid reverse transitions** rather than reusing forward rules blindly.

### 14.4. Teleports/portals

If a portal jumps from cell u to cell v at cost 1, it is simply **an extra edge** in the graph. BFS remains right if every edge (including portals) costs 1; yet Manhattan can **overestimate** remaining cost and lose admissibility. With cost-0 portals and cost-1 regular cells, consider **0–1 BFS**; with arbitrary non-negative portal costs, use Dijkstra or a proven heuristic.

### 14.5. Orientation and turning rules

If a move is valid only when facing a certain direction, or turning costs extra, state must include **direction**. Cost optimization can use Dijkstra on `(r,c,dir)`. If "move forward," "turn left," and "turn right" each cost 1, BFS on the augmented state optimizes **command count**.

### 14.6. Time and dynamic obstacles

If lights open every p turns, a state can include `(r,c,t mod p)`. Some problems need a **WAIT** action (staying in place for 1 time unit), requiring an explicit wait edge. Without WAIT, the algorithm may report no path even though waiting enables crossing.

With non-periodic obstacle changes, precomputed dist/parent from an old map can expire; update or recompute as required.

### 14.7. Permanent wall-breaking rules

In the sample variant, entering `#` spends a break and state tracks only **number of breaks used**. If breaking a wall **permanently turns it into an empty cell** reusable later for free, physical state must remember **which walls were broken**. With p special walls, `(r,c,mask)` may be needed; if p is large, states grow exponentially. Using `used` alone is invalid when which walls were broken affects later steps.

## 15. Common mistakes

1. **Confusing fewest steps with lowest cost:** BFS fails on cost-9 cells when minimizing total cost.
2. **Applying movement rules absent from the spec:** adding forbidden diagonal moves produces wrong answers.
3. **Allowing diagonal corner cutting when prohibited:** creates illegal ghost paths.
4. **Checking the wrong corner-cutting condition:** strict rules require **both side cells open**, not just one.
5. **Checking side cells before bounds on diagonal moves:** risks out-of-bounds array access.
6. **Failing to check if target cell is a wall before enqueue:** walks through obstacles.
7. **Forgetting negative or ≥R/C index bounds:** `ArrayIndexOutOfBoundsException`.
8. **Swapping row and column:** index `[r][c]`, never `[c][r]`.
9. **Treating digit characters as impassable:** depends on contract; here digits are walkable cells with entry costs.
10. **Using BFS's visited-on-first-enqueue in Dijkstra:** first discovery can be costlier than a later arrival.
11. **Marking Dijkstra closed upon PQ push:** must settle only when popping the smallest valid cost.
12. **Not skipping stale priority-queue entries:** redundantly re-expands states and risks parent corruption.
13. **Charging S's cost when starting there:** under this contract, starting at S costs 0.
14. **Forgetting to charge G's entry cost:** here entering G costs 1.
15. **Confusing exit cost with entry cost:** follow the exact problem model.
16. **Taking Manhattan as the answer when walls exist:** Manhattan is a lower bound, not true path length.
17. **Using Manhattan for cost-1 eight-directional grids:** can overestimate; use Chebyshev or another proven h.
18. **Claiming h is admissible with cheap portals without proof:** breaks A*.
19. **Using closed-only A* with an inconsistent heuristic:** requires reopen or a consistent heuristic.
20. **Stopping A* on seeing goal as a neighbor:** loses general optimality.
21. **Omitting remaining resources from the state:** same cell with different `used` has different futures.
22. **Storing parent by `(r,c)` only in wall-breaking BFS:** fails to reconstruct the state chain.
23. **Checking wall-break usage on current cell instead of entered cell:** miscounts at start/goal.
24. **Capping k at wall count in unsuitable models:** valid here only because simple optimal paths don't repeat cells; other models must re-prove.
25. **Conflating permanent wall destruction with entry budgets:** state histories differ.
26. **Equating expanded count with distance:** they are distinct quantities.
27. **Not returning -1 when unreachable:** never return a "closest cell" path as if it solved the problem.
28. **Allowing ragged grid row lengths:** breaks coordinate indexing.
29. **Failing to verify exactly one S and G:** missing or duplicate terminals cause misinterpretation.
30. **Using plain DFS and calling its path shortest:** DFS does not guarantee fewest steps.
31. **int/long overflow on cost sums or expanded size:** check arithmetic and RAM.
32. **Forgetting that changing direction order can alter specific paths:** compare optimality by cost/distance and validity rather than locking one arbitrary path.
33. **Walking parents without reversing:** prints the path backward from G to S.
34. **Counting shortest paths with a single parent:** finds one path, not total count.
35. **Omitting WAIT when waiting is permitted:** misses valid edges in the state graph.
36. **Reusing forward edges when searching backward from G under one-way rules:** need a valid reversed graph.

## 16. Independent testing and result certification

An implementation can print a "plausible-looking" path that is suboptimal. Compare against a **different-mechanism oracle** and validate every step of the path.

### Oracle for 4/8-directional BFS

On small grids, build valid transition edges per rules and run **Bellman–Ford** or another shortest-path solver independent of FIFO queues. Since every edge costs 1, oracle distance must equal BFS. For corner policies, test specifically:

- 2×2 grid `S#/#G` with corner cutting allowed ⇒ 1.
- Same map with strict no-corner-cutting ⇒ −1.
- Open 3×3 4-dir ⇒ 4; 8-dir cost 1 ⇒ 2.
- Detour-forcing wall ⇒ matches real detour, not Manhattan.

### Oracle for terrain Dijkstra

On small grids with costs 1..9, use **Bellman–Ford relaxation** to compute true distances under "pay on **cell entry**." Compare `DijkstraCost==OracleCost` and sum true entry costs along the path. Include cases where a **longer-step path is cheaper**, like `S91G/1111`.

### Oracle for breaking up to k walls

Build the augmented graph of states `(r,c,used)` with `0≤used≤k`. Use a non-BFS relaxation oracle to find minimum steps across all goal states, and compare against augmented BFS. Include:

- k=0 on wall-free paths.
- k=0 when every path crosses a wall ⇒ −1.
- k=1 for `S#G` ⇒ 2.
- k=2 for `S##G` ⇒ 3.
- Multiple paths reaching the same cell with different `used` values, catching coordinate-only visited bugs.

### Path verification as a witness

For every returned path:

1. Starts at `S` and ends at `G`.
2. Every consecutive pair of cells matches an allowed direction.
3. No cell is out of bounds.
4. Without wall-breaking, no cell on the path is `#`.
5. When corner cutting is forbidden, every diagonal step has **both side cells open**.
6. In unit BFS, `path.size()−1=distance`.
7. In terrain Dijkstra, sum of **entry costs for every cell after S** equals reported cost.
8. In wall-breaking BFS, count of `#` entries on the path equals `broken` and does not exceed k.

If a path has the same optimal cost via a different route than the oracle, **it is not necessarily wrong**. Multiple optimal paths can exist; verify **value and validity of every step**.

## 17. Extension exercises

**Exercise 1 — Rook movement.** Allowed to slide any distance along a row/column in **one move**, provided all intermediate cells have no walls. If each rook move costs 1, state stays `(r,c)` yet **each turn can generate many cells in the same row/column**, not just four neighbors. BFS remains valid; complexity depends on optimizing rook-cell generation.

**Exercise 2 — Knight movement.** A knight moves by `(±1,±2)` and `(±2,±1)`, unaffected by king-style diagonal corner cutting. With each knight move costing 1, BFS is valid for fewest moves. Do not use Manhattan directly as true cost.

**Exercise 3 — Maze with key.** Door A opens only after picking up key a. State needs `(r,c,hasA)`. Prove why plain `visited[r][c]` can prune the solution when returning to the same cell after grabbing the key.

**Exercise 4 — Walls with different breaking costs.** Entering wall A costs 3, wall B costs 1, and normal cells cost 0, aiming for **minimum breaking money**. Model edges with weights 0, 1, 3 and use Dijkstra, not step-count BFS.

**Exercise 5 — Lexicographic shortest path.** Minimize broken walls first, then minimize steps. Build a cost function on `(breaks,steps)` pairs with lexicographic comparison, or prove a reduction to a 1D cost using a sufficiently large multiplier from finite state bounds.

**Exercise 6 — Robot with turning cost.** A robot starts facing up; turning left/right costs 1, moving forward one cell costs 1. State `(r,c,dir)`; command-based BFS minimizes commands, not merely visited cells.

**Exercise 7 — A* with portal.** A portal jumps from one corner of the map near the goal for cost 1. Show why Manhattan can overestimate and construct an always-admissible heuristic, at minimum h=0.

## 18. Pre-submission checklist

- Does the problem optimize **step count**, **total cost**, **wall breaks**, or a lexicographic priority?
- Is row/column indexing consistent and bounds-checked on every move?
- Does the direction set match 4, 8, rook, knight, or custom actions?
- For diagonal steps, does the spec **allow corner cutting**? If forbidden, are **both side cells** checked?
- Are walls strictly impassable, or breakable via a resource?
- For terrain costs, is cost paid at the **destination**, **source**, or **edge**?
- Use BFS when all steps cost 1; deque for 0/1; Dijkstra/A* for non-negative costs?
- For A*, is the heuristic **admissible** and consistent for the exact movement rules implemented?
- Does the state include **`usedBreaks`, `direction`, `keyMask`, `time`** whenever they affect the future?
- Does `visited` have the right dimensions for the state key without merging distinct states?
- For Dijkstra, do you store best cost, skip stale entries, and settle only on pop?
- When unreachable, do you return a clear sentinel and empty path?
- When reachable, are parents valid and does the path run from S to G along valid edges?
- With k walls, does usage stay within budget, distinguishing entry-cost breaks from permanent destruction?
- Does path cost match reported cost, especially goal entry cost?
- Are time and memory computed in terms of **actual states**, not merely cell counts?
- Did you note RAM risk for 3D `R·C·(k+1)` arrays?
- Did you test open grids, detours, blocked goals, 2×2 corners, expensive terrain, and varying k?
- Did you compare against an independent oracle rather than checking a solver only against itself?

**Conclusion:** a grid is a representation of an **implicit state graph**; what matters is not only where obstacles lie, but **which states can be reached from a state, at what cost, and what information must be remembered**. When all steps cost 1, BFS following the exact transition rules finds the fewest steps; with non-negative terrain costs, Dijkstra finds the minimum total cost; with proven heuristics, A* prioritizes effectively while staying optimal. When wall-breaking budgets or history-dependent conditions exist, augment the state key and visited/parent arrays accordingly. A trustworthy pathfinding solution not only outputs the minimum number, it proves **the path exists, every step is valid, and the value matches the exact problem rules**.
