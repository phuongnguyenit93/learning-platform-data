# Determining Ready Nodes from Dependency Relations

## Lesson Objectives

In **Dataflow Programming**, a program is described by processing nodes and edges representing data or dependency conditions between them. The scheduler must determine which nodes have met the conditions to run, select suitable nodes among them, allocate resources, and update states when tasks complete.

A node may already be ready in terms of dependencies yet still have to wait for CPU, a worker, a database connection, or space in a queue. Therefore, it is necessary to distinguish **satisfying dependency relations** from **being dispatched for execution**.

After this lesson, learners will be able to:

- Read a dependency graph and identify the mandatory predecessors of each node.
- Determine the set of ready nodes after each task completion.
- Explain the roles of fan-out, fan-in, and barriers.
- Use Kahn's algorithm to produce a topological order for a DAG and detect cycles.
- Distinguish dependency-ready, runnable, and running.
- Design a scheduler with worker limits, priority, fairness, and error handling.
- Recognize when the DAG model is insufficient to describe streams or feedback loops with initial tokens.

## 1. Dependency Graphs and Node States

A directed task graph can be represented by:

\[
G = (V, E)
\]

Where:

- `V` is the set of nodes/tasks.
- `E` is the set of directed edges. An edge `u → v` means `v` depends on the result or condition provided by `u`.

Example order processing pipeline:

~~~mermaid
flowchart LR
    A["A · Receive order"] --> B["B · Validate data"]
    A --> C["C · Look up customer"]
    B --> D["D · Calculate fees"]
    C --> D
    D --> E["E · Persist order"]
~~~

Node D requires both the data validation result from B and the customer information from C. Therefore, B completing alone is not enough for D to run; C completing alone is also not enough. Only when both have satisfied their conditions does D become dependency-ready.

### Common States

| State | Meaning |
|---|---|
| **WAITING** | At least one mandatory dependency is still unsatisfied |
| **READY** | All required dependency and data conditions are satisfied |
| **QUEUED** | Placed into a queue waiting for the scheduler to allocate resources |
| **RUNNING** | Currently executing |
| **SUCCEEDED** | Completed successfully |
| **FAILED** | Completed with an error |
| **BLOCKED** | Cannot proceed because a dependency failed or was cancelled |
| **CANCELLED** | Cancelled by request or policy |

State names may vary across runtimes. What matters is clearly defining state transitions and their accompanying conditions, rather than using a single boolean flag to represent every aspect.

A typical state transition flow:

~~~mermaid
stateDiagram-v2
    [*] --> WAITING
    WAITING --> READY: dependencies satisfied
    READY --> QUEUED: enqueued into ready queue
    QUEUED --> RUNNING: worker allocated
    RUNNING --> SUCCEEDED: completed successfully
    RUNNING --> FAILED: error
    WAITING --> BLOCKED: predecessor failed
    READY --> CANCELLED: cancelled before running
    QUEUED --> CANCELLED: cancelled before dispatch
    RUNNING --> CANCELLED: cancellation supported
~~~

In an implementation, READY and QUEUED may be merged into one state. However, keeping them conceptually separate is still useful when measuring resource wait time.

## 2. When Is a Node Considered Ready?

For a batch task DAG, the simplest condition is:

\[
ready(v) \iff \forall u \in pred(v),\ state(u)=SUCCEEDED
\]

`pred(v)` is the set of predecessor nodes with incoming edges to `v`. This means all mandatory preceding tasks must complete successfully.

Example:

~~~text
A -> B
A -> C
B -> D
C -> D
D -> E
~~~

- Initially only A is ready because A has no predecessors.
- When A succeeds, B and C become ready.
- When B succeeds while C is still running, D remains WAITING.
- When C also succeeds, D becomes ready.
- When D succeeds, E becomes ready.

### Tracking the READY Set Across Events

| Event | Succeeded States | New READY Set |
|---|---|---|
| Graph initialized | None | {A} |
| A completes | {A} | {B, C} |
| B completes | {A, B} | {C} |
| C completes | {A, B, C} | {D} |
| D completes | {A, B, C, D} | {E} |
| E completes | {A, B, C, D, E} | Empty |

This is a **completion-event-driven** view: the scheduler does not need to scan the entire graph after each run if it can track the remaining missing predecessors.

### Source Nodes Without Predecessors

A node with no incoming edges is usually READY as soon as the graph is initialized. However, "having no predecessors" does not necessarily mean it can run unconditionally: a source may still require configuration, access permissions, a trigger schedule, external data, or a start signal.

Therefore, dependency readiness can be a necessary condition, while the application may add its own initialization conditions.

## 3. Fan-Out, Fan-In, and Barriers

### Fan-Out: One Node Opens Multiple Branches

Fan-out occurs when a node has multiple successors:

~~~mermaid
flowchart LR
    S["Source"] --> A["Transform A"]
    S --> B["Transform B"]
    S --> C["Transform C"]
~~~

After S completes and publishes the required data, A, B, and C can become READY at the same time. The scheduler can run all three in parallel if workers and resources are available.

Fan-out does not automatically guarantee that data is safely copied or that each branch has been durably persisted. If branches require the same mutable object, ownership rules, immutable data, or synchronization must be specified to avoid race conditions.

### Fan-In: One Node Waits for Multiple Branches

~~~mermaid
flowchart LR
    A["Validate"] --> J["Join / Combine"]
    B["Lookup customer"] --> J
    C["Check inventory"] --> J
    J --> K["Create order"]
~~~

In an AND-dependency pattern, J becomes READY only when A, B, and C all succeed. This is a **logical barrier**: the branches can run independently, but the next node must wait for all results.

A common bug is waiting for only "one of the branches to complete." If business logic requires all three results, the readiness condition must be AND. For OR or threshold conditions, different activation rules must be explicitly modeled.

### Dependency Types

| Dependency Type | Activation Condition | Example |
|---|---|---|
| **AND** | All mandatory predecessors complete | A report needs both order count and total revenue |
| **OR / first-success** | One of the alternative sources succeeds | Fetch data from the first replica that responds |
| **Threshold** | At least k out of n results are received | Wait for 2 out of 3 nodes to confirm |
| **Optional** | Can run when the predecessor produces a result, but waiting is not mandatory | Enrich extra metadata if it arrives in time |
| **Temporal** | A scheduled time or window is reached | Close out end-of-day report |

Basic Kahn's algorithm solves DAGs with AND-dependency edges. OR, threshold, timeout, and optional dependencies require additional counters/rules; one cannot simply use ordinary in-degree and treat every edge as mandatory.

## 4. Counting Remaining Predecessors

A DAG scheduler can use a counter `remainingDependencies[v]`:

1. Initialize the counter to the number of mandatory predecessors of each node.
2. Put nodes with a counter of 0 into the ready queue.
3. When node `u` reaches SUCCEEDED, iterate over each successor `v` of `u`.
4. Decrement `remainingDependencies[v]` by 1.
5. When the counter reaches 0, transition `v` to READY and place it in the ready queue.

~~~mermaid
flowchart TD
    I["Initialize remainingDependencies"] --> Z["Place nodes with count = 0 into READY"]
    Z --> Q{"Ready queue has nodes?"}
    Q -->|Yes| R["Take a node and dispatch"]
    R --> S{"Task succeeded?"}
    S -->|Yes| U["Decrement count of each successor"]
    U --> V{"Successor count = 0?"}
    V -->|Yes| W["Place successor into READY"]
    V -->|No| Q
    W --> Q
    S -->|No| F["Apply failure policy"]
    F --> Q
    Q -->|No| E["Check completion or stalled graph"]
~~~

### Why Is Using Counters Efficient?

If every time a node completes we scan all edges to ask "which predecessors have finished?", the cost can be large when the graph has many nodes and edges. With counters, each edge is processed once when the corresponding predecessor completes. For a DAG, producing a topological order via Kahn's algorithm has complexity:

\[
O(|V| + |E|)
\]

Where `|V|` is the number of nodes and `|E|` is the number of edges. Counters must be updated safely when multiple predecessors complete concurrently.

### Note on Duplicate Edges and Multiple Ports

If two data ports of the same actor both depend on the same predecessor, the graph model may represent this as two dependency edges or one logical dependency. The counter must be initialized and decremented using **the same convention**. If counted twice but decremented once, the node will wait forever; if counted once but decremented twice, it may dispatch prematurely or make the counter negative.

In practice, dependencies should be defined according to business conditions, then mapped consistently to edges/counters.

## 5. Kahn's Algorithm: Topological Ordering and Cycle Detection

Kahn's algorithm uses in-degree, i.e., the number of incoming edges to each node:

1. Compute the in-degree of all nodes.
2. Enqueue nodes with in-degree 0 into the queue.
3. Dequeue a node and append it to the result.
4. For each successor, decrement its in-degree by 1; if it becomes 0, enqueue the successor.
5. Repeat until the queue is empty.
6. If the number of dequeued nodes is less than the total number of nodes, the graph contains a cycle.

Example:

~~~text
Edges:
A -> B
A -> C
B -> D
C -> D
D -> E

Initial indegree:
A=0, B=1, C=1, D=2, E=1
~~~

One valid topological order is `A, B, C, D, E`. Another valid order is `A, C, B, D, E`. The algorithm does not force B to precede C because there is no dependency relation between the two nodes.

### Java 17: Computing Topological Order with Kahn's Algorithm

~~~java
import java.util.*;

public class KahnTopologicalOrder {
    private final Map<String, List<String>> successors =
        new LinkedHashMap<>();
    private final Map<String, Integer> indegree =
        new LinkedHashMap<>();

    void addNode(String node) {
        successors.computeIfAbsent(node, ignored -> new ArrayList<>());
        indegree.putIfAbsent(node, 0);
    }

    void addDependency(String from, String to) {
        addNode(from);
        addNode(to);
        successors.get(from).add(to);
        indegree.put(to, indegree.get(to) + 1);
    }

    List<String> topologicalOrder() {
        Map<String, Integer> remaining = new LinkedHashMap<>(indegree);
        Deque<String> ready = new ArrayDeque<>();

        remaining.forEach((node, count) -> {
            if (count == 0) {
                ready.addLast(node);
            }
        });

        List<String> order = new ArrayList<>();
        while (!ready.isEmpty()) {
            String current = ready.removeFirst();
            order.add(current);

            for (String next : successors.get(current)) {
                int count = remaining.merge(next, -1, Integer::sum);
                if (count == 0) {
                    ready.addLast(next);
                }
            }
        }

        if (order.size() != indegree.size()) {
            throw new IllegalStateException(
                "Dependency graph contains a cycle");
        }
        return order;
    }

    public static void main(String[] args) {
        KahnTopologicalOrder graph = new KahnTopologicalOrder();
        graph.addDependency("A", "B");
        graph.addDependency("A", "C");
        graph.addDependency("B", "D");
        graph.addDependency("C", "D");
        graph.addDependency("D", "E");

        System.out.println(graph.topologicalOrder());
    }
}
~~~

Output with the insertion order in the example:

~~~text
[A, B, C, D, E]
~~~

This is a sequential topological order. It proves every dependency edge is respected, but it is not yet a complete concurrent scheduler: it does not bound workers, handle errors, manage timeouts, or allocate resources.

### Cycle Detection

If a graph has edges `A → B`, `B → C`, `C → A`, no node has in-degree 0. Kahn's algorithm cannot dequeue any node and concludes the graph is not a DAG.

If the graph also has an independent DAG portion alongside the cycle, the algorithm can dequeue the nodes belonging to the DAG portion before the queue empties; the un-dequeued portion is the region containing the cycle or depending on it.

## 6. READY Does Not Mean RUNNING

Once dependencies are satisfied, a node transitions to READY. However, the scheduler may not run it yet because:

- No idle worker is available.
- CPU or memory has reached its limit.
- The connection pool or API quota is exhausted.
- The node needs a specific GPU/partition that is currently busy.
- The output queue is full and cannot accept results.
- The node has a lower priority than other tasks.
- Rate limits or activation times do not yet permit execution.

Therefore, we should separate:

**Dependency-ready:** all prerequisites according to the graph are satisfied.

**Dispatchable/runnable:** dependency-ready and having sufficient runtime resources/conditions to start immediately.

**Running:** a worker has picked up the task and is executing it.

~~~text
WAITING -> READY -> QUEUED -> RUNNING -> SUCCEEDED
                     |
                     +-- still waiting for resources
~~~

### Worker Limit Example

After A completes, B and C are both READY. If there is only one worker, the scheduler may dispatch B first, then C. If there are two workers, B and C can run concurrently.

In both cases, D must still wait for both B and C to succeed. Changing the number of workers changes the execution time and schedule, but does not change the dependency edges.

## 7. Scheduling Multiple READY Nodes

When the ready queue has multiple nodes, the scheduler needs a policy to choose the next node. Some options:

| Policy | Idea | Advantages | Limitations |
|---|---|---|---|
| FIFO | Pick the node that has been READY longest | Simple, predictable | Does not consider importance or cost |
| Priority | Pick the node with high priority | Serves critical tasks | Can cause starvation if high-priority tasks arrive continuously |
| Shortest task first | Prioritize tasks with short estimated duration | Can reduce average completion time | Requires estimation; long tasks may starve |
| Critical-path first | Prioritize nodes on the critical path | Can reduce DAG makespan | Requires computing/estimating the critical path |
| Data locality | Prefer workers close to the data | Reduces data transfer | Can cause load imbalance across workers |
| Fair scheduling | Share turns across pipelines/tenants | Prevents one workload from monopolizing resources | Requires defining quotas and weights |

The selection policy must not break dependencies. The scheduler may pick any node in the dispatchable set, but must not dispatch a node still missing mandatory prerequisites.

### Starvation and Fairness

If the scheduler always picks the highest priority, low-priority tasks may never run. Ways to reduce starvation:

- Aging: increase priority according to wait time.
- Quota: limit the number of workers or CPU time per group.
- Weighted fair queue: share turns according to weights.
- Deadline-aware scheduling: consider deadlines while maintaining a policy to protect non-deadline tasks.

### Critical Path and Priority

The critical path is the dependency path with the largest total task duration. Nodes on the critical path can directly affect the completion time of the entire DAG. Prioritizing these nodes sometimes helps reduce makespan, but shared resources, wait times, and estimation accuracy must also be considered.

"Longest task first" is not always optimal. If a long task occupies a GPU that a critical branch needs, priority decisions must consider all constraints.

## 8. Handling Errors When Updating Readiness

The basic condition in Section 2 requires predecessors to succeed. If a predecessor has FAILED, the successor cannot automatically become READY as if the dependency had completed successfully.

Example:

~~~mermaid
flowchart LR
    A["A · Source"] --> B["B · Parse"]
    B --> C["C · Transform"]
    B --> D["D · Audit"]
    C --> E["E · Publish"]
~~~

If B fails:

- C is BLOCKED if it requires the parse result.
- E is BLOCKED because C cannot succeed.
- D may still run if the audit accepts error inputs or B's failure metadata.
- Another independent branch that does not depend on B can still continue.

Common policies:

| Policy | Behavior |
|---|---|
| Fail-fast | Stop the graph or pipeline immediately upon a critical error |
| Propagate failure | Mark dependent successors as BLOCKED |
| Retry | Retry the predecessor before deciding successor state |
| Fallback | Provide an alternative result according to a defined contract |
| Compensation | Run compensating tasks for side effects that already occurred |
| Error branch | Route errors as data onto a separate branch |

When retrying, the dependency counter must not be decremented again for the same predecessor. Only when the predecessor reaches a terminal state per contract (e.g., SUCCEEDED or an accepted fallback) should the successor's dependency be released.

If multiple predecessors complete concurrently, updating counters and transitioning to READY must be thread-safe to avoid dispatching a node twice or not dispatching it at all.

## 9. Cycles and Limitations of DAG Algorithms

Kahn's algorithm assumes the graph is a DAG. A graph with a cycle:

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

does not have a topological order for all nodes. If edges mean "must complete before starting," a cycle is an unschedulable dependency cycle.

However, in streaming dataflow, a cycle can have a **feedback token** or initial state:

~~~mermaid
flowchart LR
    A["Actor A"] --> B["Actor B"]
    B -->|"feedback channel<br/>initial token"| A
~~~

Such a cycle does not necessarily deadlock. An actor can consume the initial token and then emit subsequent tokens. In that case, readiness is based on **available tokens and actor rates**, not solely on whether the predecessor has SUCCEEDED.

Therefore:

- Use Kahn's algorithm for batch task dependency graphs or DAGs.
- For SDF/KPN/Reactive Streams with cycles, use an appropriate model of tokens, buffers, feedback, and firing conditions.
- Do not remove a feedback edge just to turn a graph into a DAG if doing so changes program semantics.

## 10. Readiness in Streams Differs from Readiness in Batch DAGs

In a batch DAG, a node typically waits for its predecessors to finish. In a stream, an actor can start when it has **enough tokens for the current firing**, even while upstream continues producing data.

Example: actor B needs 3 tokens from FIFO e1:

~~~text
occupancy(e1) = 0  -> B is not ready
occupancy(e1) = 1  -> B is not ready
occupancy(e1) = 2  -> B is not ready
occupancy(e1) = 3  -> B can fire
~~~

If B also has another input port needing 1 token, both ports must satisfy their firing rates. With bounded FIFOs, there must also be free space at the output ports before the actor emits results.

### SDF Example

~~~mermaid
flowchart LR
    A["A: produce 2"] -->|"e1"| B["B: consume 3"]
    B -->|"e2: produce 1"| C["C: consume 2"]
~~~

After one firing of A, e1 has 2 tokens so B is not READY. After a second firing of A, e1 has 4 tokens; B now has enough for 3 tokens and can fire. B does not need A to finish the entire program; it only needs enough data for the current firing.

In streaming systems, readiness may also depend on watermarks, windows, demand, or join state. Thus, Kahn's predecessor counter cannot be directly applied to all stream actors.

## 11. Observing and Testing the Scheduler

### Fields Worth Observing

| Field | Purpose |
|---|---|
| `nodeId`, `runId` | Identify the node and graph execution run |
| `predecessorsPending` | Number of missing prerequisites |
| `state` | WAITING, READY, QUEUED, RUNNING, SUCCEEDED, FAILED... |
| `readyAt` | Timestamp when dependency conditions were met |
| `queuedAt`, `startedAt` | Measure worker wait time |
| `finishedAt` | Measure execution duration |
| `workerId`, `resource` | Know where the node ran and what resources it used |
| `attempt` | Distinguish retries |
| `errorCode` | Classify errors |

From these fields we can separate:

- **Dependency wait:** time from WAITING to READY.
- **Queue wait:** time from READY/QUEUED to RUNNING.
- **Execution time:** time from RUNNING to terminal state.

If only a total duration is recorded, it is hard to tell whether a pipeline is slow due to unfinished dependencies or because the scheduler lacks workers.

### Invariants to Verify

- A node is dispatched only when all mandatory prerequisites are satisfied.
- A node is dispatched at most once per attempt.
- Dependency counters are non-negative and reach 0 at the right time.
- A node reaches SUCCEEDED only after its results satisfy the completion contract.
- A downstream node does not run successfully if a mandatory prerequisite FAILED, unless a fallback is declared.
- A DAG completes when all required nodes are in an accepted terminal state.
- If Kahn's algorithm does not process all nodes, it must report a cycle instead of waiting indefinitely.

### Cases to Test

1. Single source node, linear graph, and multi-branch graph.
2. Fan-in with two or more predecessors completing in different orders.
3. Two predecessors completing concurrently.
4. A predecessor failing, being cancelled, or retrying.
5. Graphs with cycles and graphs with independent components.
6. Ready queue having many nodes while workers are limited.
7. High-priority tasks arriving continuously while low-priority tasks must be protected from starvation.
8. A node with an OR/threshold dependency instead of AND.
9. A streaming actor requiring enough tokens instead of waiting for upstream completion.

Do not use `Thread.sleep()` to prove dependency ordering. Use latches/barriers, controlled futures, or simulated schedulers to create intentional completion orders and verify invariants.

## 12. Practice Exercises

### Exercise 1 — Determine READY Step by Step

Given the graph:

~~~text
A -> C
B -> C
B -> D
C -> E
D -> E
~~~

Determine the initial READY set and the READY set after A, B, C, and D succeed in turn. How many valid topological orders exist?

**Hint:** initially `{A, B}`. After A succeeds, C still waits for B. After B succeeds, both C and D become READY. E is READY only when both C and D succeed. There are **4 topological orders**: A/B can swap places, and C/D can also swap places after A and B complete.

### Exercise 2 — Write a Dependency Counter

Write pseudocode or Java to store `remainingDependencies` for each node. When a predecessor succeeds, decrement the successor's counter and place the successor in the ready queue when the counter reaches 0. Explain how to avoid double-updating when a predecessor retries.

### Exercise 3 — Distinguish READY and RUNNING

After A completes, B, C, and D are all READY, but the executor has only two workers. Describe how the scheduler dispatches them and explain why the remaining node stays READY/QUEUED rather than WAITING.

### Exercise 4 — AND and OR Dependencies

A data-fetching step can use replica 1 or replica 2, needing only the first valid response. Is this an AND or OR dependency? If ordinary Kahn in-degree is used, what happens? Propose a custom readiness condition.

### Exercise 5 — Error Handling

In the graph A→B, A→C, B→D, C→D, A succeeds, B fails, and C succeeds. Determine the state of D under three policies: fail-fast, fallback for B, and an independent error branch. State the conditions under which D is allowed to run.

### Exercise 6 — DAG and Streaming

An actor consumes 3 tokens per firing. Upstream has emitted 2 tokens and has not terminated. Is the actor READY? When the third token arrives, how does the condition change? Explain why "waiting for predecessor completion" is unsuitable for all streaming pipelines.

### Pre-Dispatch Checklist for a Node

- Are all mandatory predecessors of the node satisfied?
- Is the dependency AND, OR, threshold, or optional?
- Are upstream results ready/confirmed according to the contract?
- Are there errors, retries, fallbacks, or cancellations to handle?
- Is the dependency counter updated exactly once and thread-safely?
- Are workers and required resources ready?
- Does the output queue have enough space or does downstream have appropriate demand?
- Does the node belong to a feedback cycle requiring a separate token model?
- Is the scheduler fair and free from starvation?
- Does tracing distinguish dependency wait, queue wait, and execution time?

A correct scheduler must place a node into the READY set **if and only if its dependency conditions are satisfied**. Only then does the scheduler decide when to dispatch it based on resources and scheduling policy. Separating these two steps allows the pipeline to preserve data relations while optimizing parallelism, fairness, and throughput without running tasks prematurely.
