# Modeling States and Transitions in Algorithms

## 1. Why Model States?

Many problems cannot be solved by looking only at a single current value: a robot must remember whether it has picked up a key; a game must remember where the pieces are; an order system must know whether an order is pending, paid, or canceled. To design an algorithm, we need to represent the system's **state** and the valid **transitions** from one state to another.

- **State** is the set of information sufficient to determine the actions that can be performed next and their outcomes.
- **Transition** is the change of state after an action or event, with clear applicability conditions.
- **State space** is the set of all representable states; the **state graph** has states as vertices and directed transitions as edges.
- **Path** is a sequence of states connected by valid transitions. Finding a solution often means finding a path from an initial state to a goal state.

The goal of modeling is not to describe every physical detail, but to retain exactly the information that can alter future decisions. A good state must have **sufficient information**, be **unambiguous**, and **avoid redundant variables**.

## 2. Basic Mathematical Model

A finite state-transition system can be denoted:

**M = (S, I, A, T, G, c)**

| Component | Meaning |
| --- | --- |
| **S** | Set of representable states. |
| **I ⊆ S** | Set of initial states; many problems have only one start state. |
| **A** | Set of actions or events. |
| **T ⊆ S × A × S** | Transition relation. A triple (s, a, s′) ∈ T means action a can be taken from s to reach s′. |
| **G ⊆ S** | Set of states satisfying the goal condition. |
| **c** (optional) | Cost of a transition, such as time, energy, or money. |

Write **s —a→ s′** when action a takes s to s′. Each action a can be described by:

1. **Guard / precondition** gₐ(s): the action is allowed only if the condition holds.
2. **Effect / post-state** fₐ(s): the state after performing the action.
3. **Invariant** Inv(s): a property that must hold in every reachable state.

In a deterministic model, when gₐ(s) holds, fₐ(s) returns a unique state. In a **nondeterministic** model, the same state and action can lead to multiple next states—for example, receiving a network response may succeed or fail. Nondeterminism does not mean the model is wrong: it can reflect inputs, the environment, or unresolved choices.

Let **Succ(s) = {s′ ∈ S | there exists a ∈ A: (s, a, s′) ∈ T}**. From here, the **reachability** problem asks whether a path exists from I to G; the **shortest path** problem further optimizes the number of steps or total cost. A goal state does not have to be a terminal sink with no outgoing edges: the algorithm can actively stop as soon as a goal is reached.

## 3. How to Choose the Right State

### 3.1. Information Must Suffice for Future Decisions

Consider a robot moving on a grid with one locked door and one key. If you only store position **(row, col)**, you do not know whether the robot can pass through the door when returning to the same cell. An appropriate state is **(row, col, hasKey)**. Two visits by the robot to the same coordinates with different values of hasKey are **two distinct states**, because future valid transitions differ.

Practical principle: if two histories lead to the same stored state, then all future choices and outcomes relevant to the problem must be identical. Otherwise, the model is missing state variables.

### 3.2. Do Not Store Derived Data or Data That Does Not Affect the Future

If finding the fewest steps using BFS, the **number of steps taken** is usually stored separately in a distance array or backtracking structure, rather than included in the state identifier key if it does not affect subsequent actions. Conversely, if the problem imposes a limit of at most 10 turns, the remaining turns may be part of the state because it determines which actions remain valid.

For example: a knight's position on an 8 × 8 chessboard can be encoded as the pair (r, c), with 0 ≤ r, c < 8. There is no need to store the entire prior move sequence when the rules depend only on the current square.

### 3.3. Define Ranges and Validity

Record data types, value domains, and constraints clearly. With a pair of jugs of capacity 4 liters and 3 liters, state (a, b) satisfies **0 ≤ a ≤ 4** and **0 ≤ b ≤ 3**. Since water amounts are measured in integer liters, the candidate set has at most **5 × 4 = 20** states. This is the number of representable states; the number of **actually reachable** states also depends on the transition rules.

If a state has multiple fields, consider an immutable type like a Java **record** so equality comparison, hashing, and insertion into a visited set are safe. Avoid using keys containing objects that are mutated after being added to a HashSet or HashMap.

## 4. Designing Transitions

A sound workflow:

1. Identify the **step unit**: one pour, one chess move, one network event, or one command execution?
2. List all meaningful actions, along with a **guard** checking when each may execute.
3. Write the effect on **all modified variables**; leave the remaining variables unchanged.
4. Ensure every outcome remains inside the valid state domain.
5. Define per-step cost, goal condition, and whether environment choices need representation.
6. Test boundary cases and verify no actions are missing or duplicated.

Two common ways to express transitions:

- **Transition function:** next = f(state, action), usable when every action produces at most one outcome. Guards must be checked before calling f.
- **Relation or successor generator:** successors(state) returns a list of (action, nextState) pairs; suitable for BFS, DFS, Dijkstra, and models with multiple branches.

A transition must have a clear **atomic** boundary: the algorithm treats the action as one complete step. If intermediate phases of an operation must be simulated, add intermediate states instead of implicitly assuming changes occur simultaneously.

## 5. Full Example: Two Water Jugs of 4 Liters and 3 Liters

**Problem:** Two jugs A and B have capacities 4 and 3 liters respectively; you may fill a jug completely, empty it completely, or pour from one jug into the other until the source jug is empty or the target jug is full. Start with both jugs empty. Find the minimum number of operations so that one jug contains exactly **2 liters**.

**State:** s = (a, b), where a is the amount of water in A and b is the amount of water in B.

**Initial state:** I = {(0, 0)}.

**Goal:** G = {(a, b) | a = 2 or b = 2}.

**Action set** described precisely as follows:

| Action | Guard Condition | Next State |
| --- | --- | --- |
| Fill A | a < 4 | (4, b) |
| Fill B | b < 3 | (a, 3) |
| Empty A | a > 0 | (0, b) |
| Empty B | b > 0 | (a, 0) |
| Pour A to B | a > 0 and b < 3 | t = min(a, 3 − b); (a − t, b + t) |
| Pour B to A | b > 0 and a < 4 | t = min(b, 4 − a); (a + t, b − t) |

Note: filling and emptying exchange water with the outside. **The sum a + b is not an invariant of the whole system.** Only during a pour between the two jugs is the total water volume conserved.

A path reaching the goal:

1. (0, 0) —Fill B→ (0, 3)
2. (0, 3) —Pour B to A→ (3, 0)
3. (3, 0) —Fill B→ (3, 3)
4. (3, 3) —Pour B to A→ (4, 2)

There are **4 transitions**. Since every action has cost 1, BFS on the state graph verifies this is a shortest solution.

### 5.1. Invariant and Transition Checks

The core invariant is **Inv(a, b) ≡ 0 ≤ a ≤ 4 and 0 ≤ b ≤ 3**. Initially (0, 0) satisfies Inv. Filling or emptying sets an amount to 0 or full capacity, so bounds are never exceeded. When pouring A → B, the transferred amount t = min(a, 3 − b) ensures 0 ≤ a − t and b + t ≤ 3; pouring the other way is analogous. By induction on the number of steps, every state produced by valid transitions satisfies Inv.

Guards also prevent **meaningless self-loops**, such as filling an already full jug or pouring into an already full jug. However, visited tracking is still necessary: different action sequences can lead to the same state.

## 6. Pathfinding with BFS on the State Graph

For each state dequeued, BFS generates successor states using the exact six transition rules. A **visited** set ensures each state is enqueued only once. Two maps **parent** and **via** store the previous state and action name, from which the path is reconstructed.

Algorithm:

1. Add the initial state to the queue and visited.
2. Remove the front state from the queue. If it satisfies the goal, stop.
3. Generate all valid transitions; for each unvisited next state, mark it visited **immediately upon enqueuing**, and record parent/via.
4. Repeat until a goal is found or the queue is empty.
5. Trace parent backward from the goal to the initial state, then reverse the step list.

For a finite graph, BFS visits each vertex and edge at most a constant number of times: **O(|S| + |E|)** time and **O(|S|)** memory (including queue, visited, and backtracking). For the two-jug problem, |S| ≤ 20 and each state has at most six actions. When all edges have equal cost, BFS finds the minimum number of steps. If costs are nonnegative but unequal, use **Dijkstra**; if only checking reachability, DFS may suffice but does not guarantee fewest steps.

## 7. Java 17: Implementing the Model and Reconstructing the Solution

The example below is a standalone program. Each **State** is an immutable record; **Move** holds the action name and next state. Action generation order is fixed so the example has reproducible output.

Save the code into **StateTransitionBfs.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util HashSet;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.Set;

public class StateTransitionBfs {
    private static final int CAP_A = 4;
    private static final int CAP_B = 3;

    record State(int a, int b) {}
    record Move(String name, State next) {}

    static List<Move> successors(State state) {
        int a = state.a();
        int b = state.b();
        List<Move> result = new ArrayList<>();

        if (a < CAP_A) result.add(new Move("Fill A", new State(CAP_A, b)));
        if (b < CAP_B) result.add(new Move("Fill B", new State(a, CAP_B)));
        if (a > 0) result.add(new Move("Empty A", new State(0, b)));
        if (b > 0) result.add(new Move("Empty B", new State(a, 0)));

        if (a > 0 && b < CAP_B) {
            int t = Math.min(a, CAP_B - b);
            result.add(new Move("Pour A to B", new State(a - t, b + t)));
        }
        if (b > 0 && a < CAP_A) {
            int t = Math.min(b, CAP_A - a);
            result.add(new Move("Pour B to A", new State(a + t, b - t)));
        }
        return result;
    }

    static boolean isGoal(State state) {
        return state.a() == 2 || state.b() == 2;
    }

    public static void main(String[] args) {
        State start = new State(0, 0);
        Queue<State> queue = new ArrayDeque<>();
        Set<State> visited = new HashSet<>();
        Map<State, State> parent = new HashMap<>();
        Map<State, String> via = new HashMap<>();

        queue.add(start);
        visited.add(start);
        State goal = null;

        while (!queue.isEmpty()) {
            State current = queue.remove();
            if (isGoal(current)) {
                goal = current;
                break;
            }
            for (Move move : successors(current)) {
                State next = move.next();
                if (visited.add(next)) {
                    parent.put(next, current);
                    via.put(next, move.name());
                    queue.add(next);
                }
            }
        }

        if (goal == null) {
            System.out.println("No solution.");
            return;
        }

        List<String> steps = new ArrayList<>();
        for (State s = goal; !s.equals(start); s = parent.get(s)) {
            steps.add(via.get(s) + " -> " + s);
        }
        Collections.reverse(steps);

        System.out.println("Start: " + start);
        for (int i = 0; i < steps.size(); i++) {
            System.out.println((i + 1) + ". " + steps.get(i));
        }
        System.out.println("Transitions: " + steps.size());
    }
}
~~~

Compile and run with JDK 17 or later, saving the file as UTF-8:

~~~text
javac -encoding UTF-8 StateTransitionBfs.java
java StateTransitionBfs
~~~

Program output:

~~~text
Start: State[a=0, b=0]
1. Fill B -> State[a=0, b=3]
2. Pour B to A -> State[a=3, b=0]
3. Fill B -> State[a=3, b=3]
4. Pour B to A -> State[a=4, b=2]
Transitions: 4
~~~

**Explanation:** method successors implements the single set of transition rules; the condition in each branch is the guard. record automatically provides equals and hashCode over fields a and b, so HashSet accurately recognizes visited states. Marking visited upon enqueue avoids adding the same state multiple times. parent and via store backtracking metadata separately without bloating the definition of State.

## 8. Correctness Reasoning for the Model and Algorithm

A solution built on a state model should answer three questions:

**(1) Is the model safe?** Initial states satisfy the invariant; every transition preserves the invariant. The two-jug example proved water amounts always stay within capacity. If any transition produces an out-of-domain state, the model or guard is wrong.

**(2) Does the model cover all allowed operations?** The successors generator must list every valid operation per the problem statement, without adding forbidden ones. Omitting a transition rule can cause the algorithm to falsely report "no solution"; adding an unrealistic operation can yield an unexecutable path.

**(3) Does the search algorithm guarantee the requirements?** BFS explores states in nondecreasing order of step count. When all edges share the same cost, the first goal state dequeued has the fewest steps. Since the space is finite and each state is visited at most once, BFS terminates. Optimality is guaranteed in **number of operations**, which does not imply optimality in water consumed or time if operations have different costs.

Distinguish commonly used properties:

- **Reachability:** does a path exist from an initial state to a goal?
- **Safety:** can a "bad" state ever be reached? For example, water exceeding capacity.
- **Liveness:** does a desired event eventually occur? In systems with nondeterministic choices, liveness conclusions require clarifying assumptions about scheduling and fairness.
- **Termination:** does the algorithm or process halt? A state with a cycle back to itself can prevent a simulation from halting if control conditions are missing.

## 9. Applying the Same Mindset to Other Algorithm Families

**Dynamic programming (DP):** a state consists of the parameters defining a subproblem, such as (i, remainingCapacity) in the knapsack problem. Transitions correspond to choosing or skipping item i; the recurrence combines optimal values of successor states. You must determine dependency direction and base cases to avoid circular dependencies without a clear solution.

**Grid paths:** state (r, c) suffices when movement depends only on position; you need to add hasKey, fuel level, or a bitmask of switches when those factors alter valid next moves. Transitions are moving up/down/left/right with guards checking bounds, obstacles, and door conditions.

**Protocols or workflows:** state can be (phase, retryCount), with phase in {IDLE, WAITING, DONE, FAILED}. Event Send transitions IDLE → WAITING; Ack transitions WAITING → DONE; Timeout can increment retryCount or transition to FAILED when exceeding a limit. It is necessary to specify when external events may arrive.

**Concurrent systems:** global state is the combination of states of tasks and shared resources. Transitions must describe atomic operations; if two operations can interleave, do not merge them into one uninterruptible step. This is crucial when detecting deadlocks, race conditions, and invariant violations.

## 10. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Missing a variable affecting future decisions | Two different situations merge into one; visited misses solutions. | Ask: "With the same stored state but different history, can the next step differ?" |
| Storing excess history, copying entire path into state | State space blows up, hard to detect duplicates. | Store only future-relevant info; store paths via parent. |
| Missing guards or boundary checks | Generates invalid states, capacity overflows, out-of-grid moves. | Write conditions before effects and test edge cases. |
| Forgetting visited in cyclic graphs | Infinite traversal loops or excessive memory. | Mark upon enqueue; use immutable state keys. |
| Merging two actions into one "step" not allowed by problem | Optimal step count becomes wrong. | Clearly define edge units from problem rules. |
| Using BFS for edges with unequal costs | Fewer edges does not mean lower total cost. | Use Dijkstra for nonnegative weights; redesign cost model if needed. |
| Testing only a few examples and claiming correctness is proved | May miss edge cases or nondeterministic branches. | Combine testing with invariants, rule-coverage checks, and algorithmic reasoning. |

**State explosion:** if there are n independent switches, on/off combinations alone can generate 2ⁿ states. Reduce size by dropping irrelevant variables, canonicalizing equivalent states, bitmask compression, on-demand exploration, or heuristic search. Only merge two states when merging **preserves all actions and goal-relevant outcomes**; otherwise the solution becomes wrong.

## 11. Model Self-Check Checklist

- Are the state fields, value domains, and meaning of each field clearly written?
- Are initial states, goal states, and error states to avoid properly defined?
- Are all actions and guards listed, ensuring effects stay within the domain?
- Do two histories encoded into the same state truly have equivalent futures?
- Are invariants, edge costs, optimization criteria, and termination conditions stated?
- Does the search/DP algorithm match graph and cost properties?
- Have initial, boundary, cyclic, unreachable, and unsolvable states been tested?

**Practice exercises:** (1) For a robot on a grid with a key and locked door, propose the state, guard for passing the door, and guard for picking up the key; explain why (r, c) is insufficient. (2) For a vending machine with balance and remaining stock, define a state and two transitions "insert money" and "buy," ensuring no sale occurs when funds are insufficient or stock is empty. (3) Modify the two-jug problem so "each fill costs 5, each pour costs 1"; state why BFS may no longer find minimum cost and choose an appropriate algorithm.

**Short answer hints:** (1) state = (r, c, hasKey); passing door is valid only when hasKey = true; stepping on key cell sets hasKey = true. (2) state = (balance, stock); inserting money increases balance by a valid amount; buying requires stock > 0 and balance ≥ price, then subtracts price and decrements stock. (3) Assign weights per operation and use Dijkstra since costs are nonnegative.

Good state modeling creates a clear "contract" between the **problem statement**, **transition rules**, and **algorithm**. When this contract is sound, choosing BFS, DFS, Dijkstra, DP, or invariant verification becomes well-grounded, explainable, and testable.
