# State Representation and Visited Checking

In **state-space search**, the most important questions are: **what information must a state store** to accurately determine subsequent steps, and **when are two states considered identical**? If the representation lacks information, the algorithm may miss solutions. If it stores redundant information, the number of states explodes. If `visited` is used incorrectly, BFS/DFS may repeat work or return wrong answers.

This lesson belongs to **State-Space Search** in Computer Science Algorithms. We will establish how to define states, identity keys, and seen sets; distinguish BFS/DFS/Dijkstra; handle Java pitfalls around `equals/hashCode`; and solve a **maze with keys and locked doors** in Java 17 with independent testing on **17,680 small grids**.

## 1. A state is not necessarily just a position

A search problem has:
- A set of valid configurations `S`; each configuration is **a vertex in the state graph**.
- An initial state `s_0`.
- A function `neighbors(s)` generating configurations reachable after **one valid operation**.
- A condition `goal(s)` determining when the objective is met.
- A cost `cost(s,s')` if the problem asks to optimize total cost.

The state graph is usually **generated dynamically**, without pre-creating every vertex and edge. When examining s, we generate the next states according to the rules.

**Sufficiency criterion:** two histories reaching the **same state key** must have **the same valid actions from then on**, the same goal satisfaction, and the same future step costs. This is what "current information suffices to determine the future" means.

Examples:

| Problem | State key typically needed |
| --- | --- |
| Maze with static walls only | `(row,col)` |
| Maze with keys/doors | `(row,col,keysMask)` |
| Robot with facing direction where turning costs a step | `(row,col,direction)` |
| Robot consuming battery while moving | `(row,col,remainingEnergy)` |
| Turn-based game | `(board,whoseTurn)` |
| Obstacles repeating with exact period L | `(row,col,time mod L)`, if there is no absolute time dependency |
| Sliding tile puzzle | Entire tile configuration, not just the empty space's position |

There is no need to record **the entire history** if it does not alter the future. For BFS where each step costs 1, the number of steps taken is usually stored in `dist[state]` or derived from parent, **not used as part of state identity**. If the problem has a deadline or remaining turns, that information must be stored because it can change which steps remain valid.

## 2. Maze with keys: counterexample to cell-only visited

Rules:
- `#` is a wall, `.` is an empty cell, `S` is the start, `T` is the target.
- Lowercase `a..z` are keys, picked up and kept permanently.
- Uppercase `A..Z` (except S,T reserved for start/target) are doors, passable if the corresponding key is held.
- Each step to an adjacent up/down/left/right cell costs exactly 1.

Maze:

~~~text
#########
#S..A..T#
#.#.###.#
#a..#...#
#########
~~~

S is at (1,1), key a at (3,1), door A at (1,4), T at (1,7), using 0-based coordinates. To reach T, one must pick up a, return through an already visited area, and then pass through A.

If we only store `visited[row][col]`, cell S is marked on the initial step. Upon returning to S after picking up a, the algorithm thinks this is an already seen state and **refuses to expand it further**, even though it now has the key to open door A. The buggy approach can conclude `−1` (no path) while the true solution takes **10 steps**.

**Correct state:**

\[
state=(row,\ col,\ keyMask).
\]

With bit 0 assigned to key a:
- `(1,1,0)`: at S, without the key.
- `(1,1,1)`: at S, with the key.

Two states at the same cell differ in action permissions, so they **must not be merged**.

With two keys a,b, the binary mask is:
- 0: no keys;
- 1: only a;
- 2: only b;
- 3: both a,b.

The key set is **unordered**: picking up a then b and picking up b then a both produce mask=3; no pickup order needs to be remembered. If a key is **consumed** upon opening a door, this model must additionally track remaining keys/door states — a bitmask of keys ever picked up is no longer sufficient.

## 3. Generating next states according to the rules

From `(r,c,mask)`, moving in one direction:
1. Compute target cell `(nr,nc)`. Out of bounds or hitting a wall → no valid step.
2. Encountering door K: the bit for key k must be set in the **current** mask; otherwise → skip this step.
3. Encountering key k: compute `newMask = mask OR (1 << index[k])`.
4. Other cells keep mask unchanged.
5. Construct the new state key `(nr,nc,newMask)`, and **only then check visited**.

Expression:

\[
newMask=mask\ \mathrm{OR}\ (1\ll k).
\]

Checking a key bit:

\[
(mask\ \mathrm{AND}\ (1\ll k))\ne0.
\]

If mask is updated **after** inserting the state into visited, the seen set stores the wrong state. If doors are treated as empty cells, invalid paths are allowed. If marking only by coordinates, two situations with different door-opening permissions are conflated.

### Bit compression for present keys

Scan the grid to find which lowercase letters appear, assigning each **key type** a bit from 0 to k−1. If only a and q appear, we can assign a→bit 0, q→bit 1, without allocating 2^26 masks. If a door X exists without key x, it cannot be opened in this model.

There are at most 26 types a..z, so an `int` can hold this bitmask. However, the theoretical number of configurations can reach `rows×cols×2^k`; even though the bitmask is compact, **the state space can still be very large**.

## 4. Equality, hashCode, and immutable keys

For this maze, two states are equal if and only if **row, col, and keyMask are all equal**.

In Java 17, one can write:

~~~text
record State(int row, int col, int keyMask) {}
~~~

A record has `equals` and `hashCode` over its three primitive fields, and fields cannot be modified after creation. Using it as a key in `HashSet<State>` and `HashMap<State,Previous>` is appropriate.

Common mistakes:

1. **Using arrays as keys:** two `new int[]{1,2}` arrays are different objects despite identical contents; `HashSet<int[]>` does not compare elements automatically.
2. **Record containing an array:** `record Board(int[] tiles) {}` still compares the array field by reference and does not generate deep equality; you must implement `Arrays.equals/Arrays.hashCode` on an immutable snapshot or use a suitable representation.
3. **Mutating a mutable key after adding to HashSet:** changing values involved in hashCode can cause lookups to fail. Use immutable keys.
4. **equals inconsistent with hashCode:** if two objects are equal, their hashCodes must be equal.
5. **Using `==` to compare String contents:** must use `equals` or an appropriate content-comparison method.
6. **Ambiguous string key concatenation:** `(1,23)` and `(12,3)` both become `"123"` if concatenated raw; use a tuple or an explicit delimiter.

### Ways to store visited

| Approach | Suitable when | Limitation |
| --- | --- | --- |
| `boolean[R][C]` | Position alone determines the future | **Wrong** when keys/energy/direction exist |
| `boolean[R][C][1<<k]` | k is small, state domain is dense | O(RC2^k) memory and array overhead |
| `HashSet<State>` | Multi-field state, stores only reachable | Hash/object overhead, requires proper equals/hashCode |

One can uniquely encode `id=((mask*R)+row)*C+col` to use a `BitSet` or 1D array when the product `R*C*2^k` does not overflow and is allocatable. Remember to keep encoding/decoding order consistent.

## 5. Visited checking in BFS

When **every edge has cost 1**, BFS traverses by increasing distance layers. The start state is at layer 0, states reached in one step are at layer 1, etc.

**Mark visited immediately when enqueuing the state.**

~~~text
queue.add(start)
visited.add(start)
distance[start] = 0

while queue is not empty:
    current = queue.removeFirst()
    if goal(current): return distance[current]

    for next in nextStates(current):
        if visited.add(next):
            distance[next] = distance[current] + 1
            parent[next] = current
            queue.addLast(next)
~~~

Because FIFO processes layer d before layer d+1, **the first discovery** of a state already has the shortest path by step count. If another path to the same state appears later, it cannot be shorter. Thus blocking duplicate enqueues is both correct and memory-saving.

If marking only on dequeue, multiple parents can enqueue the same state before it is popped; it can still be implemented correctly with careful duplicate checks, but it easily wastes work. Overwriting the parent of an already visited state with a longer path can corrupt the path witness.

**Parent must be stored by full state**, not just by grid cell. The same cell with a different mask has a different path and predecessor state.

### Distinguishing BFS, DFS, and Dijkstra

- **DFS** is suitable for finding any solution or testing reachability, without guaranteeing fewest steps. For reachability traversal, a global visited prevents cycles.
- **BFS** is suitable for fewest steps when every edge costs 1; visited-on-enqueue locks in the first discovery.
- **0–1 BFS** uses a deque and `dist[state]` when edges cost 0 or 1; it must relax when a better distance is found.
- **Dijkstra** for non-negative costs: stores `dist[state]`, uses a priority queue, and updates if a better distance is found before settling; **do not** use Boolean visited-on-enqueue like unit-step BFS.
- **Bellman–Ford** when negative edges exist, requiring negative-cycle handling and multiple relaxation passes.
- **A\*** uses an appropriate heuristic, `gScore`, and reopen/finalize rules consistent with the heuristic's properties.

If the problem asks to **enumerate all simple paths**, a global visited would exclude many valid solutions passing through the same vertex. In that case, use backtracking with the set of vertices on the **current path** and unmark on backtrack, not the single-solution BFS pattern.

## 6. Canonicalization and dominance

**Canonicalization** avoids duplicate states:
- Unordered set of keys → bitmask.
- Two genuinely **indistinguishable** agents → sometimes sort positions to merge (x,y) and (y,x).
- Traps with exact period L → can store `time mod L` instead of absolute time.

**Canonicalize only when you prove the future is unchanged.** If two agents have different roles, sorting positions can merge erroneously. If there is a deadline, storing only the time phase can lose completion conditions.

**Dominance** is an advanced optimization distinct from equality. In a maze with **non-consumable** keys, a state at the same cell with a **superset of keys** can be stronger, but to discard a state with fewer keys you must also ensure it was reached at a distance **no smaller than** the state with more keys. For example, holding {a,b} after 10 steps does not automatically beat holding {a} after 4 steps. This lesson's code uses only full equality, not dominance.

## 7. Example walk from S to T

Maze:

~~~text
#########
#S..A..T#
#.#.###.#
#a..#...#
#########
~~~

With direction search order **D, U, R, L**, a shortest path is:

~~~text
DDUURRRRRR
~~~

| Step | Position | Mask | Event |
| ---: | --- | ---: | --- |
| 0 | (1,1) | 0 | At S, no key a yet |
| 1 | (2,1) | 0 | Move down |
| 2 | (3,1) | 1 | Pick up a |
| 3 | (2,1) | 1 | Move up with a |
| 4 | (1,1) | 1 | Back at S, but **different state** |
| 5 | (1,2) | 1 | Move right |
| 6 | (1,3) | 1 | Move right |
| 7 | (1,4) | 1 | Pass door A |
| 8 | (1,5) | 1 | Move right |
| 9 | (1,6) | 1 | Move right |
| 10 | (1,7) | 1 | Reach T |

Another path with the same step count may exist; BFS with a deterministic direction order returns one specific solution. **The number of steps does not equal the number of distinct cells** because a cell can be revisited with different resources.

Two-key maze:

~~~text
############
#S.a.A.b.BT#
############
~~~

Key a then door A, key b then door B. Mask progresses 0→1→3. Shortest path is **9 steps** moving right: `RRRRRRRRR`.

Maze with door A but **without a**:

~~~text
#######
#S.A.T#
#######
~~~

Cannot pass through A, so the result is **−1**.

## 8. Java 17: BFS with record State

The program runs standalone without external libraries outside the JDK:
- `State(row,col,keyMask)` is immutable, automatically having equals/hashCode.
- `Grid` validates a rectangular grid, exactly one S and T, valid symbols; assigns bits to present keys.
- Correct BFS stores `HashSet<State>`, marking on enqueue; `HashMap<State,Previous>` stores parent and direction.
- `wrongCellOnly()` is **intentionally written wrong** for comparison.
- `oracle()` uses Dijkstra with linear scan on a **numerically encoded state graph**, checking transitions directly without calling `Grid.move`.
- `verifyTinyGrids()` enumerates 17,680 small grids to cross-check results.

~~~java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class StateIdentityVisitedDemo {
    static final int[] DR = {1, -1, 0, 0};
    static final int[] DC = {0, 0, 1, -1};
    static final char[] DIRECTIONS = {'D', 'U', 'R', 'L'};

    record State(int row, int col, int keyMask) {}
    record Previous(State from, char direction) {}
    record Item(State state, int distance) {}
    record Answer(int distance, String moves,
                  int discovered, int expanded) {}
    record Stats(int worlds, int reachable, int unreachable,
                 int wrongPositionOnly, int longest) {}

    static final class Grid {
        final String[] lines;
        final int h, w, sr, sc, tr, tc, keyCount;
        final int[] keyBit = new int[26];

        Grid(String... input) {
            if (input == null || input.length == 0
                    || input[0] == null || input[0].isEmpty())
                throw new IllegalArgumentException("Invalid grid");

            lines = Arrays.copyOf(input, input.length);
            h = lines.length;
            w = lines[0].length();
            Arrays.fill(keyBit, -1);
            boolean[] present = new boolean[26];
            int sRow = -1, sCol = -1, tRow = -1, tCol = -1;
            int sCount = 0, tCount = 0;

            for (int r = 0; r < h; r++) {
                if (lines[r] == null || lines[r].length() != w)
                    throw new IllegalArgumentException(
                            "Nonrectangular grid");
                for (int c = 0; c < w; c++) {
                    char ch = lines[r].charAt(c);
                    if (ch == 'S') {
                        sRow = r; sCol = c; sCount++;
                    } else if (ch == 'T') {
                        tRow = r; tCol = c; tCount++;
                    } else if (ch >= 'a' && ch <= 'z') {
                        present[ch - 'a'] = true;
                    } else if (ch != '#' && ch != '.'
                            && !(ch >= 'A' && ch <= 'Z')) {
                        throw new IllegalArgumentException(
                                "Invalid symbol");
                    }
                }
            }
            if (sCount != 1 || tCount != 1)
                throw new IllegalArgumentException(
                        "Exactly one S and T required");

            sr = sRow; sc = sCol; tr = tRow; tc = tCol;
            int count = 0;
            for (int i = 0; i < 26; i++)
                if (present[i]) keyBit[i] = count++;
            keyCount = count;
        }

        State start() {
            return new State(sr, sc, 0);
        }

        boolean goal(State s) {
            return s.row() == tr && s.col() == tc;
        }

        State move(State cur, int dir) {
            int r = cur.row() + DR[dir];
            int c = cur.col() + DC[dir];
            if (r < 0 || r >= h || c < 0 || c >= w)
                return null;
            char ch = lines[r].charAt(c);
            if (ch == '#') return null;

            int mask = cur.keyMask();
            if (ch >= 'A' && ch <= 'Z'
                    && ch != 'S' && ch != 'T') {
                int bit = keyBit[ch - 'A'];
                if (bit < 0 || (mask & (1 << bit)) == 0)
                    return null;
            }
            if (ch >= 'a' && ch <= 'z')
                mask |= 1 << keyBit[ch - 'a'];
            return new State(r, c, mask);
        }

        Answer solve() {
            State start = start();
            Set<State> seen = new HashSet<>();
            Map<State, Previous> parent = new HashMap<>();
            ArrayDeque<State> queue = new ArrayDeque<>();
            seen.add(start);
            queue.addLast(start);
            int expanded = 0;

            while (!queue.isEmpty()) {
                State u = queue.removeFirst();
                expanded++;
                if (goal(u)) {
                    StringBuilder rev = new StringBuilder();
                    State at = u;
                    while (!at.equals(start)) {
                        Previous p = parent.get(at);
                        if (p == null)
                            throw new IllegalStateException(
                                    "Broken parent chain");
                        rev.append(p.direction());
                        at = p.from();
                    }
                    String moves = rev.reverse().toString();
                    return new Answer(
                            moves.length(), moves,
                            seen.size(), expanded);
                }

                for (int d = 0; d < 4; d++) {
                    State v = move(u, d);
                    if (v != null && seen.add(v)) {
                        parent.put(v,
                                new Previous(u, DIRECTIONS[d]));
                        queue.addLast(v);
                    }
                }
            }
            return new Answer(-1, "",
                    seen.size(), expanded);
        }

        // INTENTIONALLY WRONG: visited by row,col only.
        int wrongCellOnly() {
            boolean[][] seen = new boolean[h][w];
            ArrayDeque<Item> queue = new ArrayDeque<>();
            seen[sr][sc] = true;
            queue.addLast(new Item(start(), 0));

            while (!queue.isEmpty()) {
                Item x = queue.removeFirst();
                if (goal(x.state())) return x.distance();
                for (int d = 0; d < 4; d++) {
                    State v = move(x.state(), d);
                    if (v == null || seen[v.row()][v.col()])
                        continue;
                    seen[v.row()][v.col()] = true;
                    queue.addLast(
                            new Item(v, x.distance() + 1));
                }
            }
            return -1;
        }

        boolean validMoves(Answer a) {
            if (a.distance() == -1)
                return a.moves().isEmpty();
            if (a.distance() != a.moves().length())
                return false;
            State cur = start();
            for (int i = 0; i < a.moves().length(); i++) {
                int d = -1;
                for (int j = 0; j < 4; j++)
                    if (DIRECTIONS[j] == a.moves().charAt(i))
                        d = j;
                if (d < 0) return false;
                cur = move(cur, d);
                if (cur == null) return false;
            }
            return goal(cur);
        }

        // Dijkstra oracle without using solve()/move().
        // Only for small grids with <=4 key types.
        int oracle() {
            if (keyCount > 4)
                throw new IllegalArgumentException(
                        "Oracle too many keys");
            int stride = h * w;
            int count = stride * (1 << keyCount);
            int INF = 1_000_000;
            int[] dist = new int[count];
            boolean[] used = new boolean[count];
            Arrays.fill(dist, INF);
            dist[sr * w + sc] = 0;

            for (int round = 0; round < count; round++) {
                int u = -1;
                for (int i = 0; i < count; i++)
                    if (!used[i]
                            && (u < 0 || dist[i] < dist[u]))
                        u = i;
                if (u < 0 || dist[u] == INF) break;

                int mask = u / stride;
                int pos = u % stride;
                int row = pos / w, col = pos % w;
                if (row == tr && col == tc) return dist[u];
                used[u] = true;

                for (int d = 0; d < 4; d++) {
                    int nr = row + DR[d], nc = col + DC[d];
                    if (nr < 0 || nr >= h || nc < 0 || nc >= w)
                        continue;
                    char ch = lines[nr].charAt(nc);
                    if (ch == '#') continue;
                    int newMask = mask;
                    if (ch >= 'A' && ch <= 'Z'
                            && ch != 'S' && ch != 'T') {
                        int bit = keyBit[ch - 'A'];
                        if (bit < 0
                                || (mask & (1 << bit)) == 0)
                            continue;
                    }
                    if (ch >= 'a' && ch <= 'z')
                        newMask |= 1 << keyBit[ch - 'a'];

                    int v = newMask * stride + nr * w + nc;
                    if (dist[v] > dist[u] + 1)
                        dist[v] = dist[u] + 1;
                }
            }
            return -1;
        }
    }

    static final class Counter {
        int worlds, reachable, unreachable;
        int wrong, longest;
    }

    static void enumerate(
            int h, int w, char[] alphabet, Counter c) {
        int total = 1;
        for (int i = 0; i < h * w - 2; i++)
            total *= alphabet.length;

        for (int code = 0; code < total; code++) {
            char[] cells = new char[h * w];
            Arrays.fill(cells, '.');
            cells[0] = 'S';
            cells[cells.length - 1] = 'T';
            int number = code;

            for (int i = 1; i < cells.length - 1; i++) {
                cells[i] = alphabet[number % alphabet.length];
                number /= alphabet.length;
            }
            String[] rows = new String[h];
            for (int r = 0; r < h; r++)
                rows[r] = new String(cells, r * w, w);

            Grid g = new Grid(rows);
            Answer actual = g.solve();
            int expected = g.oracle();
            if (actual.distance() != expected
                    || !g.validMoves(actual))
                throw new AssertionError(
                        "Mismatch " + Arrays.toString(rows));

            int wrong = g.wrongCellOnly();
            c.worlds++;
            if (actual.distance() >= 0) {
                c.reachable++;
                c.longest = Math.max(
                        c.longest, actual.distance());
            } else {
                c.unreachable++;
            }
            if (wrong != actual.distance()) c.wrong++;
        }
    }

    static Stats verifyTinyGrids() {
        Counter c = new Counter();
        enumerate(2, 3,
                new char[]{'.', '#', 'a', 'A', 'b', 'B'}, c);
        enumerate(3, 3,
                new char[]{'.', '#', 'a', 'A'}, c);

        if (c.worlds != 17680 || c.reachable != 10366
                || c.unreachable != 7314 || c.wrong != 333
                || c.longest != 8)
            throw new AssertionError("Unexpected counts");

        return new Stats(c.worlds, c.reachable,
                c.unreachable, c.wrong, c.longest);
    }

    public static void main(String[] args) {
        Grid maze = new Grid(
                "#########",
                "#S..A..T#",
                "#.#.###.#",
                "#a..#...#",
                "#########");
        Answer m = maze.solve();
        System.out.println("mazeSteps=" + m.distance());
        System.out.println("mazeMoves=" + m.moves());
        System.out.println("mazeVisitedStates=" + m.discovered());
        System.out.println("mazeExpandedStates=" + m.expanded());
        System.out.println("mazeValidPath=" + maze.validMoves(m));
        System.out.println("wrongCellOnlyMaze="
                + maze.wrongCellOnly());

        State before = new State(1, 1, 0);
        State after = new State(1, 1, 1);
        System.out.println("sameCellDifferentState="
                + !before.equals(after));
        System.out.println("equalRecordKeys="
                + new State(1, 1, 1).equals(after));

        Answer simple = new Grid(
                "#######", "#S..T.#", "#######").solve();
        System.out.println("simpleSteps=" + simple.distance()
                + " moves=" + simple.moves());

        Answer twoKeys = new Grid(
                "############", "#S.a.A.b.BT#",
                "############").solve();
        System.out.println("twoKeysSteps=" + twoKeys.distance()
                + " moves=" + twoKeys.moves());

        System.out.println("lockedWithoutKey="
                + new Grid("#######", "#S.A.T#",
                           "#######").solve().distance());
        System.out.println("wallBlocked="
                + new Grid("#####", "#S#T#",
                           "#####").solve().distance());

        try {
            new Grid("S..", "..T#");
            throw new AssertionError("Bad grid accepted");
        } catch (IllegalArgumentException ex) {
            System.out.println("badGridRejected="
                    + ex.getMessage());
        }

        Stats s = verifyTinyGrids();
        System.out.println("testedGrids=" + s.worlds());
        System.out.println("reachableGrids=" + s.reachable());
        System.out.println("unreachableGrids=" + s.unreachable());
        System.out.println("positionOnlyWrong="
                + s.wrongPositionOnly());
        System.out.println("maxShortestDistance="
                + s.longest());
    }
}
~~~

Save to **StateIdentityVisitedDemo.java** and run with **JDK 17 or later**:

~~~bash
javac StateIdentityVisitedDemo.java
java StateIdentityVisitedDemo
~~~

**Expected output:**

~~~text
mazeSteps=10
mazeMoves=DDUURRRRRR
mazeVisitedStates=19
mazeExpandedStates=19
mazeValidPath=true
wrongCellOnlyMaze=-1
sameCellDifferentState=true
equalRecordKeys=true
simpleSteps=3 moves=RRR
twoKeysSteps=9 moves=RRRRRRRRR
lockedWithoutKey=-1
wallBlocked=-1
badGridRejected=Nonrectangular grid
testedGrids=17680
reachableGrids=10366
unreachableGrids=7314
positionOnlyWrong=333
maxShortestDistance=8
~~~

The first four lines show that BFS finds a 10-step path, with 19 **full states** added to visited. `sameCellDifferentState=true` demonstrates that the same coordinate with different masks is distinguished; `wrongCellOnlyMaze=-1` is the counterexample for the faulty implementation.

## 9. Independent verification of 17,680 grids

The program enumerates:
- **2×3**: S first, T last, the remaining four cells each having 6 choices `. # a A b B`, totaling `6^4=1,296`.
- **3×3**: S first, T last, the remaining seven cells having 4 choices `. # a A`, totaling `4^7=16,384`.

For each grid, the correct BFS is compared against **explicit Dijkstra on state ids**. The direction sequence is replayed using the transition rules to verify it never passes through walls or locked doors. The buggy coordinate-only BFS is also run to count how many grids produce a wrong answer.

| Result | Count |
| --- | ---: |
| Total grids | 17,680 |
| Reachable T grids | 10,366 |
| Unreachable grids | 7,314 |
| Grids where cell-only visited returns wrong | **333** |
| Largest shortest distance in the set | 8 |

A minimal counterexample:

~~~text
SA.
a#T
~~~

Full-state BFS finds a **5-step** path by picking up a and returning up to open A. Coordinate-only visited reports **unreachable**. This is a **state representation** bug, not a FIFO or traversal-order bug.

The O(N²) Dijkstra oracle is only suitable for **small grids** and is not the algorithm used in production. Finite cross-checking is useful for catching bugs, though it does not replace the BFS correctness proof.

## 10. Correctness proof

**State sufficiency.** Given `(row,col,keyMask)`, the static grid and rules determine all valid adjacent moves, which doors can open, whether picking up a key changes the mask, and whether T is reached. Two histories with identical values for all three fields share the same future and can be safely merged. Storing only `(row,col)` is insufficient because door-opening permissions differ.

**BFS locks in distance on first discovery.** Suppose state v is first generated from u at layer d. There is a path of length d+1 to v. If a shorter path existed, the state immediately preceding v on that path would lie in a layer smaller than d and would have been processed by BFS before u, contradicting first discovery. Hence marking on enqueue never drops a shorter path.

**Completion or no-path conclusion.** The number of state keys is finite (at most `RC·2^k`) and each key is enqueued at most once. BFS either reaches T in increasing layer order, yielding the fewest steps, or empties the queue with no valid path.

**Correct path reconstruction.** When generating a new state, parent and direction record the valid move from the previous state. Every parent lies in a layer one unit smaller, so the parent chain has no cycles. Reversing the directions yields a source-to-target path of exact BFS length; `validMoves` empirically verifies every step.

## 11. Complexity and limits

For an R×C grid with k key types, the maximum number of states is:

\[
N=R\cdot C\cdot2^k.
\]

Each state has at most 4 moves. Assuming O(1) average hashing:
- Grid preprocessing: **O(RC)**.
- Worst-case BFS time: **O(RC·2^k)**.
- visited/parent/queue memory: **O(RC·2^k)**.
- Final path reconstruction: O(L) where L is the returned path length.

When k=0, the bound reduces to O(RC). As k grows, the state count can grow exponentially. HashSet stores only discovered states, yet it can still approach the upper bound and incur significant overhead. When k is small and the state domain is dense, a BitSet or ID-encoded visited array usually saves memory.

If the state is an entire board String of length M, each state creation/hashing/copy can cost O(M), so representation size must be factored into the cost; do not assume every state key hashes in O(1).

## 12. Exercises with answers

**Exercise 1.** A robot has a facing direction, can only move forward along its current heading, and turning costs a step. Is storing `(r,c)` sufficient?

*Answer:* No; `(r,c,direction)` is required.

**Exercise 2.** Are two states at the same cell (2,3) with mask 1 (a) and mask 3 (a,b) equal?

*Answer:* No; the ability to pass through door B may differ.

**Exercise 3.** Mask 5 (binary 101), with bits a=0, b=1, c=2, holds which keys?

*Answer:* a and c, not b.

**Exercise 4.** Mask 1 picks up b at bit 1; what does it become?

*Answer:* `1 OR (1<<1)=3`.

**Exercise 5.** Do two separately created Java arrays `new int[]{1,2}` compare equal by content with `equals`?

*Answer:* No; array equals checks reference equality.

**Exercise 6.** Why can unit-cost BFS mark visited immediately on enqueue?

*Answer:* First discovery via FIFO is already optimal in step count.

**Exercise 7.** When edges have different costs, can visited-on-enqueue be used to find the lowest cost?

*Answer:* Not in general; one must use dist and a relaxation algorithm such as Dijkstra for non-negative weights.

**Exercise 8.** There is a door A without key a; can one pass through A?

*Answer:* No, under this problem's rules.

**Exercise 9.** Are picking up a then b versus b then a two different states when keys are not consumed?

*Answer:* No, same key set and same mask.

**Exercise 10.** Why is cell S appearing at step 0 and step 4 not merged?

*Answer:* Before picking up the key it has mask 0; after picking it up it has mask 1.

**Exercise 11.** On a 10×20 grid with 4 key types, what is the maximum state bound?

*Answer:* `10×20×2^4=3,200`.

**Exercise 12.** Can two robots with different tasks be canonicalized by sorting their positions?

*Answer:* No, if swapping labels alters allowed operations or goal conditions.

**Exercise 13.** Should DFS enumerating all simple paths use a global visited set?

*Answer:* No; it needs the set on the current path and backtracking.

**Exercise 14.** When can a trap with exact period 2 store `time mod 2`?

*Answer:* When the future depends only on parity, with no deadline depending on absolute time.

**Exercise 15.** At the same cell, one arrival has a,b after 10 steps and another has only a after 4 steps. Can we discard the fewer-keys state as dominated by the more-keys state?

*Answer:* Not automatically. Distance must also be considered; the more-keys state arriving later may not be better.

## 13. Checklist and common mistakes

1. Define **all information determining the future**; do not assume position is the full state.
2. Use **immutable** keys with consistent equals/hashCode; watch out for arrays, Strings, and mutable objects.
3. Canonicalize only after proving two configurations are equivalent.
4. Compute state-count bounds, especially the `2^k` factor.
5. Generate steps in order: check walls/doors → update mask → create state → check visited.
6. Use BFS only with uniform weights when fewest steps are desired.
7. Mark visited **on enqueue**, recording parent only on first discovery.
8. Reconstruct the path by **full** state; replay the witness to verify.
9. Test doors without keys, multiple key types, revisiting cells with new masks, invalid grids, and unreachable targets.
10. Cross-check against an independent oracle on small graphs rather than relying on a single example.

Common real-world mistakes: merging states at the same cell with different resources; using an array as a HashSet key; mutating a key after insertion; comparing Strings with `==`; using ambiguous tuple string delimiters; forgetting to update the mask when picking up a key; wrong bitmask check condition for doors; using BFS-style visited-on-enqueue for Dijkstra; overwriting an old state's parent; confusing single-solution DFS with all-paths DFS; and underestimating memory overhead.

## Key takeaways

- **State identity determines search correctness.** A state must contain enough data to describe the future.
- In a maze with keys, use `(row,col,keyMask)`; cell-only visited is incomplete and can return wrong answers.
- A record with primitive fields is a convenient HashSet/HashMap key in Java 17; a record containing an array still requires custom content equality.
- Unit-cost BFS: mark visited **on enqueue**; first discovery already yields the shortest distance.
- Weighted problems or solution-enumeration tasks require different visited rules.
- Testing 17,680 small grids uncovered 333 cases where position-only visited fails: **before optimizing the traversal algorithm, model the state graph accurately**.
