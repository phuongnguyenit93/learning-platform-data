# Breadth-First Search When All Steps Have Equal Cost

## 1. Scenario and goal

In a **state-space search** problem, each valid configuration is treated as a state. We are allowed to perform operations to transition from the current state to a next state and need to reach the goal in the **fewest operations**.

For example: from an integer `x`, one of three operations is allowed:

```text
x -> x - 1
x -> x + 1
x -> 2*x
```

Only numbers in `[0,20]` are accepted, and two states `6,8` are forbidden. From `3` to `11`, a shortest solution is:

```text
3 -> 4 -> 5 -> 10 -> 11
     +1   +1   *2   +1

Number of operations: 4.
```

When **every valid operation costs one unit**, the problem becomes finding a **path with the fewest edges in an unweighted graph**. The appropriate algorithm is **BFS — Breadth-First Search**.

BFS does not brute-force all sequences of operations and compare results. It explores states by **distance layers**: 0 steps, 1 step, 2 steps, ... Therefore, the first time the goal state is discovered, it has the smallest number of steps.

Lesson objectives: understand how to build an implicit state graph, prove BFS optimality when steps have uniform cost, handle FIFO queues, visited tracking, parents, forbidden states, and cycles, distinguish single-source from multi-source BFS, apply BFS on grids, and know when to switch to 0–1 BFS or Dijkstra. A standalone Java 17+ program will provide concrete output and cross-testing using the Floyd–Warshall algorithm.

## 2. Modeling as a state graph

Let `S` be the set of valid states. Each state `u\in S` is treated as a vertex. If from `u` **one allowed operation** can reach `v`, we place a directed edge:

\[
u\longrightarrow v.
\]

A sequence of operations corresponds to a path:

\[
s=x_0\to x_1\to\cdots\to x_k=t,
\]

having exactly `k` edges, i.e., `k` steps.

### 2.1. Edges can be directed

If the problem allows `x\to2x`, do not automatically assume `2x\to x` by division is a valid operation. There might be a `-1` operation allowing return from some states, but reversibility must be checked **rule by rule**.

For example, with only the single rule `x\to2x`:

```text
2 -> 4 -> 8
```

There is a path from `2` to `8`, but not necessarily from `8` back to `2`. When writing the neighbor-generation function, emit only edges that the problem actually permits.

### 2.2. How fewest steps differs from lowest cost

If every step has a fixed cost `c>0`, then a path of `k` steps has total cost:

\[
Cost(P)=c\,k.
\]

Because `c>0`:

\[
k_1<k_2\iff ck_1<ck_2.
\]

Thus the fewest-step path is also the path with **minimum total cost**. With `c=1`, the cost answer is simply the BFS distance.

However:

- If `c=0`, every finite path has total cost `0`; BFS still returns a fewest-step path, which is also a minimum-cost solution, but there is no strict equivalence between step-count ordering and cost ordering.
- If `c<0`, a path with more steps can have a lower cost; looping around a negative cycle can decrease cost without bound if repeated walks are allowed. **Do not use BFS to minimize negative total cost merely because all edges have equal weight.**
- If operation costs differ, FIFO BFS only optimizes **step count**, not total weight.

**Condition for using BFS in this topic:** the problem asks for **fewest steps**, or asks to minimize cost and **all steps have the same positive cost**.

## 3. Explicit graphs and implicit graphs

In an explicit graph, we can read a prebuilt adjacency list `adj[u]` and run BFS. In an **implicit state graph**, the problem only provides a neighbor-generation function:

```text
nextStates(u):
    return all states v reachable from u in exactly 1 operation
```

For example, on domain `0..20`:

```text
nextStates(5) in terms of values:
    4  (subtract 1)
    6  (add 1)
    10 (multiply by 2)
```

If `6` is forbidden, candidate `6` is filtered out before entering the queue.

There is no need to build the entire graph upfront. When popping `u` from the queue, the program generates `u`'s neighbors. This is useful when the state set is huge while the number of actually reachable states is small.

### 3.1. State model must contain enough information

In a maze with keys, `(row,col)` may not be enough:

- Reaching `(r,c)` without the key: cannot open the door.
- Reaching the same `(r,c)` with the key: can pass through the door.

One must use:

\[
state=(r,c,hasKey)
\]

or `(r,c,keyMask)` if there are multiple keys.

Similarly, a state may need to contain remaining energy, special-move quota, facing direction, or a bitmask of completed tasks. **Two states may be merged only if their transition capabilities and goal conditions are equivalent under the problem rules.**

### 3.2. Domain bounds are part of the problem

With integer transformations, multiplying by `2` can produce infinitely many states if unbounded. Either a finite domain is given by the problem, or one must prove a bound guaranteed to contain all optimal solutions.

Do not arbitrarily set `MAX=1000` and conclude there is no solution when BFS fails to find the goal: a shortest solution might need to go past the goal and come back.

In the Java example, the domain `0..MAX` **is specified directly in the illustrative problem**, and `MAX\le1\,000\,000` is the program's allocation limit, not a theorem that every number-transformation problem can be capped at this value.

## 4. BFS with a FIFO queue

BFS uses a **First In, First Out (FIFO)** queue. We store:

- `distance[u]`: minimum number of steps from source to `u` if discovered; `-1` if not yet discovered.
- `parent[u]`: predecessor state of `u` on a shortest path, used when tracing back.
- `queue`: states discovered and waiting to have their neighbors expanded.

`distance[u]!=-1` can replace a separate `visited` array.

Pseudocode:

```text
distance[*] = -1
parent[*] = -1
distance[start] = 0
queue.push_back(start)

while queue not empty:
    u = queue.pop_front()

    if u == goal:
        return distance[u], reverse(parent chain from goal)

    for each v in nextStates(u):
        if v invalid or forbidden:
            continue
        if distance[v] != -1:
            continue

        distance[v] = distance[u] + 1
        parent[v] = u
        queue.push_back(v)

return UNREACHABLE
```

**Most important rule:** mark a state as discovered **immediately on enqueue**.

### 4.1. Why not wait until dequeue to mark visited?

Suppose both `a` and `b` lead to `c`. If `c` is not marked when added to the queue, both `a` and `b` can enqueue `c`, causing duplicates. In graphs with many edges and cycles, the number of duplicates can become huge. If `parent[c]` is also overwritten, the traced path can become inconsistent.

Setting `distance[c]` upon first discovery blocks all subsequent enqueues.

### 4.2. Cycles and duplicate transformations

With `x\to2x`, state `0` generates `0` again. Operations `+1` and `-1` form 2-edge cycles such as `4\to5\to4`. Different operations can also yield the same value, e.g., `1+1=2` and `1\times2=2`.

Without visited tracking, BFS could loop forever or process many duplicates. With `distance[u]!=-1`, a state is enqueued at most once regardless of how many operations lead to it.

### 4.3. How to stop early?

If only **one fixed goal** is needed, you can stop when:

1. **Popping the goal from the queue**, or
2. **Enqueuing the goal for the first time**, after setting `distance` and `parent`.

Both yield the minimum distance. The Java program uses approach 1 because its invariant is easy to see.

If **all distances** or **counting all shortest paths** is required, do not stop upon first discovering a goal: other paths with the same step count may not have been examined yet.

## 5. Proving BFS optimality in step count

Let `d^*(v)` be the fewest edges on any path from `s` to `v`, or `\infty` if no path exists.

### 5.1. Layer-order traversal invariant

BFS dequeues states in **non-decreasing order of `distance`**.

- Initially the queue contains only `s` at layer `0`.
- When popping vertex `u` at layer `k`, every newly discovered vertex from it is assigned layer `k+1` and appended to the **back of the queue**.
- Vertices already placed earlier have layer at most `k+1`.

Thus no vertex at layer `k+2` can be dequeued before all necessary vertices at lower layers are processed.

### 5.2. First discovery has the exact distance

Suppose `v` is discovered from `u` with `distance[v]=k`, yet there actually exists a path `s\to v` of only `j<k` steps.

Let `p` be the vertex immediately preceding `v` on the shorter path. Then `p` is at layer at most `j-1<k-1`. By the layer invariant, BFS must have already processed `p` and discovered `v` before discovering `v` from `u` at layer `k`. Contradiction.

Therefore:

\[
\boxed{distance[v]=d^*(v)}
\]

as soon as `v` is first discovered.

### 5.3. Parents construct a valid solution

Whenever `parent[v]=u` is set, we have `distance[v]=distance[u]+1`. Tracing parents back from the goal decreases distance by exactly `1` per edge; after `distance[goal]` steps it reaches the source, so no cycle can exist in the parent chain.

Reversing the parent chain yields a **valid** path with the exact step count reported by BFS. Thus the algorithm both finds the optimal step count and provides a verifiable **witness**.

### 5.4. Forbidden states do not break the proof

Remove forbidden states from the state graph along with all edges entering/leaving them. BFS runs on the remaining graph, so the layer-based proof still holds. If the source or goal is in the forbidden set, by the problem contract **no valid path exists**.

## 6. Detailed trace of the number-transformation problem

Domain:

\[
S=\{0,1,\ldots,20\}.
\]

Operations in generation order `x-1`, `x+1`, `2x`. Forbidden `6,8`, source `3`, goal `11`.

| Layer | Newly discovered states |
|---:|---|
| 0 | `3` |
| 1 | `2,4` (skip `6` as forbidden) |
| 2 | `1,5` (skip `8` as forbidden) |
| 3 | `0,10` |
| 4 | `9,11,20` |

When processing `10` at layer `3`, BFS discovers `11` at layer `4`.

Parent chain:

```text
parent[11] = 10
parent[10] = 5
parent[5]  = 4
parent[4]  = 3
parent[3]  = -1
```

Reversing `11,10,5,4,3`:

\[
\boxed{3\to4\to5\to10\to11,\quad 4\text{ steps}.}
\]

It does not take `3\to6` just because doubling "moves fast": `6` is forbidden.

### 6.1. Goal equals source

With `start=goal=7` and `7` not forbidden:

```text
steps = 0
path = [7]
```

No operations need to be performed; the state path has one vertex and **zero edges**.

### 6.2. Unreachable

With domain `0..6`, source `0`, goal `6`, forbidden `1`:

- `0-1=-1` is outside the domain.
- `0+1=1` is forbidden.
- `0\times2=0` is a self-loop, and `0` is already visited.

BFS discovers no new states and returns:

```text
steps = -1
path = []
```

`-1` means **no path**, not an actual negative step count.

### 6.3. Avoiding overflow when generating neighbors

Do not always compute `2*x` as an `int` and check `\le MAX` afterward; the multiplication can overflow before the comparison.

Check beforehand:

```java
int twice = x <= max / 2 ? 2 * x : -1;
```

On a non-negative domain, the computed branch guarantees `2*x\le max`. Similarly, compute `x+1` only when `x<max`.

## 7. BFS on a maze when each step costs 1

A robot moves on a grid and may only step **up, down, left, right** one cell at a time, never through walls `#`. Cells `S` and `T` are passable.

```text
S..#..
.#.#..
.#...T
...##.
......
```

A shortest path:

```text
(0,0) -> (0,1) -> (0,2) -> (1,2)
      -> (2,2) -> (2,3) -> (2,4) -> (2,5)

7 steps.
```

Coordinates are 0-based. Any two consecutive cells must satisfy:

\[
|r_1-r_2|+|c_1-c_2|=1.
\]

### 7.1. Generating exactly four neighbors

```text
dr = [-1, 1, 0, 0]
dc = [ 0, 0,-1, 1]

for dir in 0..3:
    nr = row + dr[dir]
    nc = col + dc[dir]

    if outside grid: skip
    if grid[nr][nc] == '#': skip
    if visited: skip

    distance[nr][nc] = distance[row][col] + 1
    parent[nr][nc] = (row,col)
    enqueue(nr,nc)
```

Do not add diagonal moves on your own. If the problem allows 8 directions where **every direction costs 1**, you can change the direction vectors and still use BFS. If diagonal moves cost `\sqrt2` and orthogonal moves cost `1`, steps are no longer uniform cost, so BFS does not optimize total length.

### 7.2. Encoding a cell into a single ID

For a `height\times width` grid:

\[
id=row\cdot width+col,
\]

\[
row=id/width,\quad col=id\bmod width.
\]

This lets us use 1D arrays `distance[id]`, `parent[id]`, `queue[]`. When `height\cdot width` is large, check that the product does not overflow the index type.

### 7.3. When no path exists

Single-row example:

```text
S#T
```

BFS cannot cross the wall between source and target and returns `steps=-1, path=[]`.

## 8. Multi-source BFS: multiple sources all at layer 0

Suppose we have a set of sources:

\[
S_0=\{s_1,s_2,\ldots,s_k\}.
\]

We want the minimum number of steps **from any source** to state `v`:

\[
\boxed{distance[v]=\min_{s\in S_0}d^*(s,v).}
\]

Instead of running BFS `k` times, initialize **all valid sources at layer 0** and run a single shared BFS.

```text
distance[*] = -1
queue = empty

for each source:
    if source is valid, not forbidden, and not visited:
        distance[source] = 0
        enqueue(source)

while queue not empty:
    u = dequeue()
    for each legal v in nextStates(u):
        if distance[v] == -1:
            distance[v] = distance[u] + 1
            enqueue(v)
```

Duplicate sources need to be added to the queue only **once**. Forbidden sources are skipped per the Java example's contract; if all sources are forbidden or the sources array is empty, all distances are `-1`.

### 8.1. Multi-source example — noting the doubling shortcut

On domain `0..20`, forbidden `6,8`, choosing sources `0` and `13`:

- `distance[0]=0` and `distance[13]=0`.
- `distance[11]=2` via `13\to12\to11`.
- `distance[5]=4` via `0\to1\to2\to4\to5`; **`2\to4` is a doubling step**, so this path is shorter than the 5-step +1 sequence.
- `distance[6]=-1` because state `6` is forbidden.

When testing, **all transformation operations**, including doubling, must be used to calculate the true step count. One cannot look only at arithmetic distance `|u-v|`.

### 8.2. Directed multi-source is not the same as distance back to a source

If an edge only goes `A\to B`, BFS from `A` gives `dist[B]=1`, yet `B` might not reach `A`.

Multi-source BFS from sources computes **distances from sources to v**, which does not automatically give distances **from v to the nearest source**. When the problem asks for the reverse direction, you must build **predecessor relations** or reverse the edge directions appropriately.

### 8.3. Multiple sources with different starting times

If each source has a different initial delay or startup cost, you cannot default them all to layer `0`. In that case, initial weights must be modeled, typically requiring Dijkstra or a suitable state transformation.

## 9. Path reconstruction and handling multiple optimal solutions

When discovering state `v` from `u`:

```text
distance[v] = distance[u] + 1
parent[v] = u
```

After reaching the goal, follow parents back to the source and reverse the sequence.

If the problem asks to print **operation names** instead of the state sequence, you can also store `parentMove[v]`, e.g., `MOVE_PLUS_ONE` or `MOVE_DOUBLE`. This matters when two different operations lead to the same state.

### 9.1. Shortest paths need not be unique

If multiple paths have the same minimum step count, BFS returns one path depending on neighbor order. Changing state generation order can change the parent chain, **without changing the optimal step count**.

To select the lexicographically smallest path, ordering/comparison rules meeting the problem's criteria are required. One must not assume arbitrary FIFO always produces the lexicographically smallest path.

### 9.2. Counting shortest paths

One can add `ways[v]`:

```text
ways[start] = 1

for each transition u -> v:
    if distance[v] == -1:
        distance[v] = distance[u] + 1
        ways[v] = ways[u]
        enqueue(v)
    else if distance[v] == distance[u] + 1:
        ways[v] += ways[u]
```

If results are requested modulo `10^9+7`, apply the modulo at every addition.

**Clarify what counts as a path:** if two different operations lead from the same `u` to `v`, are we counting **operation sequences** or only **state sequences**? If counting operation sequences, parallel edges create two ways; if counting state sequences, avoid double-counting by operation.

When counting all shortest paths to a goal, do not stop upon first encountering the goal, because other vertices in the previous layer may still create additional shortest paths.

## 10. Choosing data structures for states

### 10.1. Small, contiguously numbered state domains

When states are `0..MAX`, use arrays:

```java
int[] distance = new int[MAX + 1];
int[] parent = new int[MAX + 1];
Arrays.fill(distance, -1);
Arrays.fill(parent, -1);
```

`distance[u]` holds both the step count and visited status. Since each state is enqueued at most once, an `int[] queue` of size `MAX+1` also suffices. Two pointers `head,tail` manage the FIFO queue without allocating an Integer object on every push.

### 10.2. Complex or sparse states

If states are strings, records, or very large numbers with a sparse reachable set:

```java
Queue<State> queue = new ArrayDeque<>();
Map<State, Integer> distance = new HashMap<>();
Map<State, State> parent = new HashMap<>();
```

State keys must have **consistent equals/hashCode**. Java `record` often helps represent immutable states.

Do not use `==` between two separate objects to decide whether they represent the same logical configuration. Also avoid using a mutable key and mutating its fields after inserting it into HashMap/HashSet.

### 10.3. Using BFS on a product state space

If a maze has `K` keys, a state can be `(row,col,mask)`. The potential number of states is up to `H\cdot W\cdot2^K`, not merely `HW`.

BFS remains valid in principle if each state transition costs one step, but **time and memory complexity** must be recomputed in terms of that product space size. If that size exceeds allocation capacity, optimize the representation or choose another technique rather than ignoring the `2^K` factor.

## 11. When FIFO BFS must not be used

| Problem type | Usually suitable technique | Reason |
|---|---|---|
| Every step costs `1` or the same positive constant | **BFS** | Fewer steps ↔ lower cost |
| Edges have cost `0` or `1` | **0–1 BFS** | Deque puts `0`-edges at front, `1`-edges at back |
| Varying non-negative weights | **Dijkstra** | Selects by lowest total cost |
| Negative weights without relevant negative cycles | **Bellman–Ford** or specialized method | BFS ignores total cost; Dijkstra is generally invalid |
| DAG with negative-cost edges | DP in **topological order** | Acyclic, computes shortest paths in topological order |
| Equal step costs but states have masks/keys | **BFS on augmented state** | Still an unweighted graph |
| Searching from both ends with known inverse transitions | **Bidirectional BFS** | Can reduce explored states if implemented properly |
| Network with a proven suitable heuristic | **A\*** | Prioritizes by spent cost plus remaining estimate |

### 11.1. Counterexample for BFS under non-uniform costs

```text
s -> t       cost 1
s -> a       cost 0
a -> t       cost 0
```

Fewest-step BFS picks `s\to t`: one step, cost `1`. Yet the minimum-cost path is `s\to a\to t`: two steps, cost `0`. With weights only `0/1`, the appropriate algorithm is **0–1 BFS**, not ordinary FIFO BFS.

### 11.2. Bidirectional BFS must watch edge directions

On a **directed** graph, when searching backward from the goal toward the source, you must use **reversed/predecessor edges** corresponding to the forward operations. Do not search backward from the goal using the same `nextStates` function unless the relation is symmetric.

To stop at a meeting point while preserving optimality, both sides must maintain layers/distances properly; a naive "stop as soon as the two sides meet anywhere" rule can fail if both sides do not expand by matching layers.

## 12. Complete Java 17+: number-transform BFS, multi-source BFS, and grid BFS

The following program uses two models:

- **`NumberSpace`:** integer states in `0..MAX`, three operations `x-1,x+1,2x`, forbidden list, and BFS returning an optimal solution. Also includes multi-source BFS.
- **`GridSpace`:** rectangular grid of `. # S T`; 4-directional movement over unblocked cells, BFS returning step count and path coordinates.
- **Floyd–Warshall oracle:** builds an all-pairs shortest-path matrix **independently of BFS's queue and parent** on small integer/grid instances to verify optimality.
- **Witness validation:** checks every step of printed paths, including endpoints, valid moves, and avoiding walls/forbidden states.
- **Randomized tests:** 2,500 integer cases, 600 multi-source cases, and 800 grid cases.

This is the **complete file** `UniformCostStateBfsDemo.java`, with no dependencies outside JDK 17.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Random;
import java.util.StringJoiner;

public final class UniformCostStateBfsDemo {
    private UniformCostStateBfsDemo() {
    }

    public record Answer(int steps, List<Integer> path) {
        public Answer {
            path = List.copyOf(path);
        }
    }

    public record Cell(int row, int col) {
    }

    public record GridAnswer(int steps, List<Cell> path) {
        public GridAnswer {
            path = List.copyOf(path);
        }
    }

    private static final class NumberSpace {
        final int max;
        final boolean[] blocked;

        NumberSpace(int max, int[] forbidden) {
            Objects.requireNonNull(forbidden, "forbidden");
            if (max < 0 || max > 1_000_000) {
                throw new IllegalArgumentException(
                    "MAX must be between 0 and 1,000,000"
                );
            }
            this.max = max;
            blocked = new boolean[max + 1];

            for (int x : forbidden) {
                check(x);
                blocked[x] = true;
            }
        }

        private void check(int x) {
            if (x < 0 || x > max) {
                throw new IllegalArgumentException(
                    "state outside 0..MAX"
                );
            }
        }

        private int[] next(int x) {
            return new int[]{
                x > 0 ? x - 1 : -1,
                x < max ? x + 1 : -1,
                x <= max / 2 ? 2 * x : -1
            };
        }

        Answer shortest(int start, int goal) {
            check(start);
            check(goal);
            if (blocked[start] || blocked[goal]) {
                return new Answer(-1, List.of());
            }

            int[] distance = new int[max + 1];
            int[] parent = new int[max + 1];
            int[] queue = new int[max + 1];
            Arrays.fill(distance, -1);
            Arrays.fill(parent, -1);

            int head = 0, tail = 0;
            distance[start] = 0;
            queue[tail++] = start;

            while (head < tail) {
                int x = queue[head++];

                if (x == goal) {
                    List<Integer> reverse = new ArrayList<>();
                    for (int cur = goal; cur != -1;
                            cur = parent[cur]) {
                        reverse.add(cur);
                    }
                    Collections.reverse(reverse);
                    return new Answer(distance[goal], reverse);
                }

                for (int y : next(x)) {
                    if (y < 0 || blocked[y]
                            || distance[y] != -1) {
                        continue;
                    }
                    distance[y] = distance[x] + 1;
                    parent[y] = x;
                    queue[tail++] = y;
                }
            }
            return new Answer(-1, List.of());
        }

        int[] distancesFromSources(int[] sources) {
            Objects.requireNonNull(sources, "sources");
            int[] distance = new int[max + 1];
            int[] queue = new int[max + 1];
            Arrays.fill(distance, -1);
            int head = 0, tail = 0;

            for (int source : sources) {
                check(source);
                if (!blocked[source] && distance[source] == -1) {
                    distance[source] = 0;
                    queue[tail++] = source;
                }
            }

            while (head < tail) {
                int x = queue[head++];
                for (int y : next(x)) {
                    if (y < 0 || blocked[y]
                            || distance[y] != -1) {
                        continue;
                    }
                    distance[y] = distance[x] + 1;
                    queue[tail++] = y;
                }
            }
            return distance;
        }
    }

    private static final class GridSpace {
        private static final int[] DR = {-1, 1, 0, 0};
        private static final int[] DC = {0, 0, -1, 1};

        final char[][] cells;
        final int height;
        final int width;
        final int start;
        final int goal;

        GridSpace(List<String> rows) {
            Objects.requireNonNull(rows, "rows");
            if (rows.isEmpty()) {
                throw new IllegalArgumentException(
                    "grid cannot be empty"
                );
            }
            height = rows.size();
            width = Objects.requireNonNull(
                rows.get(0), "first row"
            ).length();

            if (width == 0
                    || (long) height * width > 1_000_000L) {
                throw new IllegalArgumentException(
                    "invalid grid size"
                );
            }
            cells = new char[height][width];
            int s = -1, t = -1;

            for (int r = 0; r < height; r++) {
                String line = Objects.requireNonNull(
                    rows.get(r), "row"
                );
                if (line.length() != width) {
                    throw new IllegalArgumentException(
                        "grid must be rectangular"
                    );
                }

                for (int c = 0; c < width; c++) {
                    char ch = line.charAt(c);
                    if (ch != '.' && ch != '#'
                            && ch != 'S' && ch != 'T') {
                        throw new IllegalArgumentException(
                            "unexpected character"
                        );
                    }
                    cells[r][c] = ch;

                    if (ch == 'S') {
                        if (s != -1) {
                            throw new IllegalArgumentException(
                                "multiple S"
                            );
                        }
                        s = r * width + c;
                    }
                    if (ch == 'T') {
                        if (t != -1) {
                            throw new IllegalArgumentException(
                                "multiple T"
                            );
                        }
                        t = r * width + c;
                    }
                }
            }
            if (s == -1 || t == -1) {
                throw new IllegalArgumentException(
                    "require exactly one S and T"
                );
            }
            start = s;
            goal = t;
        }

        private Cell cellAt(int id) {
            return new Cell(id / width, id % width);
        }

        GridAnswer shortest() {
            int count = height * width;
            int[] dist = new int[count];
            int[] parent = new int[count];
            int[] queue = new int[count];
            Arrays.fill(dist, -1);
            Arrays.fill(parent, -1);
            int head = 0, tail = 0;

            dist[start] = 0;
            queue[tail++] = start;

            while (head < tail) {
                int u = queue[head++];

                if (u == goal) {
                    List<Cell> reverse = new ArrayList<>();
                    for (int x = goal; x != -1;
                            x = parent[x]) {
                        reverse.add(cellAt(x));
                    }
                    Collections.reverse(reverse);
                    return new GridAnswer(dist[goal], reverse);
                }

                int r = u / width, c = u % width;

                for (int dir = 0; dir < 4; dir++) {
                    int nr = r + DR[dir];
                    int nc = c + DC[dir];

                    if (nr < 0 || nr >= height
                            || nc < 0 || nc >= width
                            || cells[nr][nc] == '#') {
                        continue;
                    }

                    int v = nr * width + nc;
                    if (dist[v] == -1) {
                        dist[v] = dist[u] + 1;
                        parent[v] = u;
                        queue[tail++] = v;
                    }
                }
            }
            return new GridAnswer(-1, List.of());
        }
    }

    private static String formatCells(List<Cell> path) {
        StringJoiner join = new StringJoiner("->");
        for (Cell cell : path) {
            join.add(
                "(" + cell.row() + "," + cell.col() + ")"
            );
        }
        return join.toString();
    }

    // Independent oracle: Floyd-Warshall on small number graphs.
    // Uses Math.min so self-loop x=0 does not overwrite d[0][0]=0.
    private static int[][] oracleNumberDistances(
            NumberSpace space) {
        int n = space.max + 1;
        final int INF = 1_000_000;
        int[][] d = new int[n][n];

        for (int x = 0; x < n; x++) {
            Arrays.fill(d[x], INF);
            if (!space.blocked[x]) {
                d[x][x] = 0;
            }
        }

        for (int x = 0; x < n; x++) {
            if (space.blocked[x]) {
                continue;
            }
            int[] candidates = {
                x > 0 ? x - 1 : -1,
                x < space.max ? x + 1 : -1,
                x <= space.max / 2 ? 2 * x : -1
            };
            for (int y : candidates) {
                if (y >= 0 && !space.blocked[y]) {
                    d[x][y] = Math.min(d[x][y], 1);
                }
            }
        }

        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                if (d[i][k] == INF) {
                    continue;
                }
                for (int j = 0; j < n; j++) {
                    if (d[k][j] != INF) {
                        d[i][j] = Math.min(
                            d[i][j], d[i][k] + d[k][j]
                        );
                    }
                }
            }
        }
        return d;
    }

    private static int oracleGridSteps(GridSpace grid) {
        int n = grid.height * grid.width;
        final int INF = 1_000_000;
        int[][] d = new int[n][n];

        for (int u = 0; u < n; u++) {
            Arrays.fill(d[u], INF);
            int r = u / grid.width;
            int c = u % grid.width;

            if (grid.cells[r][c] == '#') {
                continue;
            }
            d[u][u] = 0;

            for (int dir = 0; dir < 4; dir++) {
                int nr = r + GridSpace.DR[dir];
                int nc = c + GridSpace.DC[dir];
                if (nr >= 0 && nr < grid.height
                        && nc >= 0 && nc < grid.width
                        && grid.cells[nr][nc] != '#') {
                    d[u][nr * grid.width + nc] = 1;
                }
            }
        }

        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                if (d[i][k] == INF) {
                    continue;
                }
                for (int j = 0; j < n; j++) {
                    if (d[k][j] != INF) {
                        d[i][j] = Math.min(
                            d[i][j], d[i][k] + d[k][j]
                        );
                    }
                }
            }
        }
        return d[grid.start][grid.goal] == INF
            ? -1 : d[grid.start][grid.goal];
    }

    private static void assertNumberPath(
            NumberSpace space, int s, int t, Answer answer) {
        List<Integer> path = answer.path();
        if (answer.steps() == -1) {
            if (!path.isEmpty()) {
                throw new AssertionError(
                    "unreachable state has a path"
                );
            }
            return;
        }

        if (path.size() != answer.steps() + 1
                || path.get(0) != s
                || path.get(path.size() - 1) != t) {
            throw new AssertionError(
                "invalid state path endpoints/length"
            );
        }
        for (int i = 0; i < path.size(); i++) {
            int x = path.get(i);
            if (x < 0 || x > space.max || space.blocked[x]) {
                throw new AssertionError(
                    "path enters a forbidden state"
                );
            }
            if (i > 0) {
                int prev = path.get(i - 1);
                boolean legal =
                    x == prev - 1
                    || x == prev + 1
                    || (prev <= space.max / 2
                        && x == 2 * prev);
                if (!legal) {
                    throw new AssertionError(
                        "illegal number transition"
                    );
                }
            }
        }
    }

    private static void assertGridPath(
            GridSpace grid, GridAnswer answer) {
        List<Cell> path = answer.path();
        if (answer.steps() == -1) {
            if (!path.isEmpty()) {
                throw new AssertionError(
                    "unreachable grid has a path"
                );
            }
            return;
        }

        if (path.size() != answer.steps() + 1
                || !path.get(0).equals(
                    grid.cellAt(grid.start))
                || !path.get(path.size() - 1).equals(
                    grid.cellAt(grid.goal))) {
            throw new AssertionError(
                "invalid grid path endpoints/length"
            );
        }

        for (int i = 0; i < path.size(); i++) {
            Cell c = path.get(i);
            if (c.row() < 0 || c.row() >= grid.height
                    || c.col() < 0 || c.col() >= grid.width
                    || grid.cells[c.row()][c.col()] == '#') {
                throw new AssertionError(
                    "grid path uses a blocked cell"
                );
            }
            if (i > 0) {
                Cell p = path.get(i - 1);
                int manhattan =
                    Math.abs(c.row() - p.row())
                    + Math.abs(c.col() - p.col());
                if (manhattan != 1) {
                    throw new AssertionError(
                        "grid path has an illegal move"
                    );
                }
            }
        }
    }

    public static void main(String[] args) {
        NumberSpace space =
            new NumberSpace(20, new int[]{6, 8});

        Answer main = space.shortest(3, 11);
        System.out.println(
            "State: steps=" + main.steps()
            + " path=" + main.path()
        );

        Answer same = space.shortest(7, 7);
        System.out.println(
            "State same: steps=" + same.steps()
            + " path=" + same.path()
        );

        Answer blocked = space.shortest(3, 6);
        System.out.println(
            "State blocked target: steps=" + blocked.steps()
            + " path=" + blocked.path()
        );

        NumberSpace tiny =
            new NumberSpace(6, new int[]{1});
        Answer impossible = tiny.shortest(0, 6);
        System.out.println(
            "State unreachable: steps=" + impossible.steps()
            + " path=" + impossible.path()
        );

        int[] multi = space.distancesFromSources(
            new int[]{0, 13}
        );
        System.out.println(
            "Multi-source: d[11]=" + multi[11]
            + " d[5]=" + multi[5]
            + " d[6]=" + multi[6]
        );

        GridSpace grid = new GridSpace(List.of(
            "S..#..",
            ".#.#..",
            ".#...T",
            "...##.",
            "......"
        ));
        GridAnswer route = grid.shortest();
        System.out.println(
            "Grid: steps=" + route.steps()
            + " path=" + formatCells(route.path())
        );

        GridAnswer blockedGrid =
            new GridSpace(List.of("S#T")).shortest();
        System.out.println(
            "Grid unreachable: steps=" + blockedGrid.steps()
            + " path=" + blockedGrid.path()
        );

        boolean rejected = false;
        try {
            new NumberSpace(5, new int[]{7});
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println(
            "Invalid state rejected: " + rejected
        );

        Random random = new Random(355L);
        int numberChecks = 0;
        int multiChecks = 0;

        for (int trial = 0; trial < 2_500; trial++) {
            int max = random.nextInt(13);
            List<Integer> forbidden = new ArrayList<>();
            for (int x = 0; x <= max; x++) {
                if (random.nextInt(6) == 0) {
                    forbidden.add(x);
                }
            }
            int[] bans = new int[forbidden.size()];
            for (int i = 0; i < bans.length; i++) {
                bans[i] = forbidden.get(i);
            }

            NumberSpace small = new NumberSpace(max, bans);
            int s = random.nextInt(max + 1);
            int t = random.nextInt(max + 1);
            Answer got = small.shortest(s, t);
            int[][] oracle = oracleNumberDistances(small);

            int expected = oracle[s][t] == 1_000_000
                ? -1 : oracle[s][t];
            if (got.steps() != expected) {
                throw new AssertionError(
                    "state mismatch trial=" + trial
                );
            }
            assertNumberPath(small, s, t, got);
            numberChecks++;

            if (trial < 600) {
                int srcA = random.nextInt(max + 1);
                int srcB = random.nextInt(max + 1);
                int[] multiDist =
                    small.distancesFromSources(
                        new int[]{srcA, srcB}
                    );

                for (int v = 0; v <= max; v++) {
                    int best = 1_000_000;
                    if (!small.blocked[srcA]) {
                        best = Math.min(
                            best, oracle[srcA][v]
                        );
                    }
                    if (!small.blocked[srcB]) {
                        best = Math.min(
                            best, oracle[srcB][v]
                        );
                    }
                    int want = best == 1_000_000
                        ? -1 : best;
                    if (multiDist[v] != want) {
                        throw new AssertionError(
                            "multi-source distance mismatch"
                        );
                    }
                }
                multiChecks++;
            }
        }

        int gridChecks = 0;
        for (int trial = 0; trial < 800; trial++) {
            int h = 2 + random.nextInt(3);
            int w = 2 + random.nextInt(3);
            List<String> rows = new ArrayList<>();

            for (int r = 0; r < h; r++) {
                StringBuilder line = new StringBuilder();
                for (int c = 0; c < w; c++) {
                    line.append(
                        random.nextInt(4) == 0 ? '#' : '.'
                    );
                }
                rows.add(line.toString());
            }
            StringBuilder first =
                new StringBuilder(rows.get(0));
            first.setCharAt(0, 'S');
            rows.set(0, first.toString());

            StringBuilder last =
                new StringBuilder(rows.get(h - 1));
            last.setCharAt(w - 1, 'T');
            rows.set(h - 1, last.toString());

            GridSpace smallGrid = new GridSpace(rows);
            GridAnswer got = smallGrid.shortest();
            int expected = oracleGridSteps(smallGrid);

            if (got.steps() != expected) {
                throw new AssertionError(
                    "grid distance mismatch trial=" + trial
                );
            }
            assertGridPath(smallGrid, got);
            gridChecks++;
        }

        System.out.println(
            "Random number comparisons: " + numberChecks
        );
        System.out.println(
            "Random multi-source comparisons: " + multiChecks
        );
        System.out.println(
            "Random grid comparisons: " + gridChecks
        );
    }
}
```

Compile and run with **JDK 17+**; save as UTF-8:

```bash
javac -encoding UTF-8 UniformCostStateBfsDemo.java
java UniformCostStateBfsDemo
```

**Expected output:**

```text
State: steps=4 path=[3, 4, 5, 10, 11]
State same: steps=0 path=[7]
State blocked target: steps=-1 path=[]
State unreachable: steps=-1 path=[]
Multi-source: d[11]=2 d[5]=4 d[6]=-1
Grid: steps=7 path=(0,0)->(0,1)->(0,2)->(1,2)->(2,2)->(2,3)->(2,4)->(2,5)
Grid unreachable: steps=-1 path=[]
Invalid state rejected: true
Random number comparisons: 2500
Random multi-source comparisons: 600
Random grid comparisons: 800
```

### 12.1. The queue array cannot overflow

`distance[v]` is assigned immediately on enqueue, so each state enters the queue at most once. For domain `0..MAX`, a queue array of `MAX+1` elements suffices for the entire potential state space. For a grid, a queue array of length `height\cdot width` also suffices.

However, allocation cost still scales with the full domain size; if the space is sparse and huge, `HashMap/HashSet` may be more appropriate.

### 12.2. Important self-loop handling line in the oracle

In the number model, from `x=0` the operation `2x=0` creates a self-loop. Floyd–Warshall must preserve:

\[
distance(0,0)=0,
\]

because staying at the current state requires zero steps. Hence when constructing the edge matrix, the code uses:

```java
d[x][y] = Math.min(d[x][y], 1);
```

instead of blindly setting `d[x][y]=1`, avoiding overwriting the 0-length empty path with a 1-length self-loop. This is a boundary case that easily breaks a **test oracle** even when BFS is right.

### 12.3. Why is the multi-source output to 5 equal to 4?

From source `0`:

\[
0\to1\to2\to4\to5.
\]

That is **4 steps**; the step `2\to4` is doubling, not going through `3`. Thus the distance to `5` is not `5`. The Floyd–Warshall oracle confirms this.

### 12.4. Verifying printed paths

Before accepting an answer, `assertNumberPath` checks:

- Path is non-empty when a solution exists.
- Start and end match source/goal.
- Number of states is `steps+1`.
- No state is out of domain or forbidden.
- Every transition matches one of the three rules.

`assertGridPath` checks endpoints, step count, avoiding walls, and that each consecutive pair of cells has **Manhattan distance 1**.

This catches a bug that comparing `distance` alone would miss: correct step count, yet the parent path was overwritten or contains an invalid transition.

## 13. Complexity

Let `V` be the number of states and `E` be the number of transition edges in the state graph. With an explicit adjacency list:

\[
\boxed{\text{Time}=O(V+E),\qquad
\text{ExtraSpace}=O(V).}
\]

BFS discovers each state at most once; neighbors/edges are examined at most once from each expanded state.

If each state has at most `b` operations, time is often written `O(Vb)`. When `b` is small and constant (3 integer operations, 4 grid directions), time is linear in the number of examined/allocated states.

| Variant | Time | Space |
|---|---|---|
| Integer BFS `0..MAX`, 3 operations | `O(MAX)` | `O(MAX)` |
| Grid BFS `H\times W`, 4 directions | `O(HW)` | `O(HW)` |
| Multi-source BFS | `O(V+E)` plus source setup | `O(V)` |
| Reconstructing a `d`-step path | `O(d+1)` | `O(d+1)` for list |
| Floyd–Warshall oracle on small `V` states | `O(V^3)` | `O(V^2)` |

**Distinction:** a goal may be found early, yet the function still allocated arrays of size `MAX+1` or `HW`. If finite states are not numbered contiguously or are too large, array storage may be unsuitable.

BFS cannot be claimed to run in `O(\log V)` merely because the solution is short; in the worst case it must explore the entire reachable component.

## 14. Independent testing: not just comparing two BFS runs

The program does not use the same BFS routine to generate expected answers. The oracle on small data is **Floyd–Warshall**:

1. Create matrix `d[u][v]`: `0` on the empty path of valid states, `1` when a valid transition exists, `INF` if no edge exists yet.
2. For each intermediate vertex `k`, relax:

\[
d[i][j]=\min(d[i][j],d[i][k]+d[k][j]).
\]

3. After all `k`, `d[start][goal]` is the minimum number of steps; `INF` represents unreachable.

The oracle must not treat a forbidden state as a valid vertex, and must preserve `d[u][u]=0` even with self-loops.

### 14.1. Randomized integer testing

The program tests **2,500** domains `MAX=0..12` with random sources/goals and forbidden states. Each case compares BFS distance against Floyd–Warshall; if BFS finds a path, every transition is also verified.

In the first **600** cases, the program also picks two random sources, computes the best distance from the oracle matrix across **each valid source**, and compares against the entire multi-source BFS array. Cases with duplicate sources, forbidden sources, and forbidden goals are handled per contract as well.

### 14.2. Randomized maze testing

The program generates **800** grids from `2\times2` to `4\times4` with random walls, source at top-left and target at bottom-right.

Each case is cross-checked against Floyd–Warshall on the valid adjacent-cell graph and checks that the reconstructed path stays in bounds, avoids walls, and moves only in four directions.

### 14.3. Edge cases to remember

```text
MAX=0, source=goal=0, not forbidden:
  steps=0, path=[0]

MAX=0, forbid 0:
  steps=-1, path=[]

Source equals goal:
  0 steps if state is valid

Forbidden source or forbidden goal:
  no path

0 -> 0 via multiply by 2:
  must not overwrite empty path of length 0

Two operations from u both lead to v:
  v is enqueued only once

Two identical sources:
  only one layer-0 queue entry

Source 0, goal 6, forbid 1, MAX=6:
  unreachable

Grid S#T:
  unreachable

Grid with wall blocking direct path:
  finds detour if one exists

Graph with one-way edges only:
  do not assume reverse edges
```

**Finite testing does not replace the proof** in Section 5. However, independent cross-checking and real-path validation help catch common implementation bugs.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using DFS and returning on first goal hit | May return a longer path | Use layer-by-layer FIFO BFS |
| Marking visited on dequeue | Enqueues duplicates, overwrites parent | Mark immediately on enqueue |
| No visited tracking | Can loop infinitely on cycles | Use `distance!=-1` |
| Forgetting `distance[start]=0` | Shifts all state layers | Initialize source properly |
| Setting `distance[v]=distance[u]` | Misses one step per edge | Add `1` |
| Counting vertices instead of edges | Off by `1` | `steps=path.size()-1` |
| Using BFS for differing costs | Fewest-step path need not be cheapest | 0–1 BFS or Dijkstra |
| Adding reverse edges to directed ops | Permits nonexistent transformations | Generate true successors only |
| Picking MAX arbitrarily | May cut off optimal solution | Rely on spec/proven bound |
| Computing `2*x` before overflow check | Produces wrong values | Check `x<=MAX/2` |
| Forgetting forbidden states | Path passes through barriers | Filter before enqueue |
| Not handling forbidden source/goal | Returns fake path | Check at the start |
| Merging distinct states by omitting key/mask | Loses valid continuations | Use full state |
| Not storing parent when solution output is needed | Cannot reconstruct operations | Store parent and/or op ID |
| Overwriting parent a second time | Can produce invalid witness | Save only on first discovery |
| Stopping early when counting all optimal paths | Misses equal-length paths | Process full required layer |
| Multi-source forgetting to mark initial sources | Duplicate sources or wrong distances | All sources start at layer 0 |
| Reversing direction interpretation of multi-source | Wrong on directed graphs | Check required path direction |
| Non-rectangular grid | Indexing errors | Validate row widths |
| Allowing diagonal moves unprompted | Artificially small step count | Use exact allowed direction set |
| Floyd oracle overwriting `d[0][0]=0` with self-loop | Test fails even when BFS is right | Use `Math.min` when adding edges |
| Path has right step count but invalid edge | Not a real solution | Validate every step of path |
| Using mutable Map keys | Cannot look up visited states | Use immutable states |
| Treating `-1` as 0 steps | Fails to distinguish unreachable | Keep sentinel convention clear |

## 16. Self-practice exercises with answers

**Exercise 1.** Why does BFS rather than DFS return the fewest operations?

*Answer:* BFS explores in non-decreasing step-count layers thanks to FIFO; DFS can go deep down a long branch before trying a short branch.

**Exercise 2.** Why should visited be marked upon enqueue?

*Answer:* Each state is added only once, preventing queue blowup from multiple paths to the same state and preserving the parent from the optimal first discovery.

**Exercise 3.** With source and goal both equal to `7` (not forbidden), what are the step count and path?

*Answer:* `0` and `[7]`.

**Exercise 4.** With `MAX=20` and forbidden `6,8`, what is the fewest steps from `3` to `11`?

*Answer:* `4`, via `3\to4\to5\to10\to11`.

**Exercise 5.** A solution has `4` operations, each costing `9` units. What is the total cost?

*Answer:* `36`.

**Exercise 6.** If every operation costs `0`, can we conclude the fewest-step path is the unique minimum-cost path?

*Answer:* No. Every finite path has cost `0`. BFS returns one fewest-step path, yet longer paths can share the same cost.

**Exercise 7.** Given `s\to t` costing `5` and `s\to a\to t` with each edge costing `1`, are the fewest-step path and lowest-cost path the same?

*Answer:* No; fewest-step BFS chooses `s\to t`, whereas lowest-cost is `s\to a\to t` with total `2`.

**Exercise 8.** From `0` with operation `x\to2x`, is a new state discovered?

*Answer:* No, because `0\times2=0` is already visited. BFS must skip the self-loop.

**Exercise 9.** Why does the multi-source example from `0,13` reach `5` in only `4` steps?

*Answer:* Via `0\to1\to2\to4\to5`; step `2\to4` is doubling.

**Exercise 10.** Does multi-source BFS compute distances from `s_i` to `v` or from `v` to the nearest source?

*Answer:* It computes **from a source to `v`** along edge directions. The two directions need not be equal on a directed graph.

**Exercise 11.** If a grid allows only four directions and a path has `8` cells, how many steps are there?

*Answer:* `7`, because step count is the number of edges connecting the cells.

**Exercise 12.** If a robot holds keys, is visited by coordinates always correct?

*Answer:* No. You must distinguish the same cell with and without keys, e.g., `(r,c,hasKey)`.

**Exercise 13.** Why check `x<=MAX/2` before computing `2*x`?

*Answer:* To ensure the result stays within domain bounds and avoid numeric overflow.

**Exercise 14.** With edge weights only `0` and `1`, which algorithm should be used?

*Answer:* 0–1 BFS; standard FIFO BFS minimizes edge count rather than total cost.

**Exercise 15.** When counting all shortest paths, if encountering edge `u\to v` with `distance[v]=distance[u]+1` while `v` is already visited, how do we handle it?

*Answer:* Add `ways[u]` to `ways[v]`; do not enqueue `v` again.

**Exercise 16.** When can we stop immediately upon discovering the goal?

*Answer:* When only a single path or minimum step count to a fixed goal is needed; assign distance/parent beforehand. Do not apply carelessly when all distances or all shortest-path counts are needed.

**Exercise 17.** Why is Floyd–Warshall a suitable independent oracle for BFS on small problems?

*Answer:* It uses a matrix and dynamic programming over intermediate vertices, independent of BFS's queue/parent; it can compare step counts and catch bugs.

**Exercise 18.** If states cannot be numbered contiguously and reachable states are few, what can replace arrays?

*Answer:* `HashMap/HashSet` with immutable state keys and `ArrayDeque`; still maintain visited-on-enqueue.

## 17. Pre-submission checklist for state BFS solutions

1. Have you modeled the **complete state**, including keys, special turns, direction, and energy if applicable?
2. Does `nextStates` follow the rules, edge directions, and forbidden conditions accurately?
3. Does the problem ask for **fewest steps**, or do all steps genuinely share the **same positive cost**?
4. If steps cost `0/1` or have varying weights, have you considered 0–1 BFS/Dijkstra?
5. Is the state domain justified rather than truncated arbitrarily?
6. Are source/goal validity and forbidden checks performed?
7. Did you initialize `distance[start]=0` and enqueue the source?
8. Is marking done **on enqueue**, not on dequeue?
9. Does each new transition increment `distance` by exactly one?
10. Is overflow prevented when computing the next state value?
11. Are self-loops and duplicate states skipped?
12. If a path is needed, is parent saved exactly once and reversed during reconstruction?
13. When source equals goal, is the result `0` steps with a single-vertex path?
14. When unreachable, is the result clearly `-1` and an empty path?
15. For multi-source, do all valid sources have `distance=0` and respect edge directions?
16. For grids, are walls, bounds, allowed directions, and cell counts checked?
17. Is complexity calculated in terms of **states/edges**, not just a single input number?
18. Have you tested a small graph independently and verified **every transition in the returned path**?

## Key takeaways

BFS is the standard algorithm for **fewest steps on unweighted graphs**. When every step has the same positive cost `c`, the fewest-step result also minimizes total cost `c\cdot steps`.

Core invariant:

\[
distance[start]=0,\qquad
distance[v]=distance[u]+1
\]

when `v` is first discovered from `u`.

**FIFO explores by layers; mark visited on enqueue; parents enable path reconstruction.** The state graph can be generated implicitly, provided each state holds enough information and neighbors are generated accurately.

\[
\boxed{Time=O(V+E),\quad ExtraSpace=O(V)}
\]

for explicit BFS; when each state has a constant number of operations, complexity is linear in the number of examined/allocated states. Multi-source BFS places all sources at **layer 0**.

Do not confuse "fewest operations" with "lowest total cost" when step costs differ. **Accurate state modeling, preserving FIFO order, and marking visited on enqueue are the three most critical conditions for making BFS both correct and efficient.**
