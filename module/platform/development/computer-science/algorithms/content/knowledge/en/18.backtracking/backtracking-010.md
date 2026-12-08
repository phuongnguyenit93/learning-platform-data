# Finding Words or Paths on a Grid

**Grid backtracking** tries valid moves step by step, marks cells used on the **current path**, explores deeper via DFS, and **undoes** those marks when a branch fails to yield a result. This technique solves **word search on character matrices**, **finding a simple path from S to T**, and **counting or enumerating all simple paths**. Though all use DFS, "find one", "count all", and "shortest" do not mean the same thing.

This topic belongs to **Backtracking** in Computer Science Algorithms. Learners should understand 4/8-directional adjacency rules, `visited` and `path` state, stopping conditions, non-repeating cell invariants, branch pruning, complexity analysis, and when BFS must be used instead of backtracking.

## 1. Grid Model and Movement Rules

A rectangular grid has R rows and C columns. Cell `(r,c)` is 0-indexed and valid when:

\[
0 \le r < R,\qquad 0 \le c < C.
\]

In this lesson, every move goes in **four edge-sharing directions**:

| Direction | dr | dc |
| --- | ---: | ---: |
| Up | −1 | 0 |
| Right | 0 | +1 |
| Down | +1 | 0 |
| Left | 0 | −1 |

Represented as `DR={-1,0,1,0}`, `DC={0,1,0,-1}`; when trying direction d, the next cell is `(r+DR[d],c+DC[d])`.

Every step must be checked: the new cell lies inside the grid, is not a wall (if applicable), is unused on the current path, and holds the right character (for word search). **Check bounds before reading** `board[r][c]`.

**Do not allow diagonal moves automatically.** If the specification says 8-directional, add `(-1,-1),(-1,1),(1,-1),(1,1)`. Results, branching factors, and complexity change. Variants with wrap-around edges, cell jumping, weights, or cell revisits also require their own specifications.

Two grid forms used in examples:
- **Character grid:** every cell holds a `char`; word search only checks characters in order.
- **Path grid:** `'#'` is a wall; every other character, including `'.'`, `'S'`, `'T'`, is passable. Start and goal are passed as coordinates.

All rows must have the same column count. Ragged grids can break shared `visited` tables or column bounds.

## 2. The Choose – Try – Undo Mindset

The core invariant of DFS backtracking is:

> `visited[r][c]=true` if and only if cell `(r,c)` lies on the **currently explored branch**; `path` holds the coordinate sequence of that exact branch.

Basic template:

~~~text
dfs(current):
    if current is out of bounds / is a wall / already visited:
        return failure

    mark visited[current] = true
    append current to path

    if completion condition reached:
        found = true
    else:
        try valid neighbors, updating found

    unmark visited[current]
    if branch did not succeed:
        remove current from path
    return found
~~~

**Must undo `visited` when backtracking.** If a branch used cell X and failed, another branch can still pass through X with a different set of used cells. Leaving X marked permanently loses solutions.

**Do not undo too early.** Clearing `visited` before trying neighbor cells lets the next step immediately walk back to the previous cell and create a cycle.

**Preserving the successful path:** if returning a coordinate list, keep `path` when `found=true`, popping from `path` only when a branch fails. `visited` can be cleaned up on all exit paths without affecting `path`.

### Why Does This Differ from BFS's `visited`?

In **unweighted shortest paths**, BFS marks a cell upon first discovery because that first arrival already gives the fewest steps to that cell. There is no need to revisit via a longer path, so `visited` can remain marked permanently.

In **counting all simple paths**, two different paths arriving at the same cell may have different `visited` sets, allowing different continuations afterward. Thus permanent `visited` is wrong. Memoizing by `(r,c)` or `(r,c,index)` is also wrong if omitting the set of already-used cells.

## 3. Problem A: Word Search on a Matrix

Given a character matrix and a string `word` of length L. Find a sequence of L distinct cells whose characters form the exact word, with consecutive cells 4-directionally adjacent.

Example:

~~~text
      c0 c1 c2 c3
r0     A  B  C  E
r1     S  F  C  S
r2     A  D  E  E
~~~

Word `ABCCED` has path:

~~~text
(0,0)->(0,1)->(0,2)->(1,2)->(2,2)->(2,1)
  A      B      C      C      E      D
~~~

Word `SEE` has path:

~~~text
(1,3)->(2,3)->(2,2)
  S      E      E
~~~

However, `ABCB` has **no valid path**. Reusing B at `(0,1)` after having visited it earlier **repeats a cell**, violating the specification.

### DFS State

A call can be `dfsWord(r,c,index)`:
- `(r,c)`: coordinates of the cell about to be used.
- `index`: position in the word to match.
- `visited`: cells already used in the path prefix.
- `path`: coordinate sequence serving as a witness.

Invariant: before processing `word[index]`, cells currently in `path` are distinct, adjacent per rules, and their characters match `word[0..index-1]`.

Algorithm:
1. Iterate over every starting cell in row then column order.
2. If out of bounds, already used, or character does not match `word[index]`, return false.
3. If matching, mark `visited` and append cell to `path`.
4. If the **last character** matched, `found=true`.
5. Otherwise, try four neighbors with `index+1`.
6. Clear `visited`; if failed, remove the last cell from `path`.
7. Stop at the first solution if only one path is needed; if none exists, return `null`.

**Empty word:** the program in this lesson adopts the convention that an empty word has empty path `[]`; returning `null` means no solution exists. If the specification forbids empty words, reject them rather than assuming another convention.

**Empty grid:** cannot form a non-empty word. On a single-cell grid containing `A`, word `A` has a one-cell solution, whereas `AA` has no solution because coordinates cannot repeat. Multiple distinct cells holding `A` can still participate together in one path.

### Proven Pruning

- If `L>R*C`, the word exceeds cell count so it cannot be formed when each cell is used at most once.
- If the word requires more copies of a character than total cells holding that character, no solution exists.
- If a neighbor does not hold the next character, skip that branch.
- If the last character is very rare, one can search the reversed word to reduce starting points; on an undirected grid paths are reversible, though tie-break rules for which path is returned may change.

Never prune merely because "this path looks unlikely". Every prune must eliminate a condition **incapable of leading to a solution**.

### Complexity

Let `N=R*C`. There are up to N starting cells. From each start, the first step has up to four directions, and subsequent steps cannot step back to the previous cell so at most three directions continue. A coarse bound is **O(N·4^L)**; for L≥2 one can bound branches as `O(N·4·3^(L−2))`. Practical cases can be fast due to character mismatches, yet O(N) is not guaranteed.

The `visited` grid takes O(N); recursion stack and `path` reach length L adding O(L), totaling **O(N+L)** auxiliary space.

## 4. Problem B: Finding a Simple Path from S to T

A simple path is a sequence of cells:

\[
v_0=S,\ v_1,\ldots,v_k=T
\]

such that every cell is passable, consecutive cells share an edge, and no cell appears twice. **Step count** is k; **cell count** is k+1.

Grid with a center wall:

~~~text
S . .
. # .
. . T
~~~

S=(0,0), T=(2,2). Trying directions in **up → right → down → left** order, DFS finds the first path:

~~~text
(0,0)->(0,1)->(0,2)->(1,2)->(2,2)
~~~

It has 5 cells, **4 steps**. Another path goes left and bottom:

~~~text
(0,0)->(1,0)->(2,0)->(2,1)->(2,2)
~~~

There are exactly **2 simple paths** in this grid.

**S=T:** if passable, there is one 1-cell path, **0 steps**. If that cell is a wall, no path exists.

### Finding One Path

DFS picks a new cell if it is not a wall and not `visited`. Upon reaching T, succeed. Otherwise try four neighbors. If the branch fails, remove the last cell from `path`; always clear `visited` on exit. For path existence, **stopping at the first solution** is valid.

### Counting All Paths

If asked for the number of simple paths, change DFS to return a count:

~~~text
count(r,c):
    if out of bounds / wall / visited: return 0
    if at T: return 1

    visited[r][c] = true
    total = 0
    for each neighbor:
        total += count(next)
    visited[r][c] = false
    return total
~~~

**Stop immediately upon hitting T** within that branch, since a path finishes upon reaching the goal. When exiting a branch that did not reach T (or after returning from T's caller), undo `visited` for other branches. Never return globally on the first solution when required to **count all**.

When enumerating paths, replace addition with **saving a copy of `path`** upon reaching T. Never store the same mutable `ArrayList` reference and continue backtracking, as saved results will mutate.

### Complexity

With V passable cells, a simple path has at most V cells, needing O(RC) for `visited` and stack/path. However, the count of simple paths can grow **exponentially** with grid size, so counting/enumerating simple paths cannot promise O(RC) runtime. If cell revisits are allowed without a step limit, path counts can even be **infinite** whenever a reachable cycle exists.

## 5. First DFS Path Is Not Guaranteed Shortest

Consider an open grid:

~~~text
S . .
. . .
T . .
~~~

S=(0,0), T=(2,0). DFS prioritizing up, right, down, left can find first path:

~~~text
(0,0)->(0,1)->(0,2)->(1,2)->(2,2)->(2,1)->(1,1)->(1,0)->(2,0)
~~~

This path has length **8 steps**. Yet the path:

~~~text
(0,0)->(1,0)->(2,0)
~~~

takes only **2 steps**.

DFS is correct when asked to **find one valid path**, yet wrong if claiming it is the **shortest path**.

### BFS When Minimum Steps Are Required

On an unweighted grid:
1. Set `dist[S]=0`, all other cells undiscovered (−1).
2. Enqueue S.
3. Pop front cell, inspect non-wall undiscovered neighbors.
4. Set `dist[next]=dist[current]+1` and enqueue `next`.
5. When popping T, `dist[T]` is the minimum step count; if unreachable, return −1.

BFS explores in increasing distance layers; first discovery already has shortest distance, so `visited` can stay set permanently. Time and space are **O(RC)** on a 4-directional grid.

If edges have **unequal non-negative weights**, Dijkstra may be needed instead of BFS. If needing to **count all simple paths**, shortest-path BFS cannot substitute.

## 6. Correctness Proof

**Invariant:** `path` contains only valid, distinct, adjacent cells; for word search, their characters form the exact matched prefix.

**Choice step:** adds only in-bounds cells matching character/non-wall and not `visited`. Hence the invariant is preserved.

**Full directions:** every valid path continues via one of the neighbor cells DFS will try. If a solution exists, its direction sequence lies in the search tree; DFS misses none when exploring all branches or stops early only after already finding another solution.

**Undo:** after a failing branch, remove the added coordinate and unmark `visited`, restoring state exactly as before the choice. Thus independent branches are evaluated fairly.

**Termination:** each step picks a new cell; no path can exceed total cell count when revisits are forbidden. Reaching word end or T is a complete state. For counting, each simple path is added once at its leaf reaching T.

This proves **soundness and completeness**, not that the first path found is shortest.

## 7. Standalone Java 17 Program

The program covers word search, finding one simple path, counting simple paths, and BFS. Results use `List<Cell>`; `null` means no path, while `[]` for an empty word means a valid empty match path. The character grid is never mutated during search.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.StringJoiner;

public class GridBacktrackingDemo {
    record Cell(int r, int c) {}

    static final int[] DR = {-1, 0, 1, 0};
    static final int[] DC = {0, 1, 0, -1};

    static int columns(char[][] grid) {
        if (grid == null) throw new IllegalArgumentException("Null grid");
        int cols = grid.length == 0 ? 0
                : (grid[0] == null ? -1 : grid[0].length);
        for (char[] row : grid) {
            if (row == null || row.length != cols) {
                throw new IllegalArgumentException("Ragged grid");
            }
        }
        return cols;
    }

    static boolean inside(char[][] grid, int r, int c) {
        return r >= 0 && r < grid.length
                && c >= 0 && c < grid[r].length;
    }

    static boolean open(char[][] grid, int r, int c) {
        return inside(grid, r, c) && grid[r][c] != '#';
    }

    static String show(List<Cell> path) {
        if (path == null) return "none";
        if (path.isEmpty()) return "[]";
        StringJoiner out = new StringJoiner("->");
        for (Cell p : path) {
            out.add("(" + p.r() + "," + p.c() + ")");
        }
        return out.toString();
    }

    static List<Cell> findWord(char[][] board, String word) {
        int cols = columns(board);
        if (word == null) throw new IllegalArgumentException("Null word");
        if (word.isEmpty()) return List.of();
        int rows = board.length;
        if (rows == 0 || cols == 0
                || word.length() > (long) rows * cols) return null;

        boolean[][] visited = new boolean[rows][cols];
        List<Cell> path = new ArrayList<>();
        for (int r = 0; r < rows; r++) {
            for (int c = 0; c < cols; c++) {
                if (dfsWord(board, word, r, c, 0, visited, path)) {
                    return List.copyOf(path);
                }
            }
        }
        return null;
    }

    static boolean dfsWord(
            char[][] board, String word, int r, int c, int index,
            boolean[][] visited, List<Cell> path) {
        if (!inside(board, r, c) || visited[r][c]
                || board[r][c] != word.charAt(index)) return false;

        visited[r][c] = true;
        path.add(new Cell(r, c));
        boolean found = index == word.length() - 1;

        if (!found) {
            for (int d = 0; d < 4; d++) {
                if (dfsWord(board, word, r + DR[d], c + DC[d],
                        index + 1, visited, path)) {
                    found = true;
                    break;
                }
            }
        }

        visited[r][c] = false;
        if (!found) path.remove(path.size() - 1);
        return found;
    }

    static void endpoints(char[][] grid, Cell start, Cell goal) {
        columns(grid);
        if (start == null || goal == null
                || !inside(grid, start.r(), start.c())
                || !inside(grid, goal.r(), goal.c())) {
            throw new IllegalArgumentException("Invalid endpoints");
        }
    }

    static List<Cell> firstPath(
            char[][] grid, Cell start, Cell goal) {
        endpoints(grid, start, goal);
        if (!open(grid, start.r(), start.c())
                || !open(grid, goal.r(), goal.c())) return null;

        boolean[][] visited =
                new boolean[grid.length][grid[0].length];
        List<Cell> path = new ArrayList<>();
        if (dfsPath(grid, start.r(), start.c(),
                goal, visited, path)) {
            return List.copyOf(path);
        }
        return null;
    }

    static boolean dfsPath(
            char[][] grid, int r, int c, Cell goal,
            boolean[][] visited, List<Cell> path) {
        if (!open(grid, r, c) || visited[r][c]) return false;

        visited[r][c] = true;
        path.add(new Cell(r, c));
        boolean found = r == goal.r() && c == goal.c();

        if (!found) {
            for (int d = 0; d < 4; d++) {
                if (dfsPath(grid, r + DR[d], c + DC[d],
                        goal, visited, path)) {
                    found = true;
                    break;
                }
            }
        }
        visited[r][c] = false;
        if (!found) path.remove(path.size() - 1);
        return found;
    }

    static long countPaths(
            char[][] grid, Cell start, Cell goal) {
        endpoints(grid, start, goal);
        if (!open(grid, start.r(), start.c())
                || !open(grid, goal.r(), goal.c())) return 0;

        boolean[][] visited =
                new boolean[grid.length][grid[0].length];
        return dfsCount(grid, start.r(), start.c(), goal, visited);
    }

    static long dfsCount(
            char[][] grid, int r, int c, Cell goal,
            boolean[][] visited) {
        if (!open(grid, r, c) || visited[r][c]) return 0;
        if (r == goal.r() && c == goal.c()) return 1;

        visited[r][c] = true;
        long total = 0;
        for (int d = 0; d < 4; d++) {
            total = Math.addExact(total, dfsCount(
                    grid, r + DR[d], c + DC[d], goal, visited));
        }
        visited[r][c] = false;
        return total;
    }

    static int shortestSteps(
            char[][] grid, Cell start, Cell goal) {
        endpoints(grid, start, goal);
        if (!open(grid, start.r(), start.c())
                || !open(grid, goal.r(), goal.c())) return -1;

        int[][] dist = new int[grid.length][grid[0].length];
        for (int[] row : dist) Arrays.fill(row, -1);
        ArrayDeque<Cell> queue = new ArrayDeque<>();
        queue.add(start);
        dist[start.r()][start.c()] = 0;

        while (!queue.isEmpty()) {
            Cell cur = queue.remove();
            if (cur.equals(goal)) return dist[cur.r()][cur.c()];
            for (int d = 0; d < 4; d++) {
                int r = cur.r() + DR[d];
                int c = cur.c() + DC[d];
                if (open(grid, r, c) && dist[r][c] < 0) {
                    dist[r][c] = dist[cur.r()][cur.c()] + 1;
                    queue.add(new Cell(r, c));
                }
            }
        }
        return -1;
    }

    public static void main(String[] args) {
        char[][] letters = {
            {'A', 'B', 'C', 'E'},
            {'S', 'F', 'C', 'S'},
            {'A', 'D', 'E', 'E'}
        };
        System.out.println("wordABCCED="
                + show(findWord(letters, "ABCCED")));
        System.out.println("wordSEE="
                + show(findWord(letters, "SEE")));
        System.out.println("wordABCB="
                + show(findWord(letters, "ABCB")));
        System.out.println("emptyWord="
                + show(findWord(letters, "")));

        char[][] ring = {
            {'S', '.', '.'},
            {'.', '#', '.'},
            {'.', '.', 'T'}
        };
        Cell ringStart = new Cell(0, 0);
        Cell ringGoal = new Cell(2, 2);
        List<Cell> rpath = firstPath(ring, ringStart, ringGoal);
        System.out.println("ringPath=" + show(rpath)
                + " steps=" + (rpath.size() - 1));
        System.out.println("ringCount="
                + countPaths(ring, ringStart, ringGoal));
        System.out.println("ringBFS="
                + shortestSteps(ring, ringStart, ringGoal));

        char[][] openGrid = {
            {'S', '.', '.'},
            {'.', '.', '.'},
            {'T', '.', '.'}
        };
        Cell openStart = new Cell(0, 0);
        Cell openGoal = new Cell(2, 0);
        List<Cell> opath = firstPath(openGrid, openStart, openGoal);
        System.out.println("openPath=" + show(opath)
                + " steps=" + (opath.size() - 1));
        System.out.println("openCount="
                + countPaths(openGrid, openStart, openGoal));
        System.out.println("openBFS="
                + shortestSteps(openGrid, openStart, openGoal));

        char[][] blocked = {{'S', '#', 'T'}};
        Cell blockedStart = new Cell(0, 0);
        Cell blockedGoal = new Cell(0, 2);
        System.out.println("blockedPath="
                + show(firstPath(blocked, blockedStart, blockedGoal)));
        System.out.println("blockedCount="
                + countPaths(blocked, blockedStart, blockedGoal));
        System.out.println("blockedBFS="
                + shortestSteps(blocked, blockedStart, blockedGoal));
    }
}
~~~

Save as **GridBacktrackingDemo.java**. With **JDK 17 or later**, run:

~~~bash
javac GridBacktrackingDemo.java
java GridBacktrackingDemo
~~~

**Output:**

~~~text
wordABCCED=(0,0)->(0,1)->(0,2)->(1,2)->(2,2)->(2,1)
wordSEE=(1,3)->(2,3)->(2,2)
wordABCB=none
emptyWord=[]
ringPath=(0,0)->(0,1)->(0,2)->(1,2)->(2,2) steps=4
ringCount=2
ringBFS=4
openPath=(0,0)->(0,1)->(0,2)->(1,2)->(2,2)->(2,1)->(1,1)->(1,0)->(2,0) steps=8
openCount=11
openBFS=2
blockedPath=none
blockedCount=0
blockedBFS=-1
~~~

### Implementation Notes

- **`findWord`:** returns `List<Cell>` on a match, or `null` when absent. `[]` means **matched empty word** by convention, so test existence with `result != null`.
- **`dfsWord` and `dfsPath`:** always clear `visited` before exiting; if `found`, keep `path` as witness; if failed, remove the last element.
- **`List.copyOf(path)`:** returns a result list independent of the internal mutable `ArrayList`, preventing changes after returning.
- **`countPaths`:** stores no paths, summing solution counts only. `Math.addExact` catches `long` overflow, though it does not prevent branch explosion.
- **`shortestSteps`:** uses `ArrayDeque` and `dist` array; first arrival at T in BFS gives shortest distance in the unweighted model.
- **`Cell`:** Java 17 record compares by coordinates, so `cur.equals(goal)` works directly.
- **`columns`:** rejects null or ragged grids; `endpoints` rejects out-of-bounds coordinates. Walls at S/T are treated as **no path**, not passable endpoints.
- **Word search** has no wall concept in this code; `'#'` can also be matched if present in the word.

The program uses `char` and `String.charAt`, i.e., **UTF-16 code units**. If each cell holds a non-BMP code point or a multi-code-point grapheme cluster, a broader model than `char[][]` and matching `String` traversal is required.

## 8. Testing and Witness Path Verification

A returned witness path should be **validated independently**, rather than trusting a boolean alone:
- Coordinates lie inside the grid.
- First cell matches S / first character.
- Last cell matches T / last character.
- Every consecutive step is edge-adjacent, Manhattan distance equal to 1.
- No coordinate repeats.
- No wall cell lies on the path.
- For word search, each step's character matches `word[index]`.

On tiny grids, an oracle can represent `visited` as a **bitmask of used cells**. Each recursive call passes a new bitmask; paths with distinct bitmasks represent independent histories.

An illustrative test suite:
- All 2×3 grids where each cell is A or B: `2^6=64` grids.
- All words of length 0..4 over `{A,B}`: `1+2+4+8+16=31` words.
- Total **64×31=1,984** grid/word pairs verifying existence and witness path validity.
- All 64 wall configurations on a 2×3 grid, with S=(0,0), T=(1,2), cross-checking simple path count, valid DFS path, and BFS step count against an exhaustive oracle.

These checks help catch `visited` bugs, miscounts, or invalid character/boundary handling. Yet **testing does not replace proof** across all valid grids; proof rests on invariants and exhaustive choice exploration.

## 9. Edge Cases

| Case | Result or convention |
| --- | --- |
| Empty grid, non-empty word | No matching path |
| Empty word | Example returns `[]` |
| Word longer than cell count | No solution when cell repeats are forbidden |
| Single cell A, word A | One-cell path exists |
| Single cell A, word AA | None since cell cannot repeat |
| Two adjacent A cells, word AA | Path across two distinct coordinates |
| Only diagonally adjacent | Invalid under 4-directional rules |
| S and T equal on open cell | One simple path, 0 steps |
| S and T equal on wall cell | No path |
| S/T outside grid | Invalid input |
| Single-row grid `S#T` | No path |
| Unreachable | DFS returns null, count=0, BFS=−1 |
| Multiple paths | DFS finds one; count must explore all |
| Large open grid | Path count can be exponential and overflow `long` |
| Ragged grid rows | Needs special handling; code rejects |

In other specifications, conventions for empty words, walls, special markers, indexing, or zero-length paths may vary; publish conventions upfront.

## 10. Common Mistakes

1. **Not checking bounds before reading a cell**, causing out-of-bounds errors.
2. **Forgetting to undo `visited`** after an unsuccessful branch, losing valid paths in other branches.
3. **Undoing too early**, letting a child step return to its parent cell and repeat cells.
4. **Not undoing `path`** on failing branches, leaving extra cells in paths.
5. **Clearing `path` even on success**, erasing the witness path.
6. **Not advancing `index`** when matching the next character, or missing the last-character base case.
7. **Forbidding repeated characters instead of coordinates**, wrongly rejecting words with duplicate letters.
8. **Allowing diagonal moves** in a 4-directional problem, creating phantom solutions.
9. **Stopping at the first path** when counting/enumerating all paths.
10. **Storing a mutable `path` reference** during enumeration, causing saved paths to change after backtracking.
11. **Confusing cell count with step count**: a path has k+1 cells yet only k steps.
12. **Assuming the first DFS path is shortest**, refuted by the 3×3 open grid.
13. **Using permanent BFS `visited` to count simple paths**, missing paths with different histories.
14. **Memoizing only by cell or cell+index** without `visited` set, merging distinct states wrongly.
15. **Continuing past T to count further**, violating path termination at the goal.
16. **Using small counter types** when path counts grow huge, causing overflow.
17. **Calling every grid problem O(RC)** even when enumerating exponential path counts.
18. **Pruning by unproven intuition**, potentially dropping valid solutions.
19. **Confusing character grids with wall grids**, mishandling special symbols.
20. **Equating Java `char` with arbitrary Unicode graphemes**, invalid beyond the example model.

## 11. When to Choose Which Method?

| Requirement | Solution | Notes |
| --- | --- | --- |
| Does word appear along a non-repeating cell path? | DFS backtracking + index | Existence |
| Return one word-forming path | DFS + path | Stop at first solution |
| Count/enumerate all word-forming paths | DFS without early stop | Copy path at each solution |
| Does a non-repeating S→T path exist? | DFS or BFS | One path suffices |
| Return one simple S→T path | DFS backtracking | Not guaranteed shortest |
| Count all simple S→T paths | DFS backtracking counting branches | Can be exponential |
| Fewest steps on unweighted grid | BFS | O(RC) |
| Minimum cost with non-negative weighted edges | Dijkstra | Do not use plain BFS when costs differ |

Before coding, clarify **adjacency rules**, **cell-repeat conditions**, **solution definition**, **whether early stopping is allowed**, and **whether `visited` is per-path or global**.

## 12. Self-Practice Exercises with Answers

**Exercise 1.** On grid:

~~~text
A B
C D
~~~

Can `ABDC` be formed 4-directionally?

*Answer:* Yes, via `(0,0)A→(0,1)B→(1,1)D→(1,0)C`.

**Exercise 2.** Can a single cell A form `AA`? What about two adjacent A cells?

*Answer:* One cell A cannot because coordinates cannot repeat; two adjacent A cells can.

**Exercise 3.** Cells A=(0,0), B=(1,1) touch only diagonally. Can `AB` be formed 4-directionally?

*Answer:* No; with 8-directional movement, yes.

**Exercise 4.** Why must `visited` be cleared when a branch has no solution?

*Answer:* Another branch can reuse that cell with a different set of already-visited cells; `visited` only forbids repeats on the current path.

**Exercise 5.** How many simple S→T paths does `S../.#./..T` have?

*Answer:* 2 paths going around either outer side, each 4 steps long.

**Exercise 6.** On an open 3×3 grid with S=(0,0), T=(2,0), how long can the first DFS path in up/right/down/left order be? What is the BFS shortest step count?

*Answer:* First DFS path 8 steps; BFS only 2 steps.

**Exercise 7.** If S=T on an open cell, how many simple paths and how many steps?

*Answer:* One path consisting of just that cell, 0 steps.

**Exercise 8.** For a 10-character word on a 3×3 grid (9 cells) with no cell repeats, do we need to run DFS?

*Answer:* No. Fewer cells than word length means immediately unsolvable.

**Exercise 9.** Problem asks to count all simple paths. Why can't we return immediately upon finding the first path?

*Answer:* Other paths remain in unexplored branches; hitting T only contributes 1 for the current branch.

**Exercise 10.** Why can't we claim counting simple paths on a grid is O(RC)?

*Answer:* Path counts can grow exponentially; many paths share cells while having different `visited` histories.

**Exercise 11.** If cell revisits are allowed with no step limit, what can happen when counting paths?

*Answer:* There can be infinitely many S-to-T paths whenever a repeatable cycle exists before reaching T; a bound or different model is needed.

**Exercise 12.** To list all word-forming paths, what changes in the find-one-word code?

*Answer:* Do not return early; copy `path` each time the full word matches, continue exploring branches, and undo `visited`/`path` properly.

## Summary

**Word or path search on a grid using backtracking** centers on a simple yet vital invariant: `path` is the current route, `visited` marks only cells on that route, and after each branch we must **undo**. Word search adds character index; path counting explores all branches; shortest paths on unweighted grids should use **BFS**.

Correctness comes from picking only valid steps, trying all directions, avoiding cell repeats, and restoring state. Efficiency comes from detecting unsolvable cases early, proven pruning, and choosing the right algorithm for the **problem's objective**.
