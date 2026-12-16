# Specifying Correctness Conditions Differs from Guaranteeing Termination

A declarative specification typically describes conditions that results must satisfy: which rows a query must return, which constraints a solution must meet, or which state a service must reach. However, being able to describe a valid result does not mean the engine is guaranteed to find one, nor does it prove the computation will terminate.

These are two separate questions:

- **Correctness:** if the program returns a result, does that result satisfy the specification?
- **Termination:** given the stated inputs and assumptions, does the program finish in finite steps?

A program can always answer correctly whenever it answers, yet still run forever on certain inputs. Conversely, a program can terminate very quickly yet return the wrong answer. When evaluating declarative programs, evaluate correctness conditions, solvability, termination, and execution cost separately.

## 1. Result Specifications and Execution Behavior

Suppose we need to find a route from city `A` to city `B`. The specification may require the returned route to:

- Start at `A` and end at `B`.
- Traverse only edges present in the road network.
- Not exceed a given cost limit.
- Have the smallest total length among valid routes.

These conditions define what makes a result valid and optimal. They do not state whether the engine must traverse the graph depth-first or breadth-first, use a priority queue or another algorithm, nor do they automatically prove the search will terminate.

Specifications can be expressed in SQL, logic rules, constraint models, or DSLs. The engine is responsible for interpreting that representation. To conclude whether the engine will finish, we also need to know the data domain, search strategy, cycle handling, stopping conditions, and resource assumptions.

### 1.1. Four Questions to Separate

| Question | Content | Example |
| --- | --- | --- |
| Existence | Does at least one result satisfy the specification? | Does any conflict-free shift assignment schedule exist? |
| Correctness | Does the returned result satisfy all conditions? | Does the schedule returned by the solver meet every constraint? |
| Termination | Does the process halt after finite steps? | Does a recursive query stop generating new rows? |
| Performance | Does the process finish within acceptable time and memory? | Does finding the schedule finish within the operational deadline? |

These questions are related but not interchangeable. Existence of a solution does not guarantee a specific search strategy will find it. An algorithm terminating does not prove the result is correct. An algorithm that is both mathematically correct and terminating can still be too slow or run out of memory in production.

## 2. Partial Correctness and Total Correctness

In program theory, we distinguish *partial correctness* from *total correctness*.

Given:

- `P`: the *precondition* that inputs must satisfy.
- `C`: the program or computation under consideration.
- `Q`: the *postcondition* describing a valid result.

The Hoare triple is written:

```text
{P} C {Q}
```

### 2.1. Partial Correctness

Partial correctness states: for every input state satisfying `P`, **if** `C` terminates normally, then the resulting state satisfies `Q`.

The key word is "if." This assertion does not claim `C` will terminate. An infinite loop does not produce a counterexample to the postcondition under partial correctness, because there is no terminating state in which to check `Q`.

For example, suppose a program returns `n` only when `n` is a non-negative integer. Whenever it returns, the result may always obey the specification; yet one execution branch could still loop infinitely on certain inputs.

### 2.2. Total Correctness

*Total correctness* encompasses both requirements:

1. If the input satisfies `P`, the program must terminate.
2. Upon termination, the result must satisfy `Q`.

Therefore, proving total correctness requires proving both partial correctness and termination over the committed input domain.

For example:

```text
Requirement:
  P: n is a non-negative integer
  C: while n > 0: n = n - 1
  Q: n = 0
```

Each iteration decreases `n` by one. Because `n` starts as a non-negative integer and cannot decrease indefinitely while remaining above 0, the loop terminates at `n = 0`. Both the result and termination can be proven.

If the precondition `n >= 0` is dropped, the program may fail the stated guarantee. For instance, with negative numbers, the loop does not run and the result is not `0`. Every proof must state the input domain to which it applies.

### 2.3. Comparison Table

| Partial Correctness | Termination | Conclusion |
| --- | --- | --- |
| Yes | Yes | Totally correct over the examined input domain. |
| Yes | Unproven or No | Result is correct if the program terminates; may still run infinitely. |
| No | Yes | Program halts but may return incorrect results. |
| No | No | No guarantee on results or completion. |

In practice, a system may require only partial correctness for certain long-running operations or background processes. Yet if an API promises a reply within a single call, deadlines and behavior when unable to complete must be clearly specified.

## 3. Why Do Declarative Specifications Not Automatically Guarantee Termination?

Declarative specifications usually define the set of accepted results. They do not necessarily define the order in which the engine explores possibilities. If the search domain is infinite, contains cycles, or includes computations without guaranteed progress, the engine can keep processing without producing a final result.

### 3.1. Search Domains Can Be Infinite

If a variable has all integers as its domain, there are infinitely many candidates. The condition `x > 100` describes an infinite set of satisfying values. A solver might find one value rapidly with an appropriate strategy, yet one cannot infer that every strategy will find a solution or enumerate all solutions.

If the requirement is to enumerate every solution of an infinite set, enumeration cannot finish in finite steps. To yield finite results, the specification must bound the domain, cap the solution count, or define another finite result form.

### 3.2. Recursive Rules Can Generate Cycles

A recursive rule can invoke itself repeatedly without approaching a base case. Consider a path relation:

```prolog
reachable(X, Y) :- reachable(X, Z), edge(Z, Y).
reachable(X, Y) :- edge(X, Y).
```

The first rule expands `reachable` by calling `reachable` again. In a typical Prolog engine using depth-first search and left-to-right goal ordering, the query may enter the recursive branch before trying the base rule. If the graph has cycles or search order is unfavorable, the query may fail to answer even when the relation holds.

This illustrates the difference between the logical meaning of a relation and the behavior of a concrete execution strategy. Two logically equivalent rule formulations can exhibit different search behaviors in engines with order-dependent execution.

### 3.3. Stopping Conditions May Never Occur

A computation may wait for an event, data condition, or external system response. If that event never arrives, the program does not terminate. Specifications must distinguish indefinite waiting, waiting until a timeout, and canceling when conditions cease to hold.

### 3.4. The Engine May Need to Prove No Solutions Remain

Finding one valid solution can be easier than proving no other solution exists or no solutions exist at all. Some algorithms must explore the entire search domain before concluding infeasibility. If the domain is infinite or search lacks a complete strategy, that conclusion may never be reached.

## 4. How to Reason About Termination

Proving a computation always terminates requires showing why it cannot continue forever. Techniques vary with program structure and data domain.

### 4.1. Decreasing Variant over a Well-Ordered Set

A common technique is constructing a *ranking function* or *loop variant*. This function maps program state into the natural numbers or a well-ordered set, proving each step strictly decreases the value.

For example:

```text
while remaining > 0:
    process_one_item()
    remaining = remaining - 1
```

Choose the variant `V = remaining`. We prove:

- `V` is always a non-negative integer while the loop continues.
- Each iteration decreases `V` by at least one.
- There is no infinite strictly decreasing chain in the non-negative integers.

Hence, the loop must stop. Saying only "the variable decreases" is insufficient; we must prove it is bounded below and strictly decreases along every continuing branch.

### 4.2. Structural Recursion on Finite Data

For recursion over finite trees or lists, prove each call processes a strictly smaller substructure. For instance, a list-length function recurses on a shorter tail. When the structure is empty, the base case applies.

Proofs must verify that every recursive call progresses toward a base case and does not spawn infinite new branches. If data contains cycles or structures are lazily generated, "shrinking data" reasoning may no longer hold.

### 4.3. Finite Domains and Finite Search

If variables are finite in count, each variable has a finite domain, and the algorithm does not revisit states indefinitely, exhaustive search terminates mathematically. However, combinatorial spaces can grow rapidly. Theoretical termination does not guarantee finishing within practical deadlines.

### 4.4. Cycle Detection and State Memoization

In graph traversal or state inference, visited nodes can be recorded to avoid re-processing states. This prevents certain cycle-induced loops. Yet it guarantees termination only when the state space is finite and state-equivalence detection is accurate. If each loop generates infinitely many new states, the visited set keeps growing.

### 4.5. Bounding Resources and Setting Explicit Limits

Limiting step counts, recursion depth, time, memory, or result counts can turn an unbounded operation into a operationally bounded one. However, hitting a timeout or step limit does not prove the problem has been solved. Outcomes hitting limits need distinct statuses such as `TIMEOUT`, `CANCELLED`, `INCOMPLETE`, or `UNKNOWN`, depending on the API.

## 5. Termination in Declarative Systems

Different ecosystems have distinct representations and execution rules. Read each engine's contract to understand what is guaranteed.

### 5.1. SQL and Recursive Queries

For relational queries over finite data, ordinary operations like filtering, projection, joining, and grouping have finite inputs. Still, a query can take excessive time, block on locks or resources, or call user-defined functions that fail to terminate.

Recursive queries like recursive CTEs require extra scrutiny. If each iteration generates new rows forever, the query may not terminate. For instance, graph traversal queries need cycle handling or appropriate depth limits. Using `UNION` to deduplicate rows can help in finite models, but is insufficient if every step generates distinct rows—such as rows carrying depth or full paths.

Illustrative depth-limit example:

```sql
WITH RECURSIVE walk(node, depth) AS (
    SELECT 'A', 0
    UNION ALL
    SELECT edge.target, walk.depth + 1
    FROM walk
    JOIN edge ON edge.source = walk.node
    WHERE walk.depth < 20
)
SELECT node, depth
FROM walk;
```

The condition `depth < 20` bounds generation depth in this example. It does not by itself prove the result carries the desired business meaning, nor does it guarantee fast execution. Recursive CTE syntax and recursion limit rules differ across DBMSs; check documentation for your dialect.

### 5.2. Java Stream and Infinite Data Sources

Java Stream can operate on finite or infinite sources. Intermediate operations are generally evaluated lazily; terminal operations determine when the pipeline is consumed.

```java
long firstPositive = Stream.iterate(0, n -> n + 1)
    .filter(n -> n > 0)
    .findFirst()
    .orElseThrow();
```

The `iterate` source can generate infinitely many elements, yet `findFirst` finds the first positive element in finite steps. This illustrates a *short-circuiting* terminal operation finishing on an infinite source when the condition is satisfied after finitely many elements.

Conversely:

```java
Stream.generate(() -> 1)
    .filter(n -> n < 0)
    .findFirst();
```

This source generates infinitely many `1`s, so the predicate never holds and the pipeline keeps searching without a final result. Likewise, operations needing the entire input—like sorting an infinite source—cannot produce a completely sorted list.

Thus, when using Stream, examine whether the source is finite, whether stopping conditions are reachable, whether the terminal operation short-circuits, and whether intermediate operations require consuming the whole source.

### 5.3. Logic, Prolog, and Datalog

The declarative meaning of a logic program is usually described via facts, rules, and derivable relations. Yet how the engine finds solutions can depend on rule order, goal order, and search strategy.

In Prolog, depth-first search can dive endlessly into a recursive branch even when another branch holds a solution. Reordering goals or rules can make queries terminate in some cases, but avoid treating ordering tricks as general proofs.

In basic Datalog without function symbols generating new constants and with finite constant domains, the set of possible facts is finite. *Fixed-point evaluation* adds derived facts until no new facts appear; this terminates after finitely many additions. That guarantee rests on finite Datalog assumptions. When adding arithmetic generating new values, structure constructors, or language extensions, re-analyze termination.

### 5.4. Constraint Solvers and Optimization

For finite-domain constraint satisfaction problems, a complete solver can search or infer over the finite space to find a solution or prove infeasibility. Yet large search spaces can push solve times beyond practical limits.

With infinite domains or constraints expressing harder problem classes, decidability and termination depend on the problem class and solver. An optimization solver might find a good solution and keep searching to prove no better one exists. If stopped by timeout, the best solution found so far does not equate to proven global optimality.

When reading solver results, distinguish statuses such as:

- `SAT` or `FEASIBLE`: a valid solution was found.
- `UNSAT` or `INFEASIBLE`: proven no solution exists in the modeled problem.
- `OPTIMAL`: proven the solution achieves the optimal objective per stated criteria.
- `UNKNOWN`, timeout, or resource limit: no complete conclusion yet.

Exact status names depend on the library. The critical semantic point is never merging "no solution found yet" with "proven no solution exists."

### 5.5. Desired State and Reconciliation Loops

A desired-state controller usually runs continuously: observing actual state, comparing with desired state, making adjustments, and observing again. Once target state is reached, the controller may keep running to detect new drift.

Therefore, distinguish **a terminating control loop** from **a system converging to desired state**. A controller may never terminate by design while resources have already reached required state. Conversely, a loop can run indefinitely without converging if resources are scarce, permissions are wrong, configs conflict, or another component continually mutates state.

A good operational specification may state:

- Which condition counts as converged.
- Which environmental assumptions must hold, such as sufficient resources and healthy APIs.
- Which retry strategy the controller uses and when it transitions to an error state.
- Whether the system raises alerts, records causes, or requests intervention when convergence fails.

Do not use the fact that the controller process is still running as proof that target state has not been reached, nor treat a single successful config apply as proof all resources are ready.

## 6. Safety and Liveness in Specifications

Correctness conditions are often *safety* properties: something bad must never happen, such as inventory never becoming negative or two shifts never overlapping. Termination and progress relate to *liveness* properties: something good must eventually happen, such as a request being processed or a service eventually becoming ready.

Example of expressing a liveness requirement:

```text
If a request is accepted,
then eventually the request must either be processed successfully
or return an observable error status.
```

The word "eventually" is a temporal requirement. It does not merely describe the state of a single isolated result. Guaranteeing it may require assumptions about *fairness*, resource availability, downstream services, and retry policies.

For example, a queue might guarantee no message loss yet still leave a message waiting forever if the scheduler never picks it. To guarantee progress, add the assumption that every eligible message will eventually be processed or transitioned to a dead-letter/error state within a bound.

## 7. Timeouts, Cancellation, and Partial Results

In real systems, not every computation can be proven to terminate within expected time. APIs must define behavior when limits are hit.

Common options include:

- **Timeout:** stop waiting or instruct the engine to halt computation after a duration.
- **Cancellation:** allow the caller to abort an ongoing computation; the engine must define cancellation points and resource cleanup.
- **Depth or step limits:** prevent search from expanding excessively.
- **Partial results:** return results found so far alongside a status indicating results are incomplete.
- **Unknown status:** report that the engine could not conclude feasibility, infeasibility, or optimality.

A timeout is an operational limit, not a proof that the algorithm inherently fails to terminate. Conversely, encountering no timeout in one run does not prove all inputs terminate. When returning partial results, the API must state clearly whether callers may treat them as complete.

## 8. Testing Correctness and Termination

The two goals require different testing strategies.

### 8.1. Checking Correctness Conditions

- Supply representative cases and confirm outputs satisfy postconditions.
- Check invariants across all results, such as no overlapping shifts in a schedule or every query row matching filters.
- Test no-solution, multi-solution, and boundary data cases.
- Compare two formulations claimed equivalent across multiple datasets.

### 8.2. Checking Termination Capability

- Craft inputs that can trigger cycles, deep recursion, or huge search spaces.
- Verify whether base/stopping branches are reachable.
- Set timeouts in integration tests to catch hangs; treat timeouts as signals to investigate, not formal proofs.
- Inspect step counters, depth, memory, and cancellation behavior.
- For critical loops or recursion, reason about decreasing variants or finite data structures.

### 8.3. Checking Progress in Long-Running Systems

For workers, queues, and controllers, monitor pending job age, retry counts, terminal statuses, convergence time, and failure reasons. A system can uphold safety invariants while still stalling on new requests; measure liveness too.

Finite testing observes only a handful of runs. Stronger guarantees require reasoning on the model or using model-checking tools suited to the system. Those techniques do not replace performance benchmarking and testing under real load.

## 9. Process for Evaluating a Declarative Specification

When reading a query, pipeline, logic program, constraint model, or configuration, ask sequentially:

1. **What are the preconditions?** Which inputs are guaranteed, and are value domains finite?
2. **What is a valid result?** How are postconditions, invariants, and optimization objectives expressed?
3. **Does a solution exist?** Could the specification be infeasible, multi-solution, or infinitely-many-solution?
4. **How does the engine search?** Does it use lazy evaluation, depth-first search, fixed-point iteration, finite enumeration, or a reconciliation loop?
5. **Where are stopping conditions?** Are there base cases, depth limits, short-circuit conditions, or converged states?
6. **Is termination proven?** Can a decreasing variant or finite-domain proof be built, or is there only an empirical timeout?
7. **What if it does not finish?** Does the API return `UNKNOWN`, timeout, partial results, an error, or keep retrying?
8. **What do progress guarantees depend on?** Do they require fairness, resources, permissions, or external services?

## 10. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| If a specification states the right result, the program definitely terminates. | Result conditions and termination are two separate obligations. |
| No result means the problem has no solution. | The engine may not have found a solution yet, timed out, or failed to prove infeasibility. |
| If a solution exists, the solver will definitely find it. | Findability depends on search domain, strategy, completeness, and termination assumptions. |
| A forever-running loop is always a bug. | Desired-state controllers may be designed to run continuously; what must hold is state convergence and progress. |
| A timeout proves the algorithm does not terminate. | A timeout only shows that specific run exceeded the configured limit in that environment. |
| Using finite domains guarantees fast execution. | Finite domains can be enormous; theoretical termination does not mean acceptable performance. |
| Finding one solution means finding the optimal solution. | Feasible solutions and optimality proofs are two different statuses. |

## Conclusion

Specifying correctness conditions defines which results are accepted. Guaranteeing termination determines whether the computation finishes on the committed input domain. Partial correctness constrains results only if the program halts; total correctness also requires proving the program halts.

In recursive SQL, Java Stream over infinite sources, logic search, constraint solvers, and desired-state controllers, termination depends on data domains, engine strategy, stopping conditions, and environment. Thus, a good specification must clarify valid results, input assumptions, progress requirements, resource limits, and how incomplete states are reported. Only by separating these obligations can we evaluate a program accurately on both semantics and operational behavior.
