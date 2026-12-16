# Static Dataflow and Dynamic Dataflow

## 1. Both are dataflow, so why do we need two execution organizations?

In **DATAFLOW_PROGRAMMING**, a program is represented by tasks (nodes/actors) and data streams flowing along the dependencies between them. A task is triggered when appropriate inputs are available, rather than relying solely on statement position in the program. This model supports pipelines, stream joining, parallel execution, distributed processing, and APIs such as `CompletableFuture` or Reactive Streams.

Consider comparing two systems:

- **Fixed-stage image processor:** each image is sequentially decoded, resized, and encoded. On each run, the number of data units each stage reads/writes is fixed, and the relationships between stages are known in advance. We can plan a repeatable execution schedule.
- **Event-driven order processor:** some orders require additional verification while others skip this step; when shipping rates arrive depends on an external service; the number of events per order also varies. At runtime, the system must decide which tasks have sufficient data and which branches actually need to be executed.

The first example favors **static dataflow**; the second requires **dynamic dataflow semantics** in at least part of the pipeline. However, the terms *static* and *dynamic* are also used with multiple meanings in technical literature. To design accurately, it is necessary to distinguish which properties of the graph and the execution engine are changing.

After this lesson, you will be able to explain the difference between static and dynamic dataflow, analyze firing conditions and the role of tokens, recognize when static scheduling is possible, build an example in Java, and choose a model based on practical needs.

## 2. Clarifying terminology: three independent axes

A dataflow system has a **directed graph** \(G=(V,E)\): nodes \(V\) perform tasks; edges \(E\) represent data channels or dependency relationships. When speaking of static/dynamic, at least three axes may be referenced:

| Axis | Static case | Dynamic case |
|---|---|---|
| **Graph structure** | The set of nodes and edges is predetermined | Nodes/edges can be created, replaced, or removed at runtime |
| **Token rates** | Each firing reads/writes a fixed, known number of tokens | The number of tokens read/written depends on data, state, or conditions |
| **Scheduling and firing instances** | The execution plan/firing sequence can be precomputed under suitable assumptions | Ready nodes and processing instances are selected based on actual tokens/events |

**These three axes must not be conflated.** A graph can be completely fixed yet still contain a `filter` node that emits 0 or 1 element depending on data; that is a dynamic token rate. Conversely, a pipeline streaming many records over time is not necessarily dynamic dataflow: a static graph with fixed token rates can run infinitely over a data stream.

In signal processing theory and systems, **Synchronous Dataflow (SDF)** is a classic static model with a fixed number of tokens consumed/produced per firing. **Dynamic Dataflow (DDF)** typically allows firing rules or token counts to vary with data. In classical dataflow computer architecture, the terms *static dataflow* and *dynamic dataflow* also describe whether **one or multiple concurrent execution instances** of a node are permitted, using *tagged tokens* to match the correct instance. The two usages are related but not entirely synonymous.

In this lesson, we use static/dynamic models according to **execution semantics and token rates**, while indicating when structural changes or multiple concurrent instances affect the conclusions.

## 3. Static dataflow: knowing data volume and dependencies in advance

In a static model such as SDF, we assume:

1. **Actors and edges are known:** the pipeline has a predetermined structure for the running version of the program.
2. **Token counts on each edge per firing are known:** an actor consumes \(c_e\) tokens and produces \(p_e\) tokens at fixed rates on each edge \(e\).
3. **Firing rules are determinable from token counts:** an actor only runs when it has the required number of tokens and suitable resource conditions.
4. **A periodic schedule can be analyzed if the system is consistent and feasible:** determine how many times each actor runs to balance tokens; then find a valid schedule with respect to ordering and buffering.

The strength is that **consistency, memory requirements, execution schedules, and potential throughput** can be analyzed before receiving concrete data. This is why SDF is often suited for digital signal processing, media processing, and pipelines with stable data ratios.

### 3.1. Example with two actors having different token rates

Consider the pipeline:

```mermaid
flowchart LR
    A["Actor A\nProduces 2 tokens/firing"] -->|"Each A produces 2; each B consumes 3"| B["Actor B\nConsumes 3 tokens/firing"]
```

Suppose the edge initially has no tokens. Each time A runs, it puts **2 tokens** into the queue. Each time B runs, it requires **3 tokens** and removes 3 tokens from the queue. Let \(q_A\) and \(q_B\) be the number of firings in a repetition cycle. For the token count on the edge to return to its initial value after a cycle, we need:

\[
2q_A = 3q_B.
\]

The smallest positive integer solution is \(q_A=3\), \(q_B=2\). One valid schedule is:

```text
Order:           A    A    B    A    B
Tokens left:     2    4    1    3    0
```

| Step | Actor | Tokens before | Delta | Tokens after |
|---|---|---:|---:|---:|
| 1 | A | 0 | +2 | 2 |
| 2 | A | 2 | +2 | 4 |
| 3 | B | 4 | −3 | 1 |
| 4 | A | 1 | +2 | 3 |
| 5 | B | 3 | −3 | 0 |

In this simple model, the schedule reaches a **maximum buffer level of 4 tokens** and can be repeated. A schedule `A A A B B` is also balanced but requires a maximum buffer of 6 tokens. Therefore, even when firing counts in a cycle are known, **execution order still affects buffer requirements**.

Note: the balance equation only determines firing count ratios; it **does not by itself guarantee** the existence of a valid schedule when the graph has cycles, insufficient initial tokens, or buffer constraints. Progress and resources must also be considered.

### 3.2. General form of the balance equation

For an edge \(e\) going from actor \(u\) to actor \(v\), in a steady cycle:

\[
p_e\,q_u = c_e\,q_v.
\]

Where \(p_e\) is the number of tokens \(u\) produces on \(e\) per run; \(c_e\) is the number of tokens \(v\) consumes from \(e\) per run. Setting up a system of equations for the edges yields the firing count ratios if an appropriate positive solution is found.

From the solution and initial token conditions, we can find a **static schedule** or **periodic schedule**. If no executable schedule exists, missing tokens, finite buffers, or dependency cycles can cause actors to wait forever.

### 3.3. Static does not mean sequential

```mermaid
flowchart LR
    I["Input"] --> F["Fixed normalization filter"]
    F --> X["Extract feature X"]
    F --> Y["Extract feature Y"]
    X --> J["Join results"]
    Y --> J
    J --> O["Output"]
```

The two branches `X` and `Y` can run in parallel if they are independent of each other. The scheduler can pre-plan independent groups of actors, utilizing multiple CPU cores or devices while preserving dependency relationships. Hence, **static refers to pre-runtime analyzability**, not "only one task can run at a time".

## 4. Dynamic dataflow: execution conditions decided by data

In dynamic dataflow, the runtime must use **information that emerges during execution** to decide which tasks can fire. Common sources of dynamism include:

- **Conditional branching:** only part of the pipeline is selected depending on input values.
- **Variable token counts:** `filter` may produce 0 or 1 token; `flatMap` may produce multiple elements; loops have unknown iteration counts beforehand.
- **Asynchronous data arrival:** tasks depend on APIs, networks, devices, or users with variable latency.
- **Joining by key, window, or completion event:** an actor only runs when a matching set of tokens with the same `requestId` arrives, a window closes, or a watermark is received.
- **Multiple concurrent instances:** the same node processes multiple orders; tokens must carry instance/iteration identifiers so they are not mismatched.

For example, an application processing system: normal applications go straight to approval, while risky applications require an extra external verification step. The graph structure can be **predefined**, yet **each token's path depends on the data**.

```mermaid
flowchart LR
    I["Receive application"] --> C{"Needs extra verification?"}
    C -->|"Yes"| V["Additional verification"]
    C -->|"No"| P["Pass straight through"]
    V --> M["Selective merge"]
    P --> M
    M --> R["Result"]
```

For **one application**, only one of the two branches `V` and `P` typically produces a token. If the merge node `M` is implemented as an **AND-join waiting for tokens from both branches**, the pipeline will hang because the unchosen branch never emits data. `M` here needs a **selective merge** or other semantics indicating which branch was active. This is a core difference in firing rules, independent of whether the arrows change.

### 4.1. Tagged tokens for multiple execution instances

Suppose two applications `H-01` and `H-02` pass through the same `Approve` actor:

```text
token(verify, H-02) arrives first
token(base,   H-01) arrives second
token(base,   H-02) arrives next
token(verify, H-01) arrives last
```

If the actor needs `base` and `verify` for the **same application**, it must not pair the first token with the second just because they occupy the two missing ports. In a dynamic dataflow system supporting multiple instances, tokens can carry a **tag** such as `(nodeId, requestId, iteration, port)` to identify the computation/instance to trigger.

One form of readiness condition for an `AND-join` with key `k`:

\[
ready(v,k) \iff \bigwedge_{p\in required(v,k)}\mathrm{count}(v,p,k)\ge 1.
\]

The set of ports `required(v,k)` can even depend on the chosen path. This condition merely illustrates the rule of waiting for all required ports; a `merge` node, by contrast, can run when **at least one port** holds a valid token. The runtime must **atomically reserve or consume** the selected token set to prevent two workers from using the same token for two unintended runs.

### 4.2. Classical dynamic dataflow model and multiple firing instances

In classical dataflow architecture, a simple **static dataflow** model may limit each edge to one token or allow only one active instance of a node; loops and overlapping invocations are therefore difficult to execute concurrently. **Dynamic dataflow** allows multiple tokens of different instances/iterations to coexist on the same data path and uses tags to match the right arguments. This is an **architectural meaning** of "dynamic", distinct from the definition "number of tokens produced varies with data" used in some stream processing models.

All these concepts point to the same question: **can a single firing schedule be known in advance, or must each set of tokens be identified as data arrives?** Many practical runtimes use a structurally static graph, yet trigger tasks based on data and support multiple asynchronous instances.

## 5. Direct comparison of the two models

| Aspect | Static dataflow (e.g., SDF) | Dynamic dataflow (e.g., data-driven DDF) |
|---|---|---|
| Tokens per actor firing | Fixed, known in advance | Can vary by data/state |
| When an actor is eligible | Based on fixed specified token counts | Also depends on guards, keys, branches, windows, actual messages |
| Pre-scheduling capability | Can find a periodic schedule when conditions allow | Usually needs runtime scheduling; some parts can still be pre-scheduled |
| Buffer analysis | Bounds can be calculated or estimated more clearly | Depends on event volume, branches, and actual arrival rates |
| Concurrent instances | Depends on runtime; not necessarily a single instance | Often needs to manage many parallel instances/keys |
| Best suited for | DSP, periodic pipelines, steady media transformations | Event processing, conditional business logic, asynchronous APIs |
| Trade-off | Easy to optimize but inflexible when token rates vary | More flexible but requires synchronization, observability, and resource control |

**Neither model is always faster.** Static dataflow reduces coordination overhead when schedules can be prepared ahead of time. Dynamic dataflow avoids unnecessary work and reacts to actual data, but costs for token matching, state storage, queues, and scheduling can increase. Performance also depends on task granularity, parallelization, network speed, and buffering.

## 6. How the scheduler works

### 6.1. Static schedule

For a graph with fixed token rates, after proving a valid cycle, the runtime can repeat the schedule:

```text
schedule = [A, A, B, A, B]  // 2-token / 3-token model
while requests remain to be processed:
    for actor in schedule:
        wait if data or resources are needed per contract
        run actor
```

The plan can be implemented as loop code, schedule tables, or parallel task groups. If an external source temporarily stops providing data, **a predetermined schedule may still have to wait for data**; "static schedule" does not mean completion time is always fixed.

### 6.2. Dynamic schedule

With variable inputs and branches, the runtime can maintain per-port/per-key inboxes, a ready set, and a worker queue:

```text
onToken(node, port, key, token):
    store token into inbox[node, port, key]
    while firingRule(node, key, inbox) identifies a valid input set:
        reserve matching token set, do not reuse outside contract
        enqueue invocation(node, key, reservedTokens) into readyQueue

onWorkerAvailable():
    pick valid invocation by resources/priority
    execute actor and handle success, error, or cancellation
    emit output tokens with correlation key
    release resources and update state
```

One cannot simply use `inDegree(node) == received token count` for dynamic streaming: two tokens on the **same port**, or tokens belonging to **two different applications**, cannot substitute for a missing token on the other port. When processing in parallel, rule checking and token reservation must be protected by synchronization, keyed actors, or appropriate atomic mechanisms.

Some systems use **hybrid scheduling**: assigning a fixed schedule to internal stages with stable rates, while using dynamic scheduling where conditional branches, asynchronous APIs, or distributed channels arise.

## 7. Java: data conditions creating asynchronous processing branches

The following example uses `CompletableFuture` to illustrate a **task graph expanded at runtime based on results**. After the initial check, the system only creates an extra verification future when the application is flagged for review. This is a practical technique of dynamic dataflow programming, although `CompletableFuture` **is not** a general-purpose DDF machine with tagged tokens and self-managed queues.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DynamicDataflowDemo {
    static CompletableFuture<String> process(
            String requestId, boolean needsReview, ExecutorService pool) {

        CompletableFuture<String> validated =
                CompletableFuture.supplyAsync(
                        () -> "validated:" + requestId, pool);

        return validated
                .thenCompose(result -> {
                    if (!needsReview) {
                        return CompletableFuture.completedFuture(result);
                    }
                    // Only create this async task when the branch is selected.
                    return CompletableFuture.supplyAsync(
                            () -> result + ":reviewed", pool);
                })
                .thenApply(result -> "done:" + result);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> a = process("H-01", false, pool);
            CompletableFuture<String> b = process("H-02", true, pool);

            CompletableFuture.allOf(a, b).join();
            System.out.println(a.join()); // done:validated:H-01
            System.out.println(b.join()); // done:validated:H-02:reviewed
        } finally {
            pool.shutdown();
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac DynamicDataflowDemo.java
java DynamicDataflowDemo
```

In the example:

1. `validated` is a shared dependency for every application.
2. `thenCompose` selects the **next future** according to each application's conditional value; the asynchronous result is flattened into a single future instead of `Future<Future<T>>`.
3. Branch `H-01` skips verification; branch `H-02` executes an additional task.
4. `allOf` is used at the **final waiting point** to wait for both applications. This is an **AND-join** of the two outermost futures, distinct from the *merge* node of alternative paths inside one application.

Note: `thenApply` and `thenCompose` without the `Async` suffix do not guarantee the callback runs on a separate thread. `join()` blocks the calling thread at the result boundary. Errors in a future can propagate to the result and produce a `CompletionException`; real-world applications need to handle timeouts, cancellation, and failure policies. If processing millions of applications, one cannot create unbounded `CompletableFuture` instances without a mechanism to limit in-flight tasks.

### 7.1. `CompletableFuture` does not by itself decide static or dynamic

A `thenApply → thenApply` chain has a nearly fixed structure; `thenCombine` creates a wait point for two results; `thenCompose` can create tasks depending on runtime conditions. However, the API is a **tool for expressing asynchronous dependencies**: static or dynamic nature belongs to the application's **token rules, task structure, and execution schedule**, not to the library name alone.

## 8. Reactive Streams: fixed graph, dynamic stream behavior

Consider the processing pipeline:

```mermaid
flowchart LR
    P["Publisher: events"] --> F["Filter: keep valid events"]
    F --> M["Map: transform"]
    M --> S["Subscriber: store results"]
```

The diagram can be **completely fixed** at runtime. However, `filter` produces **0 or 1 token** per incoming token, depending on event content; with an operator like `flatMap`, one input event can even lead to multiple outputs. Thus, the emission schedule and total element counts on each edge **are not necessarily known in advance**, even though the graph does not change nodes or edges.

In Reactive Streams, a `Subscriber` requests demand via `Subscription.request(n)`. The `Publisher` must respect the granted demand per contract; this mechanism supports **backpressure** when downstream is slow. Variable data rates do not automatically make every pipeline a theoretical DDF model; rather, they show that the runtime must handle state and demand at execution time.

| Situation | What must be determined at runtime |
|---|---|
| `filter` drops an element | Must not wait for an output token that never exists |
| Two sources merged (`merge`) | Accept valid tokens from whichever source arrives first, respecting demand |
| Pairing (`zip`) | Wait for the next token from each side, handle when one source ends early |
| Keyed join (`join`) | Only combine elements with the same key and window/lateness policy |
| Source faster than downstream | Bound buffers, limit in-flight tasks, and signal backpressure |

**Distinguish run condition from emission condition:** an actor may have enough input tokens, yet lack buffer space or downstream demand. Depending on the design, the actor must pause, hold results, or stop consuming more inputs until capacity becomes available. That is an essential part of dynamic execution semantics in continuous pipelines.

## 9. Loops and state in the two models

A dataflow graph with cycles is not inherently wrong. Consider an accumulator:

\[
s_{t+1}=s_t+x_t,\qquad s_0=0.
\]

```mermaid
flowchart LR
    X["x(t)"] --> A["Add"]
    D["Delay: init s(0) = 0"] -->|"s(t)"| A
    A -->|"s(t+1)"| D
    A --> O["Sum at step t+1"]
```

If the `Delay` actor provides the initial token `0`, each iteration can take `x(t)` and `s(t)` to produce `s(t+1)`. When every cycle consumes/produces a fixed number of tokens, it can be modeled as a **static graph with state and initial tokens**. If the loop count depends on a `while (value < threshold)` condition or an actor emits a variable number of tokens, appropriate dynamic semantics are required.

Without initial tokens or a source capable of emitting data, a cycle full of actors waiting for inputs risks **deadlock**. Finding a firing count solution is not enough to guarantee system progress; initial tokens, firing rules, and buffer constraints must be examined. For multiple concurrent instances, state must be isolated by key or governed by clear synchronization rules.

## 10. Distributed systems: late, duplicate, and lost tokens

When placing actors across multiple machines, sending tokens over the network increases latency and can alter arrival order. In general, the following issues matter more than whether the graph is fixed:

- **Correlation:** attach `requestId`, session key, iteration index, or `eventTime` to match the right tokens and detect stale records.
- **Message redelivery:** retries can create duplicate tokens; actors with side effects need idempotency or appropriate deduplication mechanisms.
- **Timeouts:** a missing token from a branch must have rules for timeout, failure, default value, or cancellation.
- **Capacity:** bound inboxes, edge buffers, and in-flight task counts; configure inter-process backpressure where possible.
- **Recovery:** persist state, checkpoints, and data consistency if resumption after a worker or machine failure is desired.

The `ready` condition only confirms sufficient **logical inputs**; it does not guarantee inputs were delivered **exactly once**, nor does it guarantee resources exist. In dynamic dataflow, the scheduler often has to check data conditions, memory, execution capacity, and failure policies together.

## 11. Choosing a model for real-world problems

Start by asking **are token rates and firing rules known in advance?** and then see whether variation is truly needed across all stages or just a few nodes.

| Problem | Suggested approach | Reason |
|---|---|---|
| DSP pipeline: each actor reads/writes a fixed number of samples | SDF/static schedule | Balance equations can be solved and buffers optimized |
| Frame processing with a fixed number of stages | Structurally static pipeline; consider precomputed schedule | Dependencies are stable, easy to parallelize per frame |
| Event filtering and `flatMap` transformations | Stream-driven runtime | Output counts depend on each event's content |
| Conditional order approval, calling async APIs | Dynamic or hybrid task graph/schedule | Execution branches and completion times are unknown beforehand |
| Joining multiple sources by `orderId` within a window | Stateful dynamic join | Must wait for matching token pairs and handle timeouts |
| ETL with both periodic and interactive parts | Hybrid scheduling | Keep predictability in fixed stages and flexibility in event-driven parts |

When designing, explicitly document:

1. **Actor inputs/outputs:** data types and token counts consumed/produced on each edge per firing.
2. **Firing rules:** wait for all, wait for any, positional zip, keyed join, guard condition, or window close.
3. **Identity of a processing instance:** is a `requestId` tag needed, or is only one run active in the entire pipeline?
4. **Execution constraints:** worker count, maximum buffers, resources, latency, and backpressure.
5. **Completion and errors:** when sources finish, skipped branches, timeouts, retries, and task cancellation.

A **hybrid** model is often advantageous: for example, internally an audio decoding stage runs via an SDF schedule by sample blocks; externally, sources/distribution channels and user orchestration policies are organized dynamically by events. There is no need to force a single model onto the entire system when requirements differ across parts.

## 12. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "If the graph doesn't change, it must be static dataflow." | A fixed graph can still have `filter`, conditional branches, variable token counts, or multiple concurrent instances. |
| "If there is streaming, it must be dynamic dataflow." | SDF can also process continuous streams repeatedly with fixed token ratios. |
| "Static schedules always run in fixed wall-clock time." | External sources, CPU load, or buffers can still cause the schedule to wait. |
| "Finding a balance solution means running without deadlock." | Initial tokens and an executable firing order must still be verified. |
| "Receiving enough tokens means they can be joined immediately." | Tokens must match the right port, right key/instance, and satisfy node rules. |
| "Every multi-input node is an AND-join." | `merge`, `zip`, `combineLatest`, and conditional branches have different firing semantics. |
| "`CompletableFuture` manages backpressure automatically." | Futures represent asynchronous results; in-flight futures/tasks must be bounded; Reactive Streams has its own demand protocol. |

## 13. Self-practice exercises

**Exercise 1 — Token balancing.** Actor A produces 3 tokens/firing, actor B consumes 2 tokens/firing on the same initially empty edge. Find the smallest positive solution \((q_A,q_B)\). Write a valid schedule and compute the maximum buffer level of that schedule.

**Exercise 2 — Identifying the three axes.** A pipeline has a fixed `source → filter → map → sink` graph. `filter` drops 60% of records depending on data, while downstream limits demand. State whether the graph structure is static or dynamic, whether token rates are static, and what token emission scheduling depends on.

**Exercise 3 — Choosing a merge rule.** A record is sent to a classifier node. Only when flagged as high risk does an extra check step run; afterwards both cases go to a `publish` node. If `publish` waits for outputs from both the "check" branch and the "skip" branch, what happens? What rule should replace it?

**Exercise 4 — Keyed instance matching.** Two orders `O-1`, `O-2` both wait for `tax` and `shipping` results; tokens arrive interleaved. Why can they not be matched by arrival order? Propose a minimal tag and a way to prevent the same token from firing twice.

**Exercise 5 — Comparing Java constructs.** With `CompletableFuture`, explain why `thenCombine` is suitable when one computation needs two independent results, whereas `thenCompose` fits when the next step is only created after knowing the first result. Do these two operators automatically define buffer bounds between a Publisher and a Subscriber?

### Suggested answers

- **Exercise 1:** Equation \(3q_A=2q_B\), smallest solution \((2,3)\). Schedule `A B A B B` is valid: token counts are `3,1,4,2,0`; maximum buffer level is **4 tokens**.
- **Exercise 2:** Structurally static graph; output token count of `filter` per firing is **dynamic** (`0` or `1`); emission and processing depend on actual elements, demand, and downstream acceptance capacity.
- **Exercise 3:** The `publish` node gets stuck waiting for a branch that never emits a token for that run. Use a selective branch merge (`merge` or equivalent), or explicitly represent the skipped branch state.
- **Exercise 4:** Must match `tax(O-1)` with `shipping(O-1)` and similarly for `O-2`; a tag `(orderId, iteration, inputPort)` can be used when multiple iterations are needed. Atomic token reservation/consumption and state transitions are required.
- **Exercise 5:** `thenCombine` waits for both futures to succeed; `thenCompose` chains a subsequent future dependent on the prior result. Neither creates a `request(n)` protocol or backpressure for a Reactive Streams flow.

## 14. Summary

**Static dataflow** is useful when token consumption/production rates and dependency relationships can be analyzed ahead of time; models like SDF allow finding firing counts, execution schedules, and buffer needs. **Dynamic dataflow** handles cases where rules or token counts depend on data, branches are chosen at runtime, and multiple asynchronous instances must match the right tokens. Whether graph structure is static or dynamic is **a separate classification dimension**, insufficient on its own to fully determine execution semantics.

When implementing DATAFLOW_PROGRAMMING, start from the actor input/output contract, specify firing rules, determine how each processing instance is identified, and only then choose static scheduling, dynamic scheduling, or a hybrid approach. This separation helps build pipelines that both respect data dependencies and keep buffers, backpressure, and progress under control when scaling to distributed systems.
