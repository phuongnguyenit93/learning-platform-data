# Monotonicity and Convergence Conditions in Suitable Models

In dataflow, an operator typically receives data or current state, computes new information, and forwards results to dependent operators. In pipelines with loops, multiple workers, or incremental updates, an important question arises: **when does new information only add to results, when can it alter or retract old results, and what conditions ensure the computation eventually stabilizes?**

Monotonicity describes how results change when input information increases according to a defined ordering. In suitable models, monotone operators combined with an ordered state domain and fair execution scheduling allow iterative computation to progress toward a fixed point. If the state domain has finite height, iteration can terminate after finitely many updates. For infinite domains or continuously changing data, additional convergence conditions, bounds, approximations, or termination policies are needed.

This lesson belongs to the **Incremental Computation** chapter of the DATAFLOW_PROGRAMMING module. It covers partial orders, lattices, monotone functions, least fixed points, worklists, dataflow cycles, asynchronous convergence, limitations of negation and deletions, widening, and Java 17 examples.

## 1. Learning Objectives

After this lesson, you can:

1. Explain monotonicity based on an ordering relation appropriate for the problem's information.
2. Distinguish partial orders, lattices, joins, and bottom elements.
3. Describe how iterating a monotone function finds the least fixed point.
4. State conditions for iteration to terminate finitely or converge to a limit.
5. Design a worklist to propagate changes through cyclic graphs.
6. Explain why update ordering and fair scheduling matter for convergence.
7. Distinguish monotone computations from computations requiring retractions, negation, or closed inputs.
8. Explain join-semilattices and how distributed updates merge toward convergence.
9. Recognize state domains with infinite ascending chains and the role of widening.
10. Write Java 17 examples for fixed-point reachability and merging monotone counters.

## 2. Information Ordering and Monotonicity

### 2.1. Ordering Relations Are Not Necessarily Numerical Ordering

To say a result "increases," we must first define **increases in what sense**. For data, ordering typically represents the amount of information the system knows so far.

For example, two event sets:

- `A = {E1, E2}`
- `B = {E1, E2, E3}`

Under set inclusion, `A ⊆ B`: B contains at least all information in A plus E3. This is one way to model states gaining more information.

A relation `≤` on set S is a partial order if it satisfies three properties:

1. **Reflexivity:** `a ≤ a`.
2. **Antisymmetry:** if `a ≤ b` and `b ≤ a`, then `a = b`.
3. **Transitivity:** if `a ≤ b` and `b ≤ c`, then `a ≤ c`.

Partial orders allow two states to be incomparable. For example, `{E1}` and `{E2}` do not contain each other; both represent distinct pieces of information that must be merged.

### 2.2. Examples of Information Ordering

| State domain | Ordering relation | Meaning of "greater" |
| --- | --- | --- |
| Set of events | Inclusion `⊆` | More events observed |
| Set of known reachable nodes | Inclusion `⊆` | More nodes known reachable |
| Grow-only counter | Value `≤` | Observed count increased |
| Map key → set of facts | Per-key inclusion | More facts known for one or more keys |
| Distributed state lattice | Lattice order | State contains at least the prior state's information |

Do not assume every numerically larger value means "more information." For example, a bank balance dropping from 100 to 50 is a business change, not losing information. Ordering must be defined according to state semantics.

### 2.3. Bottom, Top, and Join

In a lattice-structured domain:

- `⊥` (bottom) is the state with the least information.
- `⊤` (top) is the state containing maximum information in the defined domain.
- `a ⊔ b` (join) is the least upper bound of a and b: a merged state containing the information of both.

For the subset lattice of a universe set:
- `⊥ = ∅`.
- `a ⊔ b = a ∪ b`.
- `⊤` is the entire universe set.

~~~mermaid
flowchart TD
    TOP["Top: {A, B, C}"]
    AB["{A, B}"]
    AC["{A, C}"]
    BC["{B, C}"]
    A["{A}"]
    B["{B}"]
    C["{C}"]
    BOT["Bottom: empty set"]
    BOT --> A
    BOT --> B
    BOT --> C
    A --> AB
    B --> AB
    A --> AC
    C --> AC
    B --> BC
    C --> BC
    AB --> TOP
    AC --> TOP
    BC --> TOP
~~~

Join is useful when multiple branches produce information concurrently and must merge without losing results from other branches.

## 3. Definition of Monotonicity

A function `f: S → S` is monotone if:

\[
a \le b \Rightarrow f(a) \le f(b)
\]

In other words, if the input gains more information under the chosen ordering, the output must not lose previously derived information.

### 3.1. Monotone Example

Suppose the input is the set of edges in a graph. Function `reachable(E)` returns the set of nodes reachable from node A.

When new edges are added to E, the reachable node set can grow or stay the same; an already-reachable node does not suddenly become unreachable if old edges are not deleted.

Thus, under inclusion ordering:

\[
E_1 \subseteq E_2
\Rightarrow
reachable(E_1) \subseteq reachable(E_2)
\]

This is a monotone computation over append-only edge data.

### 3.2. Non-Monotone Example

Suppose a query returns customers with no orders:

`Customers MINUS CustomersWithOrders`

When a new order arrives, a customer previously in the result may be excluded. The old result is no longer a subset of the new result. Under standard set inclusion, this computation is non-monotone.

Another example is top-3 best-selling products. When a new product overtakes third place, a previously listed product drops out of the result.

### 3.3. Monotonicity Depends on the Chosen Domain and Ordering

The same operation can be monotone in one model and non-monotone in another. For example, `max` is monotone under standard numerical ordering because as an append-only input grows, the maximum never decreases. `min` is not monotone under that numerical ordering, yet can be modeled using the reversed ordering.

Therefore, one cannot declare "addition is monotone" or "subtraction is non-monotone" without specifying:
- Which objects are ordered?
- What does the `≤` relation represent?
- Can inputs only be added, or also edited and deleted?
- Are outputs compared by set, value, version, or information level?

## 4. Incremental Computation and the Least Fixed Point

In a cyclic dataflow graph, a node can receive outputs from other nodes and update its own state. Iteration continues until no further changes need propagation.

Given transition function `F` on lattice L. Start from bottom and iterate:

\[
x_0 = \bot
\]

\[
x_{n+1} = F(x_n)
\]

A state `x*` is a fixed point if:

\[
F(x^*) = x^*
\]

The **least fixed point (LFP)** is the smallest fixed point under the ordering; it represents the minimal information needed to satisfy all inference rules.

### 4.1. Why Does the Sequence Ascend?

Since bottom is the least element, `x0 ≤ F(x0)` always holds. When F is monotone, `xn ≤ xn+1` implies:

\[
F(x_n) \le F(x_{n+1})
\]

That is:

\[
x_{n+1} \le x_{n+2}
\]

Hence, the sequence starting from bottom is non-decreasing. In information models, each step either adds to or preserves known results.

### 4.2. Stopping Conditions

In practical implementations, the algorithm usually stops when:
- No state changes after a processing round.
- The worklist has no nodes left to run.
- No new deltas/facts remain to propagate.
- The new value equals the old value under state-domain equality.

Stopping on "no change" is meaningful only if all needed work was processed and scheduling guarantees no node is starved.

### 4.3. Example of Monotone Not Guaranteed to Terminate Finitely

Consider the natural numbers and the function:

\[
F(n) = n + 1
\]

F is monotone under numerical ordering, yet iterating from 0 generates `0, 1, 2, 3, ...`; there is no finite fixed point and the algorithm never stops.

This shows **monotonicity does not automatically guarantee termination**. Conditions on the state domain or transition rules are also needed.

## 5. Convergence and Termination Conditions

Several common conditions help prove that iterative computation stabilizes.

### 5.1. Finite-Height State Domain

A lattice has finite height if no infinite strictly ascending chain exists:

\[
x_0 < x_1 < x_2 < \dots
\]

If:
- The state domain has finite height.
- F is monotone.
- Iteration starts from bottom.
- Each step applies F faithfully according to the model.

Then the ascending chain cannot continue indefinitely; it will eventually reach a stable state.

For example, reachability on a finite graph with V nodes: there are only finitely many `(source, reachableNode)` pairs. Each pair can be added only once, bounding the number of new facts.

### 5.2. Infinite Domains with Upper Bounds

A domain may have infinitely many elements yet update sequences can still converge given upper bounds and appropriate conditions. In complete partial order (CPO) models, continuity connects iterative results to the limit of the approximation sequence.

Kleene's theorem states that for an omega-continuous function on a CPO with bottom, the least fixed point can be obtained as the supremum of iterations from bottom:

\[
lfp(F) = \bigsqcup_{n \ge 0} F^n(\bot)
\]

The supremum is the least upper bound of the entire approximation sequence. In execution, the sequence may approach the limit without attaining exact equality in finitely many steps.

### 5.3. Mathematical Convergence vs. Execution Stopping

| Concept | Meaning |
| --- | --- |
| Fixed point | Applying the state transition function does not alter state |
| Finite termination | The algorithm satisfies a stopping condition after finitely many steps |
| Convergence | The sequence of states approaches a limit |
| Quiescence | No work is running or pending in the runtime model |
| Deadlock | Tasks make no progress because they wait on unsatisfiable conditions |
| Timeout | Wait time expired; does not prove convergence |

For example, floating-point iteration can approach a fixed point with shrinking error without reaching exact equality in finitely many steps. Numerical systems often use an epsilon:

\[
|x_{n+1} - x_n| < \varepsilon
\]

This is an approximate stopping criterion. Choose epsilon per acceptable business error; do not mistake it for proof that state reached an exact fixed point.

## 6. Worklists and Change Propagation in Cyclic Graphs

A common implementation is a worklist: enqueue a node only when its input changes. When a node runs, it computes deltas and propagates new information to successors.

~~~mermaid
flowchart TD
    I["Initial facts"] --> Q["Worklist"]
    Q --> N["Evaluate one node"]
    N --> D{"Did output change?"}
    D -->|"No"| Q
    D -->|"Yes"| S["Propagate delta to successors"]
    S --> Q
    Q --> E{"Worklist empty?"}
    E -->|"No"| N
    E -->|"Yes"| F["Fixed point reached"]
~~~

General procedure:

1. Initialize state with bottom or initial facts.
2. Push nodes affected by initial inputs onto the worklist.
3. Pop a node and evaluate its transition function.
4. If output changed, update state and push successors onto the worklist.
5. Continue until the worklist is empty.

### 6.1. Why Not Rerun the Whole Graph?

If a node receives no new information, rerunning it will not produce new results. The worklist wakes only affected nodes, avoiding scanning the entire graph every round.

This forms the basis of many algorithms in dataflow analysis, dependency propagation, and incremental computation.

### 6.2. Cycles Do Not Necessarily Cause Infinite Execution

A cycle `A → B → C → A` can converge if:
- Updates only ascend along a lattice.
- Each node adds only finite information.
- No rule generates unbounded new information.
- The worklist schedules fairly.

For instance, propagating reachable node sets around a cycle stops once all reachable nodes have been added. If an operator generates ever-increasing numbers or continually spawns new events, the cycle may not terminate.

## 7. Datalog Example: Monotone Recursive Queries

Suppose we have graph edge facts:

~~~text
edge(A, B)
edge(B, C)
edge(C, D)
~~~

Define the `reachable` relation:

~~~text
reachable(x, y) :- edge(x, y).
reachable(x, z) :- reachable(x, y), edge(y, z).
~~~

The first rule generates direct reachability. The second rule extends the relation by joining a known path with a subsequent edge.

When new edges are added, the system can derive more reachable facts. If data is only appended and never deleted, the reachable set grows under inclusion. Repeatedly evaluating the rules until no new facts appear produces the least fixed point.

~~~mermaid
flowchart LR
    E["edge facts"] --> R["Reachability rules"]
    R --> F["reachable facts"]
    F --> R
    F --> O["Query result"]
~~~

### 7.1. Query Monotonicity

If the input `edge` relation grows under inclusion, the output `reachable` relation also grows or stays the same. A previously inferred result remains valid when edges are added; new edges can only create additional paths.

However, if the query contains negation such as "nodes with no path to D," adding a new edge can disqualify a previously matching node. Queries with negation usually require knowing inputs are complete up to some boundary or supporting retractions.

## 8. Asynchronous Convergence and Distributed Merging

In distributed systems, replicas may receive updates at different times and in different orders. If updates are modeled as joins on a join-semilattice, replicas can merge states independently of arrival order, provided delivery conditions hold.

A well-behaved join has three properties:

- **Commutativity:** `a ⊔ b = b ⊔ a`.
- **Associativity:** `(a ⊔ b) ⊔ c = a ⊔ (b ⊔ c)`.
- **Idempotence:** `a ⊔ a = a`.

Because of idempotence, re-delivering the same update leaves state unchanged. Because of commutativity and associativity, replicas can receive updates in different orders and still converge to the same joined result.

### 8.1. Conditions for Convergence in Distributed Execution

An asynchronous convergence model typically requires:

1. State has a defined ordering and join operation.
2. Each update advances state only upward in that order.
3. Replicas merge via join rather than arbitrarily overwriting with older copies.
4. Updates eventually reach relevant replicas (eventual delivery).
5. Fair scheduler: pending work is never starved indefinitely.
6. Bounded updates or state domains satisfying convergence conditions.
7. No out-of-model operations deleting or reversing information unrepresented in the model.

This underpins many state-based CRDT replicated data structures. Note that state convergence alone does not guarantee external side effects happen once; emails, payments, or database writes still need proper idempotency and transactions.

### 8.2. Join-Semilattice Example for Grow-Only Counters

A G-Counter stores one component per replica. Each replica increments only its own component; merging takes the component-wise maximum; total value is the sum of all components.

~~~java
import java.util.HashMap;
import java.util.Map;

public record GCounter(Map<String, Long> components) {
    public GCounter {
        components = Map.copyOf(components);
    }

    public GCounter increment(String replicaId) {
        Map<String, Long> next = new HashMap<>(components);
        next.merge(replicaId, 1L, Long::sum);
        return new GCounter(next);
    }

    public GCounter merge(GCounter other) {
        Map<String, Long> merged = new HashMap<>(components);
        other.components().forEach((replica, value) ->
            merged.merge(replica, value, Math::max)
        );
        return new GCounter(merged);
    }

    public long value() {
        return components.values().stream()
            .mapToLong(Long::longValue)
            .sum();
    }

    public static void main(String[] args) {
        GCounter replicaA = new GCounter(Map.of())
            .increment("A")
            .increment("A");

        GCounter replicaB = new GCounter(Map.of())
            .increment("B");

        GCounter merged = replicaA.merge(replicaB);

        System.out.println(merged.value()); // 3
        System.out.println(merged.merge(replicaA).value()); // 3
    }
}
~~~

If replicas A and B exchange states, merging yields total 3. Merging again does not increase the total because component-wise `max` is idempotent.

**Important assumption:** each replica ID has a single logical writer, or writers use distinct component IDs. If two independent processes both increment component `A` from the same old copy and merge via max, one increment can be lost. Real systems need proper component/actor identification and durable persistence.

## 9. When Computations Are Non-Monotone

Not every problem can be expressed using information-adding updates alone.

### 9.1. Negation and Absence

The query "customers without orders" depends on the absence of a fact. When a new order arrives, the earlier result must be retracted.

To handle this accurately, systems typically need to:
- Wait for sources or partitions to be marked complete within an epoch/window.
- Use watermarks/frontiers to determine where data progress is sufficient.
- Emit retractions/corrections when old facts cease to hold.
- Recompute the affected result portion.

### 9.2. Retractions and Deleted Data

If a source allows deleting or editing events, state does not grow solely upward. An incremental model can represent changes using positive/negative deltas, such as `+1` for insertion and `-1` for deletion.

This enables incremental updates, but is no longer monotone under an append-only set lattice. The system must manage versions, ordering, duplicates, and ensure net deltas stay consistent.

### 9.3. Count, Min, Max, and Top-K

- **Count on append-only input:** counts do not decrease, making them monotone under numerical order. Yet final results can be sealed only when input completeness is known.
- **Count with deletes/corrections:** counts can decrease, so they are not monotone under standard numerical order.
- **Max on append-only input:** max values never decrease.
- **Min on append-only input:** min values never increase under standard numerical order.
- **Top-k:** a new element can push an old element out of the result set; top-k queries are non-monotone under set inclusion.

It is essential to distinguish "current value can be computed incrementally" from "every emitted result is immutable." An aggregate can update quickly yet still need corrections or completion boundaries before confirming final output.

## 10. Handling Models with Infinite Ascending Chains

For infinite-height state domains, monotone iteration can run forever. One technique in static analysis is **widening**: replacing a detailed ascending chain with a larger approximation to stabilize in finitely many steps.

For example, interval analysis on a variable:
- Initially: `[0, 0]`.
- After one round: `[0, 1]`.
- Next: `[0, 2]`.
- After many rounds: `[0, 3]`, `[0, 4]`, ...

If a loop can increment indefinitely, widening can jump the upper bound straight to `+∞` instead of stepping one integer at a time.

~~~text
Exact ascending sequence:
[0, 0] → [0, 1] → [0, 2] → [0, 3] → ...

After widening:
[0, 0] → [0, 1] → [0, +∞] → stable
~~~

Widening achieves termination at the cost of precision. **Narrowing** is sometimes applied afterward to refine the approximation while preserving analysis soundness.

### 10.1. Choosing Techniques by Goal

| Goal | Technique |
| --- | --- |
| Exact result on finite domain | Worklist until no changes remain |
| Infinite domain with supremum and continuity | Iterate toward limit per model semantics |
| Finite termination in static analysis | Widening, optionally combined with narrowing |
| Real-time bounded execution | Deadlines/iteration caps, accepting explicitly approximate or incomplete results |
| Continuous unbounded data | Emit incremental results; do not wait for global fixed point if sources keep producing |

Never label a timeout as convergence. If stopping due to an iteration cap or deadline, mark results clearly as approximate/incomplete.

## 11. Java 17: Finding Reachability via Worklist to Fixed Point

The following example computes nodes reachable from a source node. Each node holds the set of origins that can reach it. When a node gains new facts, those facts propagate to successors. Because the graph is finite and facts are only added, the process reaches a fixed point.

~~~java
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public class MonotoneReachability {
    static Map<String, Set<String>> solve(
            Set<String> nodes,
            Map<String, Set<String>> edges,
            String source) {
        Map<String, Set<String>> facts = new HashMap<>();

        for (String node : nodes) {
            facts.put(node, new HashSet<>());
        }

        if (!facts.containsKey(source)) {
            throw new IllegalArgumentException("Unknown source: " + source);
        }

        ArrayDeque<String> worklist = new ArrayDeque<>();
        facts.get(source).add(source);
        worklist.addLast(source);

        while (!worklist.isEmpty()) {
            String current = worklist.removeFirst();
            Set<String> currentFacts = Set.copyOf(facts.get(current));

            for (String next : edges.getOrDefault(current, Set.of())) {
                Set<String> nextFacts = facts.get(next);
                if (nextFacts == null) {
                    throw new IllegalArgumentException("Unknown node: " + next);
                }

                if (nextFacts.addAll(currentFacts)) {
                    worklist.addLast(next);
                }
            }
        }

        Map<String, Set<String>> result = new HashMap<>();
        facts.forEach((node, origins) ->
            result.put(node, Set.copyOf(origins))
        );
        return Map.copyOf(result);
    }

    public static void main(String[] args) {
        Set<String> nodes = Set.of("A", "B", "C", "D", "E");
        Map<String, Set<String>> edges = Map.of(
            "A", Set.of("B"),
            "B", Set.of("C"),
            "C", Set.of("A", "D"),
            "D", Set.of(),
            "E", Set.of()
        );

        Map<String, Set<String>> facts = solve(nodes, edges, "A");

        Set<String> reachable = new TreeSet<>();
        facts.forEach((node, origins) -> {
            if (origins.contains("A")) {
                reachable.add(node);
            }
        });

        System.out.println(reachable); // [A, B, C, D]
    }
}
~~~

### 11.1. Why Does the Algorithm Stop?

- Each fact has the form `(origin, node)`.
- For a fixed origin, each node can receive fact `A` at most once.
- There are finitely many nodes and edges.
- The worklist is appended to only when a fact set actually grows.
- When no new facts remain, the worklist empties and the graph has reached a fixed point.

In the example, the cycle `A → B → C → A` does not make the algorithm run forever because re-adding fact `A` into `A`'s set does not change state.

### 11.2. Extending to Multiple Sources

Multiple origins can be seeded in different nodes. Each node stores the set of origins that can reach it; the algorithm propagates these sets across edges until no changes occur. The result is all-pairs reachability, with at most `|V| × |V|` facts.

## 12. Execution Conditions Required for Convergence

Even a monotone function over a finite domain can fail to reach a fixed point in a buggy runtime if nodes are starved or messages are lost.

Key execution conditions:

1. **Fair scheduling:** every node with new input must eventually execute.
2. **Reliable propagation:** necessary changes reach successors; if messages can drop, retries or recovery mechanisms are needed.
3. **No stale overwrites:** older updates must not overwrite state that has progressed further.
4. **Idempotent merge:** reprocessing the same delta must not create spurious extra information.
5. **No hidden mutation:** operators must not mutate state outside the lattice without signaling changes.
6. **Finite work or bounded chains:** bounded updates or proper convergence conditions exist.
7. **Clear termination detection:** the runtime distinguishes empty worklists from in-flight messages or producers that can still generate work.

### 12.1. Quiescence in Distributed Graphs

In distributed systems, an empty queue at one worker does not prove the whole graph is stable. Messages may still be in flight between workers, or another node may still be computing.

Verify:
- No in-flight messages remain.
- No workers are actively processing deltas.
- No sources or timers can emit further work for the current epoch.
- Updates have propagated to all target replicas/nodes.

Only when these conditions hold under the runtime protocol can the system declare the epoch quiescent or the fixed point reached.

## 13. Common Design Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Worklist never empties | State domain has infinite ascending chains | Bound domain, apply widening, or set stopping conditions |
| State oscillates between two values | Non-monotone updates or overwrites | Define a lattice, use join and versioning |
| Replicas fail to converge | Merge lacks commutativity/associativity/idempotence | Use a proper join-semilattice |
| Old results get retracted | Queries have negation or retractions | Use frontiers/epochs, corrections, or incremental differentials |
| Graph reports done prematurely | Checking only local queues | Detect in-flight messages and active workers |
| A node never runs again | Unfair scheduler | Ensure fair worklist scheduling |
| Infinite loop due to cycles | Rules keep generating new facts | Analyze fact domain and bound fact generation |
| Approximate results treated as exact | Stopped on timeout/epsilon without status tags | Publish tolerances and incomplete/approximate status |
| Lost distributed updates | Multiple writers share one component ID | One writer/component or distinct ID per actor |

## 14. Practice Exercise

A service dependency analysis system has the edges:

~~~text
API → AUTH
AUTH → USER
USER → DB
DB → CACHE
CACHE → API
API → LOG
~~~

Each edge denotes that one service may call the next service. The system must compute nodes reachable from `API`.

Requirements:

1. Identify a suitable partial order for the set of reachable nodes.
2. Identify bottom, join, and an intermediate state after processing edge `API → AUTH`.
3. Describe fact propagation around the cycle `API → AUTH → USER → DB → CACHE → API`.
4. Explain why the cycle still converges when only adding reachable nodes in a finite graph.
5. If edge `LOG → ALERT` is added, how does the reachable result change?
6. If the query is "services unreachable from API," why can results be retracted when a new edge is added?
7. State conditions for a distributed worklist to reach quiescence.
8. For natural numbers and `F(n)=n+1`, why is monotonicity insufficient to guarantee stopping?
9. Explain how widening helps an interval sequence stabilize faster.
10. If two replicas both increment a G-Counter, why does component-wise max converge despite receiving updates in different orders?

### Reference Hints

- Use set inclusion over reachable node sets; bottom is the empty set, join is set union.
- After processing the first edge, the reachable set can be `{API, AUTH}` if the source node is seeded as reachable.
- The cycle adds only already-present or new facts; each node is added finitely many times.
- Adding `LOG → ALERT` makes `ALERT` reachable only if `LOG` is already reachable from `API`.
- Negation depends on the non-existence of a fact; new edges can invalidate prior conclusions.
- Quiescence requires no in-flight deltas/messages, active workers, or sources capable of generating new work in the epoch.
- `F(n)=n+1` creates an infinite ascending chain and thus never reaches a finite fixed point.
- Widening replaces detailed ascending sequences with a coarse over-approximation, such as upper bound `+∞`.
- Component-wise max join is commutative, associative, and idempotent; distinct writer-owned component IDs are needed to avoid lost increments.

## 15. Takeaways

- Monotonicity is always defined relative to a partial order capturing state semantics.
- Lattices provide bottom, join, and structure for merging information.
- Monotone functions starting from bottom generate non-decreasing state sequences; the least fixed point is the smallest stable state satisfying all rules.
- Finite-height lattices help guarantee finite stopping when worklists run properly; infinite domains require continuity, widening, or alternative stopping criteria.
- Worklists wake nodes only on changes, enabling incremental computation over cyclic graphs.
- Distributed convergence requires monotone updates, commutative/associative/idempotent merges, eventual delivery, and fair scheduling.
- Negation, deletion, retraction, and top-k can invalidate old results; epochs, frontiers, or corrections are needed.
- Timeouts and empty local queues do not by themselves prove fixed points or quiescence.
- Widening trades precision for finite termination; approximate results must be clearly labeled.

When designing incremental computation, determine **the ordering representing information, whether updates only move upward, whether state domains permit infinite ascending chains, and whether the runtime guarantees all changes are processed**. These four questions form the foundation for proving correctness and convergence in cyclic or distributed dataflows.
