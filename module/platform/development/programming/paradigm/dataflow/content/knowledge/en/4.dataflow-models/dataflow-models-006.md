# Data-Dependent Rate and Conditional Branching Models

In **dataflow programming**, a graph represents processing nodes and the edges that transmit data between them. Each time a node is triggered (*firing*), it can **consume** tokens from inputs and **emit** tokens to outputs. In simple models, token counts on each port are fixed: one firing takes one record and produces one record. In many real-world applications, however, token counts depend on **data values** or **conditional branches**: an invalid record is dropped, a suspicious event goes through an additional verification flow, or one order spawns multiple detail lines.

This lesson belongs to the **Dataflow Models** chapter of `DATAFLOW_PROGRAMMING`. We will examine **data-dependent rates** (consumption/emission token rates depending on data), how conditionals are expressed using **switch/select** nodes, how this differs from synchronous dataflow (SDF), and consequences for scheduling, pipeline design, backpressure, and distributed execution. Java examples illustrate asynchronous branch selection with `CompletableFuture` and connections to Reactive Streams.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish token rates that are **fixed**, **varying along a predetermined phase cycle**, and **dependent on data values**.
2. Read a graph with conditional branches and accurately describe the number of tokens consumed/emitted on each edge.
3. Explain the firing rules of **switch**, **select**, **filter**, and **flatMap**; specifically why an unselected branch does not have to emit a token.
4. Identify risks around control signal synchronization, out-of-order arrivals, congestion, data loss, and deadlock.
5. Choose an implementation approach using `CompletableFuture`, Java Streams, or Reactive Streams suited to workload type and resource bounds.

## 1. What is a token rate?

In actor-based dataflow, the **consumption rate** of a port is the number of tokens a node takes from that port in one firing; the **production rate** is the number of tokens a node places onto an output port in one firing.

A simple `double` node might have:

\[
c_{in}=1,\qquad p_{out}=1
\]

When token `3` is at the input, one firing consumes `3` and emits `6`. Subsequent tokens `5`, `8` are processed by subsequent firings under the same consumption/production rule.

In a `filter(x > 0)` node, each firing may still consume one token, while the output token count varies:

\[
c_{in}=1,\qquad
p_{out}(x)=\begin{cases}1,&x>0\\0,&x\le 0\end{cases}
\]

With input `[-2, 4, 0, 7]`, the firings have production rates `[0, 1, 0, 1]` respectively; the output is `[4, 7]`. **Same actor, same edge**, yet the number of tokens emitted on each run differs.

### Comparing model families

| Model | Consumption/production rates | Example | Schedule analyzability |
| --- | --- | --- | --- |
| **Synchronous Dataflow (SDF)** | Fixed per actor and port across firings | Each firing takes 2 samples, produces 1 aggregated sample | Token balance and static schedules can be analyzed when the graph is valid. |
| **Cyclo-static Dataflow (CSDF)** | Varies along a **predetermined phase cycle** | Phase 1 takes 2 samples, phase 2 takes 1 sample, then repeats | Still has a predictable cyclic structure. |
| **Boolean/conditional dataflow** | Selects branch or rate via **Boolean control tokens** | `riskHigh ? review : approve` | Data-dependent; analyzable under model-specific rules. |
| **Dynamic Dataflow (DDF)** | Rules or rates can depend on data/state at runtime | `flatMap(order -> order.lines)` produces line counts per order | Typically needs runtime scheduling and throttling; general buffer bounds are hard to determine. |

**CSDF is not synonymous with data-dependent conditionals.** In CSDF, the next phase is already prescribed by the actor's cycle; in conditional branching, a token holding `true` or `false` decides the path. Boolean dataflow is often considered a form of dynamically controlled dataflow with conditional operators; exact definitions and analyzability depend on the theoretical/runtime variant.

Do not take the term **dynamic dataflow** as a promise that every system always changes graph topology. One can keep nodes and edges completely fixed while **token volumes and active branches** change per event.

## 2. Running example: checking risky transactions

Suppose a system receives a stream of transactions. After format validation, a classifier computes a `risk` score:

- If `risk < 70`, the transaction goes through the **normal processing** branch.
- If `risk >= 70`, the transaction goes through the **additional review** branch.
- Each valid transaction eventually yields **exactly one** decision tagged with its own `transactionId`.

```mermaid
flowchart LR
    S["Transaction source"] --> C["Classifier: transaction + flag b"]
    C -->|"transaction"| W{"Switch by b"}
    C -.->|"b controls Switch"| W
    W -->|"b=0"| N["Normal processing"]
    W -->|"b=1"| H["Additional review"]
    N --> J["Select by b"]
    H --> J
    C -.->|"b controls Select"| J
    J --> O["Final decision"]
```

Notation `b = 1` means `risk >= 70`, while `b = 0` is the normal branch. **The control signal must be delivered to both switch and select** via a proper broadcast/sharing mechanism; never assume two nodes reading a single token via exclusive consumption will both receive it. In distributed designs, attach `transactionId` or a correlation identifier to pair control with data accurately.

The diamonds and dashed lines here depict **logical rules**. They do not themselves determine network transport, queue allocation, result ordering, or concurrency; the runtime must implement those.

## 3. Switch: emitting tokens onto the chosen branch

Suppose `Switch` has two inputs: a **data token** `x` and a **control token** `b`. One firing consumes one `x`, one `b`, and emits that `x` onto **one of the two output edges**:

\[
\begin{aligned}
c_{data} &= 1,\qquad c_{control}=1,\\
p_{normal}(b) &= 1-b,\\
p_{review}(b) &= b,\qquad b\in\{0,1\}.
\end{aligned}
\]

| Control token `b` | Tokens sent to `normal` | Tokens sent to `review` | Total tokens emitted |
| --- | ---: | ---: | ---: |
| `0` | 1 | 0 | 1 |
| `1` | 0 | 1 | 1 |

Crucially, **the production rate on each edge depends on data** even though total output tokens in this example always equal one. There is no reason for the **unchosen** branch to expect a token: it receives no token in this firing.

Pseudocode for a simple firing:

```text
switch.fire(dataToken x, controlToken b):
    if b == 0:
        emit(normal, x)
    else:
        emit(review, x)
```

This is a **routing** rule. Do not confuse it with **broadcast**, where both branches receive the data; or **work sharing**, where multiple workers perform the same kind of task and only one receives each item. With conditional branching, the difference between branches carries business semantics.

### How does Switch differ from filter?

- **Switch** has multiple outputs: an item follows the chosen path, may be processed by a distinct step, and can be merged back later.
- **Filter** only forwards items satisfying a condition: when false, one token is consumed and **no output token** appears on that edge.
- **FlatMap** can emit from `0` to many tokens depending on one input's content: e.g., a transaction with three line items emits three line tokens; one with zero lines emits none.

This distinction determines whether a consumer can expect **one output per input** or must accept **fewer/more**.

## 4. Select: waiting only on the chosen branch

After the two branches, we want to restore a single result stream. `Select` in Boolean dataflow takes one control token `b` and **one data token from the selected port**. It does **not** have to wait for both `normal` and `review` simultaneously.

\[
\begin{aligned}
c_{control} &= 1,\\
c_{normal}(b) &= 1-b,\\
c_{review}(b) &= b,\\
p_{out} &= 1.
\end{aligned}
\]

| Control `b` | Tokens needed from `normal` | Tokens needed from `review` | Firing condition |
| --- | ---: | ---: | --- |
| `0` | 1 | 0 | Has control `0` and corresponding token on `normal` branch. |
| `1` | 0 | 1 | Has control `1` and corresponding token on `review` branch. |

```text
select.fire(control b, normalQueue, reviewQueue):
    if b == 0:
        wait until matching normal token is available
        emit(out, consume(normal))
    else:
        wait until matching review token is available
        emit(out, consume(review))
```

Saying `matching` is intentional: if multiple transactions run interleaved, **simply having enough tokens on an edge may not suffice to pair the right transaction**. In FIFO-based systems, control must stay aligned with each branch's data order; in systems with parallel execution or out-of-order completions, a key/tag or holding structure is needed for matching.

**Common mistake:** replacing `Select` with a `join` that always waits for both branches. When `b=0`, `review` never receives a token, so `join` hangs forever without a special signal or completion policy. Likewise, a filtered-out branch cannot magically produce dummy tokens just to satisfy a mismatched `zip`.

### When can a 1-in/1-out Select like this not be used?

The `Select` contract above assumes **the chosen branch ultimately emits exactly one result token per transaction**. If `review` can drop transactions without emitting anything, or `flatMap` into multiple outputs, this condition no longer holds. Solutions include:

1. Emitting **one status-bearing result token** (`Approved`, `Rejected`, `Failed`) for every transaction, even on business rejection, preserving the 1-in/1-out contract; or
2. Using a merge/flatMap operator and an appropriate completion policy that accepts variable output counts; or
3. Defining a dedicated end/marker message so the consumer knows a branch produced no result.

The choice depends on application requirements. Never force `Select` to wait for a token when the chosen branch is allowed to emit `0` tokens without a completion convention.

## 5. Tracing tokens through the graph

Consider four transactions arriving in order:

| Order | `transactionId` | `risk` | `b` | Chosen branch |
| ---: | --- | ---: | ---: | --- |
| 1 | `TX-11` | 15 | `0` | `normal` |
| 2 | `TX-12` | 92 | `1` | `review` |
| 3 | `TX-13` | 9 | `0` | `normal` |
| 4 | `TX-14` | 75 | `1` | `review` |

After four firings of `Switch`, assuming both branches preserve internal order, we have:

```text
control for Select = [0(TX-11), 1(TX-12), 0(TX-13), 1(TX-14)]
normal result      = [N(TX-11), N(TX-13)]
review result      = [R(TX-12), R(TX-14)]
```

If `Select` consumes control flags in order and waits for the **matching result** on the corresponding branch, firings can produce:

```text
Select #1: control=0, consume N(TX-11) -> emit Decision(TX-11)
Select #2: control=1, consume R(TX-12) -> emit Decision(TX-12)
Select #3: control=0, consume N(TX-13) -> emit Decision(TX-13)
Select #4: control=1, consume R(TX-14) -> emit Decision(TX-14)
```

In an order-preserving synchronous model, `Select` guarantees output order matching the control flags; however, **preserving order has a cost**. If `TX-12` waits a long time in additional review, an already-finished `TX-13` on `normal` may sit waiting behind `TX-12` at the combiner. This phenomenon is called **head-of-line blocking**.

Conversely, if emitting whichever branch finishes first is acceptable, output could be `TX-11`, `TX-13`, `TX-14`, `TX-12`. Then the consumer must use `transactionId` for identification and not mistake order changes for value changes. Explicitly choose between **preserving input order** and **minimizing latency** before implementing.

## 6. Firing conditions and impact on the scheduler

In SDF, when actors fixedly consume `c_i` tokens on each port and emit `p_j` tokens on each output, the scheduler can use those rates to compute periodic schedules and buffer usage under certain conditions. In data-dependent models, the scheduler does not know beforehand which token will traverse which edge until control information arrives.

```mermaid
flowchart TD
    A["Actor receives data and control"] --> B{"Required input tokens ready?"}
    B -->|"No"| W["Wait for tokens or completion signal"]
    B -->|"Yes"| C["Read condition / select branch"]
    C --> D{"Target output has capacity?"}
    D -->|"No"| Q["Wait / propagate backpressure"]
    D -->|"Yes"| F["Execute firing"]
    F --> E["Consume and emit branch-specific token counts"]
```

The diagram illustrates a capacity-checking scheduler; runtimes may differ in output reservation, blocking send, push, or pull mechanics. A data-enabled **firing** does not guarantee immediate execution if the scheduler has not allocated resources. With conditional branching, **unchosen** ports are excluded from the required input set of that firing.

### Conditions may become known late

For example, to decide `b`, a node might have to evaluate a risk-scoring model or call an external service. Meanwhile, data has arrived yet its path remains **undetermined**. If the producer keeps emitting rapidly, tokens can pile up ahead of the classifier. You cannot use per-edge emission rates of a future event before the condition is known.

### Static analyzability and its limits

An SDF graph with fixed rates allows static scheduling, token balance calculations, and buffer sizing **when the graph meets the relevant assumptions**. In dynamic dataflow, total firings, branches, and token counts can depend on values unknown at compile time, so schedules typically adjust at runtime.

That does not mean all conditional models are unanalyzable: if conditions are bounded, branches have known token counts, or formal firing rules are explicit, properties can still be proved at an appropriate level. Conversely, one cannot automatically deduce bounded buffers merely because **each firing** of each node has a finite maximum output count.

## 7. Skewed arrivals, errors, and branch consistency

### Synchronizing control tokens with data

Consider two streams, control and data:

```text
data       : [TX-11, TX-12, TX-13]
control b  : [0,     1,     0    ]
```

If FIFO channels preserve positional alignment, `Switch` can pair items by position. But with retries, parallel processing, or multi-partition transport, control and data **can arrive out of order**. A more resilient design in distributed systems sends **a single envelope**:

```json
{
  "transactionId": "TX-12",
  "risk": 92,
  "route": "REVIEW",
  "payload": { "amount": 420000 }
}
```

Or when control and payload must be separated, both need the same correlation key, waiting storage rules, timeouts, and missing-data handling. Mis-pairing `TX-12`'s control with `TX-11`'s payload can route a transaction down the wrong workflow without triggering any type error.

### When a branch fails

If `review(TX-12)` emits an error instead of a decision, `Select` needs a clear policy: emit a `Failed` result token, propagate the error downstream, perform bounded retries, or route to a dedicated error channel. Waiting forever for a success token will never complete the transaction. You must also specify whether buffered tokens are purged on cancellation, expiration, or reprocessing.

**One logical firing does not guarantee side effects happen once.** When a branch calls a payment API or writes to a database, network errors and retries can re-execute the operation. Idempotency keys, transactions, or delivery guarantees matching business requirements are needed, especially across multiple machines.

### Deadlock, starvation, and valid waiting

- **Valid waiting:** the chosen branch is computing or awaiting source inputs that may arrive later.
- **Deadlock:** a dependency cycle where no actor can progress, e.g., a broken `join` waiting on an unchosen branch; other cycles may also need initial tokens.
- **Starvation:** a branch has work yet consistently lacks execution opportunities because scheduling, priorities, or resources are monopolized by other branches.

One cannot declare deadlock merely because no firing occurred for a brief interval. Check available token sets, branch selection conditions, whether sources remain active, buffer capacities, and upstream actor progress.

## 8. Backpressure and per-branch buffer bounds

Suppose a system steadily receives **1,000 transactions/second**, of which roughly **20%** are high-risk. After `Switch`, expected traffic if ratios hold steady is:

\[
\lambda_{normal}\approx 800\ \text{tokens/s},\qquad
\lambda_{review}\approx 200\ \text{tokens/s}.
\]

If the `review` branch can sustainably process only **150 tokens/second**, queued tokens on that branch can grow by approximately:

\[
\Delta q=(200-150)\times 120=6000\ \text{tokens after 120 seconds}.
\]

That calculation is **illustrative under steady load and capacity, without bounds or throttling**. Branch ratios can shift abruptly during attacks or traffic spikes; sizing for a 20% average is not enough to survive a burst where 90% of transactions route to `review`.

| Issue | Consequence | Mitigation to consider |
| --- | --- | --- |
| Rare yet slow branch | That branch's queue grows fast when risk ratio spikes | Bound queues, scale capacity, throttle source, or manage priorities. |
| `Select` preserves global order | Slow branch blocks finished results of fast branch behind it | Allow out-of-order output by key, or set timeouts/missing-result policies. |
| `flatMap` emits many tokens | One input can spawn thousands of outputs and flood downstream | Limit fan-out, batch outputs, throttle concurrent inner streams. |
| Unchosen branch emits nothing | Combiner waiting on wrong inputs can hang | Use control-driven `select` or branch-aware merge contracts. |
| Consumer requests few tokens | Upstream may still compute or buffer events | Verify end-to-end demand, prefetch settings, hot sources, overflow policies. |

**Backpressure is an execution/protocol property, not something automatically created by graph arrows.** In Reactive Streams, `Subscription.request(n)` caps how many `onNext` calls may be delivered per remaining demand, yet does not guarantee upstream items only start computing when requested; hot sources, buffers, or prefetching can produce data early.

## 9. Java example: launching only the chosen branch with `CompletableFuture`

In Java, `thenCompose` is useful when **the outcome of a prior stage decides which async stage runs next**. The code below uses Java 17+, reads the pre-computed risk score on `Transaction`, submits an async task for **only one** branch per transaction, and prints results in input list order.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ConditionalDataflowDemo {
    record Transaction(String id, int risk, long amount) {}
    record Decision(String id, String route, long amount) {}

    static Decision processNormal(Transaction tx) {
        return new Decision(tx.id(), "NORMAL", tx.amount());
    }

    static Decision processReview(Transaction tx) {
        // Minimal example: real business logic may check multiple steps.
        return new Decision(tx.id(), "REVIEW", tx.amount());
    }

    static CompletableFuture<Decision> process(
            Transaction tx, ExecutorService executor) {
        CompletableFuture<Transaction> source =
                CompletableFuture.completedFuture(tx);

        // Only the selected branch is submitted to the executor.
        return source.thenCompose(item -> {
            if (item.risk() >= 70) {
                return CompletableFuture.supplyAsync(
                        () -> processReview(item), executor);
            }
            return CompletableFuture.supplyAsync(
                    () -> processNormal(item), executor);
        });
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            List<Transaction> items = List.of(
                    new Transaction("TX-11", 15, 100_000L),
                    new Transaction("TX-12", 92, 420_000L),
                    new Transaction("TX-13", 9, 50_000L),
                    new Transaction("TX-14", 75, 70_000L));

            List<CompletableFuture<Decision>> futures = items.stream()
                    .map(item -> process(item, executor))
                    .toList();

            CompletableFuture.allOf(futures.toArray(new CompletableFuture<?>[0]))
                    .join(); // Wait for all selected branches to complete.

            for (CompletableFuture<Decision> future : futures) {
                System.out.println(future.join());
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Output (printed in the order of the `futures` list, though executor completion order may vary):

```text
Decision[id=TX-11, route=NORMAL, amount=100000]
Decision[id=TX-12, route=REVIEW, amount=420000]
Decision[id=TX-13, route=NORMAL, amount=50000]
Decision[id=TX-14, route=REVIEW, amount=70000]
```

Key points to read accurately:

- `thenCompose` chooses **one async dependency** based on `risk`. It does not spawn both futures and then wait on one while the other still runs.
- `supplyAsync` submits the chosen branch to the executor; execution can run on another thread, with no completion-order guarantee.
- `allOf(...).join()` waits for all futures to finish; if any future fails, `join()` can throw `CompletionException`. This snippet does not implement per-transaction timeouts or failure policies.
- `CompletableFuture` represents one asynchronous result; the code creates **one future per element of a finite list**. It **does not** implement a backpressure queue or an unbounded multi-item stream.
- The code illustrates **selected branch routing**, not a formal Boolean dataflow runtime with separate `Switch`/`Select` tokens. Do not conflate two APIs with the exact same formal semantics.

### Relation to Java Streams and Reactive Streams

In Java Streams, `filter` drops elements and `flatMap` turns one element into **zero, one, or many elements**, aptly illustrating data-dependent output counts. `Stream` intermediate operations are typically lazy: traversal starts only upon a terminal operation. For example:

```java
import java.util.List;

public class VariableRateDemo {
    record Order(String id, List<String> lines) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", List.of("apple", "pear")),
                new Order("B", List.of()),
                new Order("C", List.of("orange")));

        List<String> result = orders.stream()
                .flatMap(order -> order.lines().stream()
                        .map(line -> order.id() + ":" + line))
                .toList();

        System.out.println(result); // [A:apple, A:pear, C:orange]
    }
}
```

`Order A` emits `2` lines, `Order B` emits `0`, `Order C` emits `1`: this is a **data-dependent production rate**, even though a Java Stream pipeline does not automatically become a formal DDF runtime merely by using `flatMap`.

With `java.util.concurrent.Flow` or Reactive Streams libraries, similar operators can accept many tokens over time and propagate *demand* across stages. A `flatMap` node can produce multiple items for a single input, causing output demand and upstream demand **not to correspond one-to-one**. Active inner publishers, prefetch, buffers, errors, and cancellation must be controlled according to the specific library.

## 10. Designing and testing pipelines with conditional branches

When designing a conditional graph, specify the **per-port contract** before picking tools:

| Design question | Why does it matter? | Example answer |
| --- | --- | --- |
| Where is the condition computed? | Avoids evaluating conditions too late or against unstable data | `risk >= 70` from the same transaction version. |
| How many tokens per firing are consumed/emitted? | Determines when nodes are ready and where zero tokens may emit | Switch takes `1` data + `1` control, emits `1` to one branch. |
| Must the chosen branch return one result? | Avoids `Select` hanging if a branch may emit `0` | `Review` always emits `Approved/Rejected/Failed`. |
| Where does control go? | Prevents switch and select from drifting out of sync | Broadcast control with `transactionId`. |
| Must result order be preserved? | Determines buffering, waiting cost, and latency | Preserve by sequence number or emit out-of-order by key. |
| What if one branch is much slower? | Prevents unbounded queues and memory growth | Bound queues, concurrency, timeouts, demand. |
| What if retries re-run a branch? | Prevents duplicate writes/charges | Use idempotency keys and explicit error policies. |

### Representative test cases

1. **`normal` branch only:** all flags `b=0`; verify `review` is never asked for tokens and never erroneously invoked.
2. **`review` branch only:** all flags `b=1`; `Select` never waits on `normal`.
3. **Interleaved `0,1,0,1`:** verify outputs carry matching `transactionId`, contractual output counts, and order if required.
4. **Very slow `review` branch:** measure buffer sizes, wait times, and how backpressure propagates.
5. **Failing or silent branch:** verify timeout/failure signaling so control tokens do not linger forever.
6. **Out-of-order, duplicate, or late data:** ensure key correlation, retry handling, and deduplication per contract.
7. **Extreme fan-out values:** check memory, task limits, branch fairness, and cancellation policies.

## 11. Self-check

**Question 1.** A `filter` actor processes five tokens `[2, -1, 0, 5, -3]`, keeping positive elements. What are the corresponding consumption and production rates?

**Answer:** Each firing consumes `1`; per-token production rates are `[1,0,0,1,0]`; total output has two tokens `[2,5]`.

**Question 2.** `Switch` with flag `b=0` sends data to the `normal` branch. `Select` receives the same flag. Does it need to wait for a token from `review`?

**Answer:** **No.** By conditional select contract, it only needs a token on `normal` and the matching control token. Waiting for both branches causes a hang on the unchosen branch.

**Question 3.** An actor emits `1,2,1,2` tokens across four firings in a fixed cycle, regardless of input values. Is this necessarily data-dependent dataflow?

**Answer:** **No.** This is an example of **predetermined phase/cyclic rates** (akin to CSDF), distinct from branches/rates changing based on runtime data.

**Question 4.** `review` produces a decision for `TX-14` before `TX-12`; the consumer requires order `TX-11`, `TX-12`, `TX-13`, `TX-14`. Can the system deliver `TX-14` immediately?

**Answer:** If **global ordering is mandatory**, `TX-14` cannot be delivered ahead of `TX-12`; buffering or a contract change is needed. If **out-of-order delivery is allowed**, it can be emitted right away with `transactionId` for consumer correlation.

**Question 5.** At 1,000 events/second, 20% enter `review`, `review` capacity is 150 events/second, with no queue bounds or throttling. Roughly how much does the backlog grow after two minutes under constant load?

**Answer:** `review` inflow is `200/s`, exceeding `150/s` capacity by `50/s`; after `120` seconds, backlog grows by roughly **6,000 tokens**. If the risk ratio shifts, recalculate for actual load.

## Key takeaways

- **Data-dependent rates:** the number of tokens an actor consumes/emits per port can depend on values or conditional branches; it does not have to be fixed as in SDF.
- **Switch** routes data onto **one selected branch**; **Select** takes data from the **selected branch** without waiting on both inputs.
- **Control and payload must correlate accurately** by order or key; in distributed systems and parallel execution, arrival order alone is rarely sufficient.
- **Scheduling and buffer analysis are harder with variable rates**. Even if each firing has bounded output, a slow branch can still build a long-term backlog.
- **`CompletableFuture`, Java Streams, and Reactive Streams** can express branch selection or variable output counts, yet each API has its own execution semantics, buffering, and guarantees.

When reading a conditional graph, do not ask only **which node connects to which**. Identify **what the control token is, how many tokens each branch emits, when downstream nodes fire, and what happens when a branch is slow or produces no result**. That is the foundation for designing dataflow pipelines that are both data-correct and operable under real load.
