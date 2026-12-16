# Readiness Conditions and Node Firing Rules

## 1. The Core Question of Execution Semantics

In **dataflow programming**, a graph tells us which nodes data passes through and how nodes depend on one another. However, simply seeing an edge `A → B` is not enough to decide **when B is actually allowed to run**. The execution runtime needs to know whether data has arrived at the right port, whether all inputs that must be joined are present, whether filter conditions are satisfied, and whether the node has already processed that dataset.

Consider an order total calculation system. A node needs the **product price** and the **shipping fee** to calculate the final amount. The price arriving first does not mean the node can compute immediately: it must wait for the shipping fee of the **same order**. Conversely, a node receiving events from *one of two payment sources* can process each valid event immediately without waiting for the other source. Both cases have two incoming edges, yet their **firing rules** are different.

This is a foundational topic of the **Execution Semantics** section in the **DATAFLOW_PROGRAMMING** module: understanding how tasks are triggered by data flow in order to design pipelines, stream joins, scheduling, backpressure, distributed processing, and implementations with `CompletableFuture` or Reactive Streams.

After completing this lesson, you will be able to:

- Distinguish between a node that is **logically ready**, **scheduled**, **running**, and **completed**.
- Determine the appropriate firing rule for single-input nodes, `join`, `merge`, conditional branches, and stream-processing nodes.
- Explain how tokens/values are matched to the correct processing invocation and how to avoid duplicate runs or infinite waiting.
- Relate readiness conditions to `CompletableFuture`, `request(n)` signals, and resource bounding in Reactive Streams.

## 2. Data Arriving at a Node: Tokens, Ports, and Firings

A **node** represents a transformation or task; each **input port** receives data from an incoming edge; a **token** represents a unit of data available on an edge/port. A token can be a scalar value, a record, an event message, or the completion result of an asynchronous task. The term *token* here is an interpretive model; not every Java library creates an object named `Token`.

For example, the `total` node has two ports:

```text
total.price    <- 100_000
total.shipping <- 20_000
total.output   -> 120_000
```

To know whether a node can run yet, we need to define an **input contract**: how many values each port requires, which values belong to the same processing turn, what the branch selection condition is, and whether data will be consumed or retained after running.

| Concept | Meaning in execution | Example |
|---|---|---|
| `available` | A token has arrived and is held at the port/queue | Shipping fee calculation finished |
| `enabled` / `ready` | Enough data matching the rule is present to **allow** one firing | Both price and shipping fee for order `O-17` are present |
| `scheduled` | An execution turn has been queued into the executor | `total(O-17)` is queued |
| `running` | A worker is executing the computation | Worker is calculating total amount |
| `completed` | The execution turn finished successfully and emitted output | Emitted total amount |
| `consumed` / `reserved` | Tokens are taken out or exclusively reserved for the run | The two inputs cannot be reused by another run |

**Ready does not mean running.** A node may have enough data but have to wait for a free worker, an active request limit, memory limits, or a signal from downstream. Conversely, an idle worker does not allow a node to run when it is still missing required data.

### 2.1. Describing Firing Conditions Symbolically

For a node `v`, let `I(v)` be the set of input ports and `B(v,p,k)` be the token queue on port `p` for processing turn/correlation key `k`. An **AND-join** style node that receives one token from each required port is ready when:

\[
ready(v,k) \iff \bigwedge_{p\in I_{required}(v)} |B(v,p,k)|\ge 1
\]

If there is an additional business condition `guard(v,k)`, then:

\[
enabled(v,k) = ready(v,k)\land guard(v,k)
\]

These two formulas only apply to the **rule of waiting for all ports and one token per port**; they are not the universal definition for every dataflow model. A `merge` node may be allowed to run when **one** port has data, while a time-window aggregation node may additionally require a window-closing condition.

In real systems, `k` can be `orderId`, `requestId`, a record key, a turn index, or a batch identifier. Failing to attach a correlation key to asynchronous branches easily leads to situations where a node runs at the right time but uses the **wrong pair of values**.

## 3. Tracing One Execution: AND-join

Suppose an order requires two independent calculations: tax and shipping fee.

```mermaid
flowchart LR
    O["Order"] --> T["Calculate tax"]
    O --> S["Calculate shipping"]
    T -->|"tax(orderId)"| J["Calculate total (AND-join)"]
    S -->|"shipping(orderId)"| J
    J --> R["Result"]
```

The firing condition of node `J` is **having both `tax` and `shipping` with the same `orderId`**. For example, with `O-17`, base value 100, tax 10, and shipping fee 7:

| Time | Newly arrived token | Data currently held at `J` | `J` ready? | Action |
|---|---|---|---|---|
| `t0` | None yet | None | No | Wait |
| `t1` | `tax(O-17)=10` | `tax=10` | No | Hold tax token |
| `t2` | `shipping(O-17)=7` | `tax=10`, `shipping=7` | Yes | Create one run |
| `t3` | Node finishes running | Both tokens consumed for this run | No pending run left | Emit `total(O-17)=117` |

**At `t1`, the node already has data, but does not yet satisfy the firing condition.** At `t2`, both required ports have tokens with the same key; the system is permitted to schedule one computation. At `t3`, the node emits output; it can only fire again if there is a new valid set of tokens according to system policy.

### 3.1. Why Is a Correlation Key Needed?

Suppose tokens arrive in the order:

```text
tax(O-17) = 10
tax(O-18) = 15
shipping(O-18) = 9
shipping(O-17) = 7
```

If we pair the first tax token with the first shipping token by **arrival order**, the system will incorrectly pair `tax(O-17)` with `shipping(O-18)`. Matching by `orderId` yields the right result:

- `O-18`: `tax=15` is paired with `shipping=9`.
- `O-17`: `tax=10` is paired with `shipping=7`.

For long-running execution, waiting state needs a capacity limit or time-to-live (*TTL*): if one branch never sends data for `O-19`, holding the token on the other branch forever will leak memory. The timeout policy must clearly specify whether to cancel the run, report an error, or use a default value.

## 4. Common Firing Rules

Nodes with the same number of incoming edges **do not necessarily** share the same `ready` condition.

| Rule | Condition for one firing | Notable behavior |
|---|---|---|
| **Source** | External event, timer, or application lifecycle requests data emission | Does not necessarily need incoming edges |
| **Single input (map)** | A token is present on the required port | Usually processes one token and emits a corresponding result |
| **All (AND / join)** | Matching tokens are present on **all** required ports | Must join by key/turn, avoiding mismatched pairing |
| **Any (OR / merge)** | A token is present on **at least one** valid port | Can process each token without waiting for other sources |
| **Positional pairing (zip)** | Each source has a next element | Pairs by element order; stalls easily if one source is slow or ends |
| **Latest value (combine latest)** | Every source has an initial value; then one source produces a new value | Can emit multiple times using the latest value of the other source |
| **Conditional (guard / filter)** | Required data is present **and** condition is true | When guard is false, must clearly define whether to drop the token or keep waiting |
| **Window / batching** | Enough elements arrived or window closes per rule | Depends on event time, watermark, timeout, or custom policy |
| **Stateful accumulation** | New event arrived and state is initialized/ready | Each turn updates state in a deterministic order |

### 4.1. How Does `join` Differ from `merge`?

Given two ports A and B:

```text
AND-join: A has token + B has token -> run with (A, B)
OR-merge: A has token or B has token -> run with the token arriving from that source
```

If an alarm system receives data from a smoke **or** heat sensor, `merge` can trigger on each individual alert. If the system needs to confirm **both** signals within the same time window before escalating the alarm level, it needs a `join` rule or an explicit stateful combination. Choosing the wrong rule leads to premature alarms or missed events.

### 4.2. `zip` vs. `combineLatest`

Given two sources emitting sequentially:

```text
A:  A1 ---- A2 -------- A3
B:  ---- B1 -------- B2
```

- `zip` pairs sequentially `(A1,B1)`, `(A2,B2)` and may hold `A3` waiting for `B3`; the completion policy decides how to handle remaining leftover tokens.
- `combineLatest` usually starts emitting only after **both sources have had at least one value**. Once `(A1,B1)` is present, it emits a result; then `A2` arriving produces `(A2,B1)`, `B2` arriving produces `(A2,B2)`, and `A3` produces `(A3,B2)`.

These are two different contracts. `combineLatest` retains a copy of the latest value for reuse, whereas `zip` typically consumes each element positionally. Specific contracts regarding ordering, errors, and completion depend on the library/operator used.

### 4.3. Conditional Branches and Uncreated Tokens

```mermaid
flowchart LR
    X["Input event"] --> C{"Is valid?"}
    C -->|"True"| V["Process valid"]
    C -->|"False"| E["Record error"]
```

In an `if/else` flow, usually **only one branch** emits a token per turn. A downstream node must not wait by default for tokens from both branches if the unselected branch will never produce a token. You can use a selective merge node, a branch-completion marker token, or a contract allowing optional inputs. This rule must be specified right at graph design time, rather than hoping the scheduler infers it from arrows.

## 5. Lifecycle of a Single Firing

A processing turn can be observed through the following states:

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Ready: enough tokens + guard true
    Ready --> Scheduled: scheduler accepts run
    Scheduled --> Running: worker starts
    Running --> Completed: emits result
    Running --> Failed: throws error / expires
    Completed --> [*]
    Failed --> [*]
```

This is the **lifecycle of a single firing**, not a permanent state of the node. In a streaming pipeline, the same node can have multiple runs belonging to different `orderId` values; each run has an independent state. When concurrency quotas allow, these runs can execute simultaneously.

A practical execution procedure consists of four decisions:

1. **Inspect data:** which ports have tokens and which tokens belong to the same turn/key?
2. **Check rules:** are `AND`, `OR`, guard, window, or state conditions satisfied?
3. **Reserve inputs and schedule:** select the run's tokens, mark them reserved, and prevent a single token from creating two unintended runs.
4. **Execute and emit results:** when resources are available, perform the transformation; emit output tokens, or handle errors/cancellation per contract.

Distinguishing **logical readiness** from **available execution resources** helps avoid a common misconception: when workers are scarce or downstream is not yet receiving data, a node can still be *ready* without running yet. For a node with side effects, marking/reserving tokens must ensure **a single turn is not scheduled twice when two inputs arrive nearly simultaneously**.

## 6. Minimal Trigger Mechanism for a Single-Execution DAG

In a DAG that runs **exactly once** for a set of inputs, each node can maintain `remainingInputs`: the count of required input ports still missing. This value resembles the node's `in-degree` when each edge corresponds to exactly one required input result. When a predecessor completes successfully, the node receives an input; when the count reaches 0, it is marked `ready`.

```text
initialize:
    for each node v:
        remainingInputs[v] = number of required inputs of v
        state[v] = WAITING

onInputAvailable(v, inputPort, value):
    if inputPort already received data for this run:
        handle according to duplicate policy; do not decrement counter again
    else:
        store value at inputPort
        remainingInputs[v] -= 1

    if remainingInputs[v] == 0 and state[v] == WAITING:
        if guard(v) is satisfied:
            state[v] = READY
            push v into readyQueue exactly once

dispatcher:
    while worker available and concurrency quota remains:
        pop v from readyQueue
        transition READY -> SCHEDULED -> RUNNING safely
        run v on the locked-in inputs
        if succeeded: emit outputs to successor nodes
        if failed: mark FAILED and handle dependents/errors
```

**Limitation of counting:** you cannot reuse `remainingInputs == 0` verbatim for infinite streams, `merge` nodes, keyed joins, optional ports, or repeated tokens. With continuous streams, each port usually has a queue and the node must select **one valid set of tokens for each firing**. Counting graph edges only defines structural dependencies; it does not tell how many items are waiting in queues.

For multiple streams/keys, a conceptual algorithm can be used:

```text
onToken(v, port, key, token):
    store token in inbox[v, key, port]
    if firingRule(v, key, inbox) is satisfied:
        select and reserve the tokens needed for one run
        enqueueReady(v, key, reservedTokens)

onWorkerAvailable():
    take a valid run from readyQueue
    run with reservedTokens
    emit output or error under the same key
    release resources and check subsequent turns that still have enough data
```

Pseudocode does not dictate a single storage structure. When multiple threads are involved, the **check rule + reserve tokens + record run** step must be synchronized or serialized per key to avoid race conditions. When a rule can spawn multiple runs from multiple waiting tokens, the runtime needs to keep checking until no valid input set remains or a quota is reached.

## 7. State, Cycles, and Deadlock Risks

A dataflow graph does not have to be a DAG. Feedback loops can be valid if the stateful node can produce an initial token. For example, computing a cumulative sum:

\[
s_{t+1}=s_t+x_t, \qquad s_0=0
\]

```mermaid
flowchart LR
    X["New token x(t)"] --> A["Add"]
    S["State memory, initialized s(0)=0"] -->|"s(t)"| A
    A -->|"s(t+1)"| S
    A --> OUT["Cumulative result"]
```

On each turn `t`, node `Add` needs a token `x(t)` and the state value `s(t)`. If the state memory has no initial value, the node will wait for the state, while the state waits for the node's result: **circular wait (deadlock)**. On the other hand, if two turns updating the same state run without synchronization rules, the result may suffer lost updates or lose the intended order.

Therefore, for stateful nodes, you must clearly specify the initial value, read/write timing, state ownership, rules for competing turns, and termination conditions. Cyclic graphs can be executable, but merely having "enough incoming edges" is insufficient to prove progress.

## 8. Mapping Firing Conditions to `CompletableFuture`

In Java, `CompletableFuture` is commonly used to represent **one asynchronous result for one processing turn**. Each future combinator carries a specific dependency rule. The following example uses Java 17 to calculate total cost based on base price, discount, and shipping fee:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FiringRuleDemo {
    static CompletableFuture<Integer> total(
            int basePrice,
            ExecutorService executor) {

        // Two independent branches can run concurrently.
        CompletableFuture<Integer> discount =
                CompletableFuture.supplyAsync(() -> 15, executor);
        CompletableFuture<Integer> shipping =
                CompletableFuture.supplyAsync(() -> 8, executor);

        // AND-join: only computes after both futures complete successfully.
        return discount.thenCombine(shipping,
                (d, s) -> basePrice - d + s);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            System.out.println(total(100, executor).join()); // 93
        } finally {
            executor.shutdown();
        }
    }
}
```

Compile and run:

```bash
javac FiringRuleDemo.java
java FiringRuleDemo
```

In the example, `discount` and `shipping` complete independently. `thenCombine` describes a **branch join point**: the function `(d,s) -> ...` runs only when **both futures complete normally**, regardless of which branch finishes first. If one branch completes with an error, the normal combiner is not called and the resulting future completes exceptionally; `join()` may throw a `CompletionException`.

| API | Typical dependency/firing rule | Notes |
|---|---|---|
| `thenApply(fn)` | Fires after **one** future completes successfully | Suitable for single-input transformation nodes |
| `thenCompose(fn)` | After the prior future succeeds, initiates/chains the next future | Suitable for sequential asynchronous dependencies |
| `thenCombine(other, fn)` | Waits for **both** futures to complete successfully | `AND-join` for two inputs |
| `allOf(futures...)` | Composite future completes normally only when **all** complete normally | Manually retrieve result values from each future if needed |
| `anyOf(futures...)` | Completes with the **first future to complete**, even on error | Not equivalent to "take the first successful result" |
| `applyToEither(other, fn)` | Applies the function when either future completes **normally** per API rules | Different error semantics from `anyOf` |
| `exceptionally(fn)` / `handle(fn)` | Allows redirecting the result on error | Must explicitly decide recovery strategy, does not retry by default |

The `*Async(..., executor)` variants allow dispatching the next function onto the specified executor. Methods without the `Async` suffix do not guarantee the callback runs on a separate thread; it may run on the thread that completed the future or under other API-allowed conditions. The **firing rule** decides the *condition* under which the callback is allowed to run, while the **executor** decides *how resources are allocated*.

`CompletableFuture` does not inherently handle infinite event streams, keyed token matching, or backpressure. With many concurrent orders, the application must manage futures and state per order, along with bounding active tasks.

## 9. When a Node Processes Continuous Streams: Demand and Backpressure

Suppose node `parse` continuously receives events from a source and downstream node `save` writes to a database. `parse` might have input and be ready to process, but if `save` is slow while `parse` keeps emitting unbounded output, the queue between the two nodes can grow uncontrollably.

```mermaid
flowchart LR
    P["Publisher: receives events"] --> A["Processor: parse"]
    A -->|"data + demand"| B["Subscriber: save to DB"]
```

In **Reactive Streams**, a `Subscriber` can signal how many elements it wants to receive via `Subscription.request(n)`; the `Publisher` must honor the requested demand according to the protocol contract. That is **backpressure**: downstream helps regulate the amount of data pushed to it. In Java, `java.util.concurrent.Flow` provides the corresponding interfaces.

Example of a subscriber requesting one element at a time:

```java
import java.util.concurrent.Flow;

class OneAtATimeSubscriber implements Flow.Subscriber<Integer> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        subscription = s;
        s.request(1);
    }

    @Override
    public void onNext(Integer item) {
        try {
            process(item);                 // Example: synchronous processing of one element
            subscription.request(1);      // Only request the next element afterward
        } catch (RuntimeException ex) {
            subscription.cancel();
            System.err.println("Processing failed: " + ex.getMessage());
        }
    }

    private void process(Integer value) {
        System.out.println(value);
    }

    @Override public void onError(Throwable error) {
        System.err.println("Stream error: " + error.getMessage());
    }

    @Override public void onComplete() {
        System.out.println("Stream completed");
    }
}
```

The pattern above illustrates **requesting more only after finishing processing**. With asynchronous processing, the `request(1)` call site must be tied to the event where work actually finishes; calling it right after starting an async task can allow too many concurrent tasks. In real applications, subscriber errors should be routed through cancellation/logging policies matching the library contract. Do not throw exceptions out of `onNext` expecting the publisher to call `onError`: `onError` is meant to receive errors signaled from upstream.

**Two kinds of conditions to distinguish:** a node having *enough input tokens* is **data-ready**, yet the node or edge may still need to *wait for demand/capacity* so it does not produce output beyond limits. A well-designed system specifies both the **firing rule** and the **backpressure policy**, including bounded buffers, max concurrent tasks, and failure policies when the source cannot slow down.

## 10. Errors, Completion, and Timeouts Are Also Part of Semantics

A "data available" firing condition only describes the happy path. In practice, every node and edge can also receive **errors**, **source completion** signals, **cancellations**, or **timeouts**. If a required branch fails, an `AND-join` node will be unable to produce a normal result from the remaining inputs.

| Situation | If no policy is defined | An explicit way to handle it |
|---|---|---|
| Branch A has data, branch B never arrives | Node waits forever, token backlog accumulates | Per-key timeout; emit error/cancel or use an intentional default |
| One branch completes with an error | Join run cannot succeed | Propagate error, recover, or perform bounded retries |
| Source finishes before enough pairs for `zip` | Leftover waiting tokens have no partner | Define completion condition and handle remaining elements |
| Two inputs arrive simultaneously | One run gets scheduled twice | Atomic token reservation and state transition |
| Duplicate message delivery after retry | Node fires again, writes duplicate results | Deduplicate by key/turn, ensure idempotency for side effects |
| Running worker is cancelled | Reserved tokens are not released | Cancellation policy and resource cleanup, report final state |

In distributed processing, **at-least-once message delivery** can deliver duplicates. Edge counters or `ready` checks do not automatically create exactly-once processing semantics. You must distinguish **one logical computation** from **one execution attempt**, and design deduplication keys, checkpoints, transactional sinks, or equivalent methods matching the required guarantee level.

An important principle is **do not conflate "right count" with "right semantics"**: two tokens matching the port count but having mismatched keys, wrong data versions, or wrong windows are still not a valid input set.

## 11. Observing and Testing Firing Rules

When inspecting a pipeline, you should be able to record the event sequence of each processing turn:

```text
12:00:00.001  receive tax         key=O-17 port=tax
12:00:00.001  waiting             key=O-17 missing=shipping
12:00:00.008  receive shipping    key=O-17 port=shipping
12:00:00.008  ready               key=O-17 rule=AND
12:00:00.009  running             key=O-17 worker=2
12:00:00.011  completed           key=O-17 total=117
```

Useful fields to observe include `nodeId`, `key`, `inputPort`, `rule`, before/after state, queue depth, token wait time, worker wait time, processing duration, retry count, and failure cause. You should not log raw sensitive data verbatim just to debug a node.

Test scenarios should include:

1. **Complete arrival, reversed order:** for `AND-join`, runs exactly once whether token A arrives first or B arrives first.
2. **Mismatched keys:** tokens from two orders are not paired together.
3. **Missing or failing branch:** the system terminates properly per timeout/error policy.
4. **Duplicate tokens arriving:** does not create duplicate runs or side effects outside the contract.
5. **Two events arriving concurrently:** does not create two runs from the same set of tokens.
6. **Slow downstream:** queue depth and in-flight task count remain bounded.
7. **Unselected conditional branch:** downstream merge node does not wait for a token that will never be emitted.

Verify **safety**: never fire when data is missing, never use mismatched keys, and never consume tokens the wrong number of times. Simultaneously verify **liveness**: if data and resources satisfy the contract, a processing turn eventually completes or terminates with a definite error rather than hanging indefinitely.

## 12. Self-Practice Exercises

**Exercise 1 — Determining readiness time.** Node `Charge` requires `stockReserved(orderId)` and `paymentAuthorized(orderId)`. Tokens arrive in order: `stockReserved(A)` at `t1`, `paymentAuthorized(B)` at `t2`, `paymentAuthorized(A)` at `t3`, `stockReserved(B)` at `t4`. State from which point each order is allowed to fire and why the first two tokens cannot be paired.

**Exercise 2 — Choosing a rule.** For each scenario, choose `AND-join`, `merge`, `zip`, or `combineLatest`: (a) receiving independent alerts from two sensors; (b) pairing the `n`-th measurement byte from two turn-synchronized devices; (c) updating the UI whenever temperature or humidity changes after both have initial values; (d) waiting for both front and back images of the same document before processing.

**Exercise 3 — Spotting a design bug.** A node receives events from two sources and decrements `remainingInputs` for each message. Source A sends a duplicate twice while source B has not sent anything yet; the counter hits 0 and the node runs. Explain the bug and propose a fix. If the same node is used for a continuous stream, what else needs to be added?

**Exercise 4 — Relating to Java.** In `CompletableFuture`, explain why `allOf(A,B)` and `anyOf(A,B)` have different completion conditions; what happens if A fails before B succeeds? Why is `anyOf` not automatically "take the first successful result"?

### Suggested Answers

- **Exercise 1:** `Charge(A)` is ready at `t3`, `Charge(B)` is ready at `t4`. The two tokens `stockReserved(A)` and `paymentAuthorized(B)` have different `orderId` values, so they do not form a valid pair.
- **Exercise 2:** (a) `merge`; (b) `zip` when producers guarantee order synchronization; (c) `combineLatest`; (d) `AND-join` by document key.
- **Exercise 3:** The counter decrements per **message count** instead of **number of required ports that have valid data**. You must track state per port/turn, detect duplicates, and transition to ready atomically; for streams, you need per-key queues, per-turn token consumption, completion policies, and backpressure.
- **Exercise 4:** `allOf(A,B)` waits for all futures to complete and only completes normally when all succeed; `anyOf(A,B)` completes with the first future to finish, including failures. If A fails first, `anyOf` can complete exceptionally right away even if B succeeds later; to pick a successful result, use an appropriate combinator/policy rather than defaulting to `anyOf`.

## 13. Summary

**Readiness conditions** describe whether a node has the right set of inputs to execute **one logical computation turn**. **Firing rules** determine how tokens are selected and consumed: wait for all, accept any, pair by turn, use latest values, evaluate guards, or wait for window closure. After becoming ready, the scheduler still needs resources and reservation mechanisms to execute safely.

In **DATAFLOW_PROGRAMMING**, clearly separating `ready → scheduled → running → completed` helps build pipelines faithful to dependency relationships, understand `CompletableFuture` combinators, control Reactive Streams demand, and handle real-world issues such as mismatched-key tokens, backpressure, errors, and retries in distributed systems.
