# Choosing a Dataflow Model by Analysis and Execution Requirements

> **Design question:** For a system processing along a data graph, we need to know **what can be verified before running** and **what must be decided when real data appears**. The right dataflow model depends on emission/consumption cadences, graph dynamism, scheduling style, memory needs, ordering, state, and the operational environment.

This lesson belongs to the **Dataflow Models** chapter of the **DATAFLOW_PROGRAMMING** module. The module spans dependency graphs, pipelines, stream joining, scheduling, backpressure, distributed processing, and implementations with Java `CompletableFuture` or Reactive Streams. Here, the focus is on **choosing a model** based on the system properties you need to analyze and guarantee, rather than simply picking a familiar API.

## 1. From identical graphs to different execution approaches

Consider a three-step pipeline:

~~~mermaid
flowchart LR
    S["Data source"] --> A["Preprocess"]
    A --> B["Transform"]
    B --> C["Emit result"]
~~~

The graph shape is identical, yet execution requirements can differ vastly:

- **Audio signal** processing: each transform takes exactly 256 samples, produces exactly 256 samples, repeating periodically; must precompute buffers and real-time responsiveness.
- **Irregular image** processing: one image yields 0 extracted objects, another yields 15; item counts on edges depend on image content.
- **Nightly ETL** processing: each node is a finite job; downstream waits for upstream to succeed.
- **Continuous order-event** processing: sources may emit faster than sinks; needs backpressure, keyed state, and late-data policies.

The shared concepts of **nodes** and **edges** are insufficient to determine the scheduler, buffers, error handling, or static analysis outcomes. We must know the **model's semantics**.

After this lesson, learners will be able to:

1. Distinguish the model families: **Synchronous Dataflow (SDF)**, **Cyclo-Static Dataflow (CSDF)**, **Dynamic Dataflow (DDF)**, **Kahn Process Networks (KPN)**, **task DAG**, and **reactive/streaming dataflow**.
2. Explain which models allow static analysis of firing counts, buffer needs, or execution order, and under what conditions.
3. Select a model matching problem traits: fixed rates, data-dependent branching, finite workflows, or continuous streams.
4. Read a token balance equation example and construct a valid SDF schedule.
5. Separate what the **model** guarantees, what the **runtime** is responsible for, and what must be explicitly designed in the application.

## 2. Six decision axes before choosing a model

Instead of starting with a framework name, answer these questions:

| Decision axis | Question to answer | Impact on model choice |
| --- | --- | --- |
| **Token rates** | Each time a node runs, does it consume/emit fixed, periodic, or data-dependent item counts? | Directly determines pre-runtime scheduling and buffer analyzability |
| **Graph structure** | Are nodes/edges known upfront or can they be added/removed per data? | Decides static analyzability and coordination overhead |
| **Lifecycle** | Does the graph run once to completion or process unbounded data? | Separates finite task DAGs from streaming pipelines |
| **Analysis needs** | Must you prove deadlock-freedom, bounded buffers, or deadline compliance? | Favors models with enough regularity for formal analysis |
| **Result semantics** | Are determinism, per-key ordering, or feedback loops required? | Affects channel read rules, state, and schedulers |
| **Execution environment** | Single machine, multi-threaded, cluster; how fast/slow does data arrive? | Requires examining demand, backpressure, checkpoints, recovery, networking |

**Two foundational notes:**

- **Computation model** and **implementation framework** are two distinct layers. `CompletableFuture` helps build task dependency graphs; Project Reactor helps work with data streams; neither turns every program into SDF or KPN automatically.
- The groups below are placed side by side to **support design decisions**; they **do not form a strictly mutually exclusive taxonomy**. For instance, a workflow DAG can invoke a streaming branch inside, or an SDF actor can run on a distributed scheduler.

## 3. Synchronous Dataflow (SDF): fixed rates, favorable for static analysis

### 3.1. SDF semantics

In **Synchronous Dataflow**, every time an actor (node) fires, the number of tokens it **consumes on each input port** and **produces on each output port** is declared as **fixed**. From these ratios and the graph structure, we can compute token balance relationships and find repeating execution schedules.

The word "synchronous" here denotes **synchrony in token/model ratios**, **not** that all actors must execute at the exact same wall-clock instant.

Example:

~~~mermaid
flowchart LR
    A["Actor A<br/>emits 2 tokens/firing"] -->|"2 produced / 3 consumed"| B["Actor B<br/>consumes 3 tokens/firing"]
~~~

Suppose a single edge:

- Each time **A** runs, A emits **2 tokens**.
- Each time **B** runs, B consumes **3 tokens**.
- The edge initially holds **0 tokens**; B can only run once 3 tokens are present.
- Actors have sufficient source/sink data needed to perform the planned firings.

Let `q_A`, `q_B` be the firing counts in **one steady-state cycle**; we must balance:

\[
2q_A=3q_B.
\]

The smallest positive integer solution is:

\[
q_A=3,\qquad q_B=2.
\]

This means in one balanced cycle, **A runs three times** and **B runs twice**; 6 tokens total are produced and consumed. This is called the **repetition vector**.

### 3.2. Scheduling and buffers from token ratios

One valid sequential schedule for the example above is:

~~~text
A → A → B → A → B
~~~

Checking tokens on the edge:

| Step | Actor running | Tokens before | Produced/consumed | Tokens after |
| --- | --- | ---: | ---: | ---: |
| 1 | A | 0 | +2 | 2 |
| 2 | A | 2 | +2 | 4 |
| 3 | B | 4 | −3 | 1 |
| 4 | A | 1 | +2 | 3 |
| 5 | B | 3 | −3 | 0 |

In **this illustrative sequential schedule**, the channel buffer needs to hold at most **4 tokens**. The schedule `A → A → A → B → B` is also valid yet peaks at **6 tokens**. Schedule selection directly affects memory requirements even with the same balance vector.

SDF analysis helps:

- Compute relative firing counts to avoid unbounded token accumulation across cycles.
- Find feasible sequential/periodic schedules under appropriate conditions.
- Estimate or optimize buffer capacities per schedule.
- Analyze throughput, pacing, and parallelism opportunities when actor costs are known.

**Important limitation:** having a token-balance solution is **not enough** to conclude an arbitrary graph runs without deadlock. Topology, feedback cycles, initial tokens, readiness rules, and actor assumptions must be examined. Proving finite schedules and sufficient buffers requires checking the whole graph under the specific model.

### 3.3. When should you choose SDF?

SDF fits **digital signal processing (DSP)**, image filters, audio/video processing, hardware pipelines, or embedded systems, where data ratios between actors are **predictable** and schedules/memory need pre-runtime analysis.

SDF is poorly suited if an actor can emit 0 or 100 records merely due to varying input values without an appropriate way to model fixed ratios.

## 4. Cyclo-Static Dataflow (CSDF): rates varying in known cycles

**CSDF** extends SDF by letting each actor have **multiple phases**, where token consumption/production rates can vary across phases while **the variation pattern repeats in a fixed cycle**.

For example, actor A has phases:

~~~text
Phase 1: emits 1 token
Phase 2: emits 2 tokens
Repeats: 1, 2, 1, 2, ...
~~~

Actor B consumes **3 tokens** per firing. After one cycle of two A firings, A has emitted 3 tokens total, enough for one run of B:

~~~text
A(phase 1) → A(phase 2) → B → repeat
    +1           +2      −3
~~~

CSDF retains periodic structure to calculate firing counts, buffers, and phase-aware schedules. Compared to SDF, it expresses **pattern-known cadences** more naturally, such as block processing with repeating start/middle/end stages.

**Distinction:** if an actor picks phases based on arbitrary input values, phase order is no longer a predictable static cycle and CSDF alone cannot analyze it as above. A more dynamic model or bounding assumptions are then required.

## 5. Dynamic Dataflow (DDF): data-dependent rates and branches

### 5.1. When actors decide based on token contents

In **Dynamic Dataflow**, consumed/emitted token counts or active branches can depend on **data values or runtime state**. Whether an actor fires and how many tokens it emits are not necessarily fixed by static ratios before execution.

Example event classifier:

~~~mermaid
flowchart LR
    S["Event"] --> C{"Data type?"}
    C -->|"Valid"| V["Process further"]
    C -->|"Invalid"| E["Log error"]
    V --> R["Result"]
~~~

Each event can follow a different branch; output counts on each edge depend on the data. In more general models, an actor may read varying numbers of tokens conditionally to resolve one record.

**Strengths:**

- Models conditionals, data-dependent loops, and pipelines with variable item counts.
- Naturally expresses event processing, parsers, filtering/routing workflows, and algorithms with data-driven control flow.
- Runtime decides which nodes are ready once actual data is sufficient.

**Trade-offs:**

- Hard to deduce firing counts and maximum buffer sizes solely from static graphs/ratios.
- Analyzing deadlock, throughput, schedules, or determinism can be harder; in sufficiently general models, some questions have no universal decision algorithm for all programs.
- Must design resource bounds, fairness, backpressure, state monitoring, and anomalous-data handling.

**Do not conclude** that every DDF graph is non-deterministic. Outputs can remain deterministic if actors, selection rules, and synchronization conditions are tightly specified. **Rate dynamism** differs from **output non-determinism**.

### 5.2. Bounded yet unknown exact rates

Suppose an actor reads one image and emits from **0 to 20 results**. We may know an upper bound per run without having a fixed ratio. **Worst-case** approximations remain useful, though they do not replace SDF static schedules based on exact per-firing ratios.

## 6. Kahn Process Networks (KPN): process networks, FIFO channels, and determinism

**Kahn Process Networks** describe a network of **sequential processes** communicating over **FIFO** channels. In the classic theoretical model:

- Each channel is a FIFO considered to have **unbounded capacity**.
- **Blocking read:** a process needing a token from an empty channel must wait.
- Channel writes never block on channel capacity in the ideal model.
- Each process is **deterministic** and does not inspect "which channel has data first" via a non-deterministic select.

Under these conditions, KPN has an important property: **output streams are uniquely determined by input streams**, independent of how the scheduler interleaves processes. This is valuable when reproducible results are required despite concurrent execution.

~~~mermaid
flowchart LR
    I["Input stream"] --> P["Process P"]
    P -->|"FIFO"| Q["Process Q"]
    P -->|"FIFO"| R["Process R"]
    Q --> M["Aggregator process"]
    R --> M
~~~

**Caveat:** theoretical KPN assumes unbounded FIFOs to preserve semantics. Real machines have finite memory. Replacing them with **bounded-buffer channels and blocking writes** changes waiting behavior and deadlock risks; suitable buffer bounds and scheduling strategies must be proven or selected. One cannot simply claim "KPN always uses bounded memory" or "any bounded setup preserves progress".

KPN is helpful for expressing **stable streaming process networks** where **determinism** under FIFO read rules is critical. KPN **does not** automatically yield an SDF-like static schedule; data volumes and per-process costs can be complex.

## 7. Task DAG and workflow: a finite task graph

Not every system needs actors continuously consuming tokens. In a **task DAG**, each node represents a **finite task**, and edges represent predecessor dependencies before starting or completing another task.

~~~mermaid
flowchart TD
    A["Load data"] --> B["Validate schema"]
    B --> C["Compute regional report"]
    B --> D["Compute product report"]
    C --> E["Combine results"]
    D --> E
    E --> F["Export report"]
~~~

In this DAG:

- **C** and **D** depend on **B** yet not on each other, so they can run concurrently.
- **E** becomes ready only after C and D reach the required state.
- The scheduler picks tasks that are ready and have resources, potentially handling retries or dispatching to other workers per runtime rules.
- **Topological order** describes a valid dependency ordering; it **does not** force tasks to run sequentially.

**Use when:** ETL/batch jobs, software builds, report generation, ML training pipelines, multi-call aggregator APIs, document approval workflows, or business processes with clear completion points.

A task DAG does not prescribe per-edge token rates or prove streaming buffer bounds. Task retries, side-effect safety, checkpoints/recovery, or exactly-once guarantees all depend on the orchestrator and application design.

### 7.1. Relation to Java CompletableFuture

`CompletableFuture` expresses **a value that will exist in the future** and dependencies among tasks. It is a natural implementation tool for small-scale finite graphs:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class BatchQuoteDAG {
    record Order(String id, int subtotal, boolean domestic) {}
    record Quote(String id, int total) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            Order input = new Order("O-17", 500_000, true);

            // Source node: validate before opening two branches.
            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> validate(input), executor);

            // Two independent tasks both requiring validated.
            CompletableFuture<Integer> discounted =
                validated.thenApplyAsync(
                    order -> order.subtotal() * 9 / 10, executor);

            CompletableFuture<Integer> shipping =
                validated.thenApplyAsync(
                    order -> order.domestic() ? 20_000 : 50_000,
                    executor);

            // Join point waiting for both results.
            CompletableFuture<Quote> quote =
                discounted.thenCombine(shipping,
                    (price, fee) -> new Quote(input.id(), price + fee));

            System.out.println(quote.join());
            // Quote[id=O-17, total=470000]
        } finally {
            executor.shutdown();
        }
    }

    static Order validate(Order order) {
        if (order.id().isBlank() || order.subtotal() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        return order;
    }
}
~~~

From the graph, we know `validated` must succeed before both branches; `thenCombine` waits for both branches. We do **not** know which branch finishes first or whether they actually run simultaneously. The example uses `int` for illustrative amounts; real monetary systems require appropriate types and rounding rules.

`CompletableFuture` has no demand/backpressure protocol for multi-element streams. If tasks perform long I/O, choose executors and concurrency caps carefully to avoid overload.

## 8. Streaming / reactive dataflow: continuous streams and demand-driven reactions

In streaming, nodes process **many items over time**, commonly using map, filter, flatMap, merge, zip, window, group, or keyed join operators. The graph can be long-lived with nodes running continuously rather than finishing once like a task DAG.

~~~mermaid
flowchart LR
    S["Continuous event source"] --> F["Filter"]
    F --> G["Group by customerId"]
    G --> W["Windowed aggregation"]
    W --> O["Alerts/Dashboard"]
~~~

**Traits requiring explicit design:**

- **Throughput:** source rates can fluctuate; consumers may be slower.
- **Backpressure:** if supported by the protocol, consumers signal how many more items they wish to receive.
- **State:** windows, joins, or keyed aggregations must retain state, sometimes requiring checkpoints.
- **Ordering:** per-partition order and multi-task completion order can differ.
- **Time:** event time, processing time, watermarks, and late-event policies.
- **Recoverability:** retries, replay, idempotency, and durable state storage.

In **Reactive Streams**, a `Publisher` emits signals to a `Subscriber` through a `Subscription`. `Subscription.request(n)` expresses **n additional items permitted per demand**, **not** `n` items per second. Actual load control also depends on the publisher, operators, and external sources.

### 8.1. Reactor example illustrating the model

Java example using **Project Reactor** (requires `reactor-core` dependency):

~~~java
import reactor.core.publisher.Flux;

Flux<Integer> source = Flux.range(1, 12);

Flux<Integer> pipeline = source
    .filter(n -> n % 2 == 0) // Output item count depends on data.
    .map(n -> n * 10);

pipeline.subscribe(System.out::println);
// Prints: 20, 40, 60, 80, 100, 120
~~~

This illustrates reactive stream processing, though `Flux.range` is **finite and synchronous**, used just to observe operators. Using `Flux.interval` or I/O event sources demonstrates long-lived streams. Writing a `Flux` DSL alone is **not sufficient** to claim a pipeline obeys classical DDF semantics or specific KPN provable properties.

Because `filter` can emit 0 or 1 result per item depending on data, `filter → map` cannot be treated as a simple SDF graph with fixed 1:1 emission ratios on every edge. If static analysis is needed, choose a model that expresses conditionals or impose additional bounds.

### 8.2. Reactive Streams and distribution are not synonymous

A Reactor pipeline can run entirely within **one process**; a distributed streaming system also needs partitioning, network transport, state, and checkpoints. Conversely, a cluster scheduler does not turn a batch DAG into a reactive pipeline. **Execution mechanism** and **data model** must be evaluated separately.

## 9. Comparison table of analyzability and execution

This table describes **typical characteristics**, not promises of every framework or configuration:

| Model | Token rates / lifecycle | Scheduling | Pre-runtime analyzability | Main challenges |
| --- | --- | --- | --- | --- |
| **SDF** | Fixed token counts per actor firing | Static/periodic schedule when graph is feasible | Rate balance, repetition vector, buffers/schedule under assumptions | Cycles, initial tokens, data-dependent actors |
| **CSDF** | Phase-varying rates with predetermined repeating pattern | Analyzable by phase cycle | Schedule/buffer analysis via finite pattern | Phase-state complexity; unsuitable for arbitrary branching |
| **DDF** | Rates/branches depend on data | Usually runtime readiness decisions | Many properties hard to verify generally via static analysis | Buffers, deadlocks, dynamic scheduling, anomalous data |
| **KPN** | Processes reading/writing multi-item FIFOs | Schedule runnable processes | Output determinism under standard KPN assumptions | Unbounded channels are ideal; blocking and finite memory |
| **Task DAG** | Finite tasks with dependencies | Topological readiness, resource-based worker selection | Dependency/critical paths; analyzable if durations known | Retries, side effects, state, and resources |
| **Streaming/reactive** | Multi-item streams, potentially unbounded | Event/demand/scheduler-driven | Some configured bounds analyzable; no default static schedule | Backpressure, state, ordering, windows, recovery |

**Determinism** must be evaluated carefully. A statically scheduled diagram can still have results affected by actors with side effects, changing inputs, or system failures. KPN guarantees determinism under strong conditions; DDF or streaming are not automatically non-deterministic. Never equate "concurrent execution" with "non-deterministic".

## 10. A practical model selection workflow

~~~mermaid
flowchart TD
    A["Dataflow problem"] --> B{"Finite data/tasks with clear endpoint?"}
    B -->|"Yes; task dependencies"| T["Task DAG / CompletableFuture"]
    B -->|"No; stream processing needed"| C{"Consume/produce rates fixed & known?"}
    C -->|"Yes"| S["Prefer considering SDF"]
    C -->|"Known cyclic pattern"| CS["Consider CSDF"]
    C -->|"Data-dependent"| D{"What semantics needed?"}
    D -->|"Token/dynamic branch decisions"| DD["DDF / dynamic actor model"]
    D -->|"Process network + FIFO + blocking reads"| K["Consider KPN"]
    D -->|"Event streams, demand, windows, state"| R["Streaming / Reactive Streams"]
    T --> V["Verify correctness, resources, and errors"]
    S --> V
    CS --> V
    DD --> V
    K --> V
    R --> V
~~~

The diagram is a **priority classification guide**, not an exclusive decision tree. For example, an SDF system is also streaming in the sense of processing token sequences; a dynamic actor model can use Reactive Streams as its runtime. Before finalizing, walk through four steps:

1. **State the output contract.** Must results be exact per key, ordered, windowed, or simply aggregated once branches finish?
2. **Document source bounds.** How many items per step? Are there retries, drops, late arrivals, or load spikes?
3. **Set analysis goals.** Must memory bounds/deadlock-freedom be proved pre-deployment, or are runtime monitoring/limits enough?
4. **Pick matching execution.** Static/periodic schedules, DAG executors, actor schedulers, streaming runtimes; then verify errors, timeouts, backpressure, and recovery.

### Quick scenario selection matrix

| Scenario | Initial choice | Why |
| --- | --- | --- |
| Audio filter chain with fixed sample ratios, tight RAM | **SDF** | Pre-runtime repetition vector and schedule-based buffer analysis |
| Encoder running repeating fixed phases | **CSDF** | Varying rate pattern follows a known cycle |
| Input parser emitting 0–N tokens by content | **DDF / dynamic model** | Token rates decided by data at runtime |
| Deterministic streaming processes with FIFO blocking reads | **KPN**, if assumptions hold | Prioritizes schedule-independent output determinism |
| Nightly report from dependent jobs, finite end | **Task DAG** | Schedules by task dependencies and completion status |
| API calling 3 services in parallel then aggregating | **Task DAG + CompletableFuture** | Finite result set with clear fan-out/fan-in |
| Continuous IoT events needing windowed alerts | **Streaming/reactive** | Backpressure, state, windows, event time |
| Distributed streaming, `orderId` join, retries | **Streaming runtime + keyed state** | Needs correlation, timeouts, durable state, replay policy |

## 11. One problem, three variants, and trade-offs

Suppose we process sensor data expected at 1,000 samples/second, computing averages and emitting alerts.

**Variant A: uniform data, fixed blocks**

If every exact 100 input samples produce one average result, consumption/production can be modeled by fixed ratio **100:1**. SDF is a strong candidate if sources, actors, and real-time conditions obey the fixed contract. Token volumes, pacing, and buffers can be analyzed.

**Variant B: anomaly alerts vary output length**

If encountering an anomalous sample causes an actor to emit extra diagnostic records, that actor's output rate is no longer fixed. Split into **a fixed processing branch** for the main data path and **a dynamic branch** for alerts, avoiding dragging the whole pipeline into a harder-to-analyze model unnecessarily.

**Variant C: data arrives over a network, delayed and late**

If sensors transmit over a network at irregular rates, averaging by **wall-clock/real-time windows** requires choosing timestamps, watermarks, late-record handling, and overload policies. An event-time streaming runtime fits better than counting every 100 items when the business requirement is "average within each real second".

A **hybrid** organization is valid: internally an operator can run a fixed-block algorithm, while the surrounding system uses streaming for unstable data.

## 12. Pitfalls when choosing a model

| Misconception | Why it is wrong | Correction |
| --- | --- | --- |
| "Any graph with edges is SDF" | SDF also requires fixed token rates per port | Specify consumption/production rates first |
| "SDF always runs because balance equations solve" | Cycles, missing initial tokens, or deadlocks can still happen | Verify feasible schedules and initial state |
| "CSDF is DDF because rates change" | CSDF follows a **predetermined** cyclic pattern | Distinguish periodic phases from data-driven branches |
| "KPN guarantees bounded RAM" | Theoretical channels are unbounded | Analyze execution with buffer bounds and blocking behavior |
| "DDF always gives random results" | Dynamic rates do not entail non-deterministic outputs | Check actors, ordering, and input selection rules |
| "DAG means no parallelism" | Independent nodes can run concurrently | Schedule by ready-task sets |
| "Reactive Streams handles all overload automatically" | Non-compliant sources can still push too fast | Check bounded buffers, drop, queue, overload policies |
| "Distributed execution means exactly-once" | Retries/replays can reprocess or duplicate side effects | Design idempotency, state/checkpoints, and transactions |
| "Use one model for every node" | Parts have different analysis requirements | Separate static/dynamic regions with clear boundaries |

### Evaluation criteria after selection

Whichever model is chosen, a verifiable design document should record:

- **Each actor/task:** required inputs, emitted outputs, and firing triggers.
- **Each edge/channel:** buffer bounds, ordering, retries, and lifecycle ownership.
- **Execution schedule:** designer-precomputed or runtime-decided; where parallelism is capped.
- **On errors or slowdowns:** exact rules for retry, fallback, cancel, upstream throttling, or dropping data.
- **Metrics to measure:** throughput, end-to-end latency, queue depth, memory, backlog, retry counts, per-key correctness, and deadline compliance.

## 13. Practice exercise: choosing a model and justifying it

A team is building three components:

**System X:** processes a camera video stream. Every 1 input frame produces exactly 1 filtered frame; color conversion per frame has fixed pixel count and size, needing upfront RAM estimation.

**System Y:** analyzes text. Each paragraph can contain 0–N entities; the pipeline processes each recognized entity and returns a result list.

**System Z:** runs three jobs nightly: fetch CRM data, fetch invoice data, join both datasets into a report. The first two jobs are independent; the last requires both.

**Requirements:**

1. Choose an initial model direction for X, Y, and Z, explaining based on token rates and lifecycle.
2. For X, if filtering changes to "emit frame only when motion is detected", what happens to the 1:1 fixed-rate assumption?
3. For Z, state how to express fan-out/fan-in and conceptually how to use `CompletableFuture`.
4. If Y runs on a continuous stream where the source emits faster than downstream, what operational contracts must be added?

<details>
<summary>Suggested solution</summary>

- **X:** candidate for **SDF** when production/consumption rates are fixed and all actors in the analyzed section satisfy the assumptions. RAM estimation must factor in the execution schedule, other buffers, and initial state, not just frame size.
- **Y:** candidate for **DDF/dynamic processing model** because output token count depends on content. If Y processes continuous events, a streaming runtime with map/flatMap operators is also a suitable implementation choice.
- **Z:** **task DAG**. CRM and invoice loading branches run independently, then a join waits for both. `CompletableFuture.thenCombine` or `allOf` expresses the wait dependency; add proper error and timeout handling.
- **X change:** "emit on motion" creates a content-dependent rate of **0 or 1**, breaking the original 1:1 SDF actor. One can separate the fixed-rate analysis path from the dynamic event branch.
- **Fast stream in Y:** needs demand/backpressure if source supports it, bounded buffers/concurrency, timeouts, overload policies, backlog monitoring, and late-event policies if time-windowed.

</details>

### Self-check questions

1. **Which model has fixed token rates on every actor firing?** SDF.
2. **Which model allows rates to vary along a known cycle?** CSDF.
3. **Why does having a repetition vector solution not guarantee deadlock-freedom?** Because cycles, initial tokens, feasible schedules, and other conditions still matter.
4. **Under what conditions does KPN achieve determinism?** In the standard model with deterministic processes, blocking FIFO reads, and no non-deterministic readiness-based selection.
5. **Late events and keyed joins typically belong to which models?** Streaming/reactive dataflow and time-stateful data processing.
6. **Does `CompletableFuture` automatically provide backpressure for unbounded streams?** No; it represents a single future result.

## 14. Key terms to remember

| Term | Meaning |
| --- | --- |
| **Actor / firing** | Computation node / one processing execution |
| **Token rate** | Number of tokens consumed or emitted on an edge in one firing |
| **Repetition vector** | Number of times each actor must fire in one balanced cycle |
| **Static schedule** | Execution schedule determinable before running |
| **SDF** | Dataflow with fixed token rates |
| **CSDF** | Dataflow with rates varying cyclically by phase |
| **DDF** | Dataflow with runtime data-dependent behavior/rates |
| **KPN** | Process network communicating over FIFOs with blocking reads in the standard model |
| **Task DAG** | Finite task graph with before/after dependencies |
| **Reactive Streams** | Publish/subscribe protocol with demand |
| **Backpressure** | Coordinating in-flight data volume with processing capacity |
| **Deadlock** | State where nodes cannot progress because they wait on mutual conditions |
| **Determinism** | Identical inputs yield identical outputs under specified assumptions |

## 15. Summary

No single dataflow model is best for every problem. **SDF** excels when token rates are fixed and schedule/buffer analysis is needed; **CSDF** preserves analyzability when rates vary cyclically; **DDF** expresses data-dependent branching and element counts; **KPN** emphasizes FIFO process networks with determinism under strict assumptions. **Task DAGs** suit finite dependent tasks, while **streaming/reactive** models fit long-lived event streams requiring load and state control.

A solid design begins with **consumption/production contracts, ordering, and firing conditions**, followed by analysis goals, execution schedules, and resource limits. Once those are clear, choosing `CompletableFuture`, Reactive Streams, or a distributed runtime aligns directly with actual execution requirements rather than mere technology habits.
