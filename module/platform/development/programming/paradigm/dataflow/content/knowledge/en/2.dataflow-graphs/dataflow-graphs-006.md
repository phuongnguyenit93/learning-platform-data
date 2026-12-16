# Acyclic Graphs (DAGs) and Feedback Graphs

## Learning Objectives

After this lesson, you will be able to:

- Explain DAGs (*Directed Acyclic Graphs*) and feedback graphs in the **dataflow programming** paradigm, from structure to execution semantics.
- Draw a dependency graph for a pipeline, identifying ready nodes, topological order, and work that can run concurrently.
- Detect cycles and distinguish unintentional mutual-waiting cycles from **intentionally designed feedback loops with state and delay**.
- Design feedback loops with initial values, update rules, termination conditions, resource limits, and error handling.
- Connect DAGs and feedback to scheduling, `CompletableFuture`, Reactive Streams, backpressure, and distributed processing.

In **dataflow programming**, work is described by a graph: **nodes** perform transformations, and **edges** express data or dependencies between nodes. From arithmetic expressions and ETL pipelines to event-processing systems, the graph structure answers the question: *Which task needs the result of which task?* Two fundamental structural families are **acyclic graphs (DAGs)** and **feedback (cyclic) graphs**. They differ primarily in how they determine when a node has sufficient data, how they are scheduled, and how progress is guaranteed.

## 1. From Dependency Relationships to Directed Graphs

A directed graph is denoted \(G = (V, E)\), where \(V\) is the set of nodes and \(E\) is the set of directed edges. For an edge \(u \rightarrow v\), data or results from `u` are used by `v` (or `v` requires `u` to finish), depending on system semantics.

| Component | In a Finite Computation Graph | In a Stream Processing Graph |
| --- | --- | --- |
| Node | Computation/task with inputs and result | Operator processing multiple messages over time |
| Edge | Dependency, result, or `Future` | Channel carrying items, sometimes with queues/buffers |
| Execution condition | Required dependencies have completed | Required items/signals are available per operator rules |
| State | Usually lives in task results | May span multiple items, keys, or windows |
| Termination | When all required results finish | May terminate or run continuously |

**Do not confuse an edge with a thread or a specific function call.** The same logical graph can execute sequentially on one thread, concurrently on multiple threads, or distributed across machines. The graph expresses what is *permitted* to run, whereas the scheduler and resources decide what *actually* runs concurrently.

## 2. DAGs: Directed Dependencies Without Turning Back

A **DAG** is a directed graph containing no directed cycles: there is no path following edge directions that starts at node `A` and returns to `A`.

For example, an order-pricing system must read the order, compute the item subtotal and shipping fee, and then combine them into the final price.

```mermaid
flowchart LR
    ORDER["Order"] --> VALID["Validate data"]
    VALID --> SUBTOTAL["Compute subtotal"]
    VALID --> SHIPPING["Compute shipping fee"]
    SUBTOTAL --> FINAL["Total price"]
    SHIPPING --> FINAL
    FINAL --> RESULT["Result"]
```

The graph above has key properties:

1. `Validate data` must finish before the two branches begin.
2. `Compute subtotal` and `Compute shipping fee` are independent after validation, so they can execute concurrently.
3. `Total price` needs results from **both branches**; this is a **fan-in/join** point.
4. No node needs its own result via a backward path. Thus, dependencies can be resolved in a finite order.

### 2.1. Topological order

A **topological order** is a linear ordering of nodes such that for every edge \(u \rightarrow v\), `u` appears before `v`. A DAG always has at least one topological order; multiple valid orderings may exist.

For the example above, both orders are valid:

```text
Order → Validate → Subtotal → Shipping → Total price → Result
Order → Validate → Shipping → Subtotal → Total price → Result
```

A topological order is a **valid sequential schedule**, not a requirement that the system must execute sequentially. When two independent nodes are ready and resources are available, they can run in parallel.

A common algorithm to find a topological order is **Kahn's algorithm**:

1. Compute the `in-degree` (number of incoming edges) of every node.
2. Enqueue nodes with `in-degree = 0` into a ready queue.
3. Pop a node, append it to the output order, and decrement `in-degree` of nodes receiving edges from it.
4. Any node whose `in-degree` becomes `0` is added to the ready queue.
5. If all nodes are processed, the graph is a DAG. If nodes remain while the queue is empty, the graph has a cycle.

Using an adjacency list representation, this algorithm runs in \(O(|V| + |E|)\) time.

### 2.2. Ready nodes and critical path

In a task DAG, a node becomes **ready** when its required dependencies have completed successfully (or failure outcomes have been handled per policy). The set of ready nodes changes as tasks finish. The scheduler selects ready nodes to run based on CPU, concurrency limits, priority, and resource availability.

Suppose after `Validate data`, the subtotal branch takes 8 ms, the shipping branch takes 5 ms, and the combining step takes 2 ms. Ignoring coordination overhead:

| Branch Execution Mode | Post-Validation Graph Duration |
| --- | ---: |
| Sequential | `8 + 5 + 2 = 15 ms` |
| Concurrent | `max(8, 5) + 2 = 10 ms` |

The longest dependency chain by execution duration is called the **critical path**. For a DAG whose nodes have durations \(d(v)\), the ideal earliest completion time of node `v` with unlimited resources can be computed as:

\[
T(v) = d(v) + \max_{u \in pred(v)} T(u)
\]

If `v` has no predecessors, set \(T(v) = d(v)\). The formula shows that speeding up a node off the critical path may not improve final latency. In practice, there are also task-creation, data-transfer, resource-contention, and queue-waiting costs.

### 2.3. A DAG is not necessarily a tree

If a normalized order is sent concurrently to both a risk-scoring branch and an inventory-checking branch, that is **fan-out**. The two branches may reconverge at a decision node. Sharing one result across multiple nodes means the graph is no longer a pure tree, yet it remains a DAG.

```mermaid
flowchart LR
    SOURCE["Order"] --> NORMALIZE["Normalize"]
    NORMALIZE --> INVENTORY["Check inventory"]
    NORMALIZE --> RISK["Score risk"]
    INVENTORY --> JOIN["Join by orderId"]
    RISK --> JOIN
    JOIN --> DECIDE["Decide"]
```

In a multi-order pipeline, each edge can carry a stream of messages. The `Join` node must match the two results by the same `orderId`, rather than pairing arbitrarily by arrival time. The presence of fan-out, fan-in, or per-node state **does not by itself create a cycle**.

## 3. Cycles: When an Output Feeds Back as an Input

The following graph contains the cycle `A → B → C → A`:

```mermaid
flowchart LR
    A[A] --> B[B]
    B --> C[C]
    C --> A
```

No topological order satisfies all three edges simultaneously: running `A` requires `C`; getting `C` requires `B`; getting `B` requires `A`. In a model of **one-shot tasks where all inputs are required and initially absent**, every node waits on another: the graph cannot start.

However, **a cyclic graph does not mean wrong or always deadlocked**. If a feedback edge carries a delay, initial state, seed message, or a rule allowing execution with partial inputs, a cycle can express a valid iterative algorithm.

### Distinguishing dependency cycles from feedback over time

Consider a state update:

\[
x_{k+1} = f(x_k, u_k)
\]

Where:

- \(x_k\) is the state at step `k`;
- \(u_k\) is the new input at step `k`;
- \(f\) is the processing function;
- \(x_{k+1}\) is the state **for the next step**.

At the moment \(x_{k+1}\) is computed, \(x_k\) already exists from earlier. The edge from output back to state represents **feedback with a one-step delay**, not a demand to use the future output to compute that same output.

```mermaid
flowchart LR
    INIT["Initialize x0 (once)"] --> STATE["State x_k"]
    INPUT["Input u_k"] --> UPDATE["Update f(x_k, u_k)"]
    STATE --> UPDATE
    UPDATE --> OUTPUT["Step k output"]
    UPDATE --> DELAY["Store x_(k+1) for next step"]
    DELAY -.->|"Step k + 1"| STATE
```

The **state/delay** node forms a boundary between two processing steps. State is initialized once from `x0` and updated iteratively; the feedback arrow does not mean adding two values simultaneously on every run. This interpretation prevents misreading a feedback loop as instantaneous self-recursion.

## 4. Detailed Example: Approximating Square Roots via Feedback

Suppose we want to find \(\sqrt{10}\) using Newton's iteration with positive initial value \(x_0 = 1\):

\[
x_{k+1} = \frac{1}{2}\left(x_k + \frac{10}{x_k}\right)
\]

Each iteration uses the previous iteration's result. These steps **cannot execute simultaneously** without knowing \(x_k\). With illustrative values:

| Step | Approximate Value | Role |
| --- | ---: | --- |
| `k = 0` | `1.000000` | Initial state |
| `k = 1` | `5.500000` | Updated from `x0` |
| `k = 2` | `3.659091` | Updated from `x1` |
| `k = 3` | `3.196005` | Updated from `x2` |
| `k = 4` | `3.162456` | Converging toward solution |

We can **unroll** the loop into a finite DAG if the iteration count is known beforehand:

```mermaid
flowchart LR
    X0["x0 = 1"] --> F0["f"]
    F0 --> X1["x1"]
    X1 --> F1["f"]
    F1 --> X2["x2"]
    X2 --> F2["f"]
    F2 --> X3["x3"]
```

A feedback graph is a **compact** representation for repeating the pattern `x → f → new x`. When implemented as discrete steps, dependencies **within a single iteration** can form a DAG, while transitions **between iterations** represent feedback.

A practical loop needs at least three components:

1. **Initialization:** provides `x0` so the first iteration can run.
2. **Update:** defines function `f` and how the new result feeds the next iteration.
3. **Termination/bounds:** stops when the difference between iterations is smaller than `epsilon`, when max iterations are reached, or upon an unrecoverable error.

Without a stopping condition, even a converging algorithm runs forever; if the update function does not converge, an error tolerance is never met. For continuous control systems, feedback loops may have no normal termination, yet still require safe shutdown, monitoring, and resource limits.

## 5. Java: Implementing a DAG and Stateful Feedback

### 5.1. DAG with `CompletableFuture`

The following Java 17 example creates two independent branches and combines their results. Each `CompletableFuture` represents an asynchronous result; `thenCombine` expresses the dependency edges at the aggregation node.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DagExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> subtotal =
                CompletableFuture.supplyAsync(() -> 120, pool);

            CompletableFuture<Integer> shipping =
                CompletableFuture.supplyAsync(() -> 15, pool);

            CompletableFuture<Integer> total = subtotal.thenCombine(
                shipping, Integer::sum
            );

            System.out.println("Total price: " + total.join()); // 135
        } finally {
            pool.shutdown();
        }
    }
}
```

`subtotal` and `shipping` can complete in either order. `total` receives both values only when both futures finish successfully. If either branch fails, the combined future will not produce a normal sum; real programs must define explicit recovery or error-reporting policies.

`CompletableFuture` fits finite task DAGs. It **does not natively support feedback loops** and provides no `request(n)` pacing for unbounded event streams. Do not try to construct a cycle where `futureA` waits on `futureB` while `futureB` waits on `futureA` without an independent completion source: both may hang forever.

### 5.2. Feedback loop with explicit state update

For Newton's method, the easiest-to-test implementation represents the loop boundary via an explicit state variable. Java 17 example:

```java
public class FeedbackExample {
    public static void main(String[] args) {
        final double target = 10.0;
        final double epsilon = 1e-8;
        final int maxIterations = 100;

        double x = 1.0; // initial token/state
        boolean converged = false;

        for (int step = 0; step < maxIterations; step++) {
            double next = 0.5 * (x + target / x);
            if (!Double.isFinite(next)) {
                throw new IllegalStateException("Invalid value");
            }

            if (Math.abs(next - x) < epsilon) {
                x = next;
                converged = true;
                break;
            }

            x = next; // feedback to next step
        }

        if (!converged) {
            throw new IllegalStateException("Did not converge in time");
        }
        System.out.printf("Approximate square root: %.8f%n", x);
    }
}
```

Run each example after saving under its corresponding filename:

```bash
javac DagExample.java
java DagExample
javac FeedbackExample.java
java FeedbackExample
```

In the feedback example, `x` is **the current step's state**, and `next` is the transformation's output. Assigning `x = next` forms the feedback boundary for the next iteration. `epsilon` defines the convergence criterion, while `maxIterations` bounds the loop against logic bugs or non-convergence.

In distributed dataflow, similar state may be stored per key in an operator, in checkpoints, or in a state service. Correctness requires specifying state ownership, update semantics, and crash recovery.

## 6. Comparing DAGs and Feedback Graphs

| Criterion | DAG | Feedback Graph |
| --- | --- | --- |
| Structure | No directed path returns to its starting node | Contains at least one directed cycle |
| Global topological order | Exists | Does not exist across all edges in a cycle |
| Starting trigger | Input nodes or nodes with zero remaining dependencies | Usually requires a **seed**, initial state, delay, or special loop-firing rule |
| Common workloads | Finite ETL, build systems, workflow tasks, `CompletableFuture` DAGs | Iterative optimization, feedback control, convergence algorithms, stateful event processing |
| Scheduling | By dependency, optionally via topological order | By step/epoch, token, event, or state; requires cycle rules |
| Termination | When required tasks/outputs finish | When stopping condition is met, or controlled continuous execution |
| Key risks | Slow branches, dependency failures, resource imbalance | Deadlock, infinite loops, corrupted state, full buffers, non-convergence |

**An infinitely running pipeline can still have a DAG topology.** For example, `Source → Map → Filter → Sink` continuously receives data without any backward edges. Conversely, an algorithm running only 10 iterations can still be modeled as a feedback graph, or unrolled into a 10-step DAG. Therefore, *whether a graph has cycles* and *how long a program runs* are two separate questions.

## 7. Scheduling When a Graph Has Cycles

### 7.1. Finding cycles and strongly connected components

Topological-sort algorithms detect *that* a graph contains a cycle, without immediately pinpointing every cycle's location. For deeper analysis, use **strongly connected component (SCC)** algorithms such as Tarjan's or Kosaraju's.

An SCC is a group of nodes in which every pair of nodes can reach each other along directed edges. Multi-node SCCs always contain cycles; a single-node SCC contains a cycle only if it has a **self-loop**. Contracting **each SCC into a single node** yields a *condensation graph* that is always a DAG, useful for high-level ordering of processing groups.

```mermaid
flowchart LR
    INGEST["Ingest data"] --> A[A]
    A --> B[B]
    B --> C[C]
    C --> A
    C --> EXPORT["Export result"]
```

Here `A`, `B`, and `C` belong to the same SCC. You cannot schedule `A-B-C` in a single pass via an internal topological order; they must be treated as an iterative region or investigated to see why dependencies form a waiting loop.

### 7.2. Strategies for coordinating feedback

Execution models vary depending on the problem:

- **By round/epoch:** process nodes in round `k`, commit results, and only then feed them as inputs to round `k+1`. This makes reasoning about per-round consistency straightforward.
- **By token/event:** operators fire when required tokens arrive. An edge with an initial token or delay seeds the first step. Token-matching semantics must be clear.
- **By state and trigger:** an external event or periodic schedule triggers updates; the node retains old state and emits new state for the next step.
- **By convergence condition:** iterate until deltas, error metrics, or business thresholds are met, bounded by iteration/time limits.

In **Synchronous Dataflow (SDF)**, operators consume and produce fixed token counts per firing. Analyzing token rates, initial state, and buffer capacities helps find periodic schedules using bounded memory. Not all dataflow frameworks follow SDF semantics: many allow variable emission counts, conditional branches, asynchrony, and uneven arrival rates.

### 7.3. Why feedback needs a time boundary

Two equations can carry very different meanings:

\[
y = f(y) \qquad \text{and} \qquad y_{k+1} = f(y_k)
\]

The first equation is a **fixed-point condition** requiring a solver or extra semantics; it does not specify how to begin computing. The second equation is an **iteration rule** that can be executed starting from \(y_0\) to determine values at each step.

For practical feedback loops, answer: where does the first token come from, when is an output considered part of the next round, and who decides which round is valid? Without clear answers, a system may run forever without making meaningful progress.

## 8. Backpressure, Buffers, and Deadlock Risks

Consider this network: `A` produces items for `B`, and `B` processes them and sends feedback for `A` to update state. If `A` emits too fast, the edge to `B` can accumulate data. Inside a closed loop, feedback data can also back up.

```mermaid
flowchart LR
    A["A: produce/update"] -->|"Bounded channel"| Q1["Buffer A-B"]
    Q1 --> B["B: process"]
    B -->|"Return state"| Q2["Buffer B-A"]
    Q2 --> A
```

If a node is simultaneously **waiting for input data** and **unable to emit output because a buffer is full**, multiple nodes can wait on one another. Even when a loop is properly initialized, an improper execution schedule or lock/push policy can still cause **deadlock**. Conversely, a loop may keep firing without making useful progress: **livelock**.

Typical design safeguards include:

1. **Rate and in-flight limits:** backpressure or `request(n)` when using Reactive Streams; concurrency limits and bounded queue capacities.
2. **Buffer and read/write ordering design:** avoid holding resources while waiting on another edge; analyze buffer-full conditions across the whole loop.
3. **Semantically sound initial state:** initial tokens or delays allow the loop to start, though they **do not guarantee** freedom from deadlock.
4. **Exit or failure detection mechanisms:** timeouts, iteration limits, progress checks, retries with backoff, and dead-letter queues where appropriate.
5. **Metrics:** queue depth, in-flight token count, per-iteration latency, failure rate, iterations to convergence, and state age.

In **Reactive Streams**, a subscriber signals reception capacity via `Subscription.request(n)`. That protocol regulates **requested items** between compliant publishers and subscribers; it does not turn a dependency cycle into a stateful feedback loop, nor does it eliminate deadlock in every topology. When using `java.util.concurrent.Flow` or reactive libraries to build feedback, be especially careful with cyclic subscriptions, synchronous recursive calls, and unbounded event-emission loops.

## 9. Feedback in Distributed Networks and Real Applications

### 9.1. Example: continuously updating a scoring model

A system may receive events, compute statistics, and use current results to update parameters for subsequent events:

```mermaid
flowchart LR
    EVENTS["New events"] --> FEATURES["Extract features"]
    PARAMS["Model state version k"] --> SCORE["Score"]
    FEATURES --> SCORE
    SCORE --> OBSERVE["Collect feedback"]
    OBSERVE --> TRAIN["Update parameters"]
    TRAIN --> DELAY["Store version k+1"]
    DELAY -.->|"Activate next cycle"| PARAMS
    SCORE --> OUTPUT["Scoring output"]
```

Here, model version `k` must be clearly identified for each event. When version `k+1` is ready, the system decides from which event onward the new version applies. Without explicit version boundaries, two evaluations of the same event could read different parameter sets, making results hard to reproduce.

### 9.2. Issues that surface only in real deployments

- **Initialization and checkpoints:** a feedback operator must restore initial or committed state after restarts.
- **Key partitioning:** data sharing the same `orderId` or business key typically needs to reach the same state store, or use consistent synchronization.
- **Replay and duplicates:** during retries or replays, the same event can update state twice. Apply idempotency keys, sequence numbers, deduplication, or transactional mechanisms as required.
- **Late and stale-version messages:** tagging `epoch`/`iteration`/`version` prevents results from an older cycle from feeding into a newer cycle.
- **Consistency between state and sinks:** checkpointing state does not automatically make side effects in external services execute exactly once.
- **Distributed termination:** one machine having no tasks left does not mean the whole system has stopped; messages may still be in flight or tasks pending. A proper completion protocol/acknowledgment is needed.

Feedback in business workflows is sometimes a **retry**—for example, retrying when a service fails. Retry is also a form of returning to an earlier step, yet requires its own policies: max attempts, exponential backoff, jitter, non-retryable error handling, and protecting downstream targets. Do not use an unbounded feedback edge in place of an explicit retry policy.

## 10. Guide to Choosing Structure and Verifying Correctness

Before putting a dataflow graph into production, follow this checklist:

| Question | If the answer is... | Design Direction |
| --- | --- | --- |
| Every task only needs to run once? | Yes | Start with an explicit dependency DAG |
| An output needs to feed a later processing step? | Yes | Use a stateful/delayed feedback edge or bounded iteration |
| Is the iteration count known before running? | Yes | Can unroll into a DAG or use an explicit loop |
| Iteration count unknown, only convergence condition known? | Yes | Add seed, stopping condition, timeout, and `maxIterations` |
| Can operators run from asynchronously arriving data? | Yes | Define pairing rules, queues, demand, and ordering |
| Is data distributed, delayed, or replayed? | Yes | Use keys, versions, checkpoints, and duplicate policies |

**Minimum checklist for feedback:** (1) initial data exists; (2) state belonging to each cycle/epoch is clearly identified; (3) every node has explicit firing conditions; (4) resource bounds and backpressure exist; (5) stopping conditions or controlled continuous-operation policies exist; (6) error, replay, and recovery handling are defined; (7) metrics prove the system makes progress.

## 11. Practice Exercises

### Exercise 1: Identify a DAG

Given edges: `A → C`, `B → C`, `C → D`, `B → E`.

1. Is the graph a DAG? Give one valid topological order.
2. Which nodes can start before any task finishes?
3. If edge `D → A` is added, what happens to topological sortability?

### Exercise 2: Design feedback

A system updates a moving average using the hypothetical formula:

\[
s_{k+1} = 0.8s_k + 0.2m_k
\]

With \(s_0=50\) and two consecutive samples \(m_0=70\), \(m_1=30\):

1. Compute \(s_1\) and \(s_2\).
2. Point out which part of the formula is feedback and which part is new data.
3. Without knowing `s0`, can the update node deterministically produce `s1`?
4. If samples arrive out of order, are sequence numbers or timestamps needed for updates?

### Exercise 3: Operational analysis

A branch inside a feedback loop receives an average of 500 events/second but processes only 350 events/second. If the source is unthrottled, no data is dropped, and rates persist for 20 seconds, roughly how much does the backlog grow? Name at least two mitigations instead of letting the buffer grow unboundedly.

### Suggested Answers

- **Exercise 1:** Yes, it is a DAG; for example `A, B, C, D, E` is a valid topological order. `A` and `B` are initially ready. Adding `D → A` creates the cycle `A → C → D → A`, so no global topological order exists.
- **Exercise 2:** \(s_1=0.8(50)+0.2(70)=54\); \(s_2=0.8(54)+0.2(30)=49.2\). Variable `s` is the feedback state and `m` is the new input. Without `s0`, `s1` is undetermined; sample order matters because the update depends on history.
- **Exercise 3:** Backlog increases by roughly \((500-350)\times20=3,000\) messages. You can throttle the source with backpressure, scale processing capacity, or use durable buffering / explicit load shedding.

## Summary

A **DAG** expresses dependencies with no backward loops, allowing topological scheduling and exploiting parallelism among independent branches. A **feedback graph** captures a step's output becoming state or input for a subsequent step; to work properly, it requires time semantics, initial state, firing rules, and stopping/progress policies. When scaling from small examples to distributed dataflow, buffers, backpressure, checkpoints, versioning, error handling, and state guarantees determine whether a feedback loop remains stable in practice.
