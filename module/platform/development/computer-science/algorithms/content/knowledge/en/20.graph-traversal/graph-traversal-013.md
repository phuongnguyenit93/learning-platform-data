# Grid Traversal and Implicitly Generated Graphs

> **Topic:** Computer Science Algorithms → Graph Traversal.  
> **Goal:** View a grid or state-space problem as a **graph without pre-listing edges**; generate valid neighbors on the fly, pick the right algorithm among BFS, DFS, multi-source BFS, or 0-1 BFS; mark visited states, find shortest paths, and reconstruct routes; avoid confusing 4/8-way adjacency, edge weights, state-space explosion, and indexing bugs. Complete code uses **Java 17+**.

## 1. Graphs Do Not Have to Be Given as Edge Lists

A graph has vertices `V` and edges `E`. In familiar problems, the input lists edges or provides an adjacency list. In many problems, however, vertices and edges **are defined by rules**:

- On a grid, each walkable cell is a vertex. From `(r,c)`, you can try moving up, down, left, right.
- In a combination lock puzzle, each four-wheel configuration is a vertex. Rotating one wheel creates an edge.
- In a sliding-tile puzzle, each valid arrangement of tiles is a vertex. Swapping the blank with an adjacent tile creates an edge.
- In key-collecting mazes, a state may consist of **coordinates plus the set of held keys**, not coordinates alone.
- In word-ladder transformations, each string is a vertex. Changing one character under given rules produces neighbors.

These are called **implicit graphs**: we know how to generate edges from any vertex without constructing the full edge set ahead of time.

**Core principle:** BFS/DFS remains graph traversal; what changes is how `neighbors(state)` is implemented.

### 1.1. Why Not Build an Adjacency List for Every Cell?

On an `R×C` grid, there are at most `R·C` cells; if each cell has up to four neighbors, at most `4RC` directed edges exist to check. You could build an adjacency list, yet it is usually unnecessary:

```text
for each direction in {down, right, up, left}:
    nr = r + dr[direction]
    nc = c + dc[direction]
    if coordinates inside grid and cell is walkable:
        process neighbor (nr, nc)
```

Not storing the edge list reduces memory and avoids allocating a huge intermediate structure. The trade-off is **recomputing neighbors** whenever a state is expanded.

### 1.2. Modeling Nodes and Edges Accurately

With 4-directional movement from cell `S`:

```text
      ↑
      |
  ←   S   →
      |
      ↓
```

Each arrow becomes a **valid edge** only if the destination lies inside grid bounds and is unblocked. If rules permit only one-way movement, sliding downhill, unlocking doors with keys, or spending energy, the graph can be **directed** or require multi-component states.

**Do not equate "coordinate-adjacent" with "having a graph edge."** An edge exists only when **every movement condition** is satisfied.

## 2. Grid Representation and Neighbor Generation

A grid with `R` rows and `C` columns is usually indexed:

`0 <= r < R`, `0 <= c < C`.

For four directions:

```text
dr = [ 1,  0, -1,  0]
dc = [ 0,  1,  0, -1]
```

Namely: **down, right, up, left**. Direction order does not change shortest path length when all edges have equal cost, though it can alter **which specific optimal path** is reconstructed when ties exist.

### 2.1. Bounds and Cell Condition Checks

For a candidate neighbor `(nr,nc)`, check:

1. `0 <= nr < R`.
2. `0 <= nc < C`.
3. Destination is not an obstacle (`#` in ASCII examples).
4. Problem-specific conditions: enterable terrain, required key held, valid timestamp, not blocked by another object, etc.
5. To avoid revisiting, target state has not yet been handled per algorithm policy.

Check bounds **before accessing** `grid[nr][nc]` or `grid[nr].charAt(nc)`, because Java throws `ArrayIndexOutOfBoundsException`/`StringIndexOutOfBoundsException` on bad indices.

### 2.2. Four-Way vs. Eight-Way Adjacency

**4-neighbor** includes only cells at Manhattan distance 1:

`(r+1,c), (r-1,c), (r,c+1), (r,c-1)`.

**8-neighbor** adds the four diagonals:

`(r±1,c±1)`.

Two problems can share the exact same grid input yet have **completely different answers** solely from neighbor definition. Example:

```text
.#.
#.#
.#.
```

If `.` is land and `#` is obstacle:

- Under **4 directions**, there are **5 separate connected components**.
- Under **8 directions**, all corners connect diagonally into the center cell, leaving **1 component**.

### 2.3. Are Diagonals Allowed to "Cut Corners"?

In some games/robotics problems, diagonal movement from `(r,c)` to `(r+1,c+1)` is permitted **only when both orthogonally adjacent cells** `(r+1,c)` and `(r,c+1)` are unblocked. This is often called **no corner cutting**.

In standard 8-directional region counting, diagonal edges are normally allowed **even if the two axis-adjacent cells are blocked**. Read the problem carefully to match the exact model.

No single `dr/dc` rule fits every grid problem.

### 2.4. Encoding Coordinates into a Single Integer

On a rectangular grid with `C` columns, encode:

`id = r*C + c`.

Decode:

`r = id / C`, `c = id % C`.

Conditions are `0<=id<R*C` and ensuring `R*C` **does not overflow the index type**. Encoding lets you use `int[] distance`, `int[] parent`, `boolean[] visited`, and `ArrayDeque<Integer>` instead of allocating many `Cell` objects.

If a grid has **rows of varying lengths** (*jagged grid*), a fixed-C formula fails unless normalized first. The Java programs below require rectangular grids and validate that explicitly.

## 3. BFS: Minimum Steps When All Edges Have Equal Cost

**BFS — Breadth-First Search** explores vertices in distance layers from the source. When every move costs **1**, the first time a vertex enters the queue gives the shortest path length to it.

A **FIFO queue** is required, not a stack.

### 3.1. BFS Invariant

Set `dist[s]=0` for source s. When expanding vertex u with `dist[u]=d`, each undiscovered neighbor v receives:

`dist[v] = d + 1`.

Because vertices in layer d are processed before vertices in layer d+1, no shorter path to v can appear after first discovery.

**Condition:** all edges have **equal positive cost** (1 in code). When costs vary, minimum-edge BFS does not guarantee minimum total cost.

### 3.2. When to Mark Visited?

**Mark immediately when pushing into the queue**, without waiting for dequeue.

```text
dist[source] = 0
queue.add(source)

while queue not empty:
    u = queue.removeFirst()
    for v in neighbors(u):
        if dist[v] unset:
            dist[v] = dist[u] + 1
            parent[v] = u
            queue.addLast(v)
```

Waiting until pop to mark lets the same vertex be **enqueued by multiple parent cells**, bloating memory and overwriting `parent`, especially on grids full of cycles.

`dist==-1` can represent both **unvisited** and **no path found yet**.

### 3.3. Reconstructing the Path via `parent`

When first discovering v via u, store `parent[v]=u`.

If target t is discovered:

1. Start at t and step through `t, parent[t], parent[parent[t]], ...` back to source.
2. Reverse to obtain the source → target path.
3. Step count equals `dist[t]`.
4. Cell count in the path equals `dist[t]+1`, including both source and target.

**If t is unreachable:** return `-1` or a "no path" sentinel; do not read `parent[t]` as if valid.

When **source equals target**, the answer is 0 steps and a 1-vertex path, provided source is valid. Grids using two distinct symbols `S`/`E` keep them at separate cells, so they do not directly trigger that coincident case.

## 4. Java 17: Maze BFS and Shortest Path Reconstruction

The example uses:

- `#`: wall, impassable.
- `.`: open cell.
- `S`: unique source.
- `E`: unique target.
- **4-directional** movement only, cost 1 per step.

Save as **GridShortestPathBfsDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class GridShortestPathBfsDemo {
    record Cell(int row, int col) {}
    record Result(int steps, List<Cell> path) {}

    static final int[] DR = {1, 0, -1, 0};
    static final int[] DC = {0, 1, 0, -1};

    static Result shortestPath(String[] grid) {
        Objects.requireNonNull(grid, "grid");
        if (grid.length == 0 || grid[0] == null
                || grid[0].isEmpty()) {
            throw new IllegalArgumentException("Empty grid");
        }

        int rows = grid.length;
        int cols = grid[0].length();

        if ((long) rows * cols > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Grid too large");
        }

        int source = -1;
        int target = -1;

        for (int r = 0; r < rows; r++) {
            if (grid[r] == null || grid[r].length() != cols) {
                throw new IllegalArgumentException("Ragged grid");
            }
            for (int c = 0; c < cols; c++) {
                char ch = grid[r].charAt(c);
                if (ch == 'S') {
                    if (source != -1) {
                        throw new IllegalArgumentException("Multiple S");
                    }
                    source = r * cols + c;
                } else if (ch == 'E') {
                    if (target != -1) {
                        throw new IllegalArgumentException("Multiple E");
                    }
                    target = r * cols + c;
                } else if (ch != '.' && ch != '#') {
                    throw new IllegalArgumentException("Invalid cell");
                }
            }
        }

        if (source < 0 || target < 0) {
            throw new IllegalArgumentException("Need S and E");
        }

        int cells = rows * cols;
        int[] dist = new int[cells];
        int[] parent = new int[cells];
        Arrays.fill(dist, -1);
        Arrays.fill(parent, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        dist[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int id = queue.removeFirst();
            if (id == target) {
                break;
            }

            int r = id / cols;
            int c = id % cols;

            for (int d = 0; d < 4; d++) {
                int nr = r + DR[d];
                int nc = c + DC[d];

                if (nr < 0 || nr >= rows || nc < 0 || nc >= cols
                        || grid[nr].charAt(nc) == '#') {
                    continue;
                }

                int next = nr * cols + nc;
                if (dist[next] == -1) {
                    dist[next] = dist[id] + 1;
                    parent[next] = id;
                    queue.addLast(next);
                }
            }
        }

        if (dist[target] == -1) {
            return new Result(-1, List.of());
        }

        List<Cell> path = new ArrayList<>();
        for (int id = target; id != -1; id = parent[id]) {
            path.add(new Cell(id / cols, id % cols));
        }
        Collections.reverse(path);

        return new Result(dist[target], List.copyOf(path));
    }

    static String showPath(List<Cell> path) {
        StringJoiner joiner = new StringJoiner(" -> ");
        for (Cell cell : path) {
            joiner.add("(" + cell.row() + "," + cell.col() + ")");
        }
        return joiner.toString();
    }

    public static void main(String[] args) {
        String[] maze = {
            "#######",
            "#S...##",
            "#.#.#E#",
            "#...#.#",
            "#.....#",
            "#######"
        };

        Result answer = shortestPath(maze);
        System.out.println("Steps: " + answer.steps());
        System.out.println("Cells: " + answer.path().size());
        System.out.println("Path: " + showPath(answer.path()));

        String[] blocked = {
            "#####",
            "#S#E#",
            "#####"
        };
        System.out.println("Unreachable: "
                + shortestPath(blocked).steps());

        String[] adjacent = {
            "#####",
            "#SE.#",
            "#####"
        };
        System.out.println("Adjacent: "
                + shortestPath(adjacent).steps());
    }
}
```

Run:

```bash
javac -encoding UTF-8 GridShortestPathBfsDemo.java
java GridShortestPathBfsDemo
```

Exact stdout:

```text
Steps: 9
Cells: 10
Path: (1,1) -> (2,1) -> (3,1) -> (4,1) -> (4,2) -> (4,3) -> (4,4) -> (4,5) -> (3,5) -> (2,5)
Unreachable: -1
Adjacent: 1
```

### 4.1. Reading the Path

Coordinates are **0-based**. From S at `(1,1)`, the path goes down through `(2,1),(3,1),(4,1)`, across row 4 to `(4,5)`, then up `(3,5),(2,5)` to E.

The path has **10 cells** and **9 edges**, matching `Steps: 9`. Another path might also take 9 steps, and `DR/DC` decides tie-breaking among equal-length paths.

### 4.2. Correctness

BFS sets `dist[source]=0`, discovers each unblocked cell at most once, and expands by step-count layers. Every valid move between adjacent cells has length 1. Hence when E is first discovered, `dist[E]` is minimum steps. `parent` is recorded at that same instant, so the parent chain reconstructs a valid path of length `dist[E]`.

### 4.3. Complexity

A rectangular grid has `V<=R*C` valid vertices. Each cell enters the queue at most once; each checks at most 4 directions:

- Time: **`O(R*C)`**, including scanning for S/E.
- Space: **`O(R*C)`** for `dist`, `parent`, and queue, plus up to `O(R*C)` cells in the path.

No adjacency list needs to be allocated.

**Note:** the code verifies `rows*cols` fits in `Integer.MAX_VALUE`, yet Java can run out of RAM at far smaller counts. Real systems must enforce memory caps matching machine limits.

## 5. DFS and Flood Fill: Finding Connected Regions

If the goal is "how many separate **land regions**?" or "mark every cell in a region," **DFS** is a natural choice.

Definition of a connected component on an undirected grid:

> A set of walkable cells is a **connected component** if any cell in the set can reach every other cell in the set via allowed movement edges, and no edge leads from that set to a walkable cell outside it.

**Algorithm:**

1. Iterate through all cells.
2. If a cell is land and **unvisited**, increment component count.
3. From that cell, run DFS to mark **all land cells in the same component**.
4. Continue scanning; already-visited cells do not start new components.

### 5.1. Recursive DFS or Stack-Based DFS?

Recursive DFS is concise, yet on a huge region of millions of cells forming a long winding path, Java's call stack can **overflow** (`StackOverflowError`).

For large grids, **iterative DFS using `ArrayDeque` as a stack** is safer:

```text
visited[start] = true
stack.push(start)

while stack not empty:
    u = stack.pop()
    for v in neighbors(u):
        if v is valid and unvisited:
            visited[v] = true
            stack.push(v)
```

**Marking right on push** prevents a cell from being pushed onto the stack multiple times via different paths.

### 5.2. Can BFS Also Count Regions?

Yes. For marking a component, both BFS and DFS visit every cell reachable from the start; **component counts are identical** under the **same edge definition** and proper `visited` logic. Choosing stack vs. queue affects order, not the reachable cell set.

## 6. Java 17: Counting 4-Way or 8-Way Components Using Iterative DFS

Save as **GridComponentsDfsDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.Objects;

public class GridComponentsDfsDemo {
    static final int[][] FOUR = {
        {1, 0}, {-1, 0}, {0, 1}, {0, -1}
    };

    static final int[][] EIGHT = {
        {1, 0}, {-1, 0}, {0, 1}, {0, -1},
        {1, 1}, {1, -1}, {-1, 1}, {-1, -1}
    };

    static int countComponents(String[] grid, boolean diagonal) {
        Objects.requireNonNull(grid, "grid");
        if (grid.length == 0 || grid[0] == null
                || grid[0].isEmpty()) {
            throw new IllegalArgumentException("Empty grid");
        }

        int rows = grid.length;
        int cols = grid[0].length();
        if ((long) rows * cols > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Grid too large");
        }

        for (String row : grid) {
            if (row == null || row.length() != cols) {
                throw new IllegalArgumentException("Ragged grid");
            }
            for (int c = 0; c < cols; c++) {
                if (row.charAt(c) != '.' && row.charAt(c) != '#') {
                    throw new IllegalArgumentException("Invalid cell");
                }
            }
        }

        boolean[] seen = new boolean[rows * cols];
        int[][] directions = diagonal ? EIGHT : FOUR;
        ArrayDeque<Integer> stack = new ArrayDeque<>();
        int components = 0;

        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                int start = r * cols + c;
                if (grid[r].charAt(c) != '.' || seen[start]) {
                    continue;
                }

                components++;
                seen[start] = true;
                stack.push(start);

                while (!stack.isEmpty()) {
                    int id = stack.pop();
                    int cr = id / cols;
                    int cc = id % cols;

                    for (int[] dir : directions) {
                        int nr = cr + dir[0];
                        int nc = cc + dir[1];

                        if (nr < 0 || nr >= rows
                                || nc < 0 || nc >= cols
                                || grid[nr].charAt(nc) != '.') {
                            continue;
                        }

                        int next = nr * cols + nc;
                        if (!seen[next]) {
                            seen[next] = true;
                            stack.push(next);
                        }
                    }
                }
            }
        }

        return components;
    }

    public static void main(String[] args) {
        String[] islands = {
            ".#.",
            "#.#",
            ".#."
        };

        System.out.println("Four-way: "
                + countComponents(islands, false));
        System.out.println("Eight-way: "
                + countComponents(islands, true));
        System.out.println("All blocked: "
                + countComponents(new String[]{"##", "##"}, false));
        System.out.println("One land cell: "
                + countComponents(new String[]{"."}, false));
    }
}
```

Run:

```bash
javac -encoding UTF-8 GridComponentsDfsDemo.java
java GridComponentsDfsDemo
```

Stdout:

```text
Four-way: 5
Eight-way: 1
All blocked: 0
One land cell: 1
```

### 6.1. Proof That Region Count Is Correct

Each time the scan encounters an unvisited land cell, it **does not** lie in any previously traversed component; otherwise that prior DFS would have visited it. Thus we increment the counter **once** for a new component.

DFS from that cell marks **every land cell reachable** along permitted directions, never marking walls or out-of-bounds cells. Thus no cell of the component is missed and no other component is entered.

Repeating across the grid ⇒ number of DFS starts equals number of connected components.

### 6.2. Complexity

- Time: **`O(R*C)`** because each cell is marked at most once and checks at most 8 neighbors (a constant).
- Space: **`O(R*C)`** worst case for `seen` and stack.

If only region count is needed, **no** per-region cell list is required. If each region's area is needed, increment `area` upon popping each cell and record `area` when DFS finishes.

## 7. Multi-Source BFS: Distance to the Nearest Source

**Multi-source BFS** is BFS starting simultaneously from **multiple source vertices**.

Example: on a binary grid, every `0` cell is a source. For every `1` cell, find the minimum 4-directional steps to the **nearest `0`**.

Rather than running separate BFS passes from **each `1`** or **each `0`**, we:

1. Set `dist=0` for **all `0` source cells**.
2. Push **all sources** into the same initial queue.
3. Run BFS once as usual.
4. When first visiting an unvisited cell, set `dist[neighbor]=dist[current]+1`.

**Why is this correct?** Imagine a **super-source** connected to all original sources with 0-cost edges. Simultaneous BFS from all sources expands distance layers from the **source set**; each cell receives the minimum distance to any source.

### 7.1. Example

```text
Grid:
0 0 0
0 1 0
1 1 1

Distance to nearest 0:
0 0 0
0 1 0
1 2 1
```

The middle cell on the bottom row (index `(2,1)`) is **2 steps** from the nearest 0; cells `(2,0)` and `(2,2)` are 1 step away.

### 7.2. What If There Are No Sources?

If a grid has **no `0` cells**, the initial queue is empty. No cell can have a distance to a `0`, so we can return **`-1` everywhere** (by chosen contract).

This differs from returning 0 for "no move needed": 0 applies only if **the vertex itself is already a source**. Having no sources means the distance query **has no valid destination**.

## 8. Java 17: Multi-Source BFS on a Binary Grid

Save as **MultiSourceGridBfsDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Objects;

public class MultiSourceGridBfsDemo {
    static final int[] DR = {1, -1, 0, 0};
    static final int[] DC = {0, 0, 1, -1};

    static int[][] nearestZero(int[][] grid) {
        Objects.requireNonNull(grid, "grid");

        if (grid.length == 0 || grid[0] == null
                || grid[0].length == 0) {
            throw new IllegalArgumentException("Empty grid");
        }

        int rows = grid.length;
        int cols = grid[0].length;
        if ((long) rows * cols > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Grid too large");
        }

        int[][] dist = new int[rows][cols];
        ArrayDeque<Integer> queue = new ArrayDeque<>();

        for (int r = 0; r < rows; r++) {
            if (grid[r] == null || grid[r].length != cols) {
                throw new IllegalArgumentException("Ragged grid");
            }

            Arrays.fill(dist[r], -1);

            for (int c = 0; c < cols; c++) {
                if (grid[r][c] == 0) {
                    dist[r][c] = 0;
                    queue.addLast(r * cols + c);
                } else if (grid[r][c] != 1) {
                    throw new IllegalArgumentException("Only 0 and 1");
                }
            }
        }

        while (!queue.isEmpty()) {
            int id = queue.removeFirst();
            int r = id / cols;
            int c = id % cols;

            for (int d = 0; d < 4; d++) {
                int nr = r + DR[d];
                int nc = c + DC[d];

                if (nr < 0 || nr >= rows || nc < 0 || nc >= cols
                        || dist[nr][nc] != -1) {
                    continue;
                }

                dist[nr][nc] = dist[r][c] + 1;
                queue.addLast(nr * cols + nc);
            }
        }

        return dist;
    }

    public static void main(String[] args) {
        int[][] grid = {
            {0, 0, 0},
            {0, 1, 0},
            {1, 1, 1}
        };

        for (int[] row : nearestZero(grid)) {
            System.out.println(Arrays.toString(row));
        }

        int[][] noSources = {
            {1, 1},
            {1, 1}
        };
        System.out.println("No sources: "
                + nearestZero(noSources)[1][1]);
    }
}
```

Run:

```bash
javac -encoding UTF-8 MultiSourceGridBfsDemo.java
java MultiSourceGridBfsDemo
```

Stdout:

```text
[0, 0, 0]
[0, 1, 0]
[1, 2, 1]
No sources: -1
```

**Correctness:** every source cell has distance 0 and enters the queue ahead of non-source cells; subsequent expansions proceed by increasing step count. Each cell is assigned on first discovery, matching minimum distance to the source set.

**Complexity:** `O(R*C)` time and `O(R*C)` space. Compared to running many separate BFS passes, multi-source BFS eliminates redundant overlapping work.

**Distinction from obstacle grids:** this demo allows passing through both `0` and `1` cells, because `1` is not a wall—it is a cell needing distance. For **fire spreading through open cells without crossing walls**, add walkability checks when generating neighbors.

## 9. Implicitly Generated Graphs: Non-Coordinate State Spaces

Now consider a four-wheel combination lock, each wheel showing digits `0..9`. Starting from `"0000"`, we want to reach a target state, while certain forbidden codes (*deadends*) cannot be entered.

Each valid move:

- Pick **one** of the four wheels.
- Increment or decrement by **1**, wrapping `0↔9`.
- Each turn costs **one step**.

A state `"1234"` has up to **8 neighbors**: two directions for each wheel, provided the new state is not forbidden.

### 9.1. Graph Model

- Vertices: all 4-digit strings, up to `10^4 = 10,000` states.
- Edges: pairs differing by rotating **one wheel** by one step modulo 10.
- Forbidden codes cannot be visited, including if start or target is forbidden.
- Every edge weight is 1.

Finding minimum turns from `"0000"` to target ⇒ **BFS on an implicit graph** is the right choice.

There is no need to pre-build 10,000 vertices and 80,000 edges. From any code, generate its 8 neighbor codes on the fly during traversal.

### 9.2. State Encoding

Because there are always **four digits**, we can use integers `0..9999`. Code `"0007"` is stored as integer `7`; when generating neighbors, we still treat it as four wheels for thousands, hundreds, tens, and ones digits.

With place weights `place ∈ {1,10,100,1000}`:

`digit = (state / place) % 10`.

Incrementing a wheel:

`newDigit = (digit+1)%10`.

Decrementing a wheel:

`newDigit = (digit+9)%10`.

New code:

`next = state + (newDigit-digit)*place`.

All arithmetic stays within integers `0..9999`. **Never use `String.valueOf(state)` as a four-character code** when comparing against strings with leading zeros; either zero-pad to four digits or maintain a consistent integer convention internally.

## 10. Java 17: BFS for a Four-Wheel Combination Lock

Save as **ImplicitLockBfsDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Objects;

public class ImplicitLockBfsDemo {
    static final int[] PLACES = {1, 10, 100, 1000};

    static int parseCode(String code) {
        Objects.requireNonNull(code, "code");
        if (code.length() != 4) {
            throw new IllegalArgumentException("Need four digits");
        }

        for (int i = 0; i < 4; i++) {
            if (code.charAt(i) < '0' || code.charAt(i) > '9') {
                throw new IllegalArgumentException("Only 0..9");
            }
        }
        return Integer.parseInt(code);
    }

    static int minTurns(String[] deadends, String target) {
        Objects.requireNonNull(deadends, "deadends");
        int goal = parseCode(target);

        boolean[] forbidden = new boolean[10000];
        for (String code : deadends) {
            forbidden[parseCode(code)] = true;
        }

        int start = 0;  // "0000"
        if (forbidden[start] || forbidden[goal]) {
            return -1;
        }

        int[] dist = new int[10000];
        Arrays.fill(dist, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        dist[start] = 0;
        queue.addLast(start);

        while (!queue.isEmpty()) {
            int state = queue.removeFirst();
            if (state == goal) {
                return dist[state];
            }

            for (int place : PLACES) {
                int digit = (state / place) % 10;

                for (int shift : new int[]{-1, 1}) {
                    int newDigit = (digit + shift + 10) % 10;
                    int next = state + (newDigit - digit) * place;

                    if (!forbidden[next] && dist[next] == -1) {
                        dist[next] = dist[state] + 1;
                        queue.addLast(next);
                    }
                }
            }
        }

        return -1;
    }

    public static void main(String[] args) {
        String[] deadends = {
            "0201", "0101", "0102", "1212", "2002"
        };

        System.out.println("Turns: "
                + minTurns(deadends, "0202"));
        System.out.println("Already open: "
                + minTurns(new String[0], "0000"));
        System.out.println("Blocked start: "
                + minTurns(new String[]{"0000"}, "8888"));

        String[] sealed = {
            "1000", "9000", "0100", "0900",
            "0010", "0090", "0001", "0009"
        };
        System.out.println("Sealed start: "
                + minTurns(sealed, "8888"));
    }
}
```

Run:

```bash
javac -encoding UTF-8 ImplicitLockBfsDemo.java
java ImplicitLockBfsDemo
```

Stdout:

```text
Turns: 6
Already open: 0
Blocked start: -1
Sealed start: -1
```

### 10.1. Explanation

In the first example, BFS finds a **6-turn** path from `"0000"` to `"0202"` avoiding the five forbidden codes.

If target is `"0000"` itself and `"0000"` is not forbidden, the answer is **0**. If `"0000"` is forbidden, there is no valid starting state, returning **-1**.

In `sealed`, **all 8 neighbors** of `"0000"` are forbidden; BFS cannot move anywhere, returning **-1**.

### 10.2. Complexity and Visited

There are at most `V=10^4` states, each generating 8 candidates, so:

- Time `O(V+E)` with `E<=8V` directed edges ⇒ roughly `O(8×10^4)` neighbor operations at model level.
- Space `O(V)` for `dist`, `forbidden`, and queue.

BFS marks codes only when **enqueuing**, so each valid code enters the queue at most once.

With a lock of b wheels and a digits per wheel, the space has **`a^b`** configurations, each with up to `2b` neighbors. As b grows, direct indexing arrays become infeasible; you need a `HashSet` visited set, compact encoding, or different search algorithms.

## 11. When Coordinates Alone Are Not Enough for State

Many grid problems depend on **accumulated valid history**. Then the same cell `(r,c)` may need to be visited **multiple times with different auxiliary states**.

### 11.1. Grids with Doors and Keys

Suppose:

- `a` is key A.
- `A` is a door passable only after picking up key A.
- There are k key types.

The state should be:

`(r,c,mask)`,

where bit j of `mask` records whether key j has been collected.

When stepping onto key j:

`newMask = mask | (1 << j)`.

When checking door j, allow entry only if:

`(mask & (1 << j)) != 0`.

**Mistake:** using one `visited[r][c]` across all masks. You might pass `(r,c)` **before picking up a key**, then return after picking up the key only to be blocked by old `visited`, missing the solution.

Use `visited[r][c][mask]` or a visited set keyed on **both coordinates and mask**.

With R rows, C columns, and k keys, maximum possible states are:

`R*C*2^k`.

Unit-cost BFS takes `O(R*C*2^k)` time and space for 4-way movement and full state space, assuming constant-time mask operations. This is an example of **state-space explosion**.

### 11.2. Grids with Even/Odd Time Parity

If doors toggle by **even/odd time**, moves from the same cell differ at even t vs. odd t. When rules depend only on `t mod 2`, state needs:

`(r,c,parity)` with `parity ∈ {0,1}`.

A cell may need to be visited at **both parities**, and BFS marks `(r,c,parity)`.

If **waiting one turn** is allowed, that is also a state transition to generate properly. Do not add a wait action unless the problem permits it.

### 11.3. Position and Facing Direction

A robot can move straight or turn left/right; standing at the same cell facing North differs from facing East. State:

`(r,c,direction)`.

If every action costs one unit, use BFS. If moving forward, turning, or breaking walls have different costs, use an appropriate shortest-path algorithm.

### 11.4. State Sufficiency Rule

A state must contain **enough information to determine valid actions and transition costs**, without tracking full history if older details no longer affect the future.

This is the *Markov / state sufficiency* principle: two histories can merge into one state if from that point onward they share identical **goal-relevant** future choices and needed cost state.

Merging too aggressively loses solutions; keeping too much history blows up the state space.

## 12. When Ordinary BFS Stops Working: Weighted Edges

FIFO BFS finds the path with the **fewest edges**, valid when every move costs 1. When cells have different entry costs, step count and total cost may no longer align.

For example, from S to E there are two paths:

- A short 2-step path costing 10 total.
- A longer 5-step path costing 3 total.

Ordinary BFS picks the 2-step path, **failing to minimize cost 3**.

Choose algorithm by edge weights:

| Edge Cost Rule | Appropriate Algorithm |
|---|---|
| All edges equal 1 | BFS |
| All edges have the same fixed positive cost | Step-count BFS, multiply cost if needed |
| Costs only **0 or 1** | **0-1 BFS** with deque |
| Arbitrary non-negative weights | **Dijkstra** with priority queue |
| Negative edges with no negative cycle to target | Use Bellman–Ford or specialized structure; Dijkstra is not guaranteed |
| DAG / topological order | Topological DP works, even with negative weights on a DAG |

**DFS never guarantees shortest paths**, even with all edges costing 1, because it can descend along a long path ahead of a short one.

### 12.1. Cost per Cell vs. Cost per Edge?

In the 0-1 BFS example below, **the cost of edge `u→v` equals cell `v`'s value**: entering a 0-cell costs 0, entering a 1-cell costs 1. The starting cell's cost is **not** counted because no move enters it.

Other problems may charge when **leaving** a cell, charge the start cell too, or charge per action rather than per cell; adjust the transition cost relation to match the specification.

## 13. 0-1 BFS: Using a Deque Instead of a Priority Queue

When every edge has weight **0 or 1**, **0-1 BFS** uses a double-ended `Deque`:

1. `dist[source]=0`, push source into the deque.
2. Pop a state from the **front of the deque**.
3. For edge `u→v` with cost `w∈{0,1}`, compute `candidate=dist[u]+w`.
4. If `candidate < dist[v]`, update `dist`:
   - If `w=0`, push v to the **front of the deque**.
   - If `w=1`, push v to the **back of the deque**.

**Intuition:** a 0-cost edge adds no distance and should be processed immediately; 1-cost edges wait behind states at lower current distances.

This is not plain BFS because **a vertex's distance can still be improved after first discovery**. Therefore, never permanently lock `visited` on first enqueue as in unweighted BFS. Relax **whenever a smaller distance is found**, skipping stale entries if desired.

### 13.1. Example Highlighting the Difference

Grid of **entry** costs:

```text
0 1 1
0 1 0
0 0 0
```

Source `(0,0)`, target `(0,2)`.

Fewest-step path straight across the top row:

`(0,0)→(0,1)→(0,2)`

takes only **2 steps**, yet total cost is `1+1=2`.

A longer path in steps:

`(0,0)→(1,0)→(2,0)→(2,1)→(2,2)→(1,2)→(0,2)`

takes 6 steps yet enters **only one cost-1 cell**, target `(0,2)`, for total cost **1**. Optimal cost is **1**.

Step-count BFS and 0-1 BFS **answer two different questions**.

## 14. Java 17: 0-1 BFS on a 0/1-Cost Grid

Save as **ZeroOneGridBfsDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Objects;

public class ZeroOneGridBfsDemo {
    record State(int id, int distance) {}

    static final int[] DR = {1, -1, 0, 0};
    static final int[] DC = {0, 0, 1, -1};

    static int minEntryCost(int[][] cost, int targetRow, int targetCol) {
        Objects.requireNonNull(cost, "cost");

        if (cost.length == 0 || cost[0] == null
                || cost[0].length == 0) {
            throw new IllegalArgumentException("Empty grid");
        }

        int rows = cost.length;
        int cols = cost[0].length;

        if ((long) rows * cols > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Grid too large");
        }

        if (targetRow < 0 || targetRow >= rows
                || targetCol < 0 || targetCol >= cols) {
            throw new IllegalArgumentException("Target out of grid");
        }

        for (int[] row : cost) {
            if (row == null || row.length != cols) {
                throw new IllegalArgumentException("Ragged grid");
            }
            for (int x : row) {
                if (x != 0 && x != 1) {
                    throw new IllegalArgumentException("Only 0/1 cost");
                }
            }
        }

        int[] dist = new int[rows * cols];
        Arrays.fill(dist, Integer.MAX_VALUE);

        ArrayDeque<State> deque = new ArrayDeque<>();
        dist[0] = 0; // Start at (0,0), no entry cost for source.
        deque.addFirst(new State(0, 0));

        while (!deque.isEmpty()) {
            State state = deque.removeFirst();
            int id = state.id();

            // Skip stale entry if a better distance was already found.
            if (state.distance() != dist[id]) {
                continue;
            }

            int r = id / cols;
            int c = id % cols;

            for (int d = 0; d < 4; d++) {
                int nr = r + DR[d];
                int nc = c + DC[d];

                if (nr < 0 || nr >= rows || nc < 0 || nc >= cols) {
                    continue;
                }

                int next = nr * cols + nc;
                int weight = cost[nr][nc];
                int candidate = state.distance() + weight;

                if (candidate < dist[next]) {
                    dist[next] = candidate;
                    State updated = new State(next, candidate);

                    if (weight == 0) {
                        deque.addFirst(updated);
                    } else {
                        deque.addLast(updated);
                    }
                }
            }
        }

        return dist[targetRow * cols + targetCol];
    }

    public static void main(String[] args) {
        int[][] grid = {
            {0, 1, 1},
            {0, 1, 0},
            {0, 0, 0}
        };

        System.out.println("Minimum cost: "
                + minEntryCost(grid, 0, 2));
        System.out.println("Single row: "
                + minEntryCost(new int[][]{{0, 1, 1}}, 0, 2));
        System.out.println("Start equals target: "
                + minEntryCost(new int[][]{{0}}, 0, 0));
    }
}
```

Run:

```bash
javac -encoding UTF-8 ZeroOneGridBfsDemo.java
java ZeroOneGridBfsDemo
```

Stdout:

```text
Minimum cost: 1
Single row: 2
Start equals target: 0
```

### 14.1. Why Use `record State(id,distance)`?

When `dist[v]` improves, an older entry for v may still sit in the deque. The record captures a **distance snapshot at enqueue time**. Upon popping, if `state.distance()!=dist[id]`, that entry is outdated and skipped.

This makes reasoning about relaxations clean, unlike unit-weight BFS where each cell is enqueued **once**.

### 14.2. Correctness and Complexity

With 0/1 weights, the deque keeps candidates ordered by distances differing by at most 1 across adjacent waves, akin to Dijkstra without needing a general heap. Each relaxation places the vertex at the front or back according to edge weight; once no beneficial relaxation remains, `dist` satisfies shortest-path optimality.

In standard 0-1 BFS, total time is **`O(V+E)`** and worst-case space for queue snapshots is `O(V+E)`; on a 4-way grid with `V=RC`, `E<=4RC`, this is commonly stated as **`O(RC)`** time and linear auxiliary space in cell count. `dist` alone takes `O(RC)`.

**Limitation:** the code uses `int` for distances, fitting small/normal grids. Applications supporting massive grids must guard against index/cost overflow and RAM exhaustion. Only **0/1** costs allow this deque rule; weights like 2, 7, ... require Dijkstra or another proven technique.

## 15. Generating Implicit Neighbors Safely

A good neighbor generator satisfies three properties:

1. **No omissions:** every valid transition under the problem rules is generated.
2. **No invalid generation:** every processed transition obeys bounds and rules.
3. **State consistency:** if costs or actions depend on keys, time, direction, etc., the input state includes that data.

### 15.1. Avoiding Edge Storage Still Requires Avoiding Duplicate States

A state can be reached along multiple paths—e.g., a grid cell can be entered from four neighbors. Not building an adjacency list does not eliminate cycles. You still need:

- `visited` or `dist==-1` in unweighted BFS.
- `visited` on push in region-marking DFS.
- `dist` and cost relaxation when edges are weighted.
- `Set<State>` with stable `equals/hashCode` when no compact array encoding exists.

If the state graph has millions or unbounded configurations, verify whether traversal **terminates** before blindly running BFS/DFS.

### 15.2. Never Use Mutated Keys in `HashMap`/`HashSet`

If a state holds an array and you insert an object whose `equals/hashCode` depends on that array into a `HashSet/HashMap`, then mutate the array, lookups will fail.

You can use:

- An immutable `record State(int row,int col,int mask)`.
- Integer-encoded states.
- Unmutated canonical strings.
- An immutable key object with proper `equals/hashCode`.

**Identical configurations must share the same key**; two configurations with different future capabilities must never share a key.

### 15.3. Generating Transitions in Directed Graphs

If you can move from A to B yet B **cannot** return to A, generate only `A→B` in `neighbors(A)`. Never automatically add reverse transitions just because "it looks like a grid," unless the problem confirms reverse moves are valid.

For example, an arrow cell `>` permitting movement only right, or a one-way downhill slope, creates a directed graph directly on a geometric grid.

## 16. Complexity: Measure Actual States, Not Just Visual Dimensions

For ordinary grids with constant directions:

- At most `RC` vertices.
- Each vertex tries up to 4/8 neighbors.
- BFS/DFS runs in **`O(RC)`** when all cells are reachable.

With expanded state dimensions:

| State | Maximum Possible States |
|---|---:|
| `(r,c)` | `R*C` |
| `(r,c,parity)` | `2*R*C` |
| `(r,c,direction)` with 4 directions | `4*R*C` |
| `(r,c,mask)` with k keys | `R*C*2^k` |
| `(r,c,remainingEnergy)` with E levels | `R*C*(E+1)` |
| Lock with b wheels, a digits | `a^b` |

These numbers are **upper bounds on state-space size**, not necessarily the number of states actually reachable from the start.

**Warning:** when k is large in `mask`, `1<<k` can overflow Java `int`. When k exceeds available bits, switch data types or use sparse state representations. Never allocate an array of size `R*C*2^k` without checking RAM limits and arithmetic overflow.

### 16.1. Why Sometimes Use a Map Instead of an Array?

When the encoded range is small and dense (like 10,000 lock codes), an `int[] dist` array is fast, simple, and free of object overhead.

When states are long strings, huge number pairs, or only a tiny fraction of the state space is reachable, `HashMap<State,Integer>`/`HashSet<State>` can be more practical. Average hash operations are typically `O(1)` yet depend on key length, hash quality, and memory overhead.

### 16.2. When Searches on Infinite Graphs Do Not Terminate

For instance, integer transitions from x to `x+1` and `x-1` with no domain bounds and an unreachable target due to other constraints. An unbounded BFS keeps generating new states forever.

Before using exhaustive search, prove one of:

- State space is finite; **or**
- A safe search bound exists; **or**
- A stopping condition preserves requirements and correctness.

An arbitrary `maxSteps` cap can miss valid solutions unless proven sound.

## 17. Bidirectional BFS and Searching from Both Ends

When finding the **shortest path between two specific vertices** in an **unweighted graph with reversible edges**, **bidirectional BFS** can be used:

- One BFS from source s.
- One BFS from target t along **reversed edges**.
- When the two explored regions meet, combine path lengths.

On undirected graphs (symmetric grids, symmetric +/- lock turns), this can sharply reduce expanded states when distances are long and branching factors are high.

### 17.1. Key Conditions

- In directed graphs, searching backward from target must use **reversed edges**, not arbitrary forward rules.
- When one side touches a vertex from the other side, you must track both BFS distances and control level-by-level expansion to conclude the true shortest path.
- For weighted problems, standard unweighted bidirectional BFS cannot be applied directly.
- When actions depend on history, states on both sides and the meeting/merging rule must be proven valid.

Bidirectional BFS is not always faster: if the target has a huge predecessor fan-in or reverse transitions are hard to generate, it can cost more than single-direction BFS.

## 18. Optimizing Time and Space on Large Grids

### 18.1. `BitSet` for `visited`

`boolean[][]` or `boolean[]` is readable; `BitSet` cuts memory on huge grids needing just one bit per state, indexed by `id=r*C+c`.

However, `BitSet` does not store distances or parents; if shortest paths or reconstruction are required, you still need arrays for those.

### 18.2. Primitive Integer Queues Instead of Object Allocations

`ArrayDeque<Integer>` incurs boxing overhead. For huge grids with a known state-count bound, an `int[] queue` with `head/tail` pointers avoids object allocations.

Unweighted BFS with mark-on-enqueue inserts each state at most once, so a size-V queue array suffices. 0-1 BFS with distance updates can insert duplicate entries, so do not use a fixed size-V queue array without proving a bound.

### 18.3. Never Pre-Generate Edges Before Traversal

Instead of building `List<Integer>[] adjacency` for every cell, generate up to 4 or 8 neighbors from coordinates on demand. This saves memory and allocation work, especially when most of the grid is blocked or unreachable.

### 18.4. Choosing the Right Frontier Structure

- **Queue** (FIFO) for BFS.
- **Stack** (LIFO) or recursion for DFS.
- **Deque** (double-ended) for 0-1 BFS.
- **PriorityQueue** by distance for Dijkstra.

Mixing up stacks and queues breaks **shortest path** results even if `visited` and neighbor generation are right.

## 19. Common Mistakes

### Mistake 1 — Swapping DFS for BFS Without Changing Structure

Using `stack.pop()` for minimum steps and stopping on target returns the first DFS path found, **not necessarily shortest**. Use a FIFO queue and layered BFS.

### Mistake 2 — Marking on Dequeue

In ordinary BFS, mark right on **enqueue** to prevent multiple paths from queueing the same vertex repeatedly. Marking too late causes duplicate entries and unstable parents.

### Mistake 3 — Forgetting Negative Index Checks

From `(0,0)`, stepping up/left produces index `-1`. Check bounds before indexing arrays/strings.

### Mistake 4 — Forgetting Wall Checks

Being inside grid bounds does not mean a cell is walkable. Check `grid[nr][nc] != '#'` or the corresponding rule.

### Mistake 5 — Using 8 Directions When Only 4 Are Allowed

Adding diagonal edges can shorten paths or merge disconnected regions, returning wrong answers.

### Mistake 6 — Dropping No-Corner-Cutting Rules

When diagonal corner cutting is banned, checking only the diagonal destination cell is insufficient. You must also check both axis-adjacent cells per the rules.

### Mistake 7 — Coordinate-Only `visited` When Keys Exist

Two arrivals at `(r,c)` with different `mask` values can unlock different doors. Collapsing them into `visited[r][c]` misses valid solutions.

### Mistake 8 — Not Setting `visited/dist` Before Enqueueing

If the source is enqueued with `dist[source]=-1`, neighbors can push the source back into the queue in pointless loops.

### Mistake 9 — Confusing Step Count with Cell Count

A path with k edges contains **k+1 vertices**; if source equals target, 0 edges and 1 vertex. Never print cell count as step count.

### Mistake 10 — Forgetting to Reset `visited` Between Queries

Across independent test cases, allocate fresh `visited/dist` arrays or use a properly designed generation stamp. Reusing stale `visited` skips cells that needed visiting.

### Mistake 11 — Running Separate BFS Passes for Multi-Source BFS

Running one BFS per source and taking min can be correct yet vastly redundant; seed **all sources into the queue upfront** and traverse once.

### Mistake 12 — Not Handling Forbidden Start/Target

On combination locks, check deadends before concluding `start==target`; if start is forbidden, no valid starting state exists per the demo contract.

### Mistake 13 — Losing Leading Zeros in Lock Codes

`"0007"` and `"7"` are not identical 4-character strings; when storing state as integer `7`, keep a **fixed four-wheel model**. Never use an integer's string length to drive wheel rotations.

### Mistake 14 — Using Plain BFS for 0/1 Weights

Minimum steps may not mean minimum cost. For 0/1 edge costs, use **0-1 BFS**; for general non-negative weights, use Dijkstra.

### Mistake 15 — Locking `visited` in 0-1 BFS on First Discovery

A vertex can be discovered first across a cost-1 edge and later improved via a chain of cost-0 edges. Always **relax when `candidate < dist[v]`**, never blocking subsequent visits with permanent `visited`.

### Mistake 16 — Allowing Negative Edge Weights in Dijkstra

Dijkstra relies on non-negative weights to finalize distances. With negative edges, never apply plain Dijkstra without proving special problem properties.

### Mistake 17 — Recursive DFS on Huge Grids

A long winding region can reach `O(RC)` recursion depth and throw `StackOverflowError`. Use iterative DFS with a stack or BFS.

### Mistake 18 — Integer Overflow in `visited` Array Allocation

`rows*cols` or `R*C*2^k` can overflow `int`, throwing `NegativeArraySizeException` or allocating an undersized array. Check product bounds with a wider type before allocating.

### Mistake 19 — Unstable Keys in `HashSet`

Mutating a key's fields after inserting it into a hash set breaks `contains` lookups. Use immutable states or stable integer encodings.

### Mistake 20 — Concluding Unreachable Before Search Exhausts

If BFS has not popped the target while the queue is still non-empty, never return `-1` merely because the target wasn't seen in some layer. Report unreachable only when the **frontier empties** (or under a proven pruning bound).

### Mistake 21 — Treating Directed Grids as Undirected

On grids with one-way arrows or directed transitions, edges have orientation; do not add reverse transitions.

### Mistake 22 — Stating Complexity as `O(RC)` Despite Expanded State

With keys, directions, time, or energy, each cell holds multiple states. Estimate true state count (`RC2^k`, `4RC`, ...) instead of claiming every grid problem is `O(RC)`.

## 20. Testing and Oracle Verification

### 20.1. Criteria to Verify

- **Validity:** every step along the path is a permitted edge; no stepping through walls.
- **Start/End:** starts at S, ends at E.
- **Cost:** step count, cell count, or total weight matches the definition.
- **Optimality:** no shorter/cheaper path is found by an oracle on small tests.
- **Visited:** no re-enqueues in plain BFS; in 0-1 BFS, relax only on strict improvement.
- **No path:** returns the right sentinel (`-1`, empty list, etc.).
- **Bad inputs:** empty grid, ragged grid, unknown characters, missing S/E, invalid lock code length.
- **Multiple tests:** no `visited` state leaks from one test into the next.

### 20.2. Key Test Cases

| Input / Scenario | Expected Result |
|---|---|
| Maze in Section 4 | **9 steps**, path of 10 cells |
| `#S#E#` with S/E separated by wall | **-1** |
| `#SE.#` with S next to E | **1 step** |
| Grid `.#. / #.# / .#.` 4-way | **5 regions** |
| Same grid 8-way | **1 region** |
| All `#` grid | **0 regions** |
| Single `.` grid | **1 region** |
| Multi-source 3×3 matrix in Section 7 | Bottom row distances `1,2,1` |
| Multi-source with no 0 cells | All `dist` **-1** |
| Lock `"0000"→"0202"` with sample five deadends | **6 turns** |
| Lock target `"0000"`, no deadends | **0** |
| Lock forbidding starting state | **-1** |
| Lock forbidding all 8 neighbors of `"0000"` | **-1** for any target != start |
| 0/1-cost grid in Section 13 to `(0,2)` | **Total cost 1**, not 2 |
| Single row `[0,1,1]` to last cell | **2** |
| Single-cell 0 grid to itself | **0** |

### 20.3. Explicit-Graph BFS Oracle on Small Grids

For a very small grid (e.g., 3×3), **build an explicit edge list** of valid cells under the 4-way or 8-way rules and run adjacency-list BFS. Compare against **implicit neighbor-generating BFS**.

The two programs use **different graph representations**, making them effective at catching coordinate math, column-stride, or obstacle bugs.

### 20.4. Dijkstra Oracle for 0-1 BFS

On 0/1-cost grids, run priority-queue Dijkstra with edge weight equal to destination cell cost. Outputs must match 0-1 BFS for every target cell.

Dijkstra has an extra `log V` factor on small graphs, making it an ideal **independent oracle** to verify the deque logic.

### 20.5. Oracle for Multi-Source Grids

Run individual BFS from each `0` source cell (slow on large grids). For small tests, take the minimum distance across all sources for each cell and compare with multi-source BFS. With no sources, keep `-1` everywhere.

### 20.6. Verify the Path Itself, Not Just Length

A buggy program might print the right length 9 yet reconstruct a path jumping through walls due to a `parent` bug. For each consecutive pair of cells on the path:

- Both cells are in bounds.
- Both are walkable.
- For 4-way movement: `abs(r1-r2)+abs(c1-c2)==1`.
- Total edge count equals `path.size()-1`.
- Path begins at S and ends at E.

This provides a **structural validity** check independent of distance comparison.

## 21. Practice Exercises with Answers

### Exercise 1 — Neighbor Generation

From `(2,3)` on a grid with R=5, C=7, with 4-way movement and no walls, what are the neighbor cells?

**Answer:** `(3,3)`, `(2,4)`, `(1,3)`, `(2,2)`; all in bounds.

### Exercise 2 — Corner Cell

From `(0,0)` on a 3×3 grid, at most how many 4-way neighbors exist?

**Answer:** 2: `(1,0)` and `(0,1)`. The other two directions fall out of bounds.

### Exercise 3 — Counting Regions 4-Way and 8-Way

On `.#. / #.# / .#.` containing five `.` cells, how many connected components exist under both rules?

**Answer:** 4-way has **5**, 8-way has **1** if diagonal moves across blocked corners are allowed.

### Exercise 4 — BFS vs. DFS

Need minimum steps from S to E when all edges cost 1. Choose BFS or DFS?

**Answer:** **BFS**. DFS can find a valid path yet does not guarantee minimum steps.

### Exercise 5 — Cells vs. Steps

A shortest path has 12 edges. How many vertices does it contain including source and target?

**Answer:** **13 vertices**.

### Exercise 6 — Multi-Source BFS

Three sources all start at distance 0 in the queue. A cell 4, 2, and 5 steps from the three sources respectively gets what `dist`?

**Answer:** **2**, because multi-source BFS finds the minimum distance to **any source**.

### Exercise 7 — Combination Lock

A lock has 4 wheels of 10 digits each. How many total states and how many neighbors per state when rotating one wheel by ±1?

**Answer:** **10,000 states** and up to **8 neighbors** per state before excluding deadends.

### Exercise 8 — Leading Zeros in Lock Codes

Can `"0007"` be stored as integer `7`? Under what mandatory condition?

**Answer:** yes, provided operations always treat it as **four digit places**, never relying on `String.valueOf(7)` as a 4-character string. Keep encoding and decoding consistent.

### Exercise 9 — Keys and `visited`

Why can `visited[r][c]` fail when doors open only after picking up keys?

**Answer:** the same coordinates with different held key sets have **different valid transitions**. Use `visited[r][c][mask]`.

### Exercise 10 — State Explosion

An R×C grid has 6 key types. What is the maximum number of `(r,c,mask)` states?

**Answer:** `R*C*2^6 = 64RC`. Do not assume all states are reachable.

### Exercise 11 — 0-1 BFS

When relaxing a 0-cost edge, is the vertex pushed to the front or back of the deque?

**Answer:** **front of the deque**; for a 1-cost edge, push to the **back**.

### Exercise 12 — BFS vs. Cost

A 2-step path costs 10, and a 5-step path costs 3. Which does unweighted BFS favor?

**Answer:** **2 steps** because BFS counts edges; to minimize total cost, use an appropriate weighted shortest-path algorithm.

### Exercise 13 — Illustrative 0-1 Grid

On `0 1 1 / 0 1 0 / 0 0 0`, from top-left to top-right, what is the minimum entry cost?

**Answer:** **1**, along the bottom detour; the straight 2-step path costs 2.

### Exercise 14 — Visited-on-Enqueue

Why should ordinary BFS mark visited when pushing into the queue?

**Answer:** to avoid a vertex being **enqueued repeatedly** by multiple parents, and to preserve `parent`/distance at first discovery, which is shortest when all edges cost 1.

### Exercise 15 — Iterative DFS

Should a 1-million-cell snaking region be traversed with recursive Java DFS or an iterative stack?

**Answer:** **iterative stack** is safer, avoiding deep recursion causing `StackOverflowError`.

### Exercise 16 — Generating Directed Edges

From arrow cell `>` you can only move right. Can you automatically add the reverse edge from the cell to its right back into this cell?

**Answer:** **no** unless the rules at the right cell also allow moving left. The graph can be directed.

### Exercise 17 — No Sources

Multi-source BFS on a grid of only `1` cells and no `0` cells. What is the distance to the nearest `0`?

**Answer:** **undefined / no source**; per the demo contract, return **-1** for all cells.

### Exercise 18 — Validating `parent`

For 4-way movement, if two consecutive path cells are `(1,1)` and `(2,3)`, are they directly adjacent?

**Answer:** **no**, because Manhattan distance `|1-2|+|1-3|=3`, not 1. `parent` produced an invalid jump.

## 22. Checklist for Grid and Implicit-Graph Problems

1. **What is the true vertex?** Cell `(r,c)`, lock code, or `(r,c,mask)`?
2. **What rule generates valid edges?** 4/8-way, wheel turns, tile swaps, doors/keys?
3. **Is the graph directed?** Add only transitions permitted by the specification.
4. **What does each edge cost?** Unit 1 ⇒ BFS; 0/1 ⇒ 0-1 deque BFS; general non-negative ⇒ Dijkstra.
5. **What are sources and targets?** Multiple sources, source equal to target, or forbidden states?
6. **Is the grid rectangular?** Validate R, C, empty rows, or ragged grids before using `r*C+c`.
7. **Checked bounds before indexing?** Prevent negative or out-of-range R,C indices.
8. **Which cells are walkable?** Is `#` a wall, and is `1` a wall or a cost?
9. **Any diagonal/corner-cutting rules?** Match 4/8-way exactly to the spec.
10. **Does `visited` capture enough state?** Coordinates, key mask, parity, direction, and any fields affecting future moves.
11. **In ordinary BFS, marked on enqueue?**
12. **In region DFS, marked on push?** Prevent duplicate traversal.
13. **In 0-1 BFS, relaxing whenever strictly better?** Never lock `visited` too early.
14. **If paths are needed, is `parent` saved at the right discovery/update moment?**
15. **When no path exists, returning the right sentinel and empty path?**
16. **If multi-source, seeded the entire source set at dist 0 upfront?**
17. **If implicit graph is large, how many potential states exist?** Account for bitmasks, directions, time.
18. **Any arithmetic overflow in IDs or allocations?** Check with wider integer types before multiplying.
19. **Using the right queue/stack/deque/heap?** Never pick one just because "they're all queues."
20. **Tested boundary inputs and verified against an oracle on small grids?** Paths, validity, optimality, components, unreachable.
21. **Across multiple test cases, are `visited/dist` properly reset?**
22. **If states use hash keys, are keys immutable with stable `equals/hashCode`?**

**Key takeaway:** a grid is a way of describing a graph, not a separate algorithm. Vertices can be **cells** or **complex state configurations**; edges are **generated on demand** by rules. BFS gives minimum-step distances when all edges have equal cost; DFS/BFS both flood-fill regions; multi-source BFS finds distances to the nearest vertex in a **source set**; 0-1 BFS solves optimal paths over 0/1-cost edges. Correctness depends on **defining sufficient state, generating all and only valid transitions, choosing the right algorithm for edge weights, and properly marking/relaxing/reconstructing**.
