# State Models, Actions, and Transition Costs

## 1. Why model before searching?

Many problems do not come with a prebuilt graph of vertices and edges. Instead, the problem statement describes an **initial configuration**, **allowed operations**, and a **goal**: moving a robot, solving a puzzle, managing tasks, or choosing actions to open doors or transfer resources. To solve them, we transform the problem into a **state space** and then search for a valid sequence of operations.

For example:

- A warehouse robot needs to know its position, orientation, held cargo, and remaining battery.
- A traveler on a map needs to know coordinates and which keys have been picked up.
- Passing through stations depends on ticket type, time, and remaining money.
- A sliding tile puzzle needs to know the positions of all tiles, not just the empty space.
- Task scheduling needs to know which steps are completed and what resources are available.

A **state-space search** problem asks: from the starting configuration, what actions can be executed, which configurations do they lead to, how much do they cost, and how do we find a configuration that satisfies the goal?

A formal model for a deterministic problem is usually written as:

~~~text
Problem = (S, s0, A, T, c, Goal)

S         set of valid states
s0        start state
A(s)      set of actions executable from s
T(s,a)    new state after action a at s
c(s,a)    cost of performing that transition
Goal(s)   true if s is a goal state
~~~

If an action uniquely determines the next state, T is a function. For problems with stochastic outcomes or hidden information, a more complex model is required; this lesson focuses on **deterministic, fully observable states with additive step costs**.

A solution is a path:

~~~text
s0 --a1/c1--> s1 --a2/c2--> ... --ak/ck--> sk
~~~

where every action is valid and Goal(sk)=true. The total cost of the path equals c1+c2+...+ck. If the problem asks for the **fewest steps**, we optimize k; if it asks for the **lowest total cost**, we optimize the sum of c_i. The two objectives can yield different paths.

## 2. A state is sufficient information to decide the future

A **state** is the set of information needed at a given point in time to determine:

1. Which actions are valid?
2. Executing an action leads to which state?
3. What is the cost of that action?
4. Does the current state satisfy the goal?

The key principle is the **Markov property**: two different histories leading to the **same state** must have the same future possibilities and costs. Then the algorithm can merge paths reaching the same state without remembering the entire past.

Consider a map with a door requiring a key. Two situations:

~~~text
A = (row=2,col=2,hasKey=false)
B = (row=2,col=2,hasKey=true)
~~~

have the same coordinates but **different action capabilities**: B can pass through the door, while A cannot. Therefore, if the state is only (row,col), the model is missing information.

In Java 17, a clear representation is:

~~~java
record State(int row, int col, boolean hasKey) {}
~~~

A record automatically provides equals and hashCode over all three fields, making it suitable as a key in HashMap and HashSet. Use **immutable** values so a key does not change after being inserted into a map.

### How does a state differ from a search algorithm node?

A **state** represents an actual configuration. A **search node** represents one arrival at a state via a specific path, possibly carrying:

~~~text
state      configuration
g          cost traveled from start to state
parent     previous node/state on the path under consideration
action     step from parent to state
priority   key used in the priority queue
~~~

Two different paths can reach the same state. For non-negative cost minimization problems, we usually store the best known cost for that state in dist[state], rather than treating every historical path as a new state.

## 3. Choosing state fields: sufficient but not redundant

State fields should reflect **all properties affecting the next step**, not necessarily the entire history:

| Problem rule | Appropriate state |
| --- | --- |
| Moving only in a maze without items | (row,col) |
| Door needing one key | (row,col,hasKey) |
| Having k types of keys | (row,col,keyMask) |
| Allowed to break a wall once | (row,col,usedBreak) |
| Robot with four facing directions | (row,col,direction) |
| Limited battery | (row,col,remainingBattery) |
| Door opening with period p | (row,col,timeModP) |
| TSP visiting cities | (currentCity,visitedMask) |
| Having n independent switches | (position,switchMask) |

If a state must hold a bitmask of k keys, the mask alone has up to 2^k values. You should estimate this space size before choosing an algorithm and storage structure.

**Under-modeling error:** recording only position while omitting keys, fuel, or time, thereby merging two different futures.

**Over-modeling error:** putting the entire traveled path sequence into each node's key, even though the future only depends on position and keys. This makes duplicate-state detection difficult, and the search space can grow exponentially with depth.

### Is the cost traveled so far part of the state?

Usually **no**. For a total-cost minimization problem, g is the best known cost to reach the state, stored in dist[state]. Two paths reaching the same state with costs 6 and 10 have the same future; the cost-10 path cannot be better if all future steps depend on the state in the same way.

However, if the spent cost determines the **validity of future steps**, such as having at most 10 battery units left, then you must store **remainingBattery** or multiple resource labels. If a state has multiple criteria (time, money, energy), you may need to keep multiple non-dominated **Pareto labels**; you should not arbitrarily collapse them into a single dist[position].

## 4. Action, precondition, transition, and effect

An **action** is an operation considered at state s. Every action must have:

- **Precondition:** condition allowing the action.
- **Effect/transition:** new state when the action is executed.
- **Cost:** quantity added to the path cost.

Example of the robot's RIGHT action:

~~~text
Action RIGHT
Precondition:
    col+1 is within the map
    target cell is not a wall
    if target cell is door D then must have key

Effect:
    col <- col+1
    if entering cell K then hasKey <- true

Cost:
    4 if target cell is mud cell M
    1 in other valid cases
~~~

It is best if the neighbor-generation function returns only **valid transitions**:

~~~text
neighbors(state):
    for action in allActions:
        if precondition(state,action) is false:
            continue
        next = transition(state,action)
        w = stepCost(state,action,next)
        emit (next,action,w)
~~~

Then BFS, Dijkstra, and A* can use **the same neighbors function**, so problem rules are not duplicated into three versions that could become inconsistent.

### At what moment does an effect occur?

In this lesson's example, **stepping onto cell K automatically picks up the key**. There is no separate PICK_UP action; hasKey becomes true as soon as the robot enters K, and the cost of stepping onto K is still 1.

If the problem says you must stand at K and then execute PICK_UP costing 1 turn, it must be modeled as an independent action with a different cost and effect. You cannot arbitrarily choose when items are picked up.

Similarly, if opening a door permanently alters the door's configuration, an openedDoor variable or mask may be needed. If the door always allows passage whenever hasKey=true and there is no independent state change, hasKey alone suffices.

## 5. Defining transition costs accurately

For a valid transition from s via a to s', let c(s,a,s') be the cost. The total cost of a path P is:

~~~text
Cost(P) = sum of c(s_i,a_i,s_{i+1})
          for i=0..k-1
~~~

What matters is that the cost definition **reflects the question being asked**:

- Every step costs 1 → find the path with **fewest actions**.
- Different step durations → find the **minimum total time**.
- Roads with tolls → find the minimum **total money**.
- Different energy usage → find the **minimum total energy**.
- Steps costing 0 or 1 → **0–1 BFS** can be used.
- Multiple criteria → must define a combined comparison, priority order, or multi-label solution.

**Destination cell cost or source cell cost?** The two conventions can yield different answers. This lesson charges **the cost when entering the destination cell**. Mud cell M costs 4 on the step entering M, and does not cost another 4 when leaving M.

### Negative costs and algorithm limitations

BFS counts edges and does not solve shortest weighted cost when edges have different weights. Dijkstra requires **all transition costs to be non-negative**, allowing cost-0 edges. A* needs a suitable heuristic, especially admissible and consistent for the simple stopping variant. If a finite state graph has negative edges, one can consider Bellman–Ford and analyze **negative cycles** if they are reachable and can lead to a goal.

Do not treat negative total costs as something "Dijkstra will automatically handle" merely by using long. With a negative cycle that can be repeated before reaching a goal, sometimes no finite minimum exists.

### Overflow

Many steps have costs fitting in int, yet the sum can exceed int or long. The code uses long and Math.addExact to detect overflow instead of silently wrapping around. When a problem allows sums exceeding long, consider BigInteger for costs and the priority queue.

## 6. Running example: the mud, key, and door map

Consider a 3-row, 5-column map:

~~~text
S . M # G
. # K # .
. . . D .
~~~

Encoding:

~~~java
static final String[] GRID = {
    "S.M#G",
    ".#K#.",
    "...D."
};
~~~

Rules:

- **S** at (0,0): start.
- **G** at (0,4): goal.
- **.**: empty cell, entry cost is 1.
- **M** at (0,2): mud cell, entry cost is 4.
- **#**: wall, cannot be entered.
- **K** at (1,2): key automatically picked up upon entry, cost 1.
- **D** at (2,3): door, can only be entered if the key is already held, cost 1.
- Actions: R (right), D (down), L (left), U (up), one cell at a time; no diagonal moves.
- The key is not consumed after passing through the door.
- The goal test only checks coordinate (0,4) and does not specifically require hasKey; however, every valid path to the goal on this map must pass through the door after picking up the key.

State:

~~~text
(row, col, hasKey)
start = (0,0,false)
goal(s) = (s.row == 0 && s.col == 4)
~~~

The neighbors function checks bounds, walls, and the door, then constructs the new state. If the target cell is K, hasKey becomes true. The same coordinate (2,2) has two distinct states:

~~~text
(2,2,false) -> cannot move R into D
(2,2,true)  -> can move R into D
~~~

If visited only stores (row,col), the model will miss this distinction.

### Why this example cannot be solved by "each cell visited once"

There is a path reaching (2,2) along the bottom row **without the key** at cost 4. After going up to K and coming back down, the robot is at the **same coordinate** but now has the key, with total cost 6. If Dijkstra used dist[row][col], the cost-4 record at (2,2) could discard the cost-6 record; yet the cost-6 record enables moving through D, whereas the cost-4 record does not.

Therefore, having a complete state is **more important than** optimizing the search algorithm.

## 7. BFS and Dijkstra produce two different paths

### BFS: fewest steps

BFS uses a FIFO queue and treats **every valid transition as one step**. With direction order R,D,L,U, BFS finds:

~~~text
Actions:
R, R, D, D, R, R, U, U

States:
(0,0,0) -> (0,1,0) -> (0,2,0)
-> (1,2,1) -> (2,2,1) -> (2,3,1)
-> (2,4,1) -> (1,4,1) -> (0,4,1)

Moves = 8
Cost  = 1+4+1+1+1+1+1+1 = 11
~~~

This path is shortest in **number of edges**, but it passes through mud cell M with cost 4.

### Dijkstra: lowest total cost

Dijkstra compares paths by total cost, since every step has cost 1 or cost 4 (non-negative). It takes the lower detour to **avoid the mud**:

~~~text
Actions:
D, D, R, R, U, D, R, R, U, U

States:
(0,0,0) -> (1,0,0) -> (2,0,0)
-> (2,1,0) -> (2,2,0) -> (1,2,1)
-> (2,2,1) -> (2,3,1) -> (2,4,1)
-> (1,4,1) -> (0,4,1)

Moves = 10
Cost  = 10
~~~

Stepping into K automatically sets hasKey to true. The robot then returns to (2,2) **in a different state** to unlock door D.

| Algorithm | Optimizes | Steps | Total cost |
| --- | --- | ---: | ---: |
| BFS | Number of actions | 8 | 11 |
| Dijkstra | Total cost | 10 | 10 |
| A* with valid Manhattan heuristic | Total cost | 10 | 10 |

**BFS is not wrong**: it is minimizing a different objective. If the problem asks for minimum energy cost, using BFS while ignoring cost gives the wrong answer.

## 8. Implicit state graph

We do not need to pre-generate a list of all states. Whenever the algorithm examines a state, it calls:

~~~text
neighbors(state)
    -> List<Transition(nextState, action, cost)>
~~~

This is **implicit graph search**. Vertices are states distinguishable by equals/hashCode; edges are valid transitions.

Advantages:

- Generates states only when actually needed, without enumerating every configuration.
- Centralizes problem rules in one neighbors function.
- Allows swapping between BFS/Dijkstra/A* without rewriting transitions.
- HashMap/HashSet eliminates duplicate states caused by moving back and forth or looping.
- Can store parents to reconstruct a solution when a goal is found.

With H×W cells and one boolean hasKey, the maximum theoretical number of states is:

~~~text
2 * H * W
~~~

On the 3×5 map, the upper bound is 30 states before excluding walls and unreachable states. Each state has at most four candidate actions, so the implicit number of transitions is O(4N)=O(N) for this map.

### Graph search differs from tree search

A search tree can contain multiple nodes with the same state, because multiple paths reach that state. A state graph can contain cycles (moving from cell A to B and back to A). If an algorithm only expands a search tree without deduplicating states, it can expand indefinitely around cycles.

Graph search uses visited when appropriate, or dist[state] when costs are present, to manage duplicates **by full state**.

## 9. BFS, DFS, 0–1 BFS, Dijkstra, and A*: choosing the right algorithm

| Problem | Suitable tool | Key condition |
| --- | --- | --- |
| Only asks if goal is reachable | BFS or DFS | Must deduplicate states to terminate on finite graph |
| Fewest actions | BFS | Every action counts equally as one step |
| Step costs are only 0 and 1 | 0–1 BFS | Use deque, push cost-0 to front |
| Non-negative total cost | Dijkstra | Relax and priority queue ordered by g |
| Valid lower-bound heuristic exists | A* | h admissible/consistent per implementation strategy |
| Finite graph with negative edges | Bellman–Ford or suitable technique | Analyze negative cycles |
| State graph is a DAG | Topological DP | Topological order must be determined |
| Actions have random outcomes | MDP / stochastic search | Needs probabilistic transitions, not deterministic path |

DFS can find a solution, but **does not** guarantee the fewest steps or lowest total cost. BFS guarantees the fewest steps, while Dijkstra guarantees the lowest total cost under non-negative costs. A* uses a heuristic to guide the search, but optimality is only guaranteed under the heuristic's assumptions.

## 10. Dijkstra on a state graph and the relaxation mechanism

Dijkstra stores the best known cost:

~~~text
dist[state] = best known cost from start to state
parent[state] = previous state and transition
~~~

For the current state s with g=dist[s], each transition s→t with cost w gives a candidate:

~~~text
candidate = g + w

if candidate < dist[t]:
    dist[t] = candidate
    parent[t] = (s, action, w)
    push (t, candidate) into priority queue
~~~

Start with dist[start]=0. Pop the state with the smallest g from the priority queue; if g differs from the current dist[state], that entry is **stale** (already superseded by a better path) and should be skipped.

In Java, PriorityQueue does not directly support decrease-key. The standard approach is to insert a new entry when a better dist is found and check for staleness upon popping.

**Do not mark finished immediately upon pushing onto the queue.** With varying weights, a state may first be discovered via a cost-20 path and later via a cost-6 path. Only when the state is popped from the priority queue with its smallest valid g can it be considered settled by Dijkstra's invariant.

With multiple goal states satisfying Goal(s), Dijkstra can stop at the **first valid goal popped**, because under non-negative costs, it is a goal with minimum total cost.

### Unsolvable problems

If the priority queue becomes empty with no reachable goal, return NO_SOLUTION or Optional.empty(). Do not return a fake path, and do not treat a missing dist[goal] as 0.

## 11. A* heuristic and optimality conditions

A* prioritizes states by:

~~~text
f(s) = g(s) + h(s)

g(s): known cost from start
h(s): estimated remaining cost to goal
~~~

An **admissible** heuristic never exceeds the true optimal cost from the state to the goal. A **consistent** heuristic satisfies:

~~~text
h(goal) = 0
h(s) <= cost(s,t) + h(t)
~~~

for every transition s→t. With a consistent heuristic and non-negative costs, a graph-search implementation can stop as soon as a valid goal is popped.

### Manhattan is a valid lower bound in the example

The goal is at (0,4), the robot only moves one cell up/down/left/right, and every step has cost≥1:

~~~text
h(row,col,hasKey)
    = abs(row-0) + abs(col-4)
~~~

Any valid path must take at least Manhattan steps when moving one cell at a time. Mud, walls, keys, and doors can only keep the true cost the same or increase it; they cannot make h exceed the optimum. Therefore h is admissible.

Each step reduces Manhattan by at most 1, and cost≥1, so h is consistent:

~~~text
h(s) <= 1 + h(next) <= cost(s,next) + h(next)
~~~

A* on this map gives cost 10, the same as Dijkstra, while potentially expanding fewer states.

With the specific direction order and tie-breaking of the program in Section 12:

~~~text
BFS expanded      = 19
Dijkstra expanded = 18
A* expanded       = 13
~~~

The expanded count depends on queue tie-breaking and transition generation order; there is no theorem stating that A* always expands strictly fewer states than Dijkstra in every run.

### When Manhattan is no longer valid

If a teleport moving multiple cells at low cost or a cost-0 step that reduces Manhattan is added, Manhattan multiplied by 1 can **overestimate** the remaining cost. In that case, h must be replaced with a new lower bound, or set to h=0 so A* reduces to Dijkstra.

If a heuristic is not consistent, A* may need **state reopening** and careful termination rules; one must not rely merely on the intuition that "closer to the goal is better."

## 12. Java 17 – BFS, Dijkstra, and A* on a single transition model

The program uses immutable records to represent State and Transition. It maintains a separate parent map to reconstruct the path, uses long for total costs, and uses Math.addExact when adding. All three algorithms share **one neighbors function**: this is the most important part for separating the **problem model** from the **search strategy**.

Save the entire code as **StateSpaceSearchDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.PriorityQueue;
import java.util.Set;

public class StateSpaceSearchDemo {

    private static final String[] GRID = {
            "S.M#G",
            ".#K#.",
            "...D."
    };

    private static final int GOAL_ROW = 0;
    private static final int GOAL_COL = 4;

    // Direction order R, D, L, U makes output reproducible.
    private static final int[] DR = {0, 1, 0, -1};
    private static final int[] DC = {1, 0, -1, 0};
    private static final String[] ACTION = {"R", "D", "L", "U"};

    record State(int row, int col, boolean hasKey) {}

    record Transition(State next, String action, int cost) {}

    record Parent(State previous, String action, int cost) {}

    record Node(State state, long g, long priority, long serial) {}

    record Result(
            long totalCost,
            List<String> actions,
            List<State> states,
            int expanded) {

        int moves() {
            return actions.size();
        }
    }

    private static final State START =
            new State(0, 0, false);

    private static boolean isGoal(State s) {
        return s.row() == GOAL_ROW && s.col() == GOAL_COL;
    }

    private static List<Transition> neighbors(State s) {
        List<Transition> out = new ArrayList<>();

        for (int d = 0; d < DR.length; d++) {
            int nr = s.row() + DR[d];
            int nc = s.col() + DC[d];

            if (nr < 0 || nr >= GRID.length
                    || nc < 0 || nc >= GRID[0].length()) {
                continue;
            }

            char tile = GRID[nr].charAt(nc);

            if (tile == '#') {
                continue;
            }
            if (tile == 'D' && !s.hasKey()) {
                continue;
            }

            boolean nextKey = s.hasKey() || tile == 'K';
            int cost = (tile == 'M') ? 4 : 1;

            out.add(new Transition(
                    new State(nr, nc, nextKey),
                    ACTION[d],
                    cost));
        }

        return out;
    }

    private static boolean canMove(State s, String action) {
        for (Transition tr : neighbors(s)) {
            if (tr.action().equals(action)) {
                return true;
            }
        }
        return false;
    }

    private static long manhattan(State s) {
        return Math.abs((long) s.row() - GOAL_ROW)
                + Math.abs((long) s.col() - GOAL_COL);
    }

    private static Result reconstruct(
            State goal,
            Map<State, Parent> parent,
            int expanded) {

        List<State> reverseStates = new ArrayList<>();
        List<String> reverseActions = new ArrayList<>();
        State current = goal;
        long totalCost = 0;

        while (true) {
            reverseStates.add(current);
            if (current.equals(START)) {
                break;
            }

            Parent p = parent.get(current);
            if (p == null) {
                throw new IllegalStateException(
                        "broken predecessor chain");
            }

            reverseActions.add(p.action());
            totalCost = Math.addExact(totalCost, p.cost());
            current = p.previous();
        }

        Collections.reverse(reverseStates);
        Collections.reverse(reverseActions);

        return new Result(
                totalCost,
                List.copyOf(reverseActions),
                List.copyOf(reverseStates),
                expanded);
    }

    // Minimizes the number of actions; ignores weight priority.
    static Optional<Result> bfsFewestMoves() {
        ArrayDeque<State> queue = new ArrayDeque<>();
        Set<State> seen = new HashSet<>();
        Map<State, Parent> parent = new HashMap<>();

        queue.addLast(START);
        seen.add(START);
        int expanded = 0;

        while (!queue.isEmpty()) {
            State s = queue.removeFirst();
            expanded++;

            if (isGoal(s)) {
                return Optional.of(reconstruct(
                        s, parent, expanded));
            }

            for (Transition tr : neighbors(s)) {
                State next = tr.next();
                if (seen.add(next)) {
                    parent.put(next,
                            new Parent(s, tr.action(), tr.cost()));
                    queue.addLast(next);
                }
            }
        }

        return Optional.empty();
    }

    // astar=false: Dijkstra. astar=true: A*.
    // Every transition costs at least 1 in this map.
    static Optional<Result> leastCost(boolean astar) {
        Map<State, Long> dist = new HashMap<>();
        Map<State, Parent> parent = new HashMap<>();

        PriorityQueue<Node> pq = new PriorityQueue<>(
                Comparator.comparingLong(Node::priority)
                        .thenComparingLong(Node::serial));

        long serial = 0;
        dist.put(START, 0L);
        pq.add(new Node(
                START,
                0L,
                astar ? manhattan(START) : 0L,
                serial++));

        int expanded = 0;

        while (!pq.isEmpty()) {
            Node entry = pq.poll();
            Long best = dist.get(entry.state());

            // Ignore an outdated queue entry.
            if (best == null || entry.g() != best) {
                continue;
            }

            State s = entry.state();
            expanded++;

            if (isGoal(s)) {
                return Optional.of(reconstruct(
                        s, parent, expanded));
            }

            for (Transition tr : neighbors(s)) {
                long candidate = Math.addExact(
                        entry.g(), tr.cost());
                State next = tr.next();

                Long previous = dist.get(next);
                if (previous == null || candidate < previous) {
                    dist.put(next, candidate);
                    parent.put(next,
                            new Parent(s, tr.action(), tr.cost()));

                    long priority = Math.addExact(
                            candidate,
                            astar ? manhattan(next) : 0L);
                    pq.add(new Node(
                            next, candidate, priority, serial++));
                }
            }
        }

        return Optional.empty();
    }

    private static String displayState(State s) {
        return "(" + s.row() + "," + s.col()
                + ",key=" + (s.hasKey() ? 1 : 0) + ")";
    }

    private static List<String> displayPath(
            List<State> states) {

        List<String> text = new ArrayList<>();
        for (State s : states) {
            text.add(displayState(s));
        }
        return List.copyOf(text);
    }

    public static void main(String[] args) {
        Result bfs = bfsFewestMoves().orElseThrow();
        Result dijkstra = leastCost(false).orElseThrow();
        Result aStar = leastCost(true).orElseThrow();

        System.out.println("BFS moves = " + bfs.moves());
        System.out.println("BFS cost = " + bfs.totalCost());
        System.out.println("BFS actions = " + bfs.actions());
        System.out.println("BFS expanded = " + bfs.expanded());

        System.out.println(
                "Dijkstra moves = " + dijkstra.moves());
        System.out.println(
                "Dijkstra cost = " + dijkstra.totalCost());
        System.out.println(
                "Dijkstra actions = " + dijkstra.actions());
        System.out.println(
                "Dijkstra expanded = " + dijkstra.expanded());
        System.out.println(
                "Dijkstra states = "
                + displayPath(dijkstra.states()));

        System.out.println("A* cost = " + aStar.totalCost());
        System.out.println("A* moves = " + aStar.moves());
        System.out.println("A* expanded = " + aStar.expanded());
        System.out.println(
                "A* agrees with Dijkstra = "
                + (aStar.totalCost() == dijkstra.totalCost()));

        State noKey = new State(2, 2, false);
        State hasKey = new State(2, 2, true);

        System.out.println(
                "without key can enter door = "
                + canMove(noKey, "R"));
        System.out.println(
                "with key can enter door = "
                + canMove(hasKey, "R"));
        System.out.println(
                "same coordinate different states = "
                + !noKey.equals(hasKey));
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac StateSpaceSearchDemo.java
java StateSpaceSearchDemo
~~~

**Exact stdout** with the program's R,D,L,U order and priority-queue tie-breaking:

~~~text
BFS moves = 8
BFS cost = 11
BFS actions = [R, R, D, D, R, R, U, U]
BFS expanded = 19
Dijkstra moves = 10
Dijkstra cost = 10
Dijkstra actions = [D, D, R, R, U, D, R, R, U, U]
Dijkstra expanded = 18
Dijkstra states = [(0,0,key=0), (1,0,key=0), (2,0,key=0), (2,1,key=0), (2,2,key=0), (1,2,key=1), (2,2,key=1), (2,3,key=1), (2,4,key=1), (1,4,key=1), (0,4,key=1)]
A* cost = 10
A* moves = 10
A* expanded = 13
A* agrees with Dijkstra = true
without key can enter door = false
with key can enter door = true
same coordinate different states = true
~~~

### Why is the Java example self-contained?

- A single public class StateSpaceSearchDemo, matching the .java filename; no libraries outside the JDK required.
- State is an immutable record; HashMap/HashSet properly distinguishes row,col,hasKey.
- Transition has next,action,cost; the algorithms share neighbors.
- BFS marks states on enqueue and finds the minimum number of steps.
- Dijkstra/A* use a priority queue and check for stale entries before expanding.
- Parent is updated **only when an improving path is found**, allowing reconstruction of a valid path.
- Optional.empty() represents when no goal is reachable; main uses orElseThrow because the sample map has a solution.
- Math.addExact detects long overflow in total cost instead of silently turning positive numbers negative.
- Neighbor generation order is fixed so the paths and expanded counts in stdout are reproducible.

**Reminder:** changing the direction order can change the printed path in case of ties and the expanded count, but does not change BFS's minimum step count or Dijkstra/A*'s minimum total cost if the model and assumptions remain valid.

## 13. Correctness proof: model first, algorithm second

### Soundness of transitions

Every transition generated by neighbors only moves to one of the four adjacent cells, within bounds, not a wall, and without violating the door's key requirement. Upon entering K, hasKey is updated properly; cost reflects the destination cell. Hence every transition in the implicit graph is **a genuinely valid action** of the problem.

### Completeness of transitions

The problem allows only four directions. neighbors checks all four directions and skips only invalid actions. Thus every valid action in the problem has a corresponding transition. Every valid action sequence therefore maps to a path in the state graph, and vice versa.

### State sufficiency

Coordinates determine the position and adjacent cells, while hasKey determines door entry; no other historical information affects future steps. Thus the model satisfies the Markov property. Removing hasKey breaks this property immediately at (2,2).

### BFS is correct for step count

BFS expands states in increasing order of edge count. Because each action corresponds to one edge, popping a goal for the first time yields a path with the fewest actions. It does not claim to minimize weighted total cost.

### Dijkstra is correct for total cost

Every cost in the map is 1 or 4, which are non-negative. By Dijkstra's invariant, when popping a state with the smallest valid g, no unexplored path can decrease g. Therefore the first goal popped has optimal total cost.

### A* is correct with the specific heuristic

Manhattan is a lower bound on the number of steps because each action moves by one cell. Each action costs at least 1, so Manhattan never exceeds the true cost. For every transition, Manhattan decreases by at most 1 and cost≥1, so h is consistent. A* stops when a goal is popped at optimal cost.

### The reconstructed path is real

Each state's parent is recorded only from a valid transition. reconstruct traces back to start, reverses the order, and sums the exact step costs. Every consecutive pair of states in the solution is therefore a valid step, and totalCost matches the sum of the steps.

## 14. Complexity: depends on actual state count, not just map dimensions

Let N be the number of reachable states, M be the number of transitions generated among reachable states, b be the maximum number of candidate actions, and d be the solution length.

| Algorithm | Time | Auxiliary space |
| --- | --- | --- |
| BFS | O(N+M) | O(N) for seen, queue, parent |
| DFS with deduplication | O(N+M) | O(N) |
| 0–1 BFS | O(N+M) | O(N) |
| Heap Dijkstra | O((N+M) log(N+1)) under standard bounds | O(N+M) with duplicate queue entries |
| Consistent A* | Depends on heuristic and expanded states; worst-case can be large | O(N+M) if keeping best, heap, and parent |
| Explicit Bellman–Ford | O(NM) | O(N), excluding graph storage |

For an H×W grid with a boolean hasKey, N≤2HW and M≤4N because there are at most four single-cell movement actions. With k independent keys, the bound N≤HW·2^k can become too large.

**Java memory:** HashMap<State,Long>, records, Node, and PriorityQueue carry object/boxing overhead. If the state domain is small, one can encode stateId and use primitive dist/parent arrays, but only when proven that the encoding **does not merge two distinct states**.

BFS/Dijkstra/A* can stop early upon finding a goal according to each algorithm's criteria. There is no need to build the entire graph once an optimal solution is found. However, a problem requiring **counting all optimal paths** or enumerating all reachable states has different requirements and may need full exploration.

## 15. Extending the model with time and resources

### Periodic time

If a door opens at times where t mod p belongs to a specific set, the same position at two different phases can have different valid moves:

~~~text
State = (row, col, timeModP)
Next phase = (timeModP + actionDuration) mod p
~~~

If time costs depend on absolute hours rather than just the cycle phase, timeModP may not be enough; you must prove the state still determines the future.

### Battery, fuel, and quotas

If a robot has battery R, an action consuming d battery is only valid when remainingBattery≥d:

~~~text
State = (position, remainingBattery)
Next battery = remainingBattery - d
~~~

When minimizing time under a battery limit, multiple (time,battery) labels at the same position may be needed. You must not keep only a single dist[position] if a label with less time but less battery **does not dominate** the other label.

### Switches and permanently changing doors

If there are n toggle switches, the state can be (position,maskSwitches). A switch-pressing action flips one bit. The space grows as 2^n; you must check whether n is small enough and whether symmetries or reduction rules exist.

### WAIT and cost 0

A WAIT action may be necessary if time affects move validity. If WAIT changes no state fields yet has positive cost, it never improves an optimal path. If there are cost-0 transition cycles, Dijkstra remains valid under non-negative costs, and strict relaxation prevents infinite loops merely from equal dist values.

However, **counting all optimal paths** with zero-cost cycles can allow infinitely many walks; that is a separate issue.

### Stochastic actions

If entering a cell has a probability of failure, transitions are no longer a simple deterministic function. One may need MDPs, policies, and expected costs. Do not take a single minimum-cost path and assume it is the optimal expected solution.

## 16. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| State only has position even though keys are needed | Merges two future possibilities | Add hasKey/bitmask |
| Putting the entire path into the state | Semantically duplicate states | Store parent separately |
| Checking visited by position on resource problems | Drops valid paths | Hash by full state |
| Forgetting door D entry condition | Invalid path | Explicit precondition |
| Forgetting to update hasKey when entering K | May report no solution | Effect occurs immediately on entry |
| Charging cost by source cell instead of destination cell | Total cost mismatch | One consistent convention |
| Using BFS when costs differ | Fewer steps but expensive | Dijkstra or A* |
| Dijkstra marking visited on push | Misses cheaper path found later | Use dist and stale check |
| Dijkstra with negative edges | Optimality not guaranteed | Bellman–Ford or another model |
| A* using Manhattan with cheap teleports | h overestimates | Redesign lower bound |
| A* stopping when goal is newly enqueued | Can stop too early | Stop only when valid goal is popped |
| Forgetting to update parent when a better path is found | Path and dist mismatch | Update parent on relax |
| Confusing a single goal with a goal predicate | Misses valid goals | Goal(s) per problem statement |
| Hash omits important fields | Semantic collision | equals/hashCode on full state |
| Mutable key in HashMap | State cannot be found again | Immutable record |
| Mixing up row/col, x/y | Wrong navigation | Standardize coordinate order |
| Not deduplicating states | Infinite traversal around cycles | Visited or best dist |
| Not validating legal actions | Generates out-of-domain states | neighbors filters immediately |
| Summing costs in int on long paths | Overflow | long + addExact |
| Assuming all theoretical states are reachable | Misjudges space size | Expand only valid states |
| Not storing transition cost in parent | Cannot verify trace | Parent stores action/cost |
| Not handling no-solution | Crash or fake path | Optional.empty |
| Counting solutions with zero-cost cycles as finite paths | Possibly infinite optimal walks | Clarify simple paths vs. walks |

## 17. Testing rules before testing algorithms

When encountering a state search problem, test the **transition function independently** first. If neighbors is wrong, BFS/Dijkstra/A* can all agree with each other while solving the wrong original problem.

### Hand-checked tests on the map

~~~text
State(0,0,false):
  R -> State(0,1,false), cost=1
  D -> State(1,0,false), cost=1

State(0,1,false):
  R -> State(0,2,false), cost=4
  D -> INVALID (wall)

State(2,2,false):
  R -> INVALID (door locked)
  U -> State(1,2,true), cost=1

State(2,2,true):
  R -> State(2,3,true), cost=1
~~~

### Invariants of the returned path

For a Result with states and actions:

1. states.size()==actions.size()+1.
2. First state is START, last state satisfies Goal.
3. Every transition (states[i],actions[i],states[i+1]) is valid.
4. Sum of step costs equals totalCost.
5. No state is in a wall or out of bounds.
6. Door D is entered only when the key is held.
7. Once hasKey is true, it never reverts to false in a permanent-key model.
8. No multi-cell jumps occur on a map allowing only four directions.

### Independent oracle for total cost

With the 3×5 map having at most 30 theoretical states, one can enumerate the explicit state graph and run **Bellman–Ford** to determine the optimal cost. The result must equal 10, matching Dijkstra and A*. For step count, use explicit BFS and verify 8.

You should verify transitions with the hand-checked table above before using the same neighbors function to build the oracle graph; otherwise both algorithms would share the same modeling bug.

### Testing the heuristic

For every transition s→t:

~~~text
h(goal)=0
h(s) <= cost(s,t) + h(t)
~~~

Compare Manhattan against the true cost distance from each state to the goal on a small graph to check h≤exactRemainingCost. If cost-0 moves or teleports are added, rerun verification; the old heuristic may no longer be valid.

### Testing data variations

- Change M to cost 1: BFS and Dijkstra can both achieve an 8-step, cost-8 path.
- Increase M's cost: Dijkstra favors the detour even more; BFS still only counts steps.
- Remove K: door D cannot be opened, and the problem can become unsolvable.
- Change D to an empty cell: the path may not need the key, and the state can be simpler.
- Add another key: must expand state to a bitmask.
- Add cost 0: Dijkstra remains correct, while Manhattan may become inadmissible.
- Add teleports: step count and cost change; recheck the heuristic.
- Change direction order: optimal cost/steps do not change, though printed path and expanded count may differ.
- Create an unreachable map: must return Optional.empty().
- State with resources or time: test two states at the same position with different future conditions.

## 18. Practice exercises

1. List the states, actions, preconditions, and effects of the 3×5 map.
2. For (2,2,false) and (2,2,true), explain why they cannot be merged.
3. Trace BFS and record the 8-step path and total cost 11.
4. Trace Dijkstra and record the 10-step path and total cost 10.
5. Change M's cost to 1 and rerun; do BFS and Dijkstra get the same optimal path?
6. Add a WAIT action of cost 1. Why does it not help in a static map with no time rules?
7. Add a separate PICK_UP action at K with cost 1; update state and transitions.
8. Modify D to consume the key upon passing through; check whether the model is still correct.
9. Add two key types, use a bitmask, and estimate the number of states.
10. Write a function to print the steps (from,action,to,cost) of Result.
11. Write a version without storing parent when only the optimal cost is needed.
12. Prove that BFS with only visited[row][col] can fail when keys or batteries exist.
13. Build the explicit state graph and use Bellman–Ford to cross-check Dijkstra.
14. Prove Manhattan is admissible/consistent when every step moves one cell with cost≥1.
15. Add a teleport from start to near the goal with cost 1 and find the flaw in the old heuristic.
16. Add a cost-0 step, change A* to h=0, and compare with Dijkstra.
17. Implement 0–1 BFS for a graph with weights only 0 or 1.
18. Add remainingBattery and a battery-consumption precondition when crossing M.
19. Add timeMod3 for a door opening only every three steps; is a WAIT action needed?
20. Write a validator checking a path against neighbors and total cost.
21. Encode state (row,col,hasKey) as an integer id and prove it is injective.
22. Change direction order from R,D,L,U to D,R,U,L; compare path/expanded.
23. Draw the state graph of a 2×2 maze with a key, compared to the search tree.
24. Design the state for a scheduling problem with completed tasks (bitmask) and current machine.
25. Explain why minimizing time with a battery constraint requires multiple Pareto labels.
26. Give a problem with stochastic action failures and explain why a policy is needed instead of a single path.

## 19. Implementation checklist

- Have you defined a **state with enough information** for all future actions?
- Is the state separated from the path and g cost?
- Are action preconditions and effects checked consistently?
- Does the transition cost measure the exact quantity the problem asks for?
- Have you distinguished minimizing steps from minimizing total cost?
- Are there states with the same position but different resources, keys, or time?
- Are Start and Goal(s) clear, including when multiple goal states exist?
- With varying costs, did you use Dijkstra/A* instead of BFS?
- For A*, is the heuristic truly a lower bound and consistent?
- Are dist/visited hashed by the **full state**?
- Is parent updated upon improvement and reconstructed correctly?
- Have you bounded the state space size and memory limits?
- Have you checked unsolvable graphs, cost 0, overflow, and edge cases?
- Have you tested transitions with hand examples and used an independent oracle on a small state graph?

## 20. Conclusion

To solve a **state-space search** problem, you need an accurate model before picking an algorithm. The **state** holds enough information to determine the future; an **action** is a valid operation with preconditions and effects; the **transition cost** defines the quantity to optimize. Together they form an implicit state graph, where BFS minimizes **the number of actions**, while Dijkstra or A* (with a proper heuristic) minimizes **non-negative total cost**.

On the map with mud, a key, and a door, BFS takes **8 steps costing 11**, whereas Dijkstra and A* take **10 steps costing 10**. The same coordinate (2,2) **before and after picking up the key** constitutes two distinct states. That example illustrates the two most important rules: **do not equate step count with total cost**, and **do not merge two situations with different future action capabilities into the same state**.
