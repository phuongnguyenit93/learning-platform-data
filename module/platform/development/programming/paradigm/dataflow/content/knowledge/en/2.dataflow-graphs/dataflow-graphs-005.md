# Data Units (Tokens) and the Semantics of a Firing

In a **dataflow programming** graph, nodes represent computations, edges represent data transmission and dependencies, and a **token** is the unit of data that appears on edges during execution. A node can perform a **firing** only when the model's required conditions are met, usually starting with having sufficient tokens on its input ports.

This is how to read a graph at the level of **execution semantics**: not only knowing where data flows from and to, but also **when a computation is allowed to run, which data that run consumes, and which data it produces**. This concept is foundational when designing pipelines, scheduling, branch joining, stream processing, backpressure, and distributed graphs; it also helps distinguish the token model from implementation mechanisms such as `CompletableFuture` and Reactive Streams.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a token is, what it can carry, and how it differs from a node or an edge.
2. Distinguish an **enabled** node from an **executing** node and a **completed** firing.
3. Simulate token consumption and production on FIFO edges for single-input and multi-input nodes.
4. Explain why the number of tokens consumed or produced in one firing depends on the model and operator type.
5. Recognize issues such as mismatched data pairing, missing tokens causing waits, cycles lacking initial tokens, and buffer bounds.

## 1. What Is a Token in a Dataflow Graph?

Consider a simple pipeline:

```mermaid
flowchart LR
    S["Number source"] -->|"2, 5, 7, ..."| M["Double"]
    M -->|"4, 10, 14, ..."| O["Receive result"]
```

In this diagram:

- The **node** `Double` defines the computation `x -> 2*x`.
- The **edge** from `Number source` to `Double` defines the path/dependency relationship.
- The **tokens** `2`, `5`, `7` are distinct data items appearing sequentially along the edge.

A logical edge can carry **many tokens over time**. The number of edges does not increase as more items pass through the pipeline. Depending on the language or system, a token may also be called an *item*, *record*, *message*, *value*, or *event*. These terms carry nuances: for instance, an event typically refers to something that happened, whereas a token in dataflow theory emphasizes its role of **being produced, becoming available, and being consumed** during node activation.

### What can a token carry?

| Component | Examples | Meaning |
| --- | --- | --- |
| Data value | `42`, `Order`, `byte[]` | The payload used by the computation. |
| Type/schema | `Integer`, `ValidatedOrder` | Defines valid inputs for the node. |
| Correlation key | `orderId = "ORD-42"` | Helps pair matching tokens across multiple branches. |
| Time metadata | `eventTime = 10:00:03` | Useful for time windows and late events. |
| Identifier or version | `eventId`, `version` | Useful for tracing, deduplication, and data updates. |

**Not every token has all of the fields above.** In classical models, a token might be just an integer or a control signal. In modern distributed systems, a value may carry application- or runtime-defined metadata. A token can carry an entire structure or a batch; **a token does not necessarily correspond to one byte or one record**.

### Where do tokens reside?

To study semantics, we often model each edge as a **channel holding tokens**, such as a FIFO (*first in, first out*) queue:

```text
Source  -->  edge e: [t1, t2, t3]  -->  Processing node
                     ^
             earlier-arriving token on the left
```

The node receives token `t1` before `t2` if the channel preserves FIFO order. However, **FIFO is not the default for every edge type in every system**: a `CompletableFuture` dependency is not a multi-token queue, and a distributed channel may offer different ordering guarantees. When FIFO is used in this lesson, it is an **explicit illustrative assumption**, not a promise across all dataflow libraries.

## 2. What Does a *Firing* Mean?

**One firing** is one execution of a node's computational behavior according to the model's rules: taking the required input tokens, updating internal state if any, and producing the corresponding output tokens. For a **simple stateless actor**, you can picture it as:

\[
\text{input token(s)} \xrightarrow{\text{one firing of } f} \text{output token(s)}
\]

Example of the `Double` node with one input and one output:

```text
Before firing:  in = [2, 5, 7]    out = []
Execution:      take 2; compute 2 * 2 = 4
After firing:   in = [5, 7]       out = [4]
```

The next firing can take `5` and produce `10`. Thus, **one firing does not mean "process the entire stream"**. It is a bounded unit of execution defined by the model.

### Enabled, executing, and completed are three distinct states

Suppose a `Join` node requires one token at each port `left` and `right`:

| State | Condition / Progression | Conclusion |
| --- | --- | --- |
| **Enabled** | `left` has a token and `right` has a token; other model conditions are also met | The node **can** be picked by the scheduler to run. |
| **Executing** | The runtime has started processing a firing | The computation occupies resources or is awaiting internal operations. |
| **Completed** | Firing finishes under model semantics | Outputs/state of the firing have been committed per execution rules. |

Therefore, **having enough tokens does not mean the node is already running**. The scheduler may delay it due to resources, priorities, full output buffers, or concurrency limits. Conversely, a running node has not necessarily emitted all output tokens yet; the runtime might emit results only upon completion, or implement data emission differently.

In many *actor-based dataflow* descriptions, the token-sufficiency condition is called a **firing rule**. In general streaming models, the condition may also depend on data labels, time, state, or operator-specific activation policies.

### A firing is not necessarily a thread or an API call

A firing is a **semantic unit**, not a guarantee that the OS spawns a thread. A runtime may:

- execute multiple firings sequentially on a single thread;
- run independent firings of different nodes in parallel;
- group multiple items into a batch to reduce overhead;
- execute an actor on another machine in a distributed model.

Hence, **the graph shows dependency relationships**, while **the scheduler and runtime decide how execution is realized**.

## 3. Token Consumption and Production Rules

For an actor `A`, we can specify:

- `c_i`: number of tokens that must be **consumed** at input port `i` in one firing.
- `p_j`: number of tokens **produced** at output port `j` after firing.
- `f`: the computation transforming received tokens into new outputs/state.

In **synchronous dataflow (SDF)**, consumption and production rates `c_i`, `p_j` are fixed for each actor/port. In **dynamic dataflow**, quantities or firing conditions can vary based on tokens, state, or control branches. You must not apply a "one token in, one token out" rule to all graphs.

### Single input, single output

A `square` node configured to consume `1` and produce `1`:

```text
in = [2, 3]    out = []
firing #1: consume 2 -> produce 4
firing #2: consume 3 -> produce 9
in = []        out = [4, 9]
```

A filter node `filter(x > 0)` may consume an item yet **produce no output** if the condition is false. In some models, a filter is a dynamic actor with variable output rates; in stream frameworks, `filter` is usually viewed as an operator receiving items and forwarding only matching ones.

### Two inputs: tokens needed on both sides

Suppose actor `sum` consumes **one token from each port** and emits **one sum token**. Each edge is FIFO and items correspond positionally:

```mermaid
flowchart LR
    L["left: [2, 5, 7]"] --> J["sum(left, right)"]
    R["right: [10, 20]"] --> J
    J --> O["out: [12, 25]"]
```

| Step | Remaining `left` | Remaining `right` | `out` | Can fire again? |
| --- | --- | --- | --- | --- |
| Initial | `[2, 5, 7]` | `[10, 20]` | `[]` | Yes |
| After firing 1 | `[5, 7]` | `[20]` | `[12]` | Yes |
| After firing 2 | `[7]` | `[]` | `[12, 25]` | No, missing token on `right` |

The node received enough data to run **twice**, even though `left` had three tokens. Token `7` is not consumed yet; it can be used when a new token arrives on `right`.

### One firing can consume multiple tokens on the same port

Consider actor `pairAndAdd` with consumption/production rates:

\[
c_{left} = 2, \qquad c_{right} = 1, \qquad p_{out} = 1
\]

The node takes **two** tokens from `left` and **one** token from `right`, then sums all three values:

```text
left  = [3, 4, 5, 6]
right = [10, 20]

firing #1: (3 + 4) + 10 = 17
firing #2: (5 + 6) + 20 = 31

out = [17, 31]
```

If `left` has only one token while `right` has ten tokens, the node is **not enabled** under the SDF rule in this example. One token on `left` does not satisfy `c_left = 2`.

### What is special about sources and sinks?

- A **Source** may have no data input ports; its emissions are driven by schedules, external signals, timers, or source availability.
- A **Sink** may have no data output ports; a firing consumes data to write logs, store rows, display output, or trigger side effects.

Having no inputs **does not mean a source can emit endlessly without control**. With bounded-capacity channels, emission also depends on buffers, flow control, and source policies.

## 4. Firing and Graph State Transitions

Each edge can be modeled by its count of queued tokens. Let `q_e` be the number of tokens on edge `e`; a valid firing **decreases** tokens on consumed inputs and **increases** tokens on produced outputs:

\[
q_e' = q_e - c_e + p_e
\]

Here `c_e`/`p_e` are the amounts consumed/produced **on edge `e` itself during the firing under consideration**; unaffected edges have `c_e = p_e = 0`. This formula captures **token counts**, not ordering, token payloads, or internal actor state.

On a bounded channel with capacity `K_e`, after firing the following must hold:

\[
0 \le q_e' \le K_e
\]

In bounded-resource/bounded-buffer models, the runtime must also ensure no under-reading of tokens and no writing beyond capacity when committing results. A runtime may reserve output space before running, block writes when buffers are full, or use a demand protocol. Thus, having sufficient input tokens is a **necessary** condition, though not always a **sufficient** condition to complete a firing in a real system.

### Simulating a scheduling loop

The pseudocode below illustrates a scheduler for a graph with simple SDF actors and FIFO edges. Its purpose is to describe **activation rules**, not to serve as an optimal scheduling algorithm:

```text
repeat:
    readyActors = []

    for each actor A:
        enoughInput  = all(inputQueue[i].size >= consumeRate(A, i))
        enoughOutput = all(outputCapacityAvailable(A, j))
        if enoughInput and enoughOutput:
            readyActors.add(A)

    if readyActors is empty:
        break   // Graph is waiting for data, waiting for capacity, or deadlocked.

    A = scheduler.choose(readyActors)
    inputs = takeRequiredTokens(A)     // Consume exact token count per port.
    outputs = A.compute(inputs)        // Compute according to actor definition.
    publishOutputs(A, outputs)         // Emit tokens onto output edges.
```

The pseudocode simplifies reservation and atomicity; real runtimes may separate reading, computing, and writing steps or run asynchronously. For stateful actors, the runtime must also read/update state properly. Observing no ready actors **is not enough to conclude deadlock**: the system may simply be waiting on an external source or future event.

## 5. Forking and Joining: Which Token Pairs with Which?

### Forking: one token used in multiple places

In an order-total pipeline, the same order `ORD-42` can feed both `subtotal` and `shipping`:

```mermaid
flowchart LR
    S["Order ORD-42"] --> A["Compute subtotal"]
    S --> B["Compute shipping"]
    A -->|"Subtotal ORD-42"| J["Join by orderId"]
    B -->|"Shipping ORD-42"| J
    J --> C["OrderTotal ORD-42"]
```

The graph expresses **two consumers needing data**. The execution mechanism must be explicitly defined:

- **Broadcast/fan-out:** both branches receive corresponding data from the same order.
- **Partition/work sharing:** only one worker receives each token to distribute load.

If both branches must compute two components of **the same** invoice, using a work-sharing mechanism where each token goes to only one worker leaves `Join` missing an input. Two arrows on a diagram do not specify broadcast, copying, or memory-sharing rules; the runtime must define them.

### Joining: sufficient counts do not guarantee right pairing

Suppose two branches finish in different orders:

```text
subtotal: [Subtotal(ORD-42, 240000), Subtotal(ORD-43, 50000)]
shipping: [Shipping(ORD-43, 10000), Shipping(ORD-42, 15000)]
```

If `Join` naively pulls **the head of the left queue and the head of the right queue** in FIFO order, it pairs `ORD-42` with `ORD-43`: two tokens present, yet **wrong business semantics**.

A join node keyed by `orderId` must hold or look up matching tokens:

| Key `orderId` | Subtotal | Shipping | Result |
| --- | ---: | ---: | ---: |
| `ORD-42` | `240000` | `15000` | `255000` |
| `ORD-43` | `50000` | `10000` | `60000` |

Depending on the model, a runtime may use **tagged tokens**, correlation keys, per-key buffers, or streaming join strategies. When tokens have keys, **enabled** can mean "sufficient tokens with **the same key** are present", rather than merely "each port has at least one token".

Do not confuse different operators:

| Operator / Idea | Output Condition | Consequence |
| --- | --- | --- |
| **Positional zip** | Next item available from each branch | Correct when branches already have matching positional alignment. |
| **Keyed join** | Matching items by key and join policy | Must handle out-of-order, missing, or duplicate tokens. |
| **Combine latest** | Initial values present on all sources and an update occurs per operator rules | Can reuse the latest value of the other branch; **not** pairing each token once. |

The join contract must define what happens when one side arrives very late, disappears, emits multiple records for the same key, or completes the stream. Those decisions directly affect correctness and the memory required to buffer pending tokens.

## 6. Tokens in Cycles and Infinite Waiting

A dataflow graph **need not be a DAG** (Directed Acyclic Graph). Systems allowing feedback can form cycles, such as using the previous step's result as input to the next step.

```mermaid
flowchart LR
    A["A: process"] --> B["B: update"]
    B -->|"feedback edge"| A
```

Suppose both `A` and `B` require **one input token** to fire. If both edges in the cycle are initially empty, neither node is enabled: `A` waits for `B`, and `B` waits for `A`. This is the classic case of **deadlock due to missing initial tokens**.

Some models place an **initial token/delay** on the feedback edge to start the iteration:

```text
Initial:   A -> B: []       B -> A: [state0]
Firing A:  takes state0, emits nextState onto A -> B
Firing B:  takes nextState, emits state1 onto B -> A
Repeat:    processes state1, state2, ... according to stop rules
```

However, adding an initial token **does not guarantee** the graph always makes progress: consumption/production rates, buffer capacities, branch conditions, and schedules can still cause stalls or deadlocks. In SDF, analyzing token-rate balance and periodic schedules is an important step to verify whether a graph can run stably.

### When is it deadlock vs. simply waiting?

- **Valid waiting:** a node waits for data that will later be provided by a producer or external source.
- **Deadlock:** tasks/actors depend cyclically or are condition-locked so none can progress under current rules.
- **Starvation:** an actor is eligible to run, yet the scheduler continually picks other work or it never receives needed resources.

To diagnose, inspect edge states, token counts, whether sources are still active, buffer limits, and scheduler decisions. Observing "no firing" at a single instant is not enough to conclude deadlock.

## 7. Firing, Token Rates, and Backpressure

A continuously running pipeline can produce tokens faster than the next node can consume them. For example:

\[
\lambda_{in} = 200\ \text{tokens/s},\quad \mu_{out} = 150\ \text{tokens/s}
\]

If these rates hold as assumed without throttling or buffer limits, waiting tokens grow roughly by:

\[
\Delta q = (200-150)\times 60 = 3000\ \text{tokens after 60 seconds}
\]

Consequences can include higher latency, memory exhaustion, or blocking the producer. **Backpressure** is the mechanism transmitting pressure from a slow receiver back to the sender to regulate emission rate or in-flight volume.

| Mechanism | Effect on Tokens / Firing | Key Point |
| --- | --- | --- |
| Bounded buffer | Limits tokens sitting on an edge | A full buffer can block emission or trigger an overflow policy. |
| Pull/request | Receiver signals demand for data | Demand alone does not mean all nodes have finished firing. |
| Concurrency limit | Caps concurrent firings/tasks | Prevents overload but may also limit throughput. |
| Batching | One execution handles multiple tokens | Can improve efficiency, trading off latency and processing boundaries. |
| Drop/retry/persist | Handles exceeding service capacity | Must clearly define whether loss, duplication, or storage is acceptable. |

**Tokens and firing describe data logic; backpressure describes the system's runtime flow-control capability.** Do not infer high-load safety merely because nodes have clear firing rules.

## 8. Java Illustration of Firing: Two Input Queues

The following example implements the exact rule **each firing consumes one number from each queue and emits one sum**. This is an in-memory simulation to clarify semantics, **not** an asynchronous dataflow framework or complete backpressure system.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

public class TokenFiringDemo {
    // A firing is valid only when every input port has at least one token.
    static boolean fireOnce(Deque<Integer> left,
                            Deque<Integer> right,
                            Deque<Integer> out) {
        if (left.isEmpty() || right.isEmpty()) {
            return false; // Not enabled: consume no tokens.
        }

        int a = left.removeFirst();
        int b = right.removeFirst();
        out.addLast(Math.addExact(a, b));
        return true;
    }

    public static void main(String[] args) {
        Deque<Integer> left = new ArrayDeque<>(List.of(2, 5, 7));
        Deque<Integer> right = new ArrayDeque<>(List.of(10, 20));
        Deque<Integer> out = new ArrayDeque<>();

        int firings = 0;
        while (fireOnce(left, right, out)) {
            firings++;
        }

        System.out.println("firings=" + firings); // firings=2
        System.out.println("out=" + out);         // out=[12, 25]
        System.out.println("left=" + left);       // left=[7]
        System.out.println("right=" + right);     // right=[]
    }
}
```

In this example, each `Integer` is a token. The two input `Deque` instances are FIFO edges; `fireOnce` models an actor; a `true` return corresponds to a successful firing. The remaining `[7]` demonstrates that **having a token on only one port is insufficient to fire**.

The code uses unbounded queues, does not handle concurrent production, and omits output-capacity checks. In a multi-threaded implementation, reading and writing multiple queues must be properly synchronized to avoid losing consistency between condition checks and consumption; this single-threaded example does not address that.

### Connection to `CompletableFuture` and Reactive Streams

For the dataflow programming module, distinguish two common implementation tools:

- **`CompletableFuture<T>`:** represents a future computation that completes with **a single value `T` or an error**. `thenApply`, `thenCombine`, and `allOf` declare dependencies between stages. When a stage triggers upon completion, you can *draw an analogy* to firing, yet each `CompletableFuture` is not a FIFO edge carrying many tokens; there is no per-item `request(n)` mechanism.
- **Reactive Streams / `java.util.concurrent.Flow`:** represents a stream of multiple items; a `Publisher` may emit multiple `onNext(item)` calls, and a `Subscriber` uses `Subscription.request(n)` to indicate how many items it wants. Each item can be viewed as a data unit moving through the pipeline, though one `onNext` **is not necessarily equivalent** to an SDF firing; operators like `buffer`, `filter`, `zip`, and `flatMap` have distinct consumption/production rules.

In distributed processing systems, the runtime may also re-execute tasks after failures. **A single logical firing does not guarantee external side effects happen only once in the real system.** When a sink charges money or updates external state, the application must select delivery guarantees, transactions, or idempotent operations matching business requirements.

## 9. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "An edge holds only one token." | An edge can carry many tokens over time, or buffer multiple tokens simultaneously if the model and buffer allow. |
| "Once a token arrives, the node must run immediately." | Having a token only helps enable the node; other inputs, output capacity, the scheduler, or extra conditions may still apply. |
| "A firing always takes one token and emits one token." | Consumption/production rates depend on the actor and model; it can be many-in/one-out, one-in/many-out, or emit zero items. |
| "If both branches have tokens, they always pair correctly." | Positional zip, keyed join, time-window join, and combine-latest have different semantics. |
| "Two firings mean two threads." | A firing is a semantic unit; threads are a scheduling/implementation decision. |
| "No node running means deadlock." | The system may simply be waiting on external data sources or a valid signal arriving later. |
| "Token processed once means the sink definitely wrote once." | Retries, network failures, and side effects require dedicated guarantees. |

## 10. Self-Check Exercises

**Exercise 1 — Count firings:** Actor `A` consumes `2` tokens from port `x` and `1` token from port `y`, producing one result. Currently `x=[1,2,3,4,5]`, `y=[10,20,30]`. Assume no output capacity limit and no new incoming tokens. At most how many times can `A` fire?

**Answer:** **2 times.** Port `x` supports `floor(5/2)=2` firings, port `y` supports `floor(3/1)=3`; the minimum is `2`. One token remains on `x` and one on `y`, but `x` lacks two tokens for a third firing.

**Exercise 2 — Pairing data:** The `subtotal` branch emitted a result for `ORD-42`, while `shipping` only has a token for `ORD-43`. Is the `orderId` join node enabled to compute the total for `ORD-42`?

**Answer:** **No.** For a keyed join, both tokens carrying `orderId=ORD-42` are required. Having one token on each branch with mismatched keys does not satisfy the join condition for that order.

**Exercise 3 — Cycles:** Two actors `A` and `B` are connected in a ring; each actor needs one input token to emit one output token. All edges are initially empty with no external source. What happens?

**Answer:** **Neither actor is enabled**, since each waits for a token from the other. Under the described model, the system cannot progress. It may need an initial token or a redesigned activation rule, while also considering buffer limits and emission rules.

**Exercise 4 — Firing and concurrency:** An actor receives 100 tokens/second; each firing consumes 10 tokens and takes 200 ms to complete. If the runtime can execute **only one firing at a time**, does it have enough capacity to sustain the rate?

**Answer:** **No.** Processing capacity is `1/0.2 = 5` firings/second, or `5 × 10 = 50` tokens/second, below the incoming 100 tokens/second. If rates remain unchanged without throttling, the backlog grows by about 50 tokens/second.

## Key Takeaways

- A **token** is a data/control unit transmitted or consumed according to graph rules. An edge is the logical path of tokens; a node defines the processing operation.
- A **firing** is one semantic execution of an actor: requiring sufficient tokens and relevant conditions, consuming inputs, optionally updating state, and emitting outputs.
- **Enabled is not executing, and executing is not completed.** The scheduler, resources, and buffers determine actual progress.
- **Tokens per firing are not fixed across all models.** SDF specifies fixed consumption/production rates; dynamic models allow rules dependent on data or state.
- **Correct firing alone does not ensure a correct system.** You must also specify join rules, loop initialization, buffer limits, error handling, and side-effect guarantees.

Once you can visualize tokens moving and being consumed across firings, you can analyze **graph execution semantics, actor scheduling, backpressure, batch/stream pipelines, and distributed processing** at a level you can simulate, verify, and implement.
