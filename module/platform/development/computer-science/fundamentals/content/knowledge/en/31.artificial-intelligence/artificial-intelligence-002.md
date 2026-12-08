# Knowledge Representation, Search, and Goal-Directed Decision Making

An artificial intelligence (AI) system does not simply receive data and produce an answer. When acting in an environment, a system needs to know **what is currently true**, **what actions can be taken**, **which actions lead to its goal**, and **which option to choose when multiple alternatives exist**. Three tightly coupled capabilities are **knowledge representation**, **search**, and **goal-directed decision making**.

This lesson connects these ideas to logic, graphs, algorithms, data structures, and complexity — the foundations of computer science. Our running example is a warehouse delivery robot: the robot is at location `S`, needs to reach location `G`, must travel through valid corridors, and wants to reduce travel cost.

**After this lesson, you will be able to:**

- Distinguish data, knowledge, state, inference rules, and goals.
- Model an AI problem using states, actions, state transitions, goal conditions, and costs.
- Explain when to use BFS, DFS, uniform-cost search (UCS/Dijkstra), or A*.
- Understand the role of heuristics, constraints, uncertainty, and utility functions in decision making.
- Read and run a Python example for finding an optimal path with A*, and recognize limitations when applying it to real systems.

## 1. Knowledge Representation: Turning Information into Something a Machine Can Use

### 1.1. Data, Information, Knowledge, and State

Data can be a record like `("S", "A", 2)`. When we know the three fields represent *start point*, *end point*, and *cost*, we understand there is a corridor from `S` to `A` with cost `2`. When combined with a rule such as "the robot may only enter a safe zone if it has enough battery," the system has **actionable knowledge for reasoning**.

We should distinguish these components:

| Component | Question Answered | Warehouse Example |
|---|---|---|
| Fact | What is currently or has been confirmed? | There is a corridor from `S` to `A`, cost `2` |
| Rule | From what is known, what can be inferred? | If a corridor exists, the target is safe, and battery is sufficient, movement is possible |
| Constraint | What must strictly be obeyed? | Do not enter locked zones |
| State | What situation is the environment currently in? | Robot is at `S`, with `10` battery units left |
| Goal | When is the task considered complete? | Robot reaches `G` |
| Cost/utility | Which option is preferable? | Minimize time, energy, or risk |

Some facts remain stable for a relatively long time (corridor layout); others change continuously (robot position, blocked zones, battery). Without distinguishing them, a system can easily use stale data to make new decisions.

### 1.2. Forms of Knowledge Representation

No single representation suits every problem best. The choice depends on the kinds of questions the system must answer.

| Representation | Typical Form | Suitable For | Limitations to Remember |
|---|---|---|---|
| Propositional logic | `At_S ∧ Safe_A ⇒ CanMove_S_A` | Simple rules, clear true/false values | Number of propositions grows rapidly with many objects |
| Predicate logic and rules | `Connected(x,y,c) ∧ Safe(y) ⇒ …` | Generalizing rules across many objects | Inference can be expensive; semantics must be consistent |
| Knowledge graphs | Nodes are entities, edges are relations | Relationships among people, objects, places, concepts | Stored relationships do not automatically guarantee valid reasoning |
| Frames/ontologies | Object types, attributes, inheritance relations | Domains with stable vocabulary and taxonomy | Easily grows complex when modeling exceptions |
| Probabilistic models | `P(SensorOK \mid Reading)` | Noisy sensors, uncertain information | Requires appropriate probability assumptions and estimates |
| Vectors/embeddings | Representing objects as numeric sequences | Similarity search, semantic ranking | Proximity in vector space does not mean logical correctness |

Example of a relational and rule-based knowledge base (illustrative syntax, not tied to a specific programming language):

~~~text
Connected(S, A, 2)
Connected(A, C, 2)
Safe(A)
Safe(C)
At(Robot, S)
Battery(Robot, 10)

CanMove(r, x, y) ←
    At(r, x) ∧ Connected(x, y, cost)
    ∧ Safe(y) ∧ Battery(r) >= cost
~~~

From `At(Robot,S)`, `Connected(S,A,2)`, `Safe(A)`, and `Battery(Robot,10)`, the rule allows inferring that the robot **can** move from `S` to `A`. However, concluding *can move* is not the same as *has moved*. Upon execution, the system must also update the state: position becomes `A` and battery decreases accordingly.

With rule-based knowledge, **forward chaining** starts from facts to derive new consequences, whereas **backward chaining** starts from a query or goal to prove and searches for the necessary premises. These are two common inference directions in expert systems and planning systems.

### 1.3. Missing Information Does Not Mean False

Suppose there is no fact `Blocked(C)` yet. We **cannot automatically conclude** that `C` is safe if the database might not be up to date. Two common assumptions apply:

- **Closed-world assumption:** anything absent from the data source is treated as false, *when the data source is assumed to be complete*.
- **Open-world assumption:** anything unknown remains unknown; missing facts do not allow negation.

A robot control system might use a list of confirmed safe zones or check sensors before moving. That avoids confusing "no warning seen" with "definitely no danger."

Practical knowledge also requires **provenance, update timestamps, and confidence levels**. A map stored in a database might have been accurate yesterday but wrong once a warehouse door was just locked; sensors may be fresher yet noisier. Good representation helps the system recognize and handle such differences.

## 2. From Knowledge to Search Problems

A knowledge base describes the world. To **plan actions**, we must describe how the world can change.

A search problem typically has these components:

- **State space `S`:** possible situations that can occur.
- **Initial state `s₀`:** starting point of the process.
- **Valid actions `A(s)`:** what can be done in state `s`.
- **Transition function `T(s,a)`:** state after performing action `a` in `s` (in a deterministic model).
- **Goal test `Goal(s)`:** condition to stop with success.
- **Cost `c(s,a)`:** resource or loss for each action.

A **solution** is a sequence of valid actions transforming the initial state into a goal state. When costs exist, we also want a solution that performs well under the chosen criterion.

### 2.1. Warehouse Corridor Graph Example

Consider the directed diagram below. Each edge represents an allowed direction of movement; the label beside it is the cost, not necessarily geometric distance:

~~~mermaid
flowchart LR
    S((S)) -->|2| A((A))
    S -->|5| B((B))
    A -->|2| C((C))
    A -->|9| G((G))
    B -->|1| C
    B -->|6| G
    C -->|3| G
~~~

Simplified problem: the robot starts at `S`, the goal is `G`, no paths are forbidden yet, and all costs are non-negative.

Complete paths that can be compared:

| Path | Total Cost |
|---|---:|
| `S → A → C → G` | `2 + 2 + 3 = 7` |
| `S → B → C → G` | `5 + 1 + 3 = 9` |
| `S → A → G` | `2 + 9 = 11` |
| `S → B → G` | `5 + 6 = 11` |

The best path under the objective of *minimum total cost* is **`S → A → C → G`, cost `7`**. Fewer steps does not necessarily mean cheaper: `S → A → G` has only two edges yet costs `11`.

### 2.2. Is "Location" Enough to Describe a State?

If the robot only needs to reach `G` and every edge is always traversable at a fixed cost, state can be represented by location alone: `s = location`.

If it must manage battery and pick up a package, the state needs to be expanded, for example:

~~~text
state = (location, battery, carrying_package)
initial = (S, 10, False)
goal(state) = (state.location == G and state.carrying_package == True)
~~~

We also need a `PickUp` action at `G` with specific preconditions and effects. If energy is consumed on every move, `battery` must change as well. Two situations both at `A` but with `8` versus `1` units of battery are **not equivalent** when assessing reachability of the goal.

Consequently, the **knowledge graph** and the **search state graph** are not necessarily identical: a knowledge graph may connect *locations* via a "has corridor" relation, whereas a search graph connects *complete states* via valid actions. With `n` locations, `k` battery levels, and a binary "carrying package" variable, the theoretical number of states can reach `2nk` before pruning unreachable states. Increasing state variables inflates the search space — a form of **combinatorial explosion**.

## 3. Basic Search Strategies

General graph search procedure: place the initial state into the **frontier** (states waiting to be explored), pop a state, check the goal test, generate successor states, and record seen states along with their best known cost when needed. The **order of popping from the frontier** is the core difference between strategies.

| Algorithm | How the Next State Is Chosen | When Appropriate | Optimality Guarantee |
|---|---|---|---|
| BFS — breadth-first search | FIFO queue, expanding by step count | Every action has equal cost | Yes, by edge count when all edge costs are equal |
| DFS — depth-first search | LIFO stack/recursion, going deep first | Exploration, checking solution existence; small memory when traversing trees | No guarantee |
| UCS / Dijkstra | Priority queue ordered by path cost `g(n)` | Edges have non-negative cost, shortest path needed | Yes, under standard problem conditions |
| Greedy best-first | Prioritizes remaining estimate `h(n)` | Wants to head toward goal quickly, accepting uncertain quality | No guarantee |
| A* | Prioritizes `f(n) = g(n) + h(n)` | Reliable heuristic available and optimal path desired | Yes, with suitable heuristic and state handling |

In the example graph, BFS may find the two-edge path `S → A → G` with cost `11` before the three-edge path `S → A → C → G` with cost `7`. BFS suits **fewest steps**, whereas UCS/Dijkstra suits **lowest cost**.

### 3.1. Complexity and Data Structures

For an explicitly stored finite graph with `V` vertices and `E` edges:

- BFS and DFS generally run in **`O(V + E)`**; adjacency lists support efficient neighbor lookups. BFS uses a queue, while DFS uses a stack or call stack.
- Dijkstra with an adjacency list and a binary-heap priority queue typically runs in **`O((V + E) log V)`** in standard implementations. Extract-min and priority update operations determine performance.
- A* also uses a priority queue, though the number of states explored depends heavily on heuristic quality; in very large state spaces, both time and memory can grow exponentially with solution depth.

For a search tree with average branching factor `b` per step and a solution at depth `d`, BFS may examine roughly `O(b^{d+1})` nodes in the worst case. This observation explains why practical planning problems need compact state representations, duplicate-state elimination, pruning, and heuristics.

**Note:** BFS/DFS do not directly optimize varying edge costs; standard Dijkstra and A* implementations assume **non-negative** edge costs. If negative costs exist, separate algorithms and conditions—such as Bellman–Ford for appropriate shortest-path problems—must be considered.

## 4. A*: Combining Past Cost with Remaining Estimate

A* selects the node with the smallest value of:

\[
f(n) = g(n) + h(n)
\]

Where:

- `g(n)` is the best cost found so far from the initial state to `n`.
- `h(n)` is the **estimated** remaining cost from `n` to the goal.
- `f(n)` is the estimated total cost if the path continues through `n`.

The heuristic must be meaningful for the problem. On a geometric map, straight-line distance to the destination can be a heuristic for **distance**, but is not automatically a lower bound for **time** without accounting for units and speed. For our graph example, choose:

| Node | `h(n)` | Actual Optimal Remaining Cost |
|---|---:|---:|
| `S` | 6 | 7 |
| `A` | 5 | 5 |
| `B` | 4 | 4 |
| `C` | 3 | 3 |
| `G` | 0 | 0 |

This heuristic is **admissible** because it never overestimates the optimal remaining cost. It is also **consistent** because every edge `u → v` satisfies `h(u) ≤ c(u,v) + h(v)`, with `h(G) = 0`. Consistency helps ensure that when expanding nodes in A* on a graph with non-negative costs, optimal costs are processed systematically.

A* progresses as follows (`g`, `h`, `f` values when selected for expansion):

| Selected Node | `g` | `h` | `f` | What Happens |
|---|---:|---:|---:|---|
| `S` | 0 | 6 | 6 | Discovers `A` with `f=7` and `B` with `f=9` |
| `A` | 2 | 5 | 7 | Discovers `C` with `g=4, f=7`; `G` with `g=11` |
| `C` | 4 | 3 | 7 | Updates path to `G` from `11` down to `7` |
| `G` | 7 | 0 | 7 | Reaches goal, reconstructs path |

### 4.1. Implementing A* in Python

The example below uses a dictionary for the adjacency list, `heapq` as a priority queue, `best_cost` to track best `g`, and `parent` to reconstruct the path:

~~~python
import heapq

graph = {
    "S": [("A", 2), ("B", 5)],
    "A": [("C", 2), ("G", 9)],
    "B": [("C", 1), ("G", 6)],
    "C": [("G", 3)],
    "G": [],
}

heuristic = {"S": 6, "A": 5, "B": 4, "C": 3, "G": 0}


def a_star(graph, start, goal, h):
    # Each entry: (f = g + h, g, node name).
    frontier = [(h[start], 0, start)]
    best_cost = {start: 0}
    parent = {start: None}

    while frontier:
        _, current_cost, current = heapq.heappop(frontier)

        # heapq lacks decrease-key: skip outdated entries.
        if current_cost != best_cost.get(current):
            continue

        if current == goal:
            path = []
            node = current
            while node is not None:
                path.append(node)
                node = parent[node]
            return path[::-1], current_cost

        for neighbor, edge_cost in graph.get(current, []):
            if edge_cost < 0:
                raise ValueError("A* in this example requires non-negative costs")

            new_cost = current_cost + edge_cost
            if new_cost < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_cost
                parent[neighbor] = current
                heapq.heappush(
                    frontier,
                    (new_cost + h[neighbor], new_cost, neighbor),
                )

    return None, float("inf")


path, cost = a_star(graph, "S", "G", heuristic)
print(path, cost)
# ['S', 'A', 'C', 'G'] 7
~~~

**Reading the output:** A* finds path `S → A → C → G` with total cost `7`. If a node gets a cheaper path, `best_cost` and `parent` are updated; older entries remaining in the heap are skipped when popped. With an admissible heuristic and the ability to update better paths as shown, the result remains optimal when search conditions hold; the consistent heuristic in this example keeps expansions straightforward.

Try setting every `h(n) = 0`: then `f(n) = g(n)`, and A* behaves like uniform-cost search (Dijkstra on this graph problem). Conversely, an **overestimating** heuristic can cause A* to lose its optimal-path guarantee.

The function above is illustrative code: it assumes a finite graph, heuristic values for all nodes, and non-negative costs. In production systems, resource limits, malformed input handling, runtime map updates, and failed action execution must also be handled.

## 5. Goal-Directed Decision Making: Finding a Path Is Not the End

**Search** answers "what sequences of actions lead to the goal?"; **decision making** determines which goal to prioritize and selects actions respecting constraints, resources, and risks.

### 5.1. Goals, Hard Constraints, and Optimization Criteria

Suppose the robot is given three requirements:

1. **Goal:** reach `G` to pick up a package.
2. **Hard constraints:** do not enter blocked corridors; do not perform a move if battery is insufficient.
3. **Optimization criterion:** among valid paths, minimize total time or energy.

These components play different roles. If the corridor through `C` is forbidden, we must **remove** edges into `C` from the set of valid actions. Now `S → A → G` and `S → B → G` both cost `11`; the original cost-`7` path is no longer permitted.

We should not trade off an **absolute safety rule** merely by assigning it a "high cost penalty": a violating plan could still be selected if other costs become large enough. For hard constraints, filter out invalid options **first**, then optimize over the remaining set.

When multiple soft objectives exist (time, energy, noise), priority ordering or a weighted objective function can be used after normalizing quantities to comparable scales:

\[
J(\text{plan}) =
w_t \cdot \text{Time}(\text{plan})
+ w_e \cdot \text{Energy}(\text{plan})
+ w_r \cdot \text{Risk}(\text{plan})
\]

Weights express **chosen priorities**; they do not emerge automatically from the algorithm. Changing weights can change which path is "best," so criteria must be agreed upon with real requirements before searching.

### 5.2. Decision Making Under Action Uncertainty

In the graph example, traversing an edge was assumed to always bring the robot to the target node. In real life, wheels can slip, sensors can err, or a door can close mid-trip. Then a deterministic transition model `T(s,a)` is insufficient; probabilities `P(s' \mid s,a)` may be needed.

A common model is the **Markov Decision Process (MDP)**: at state `s`, an agent picks action `a`, receives immediate utility/reward `r(s,a)`, and transitions to state `s'` according to a probability distribution. When optimizing long-term utility with discount factor `0 ≤ γ < 1`, the optimality principle takes the form:

\[
V^*(s) =
\max_{a \in A(s)}
\left[r(s,a) +
\gamma \sum_{s'} P(s' \mid s,a)V^*(s')\right]
\]

The key takeaway of this formula: actions are evaluated not only by immediate outcomes, but also by the **expected value of subsequent states**. In environments where the true state is not fully observable, the system also needs to maintain a belief distribution over states (the idea behind a **POMDP**) rather than assuming sensor readings are always accurate.

Not every problem requires an MDP/POMDP. When actions are deterministic, maps are small, and costs are clear, pathfinding with Dijkstra or A* is usually simple and effective enough. When the environment is dynamic, change detection and **replanning** mechanisms should be added.

### 5.3. Cycle of a Goal-Directed Agent

~~~mermaid
flowchart TD
    O[Observe environment] --> K[Update knowledge and state]
    K --> G[Check goal and constraints]
    G --> P[Search or plan]
    P --> D[Select valid action]
    D --> X[Execute action]
    X --> F[Receive feedback and measure new state]
    F --> O
    G -->|Goal reached| Done([Complete])
~~~

The robot may precompute `S → A → C → G`. Yet upon arriving at `A`, if a sensor reports `C` is locked, the robot must update its knowledge and search again for a valid path. A **plan** is an intention based on a model; **actual execution** must be confirmed by fresh observations.

Two complementary control policies exist here:

- **Reactive:** responds rapidly to immediate events, such as stopping at once when an obstacle is detected.
- **Deliberative:** weighs longer-term goals, such as recomputing a path to a storage shelf.

A practical system often combines both: a short-timescale reactive safety layer and a planning layer that finds an overall strategy.

## 6. Connection to Computer Science Foundations

Knowledge representation, search, and decision making can be viewed as an information-processing pipeline. Each link relies on fundamental concepts from computer science.

| Foundation | Concrete Connection |
|---|---|
| Logic and computational thinking | Turning vague descriptions into checkable facts, rules, preconditions, and goal conditions |
| Graphs and data structures | Adjacency lists store corridors; queues, stacks, heaps, and hash maps organize the frontier and visited states |
| Algorithms and complexity | For the same problem, BFS, Dijkstra, and A* differ in expansion order, results, and resource consumption |
| Databases | Storing facts, relations, map versions, and timestamps; queries supply facts to the reasoning engine |
| Operating systems | Managing memory for large search spaces, bounding processing time, and prioritizing tasks needing fast reaction |
| Computer networks | State from sensors or map services incurs latency, may drop packets, or arrive out of order; data freshness must be evaluated |
| Software testing | Verifying safety rules, comparing optimal paths on sample graphs, and testing unreachable-goal cases |

For instance, a database can return active corridors; a logic module uses them to determine valid actions; A* finds a path; the control program dispatches commands; a monitor receives feedback and updates state. These components need **consistent data contracts**: what units measure cost, when state expires, and who is responsible for marking blocked paths.

## 7. Common Mistakes and How to Check the Model

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating "no blocked fact" as proof of safety | System enters unverified areas | Distinguish false/true/unknown; require explicit safety confirmation |
| Putting only location in state when battery or cargo matters | Distinct situations get conflated; solutions may be unexecutable | List every variable affecting validity and goals |
| Using BFS to optimize varying edge costs | Chooses fewer edges at higher total cost | Use UCS/Dijkstra or A* with accurate costs |
| Using an overestimating heuristic and claiming optimality | A*'s optimality guarantee is lost | Verify lower-bound property and consistency if needed |
| Treating a computed plan as a completed action | Falsely reports completion when execution fails | Verify the new state after acting |
| Optimizing speed while ignoring hard constraints | Chooses rule-violating plans | Filter for valid actions before ranking |
| Assuming maps and knowledge never change | Plans become stale in changing environments | Use timestamped data, observations, and replanning |

When designing a goal-directed agent, check step by step: **does knowledge have clear provenance and semantics; does state include sufficient variables; do actions have accurate preconditions and effects; is the goal testable; are costs in consistent units; does the algorithm meet optimality and resource bounds; and can the system handle runtime changes?**

## 8. Connecting the Whole Example

For the warehouse robot, the problem-solving steps link directly together:

1. **Knowledge representation:** store corridors, costs, safe zones, current position, and remaining battery.
2. **Reasoning:** apply rules to determine which moves are valid from each state.
3. **Search modeling:** define initial state, action set, state transitions, goal `G`, and path cost.
4. **Search:** run A* with a valid heuristic to find `S → A → C → G`, cost `7` on the initial map.
5. **Decision making:** verify constraints before choosing actions; if `C` is locked, switch to another valid alternative.
6. **Execution and feedback:** observe position and corridor status, update knowledge, and replan when necessary.

**Core message:** to make a machine act purposefully, we need clear models of *what the world is*, *what can change*, *how the goal is defined*, and *what makes a choice good*. Knowledge representation lays the groundwork for reasoning; search explores possibilities; and decision making incorporates goals, constraints, and uncertainty into choosing actions.
