# Pure Functions, Side Effects, and Determinism

## Learning Objectives

After this lesson, learners can:

- Distinguish between **pure functions**, stateful transformations, and operations with **side effects** in a dataflow graph.
- Explain **referential transparency** and why it simplifies pipeline composition, scheduling, and testing.
- Distinguish **result determinism** from **execution order**, and identify sources of nondeterminism such as shared mutable state, time, randomness, late data, and non-associative aggregations.
- Design boundaries between computation nodes and I/O nodes, avoiding duplicate writes during retries or message replay.
- Implement a DAG using `CompletableFuture` with a pure computation core and explicit side-effecting sink nodes; recognize similar issues in Reactive Streams and distributed processing.

In the **Dataflow Programming** module, a node executes when the data it depends on becomes ready. The graph describes value flow and dependency relationships; **execution semantics** answers a deeper question: when a node runs again, runs at a different time, runs concurrently, or recovers after a failure, **do the result and observable changes stay the same?** Pure functions, side effects, and determinism are the three core concepts for answering that question.

## 1. From Graph Structure to Node Semantics

Consider an order decision pipeline:

```mermaid
flowchart LR
    SRC["Read order"] --> VALIDATE["Validate data"]
    VALIDATE --> PRICE["Calculate total"]
    VALIDATE --> RISK["Assess risk"]
    PRICE --> JOIN["Join results"]
    RISK --> JOIN
    JOIN --> SAVE["Save decision"]
    SAVE --> EMIT["Emit event"]
```

Looking at the graph, the `Calculate total` and `Assess risk` branches can run independently after input validation. However, if `Assess risk` silently reads a global variable that changes over time, it can return two different results for the same order. If `Save decision` reruns after a network error, the database might receive two records or two updates.

Thus, to understand a graph accurately, ask **what the node takes, what it returns, which state it reads or mutates, whether it affects the outside world, and whether it is safe to rerun**. A dependency edge in a DAG does not automatically eliminate concurrency bugs or guarantee correctness under retries.

| Node type | Example | Important characteristic |
| --- | --- | --- |
| Pure transform | `total = quantity × unitPrice` | Output depends solely on inputs; mutates no observable state |
| Stateful transform | Accumulate count per customer | Depends on prior state and event order |
| I/O source | Read events from Kafka, call HTTP | Payload and timing can vary with the environment |
| Side-effecting sink | Write database, send email, publish event | Creates external changes; can repeat upon rerun |
| Combinator node | Join two results by `orderId` | Must define keys, versions, and missing/late-data policies |

## 2. What Is a Pure Function?

A **pure function** simultaneously satisfies two properties:

1. Given the same input values and the same computation rules, it produces the **same result** (or the same input-determined error outcome).
2. Calling the function **produces no observable side effects** such as mutating external variables, modifying input objects, writing files, updating databases, or sending messages.

Java 17 example:

```java
static long totalCents(int quantity, long unitPriceCents) {
    if (quantity < 0 || unitPriceCents < 0) {
        throw new IllegalArgumentException("Negative value");
    }
    return Math.multiplyExact((long) quantity, unitPriceCents);
}
```

Here `totalCents(3, 2_500)` always returns `7_500` under Java integer semantics. The function mutates no external data. Exceptions on invalid inputs or integer multiplication overflow also depend solely on the inputs. This can be treated as a pure computation even though not every input returns a normal value.

Conversely:

```java
static long calculateAndRecord(int quantity, long unitPriceCents) {
    long total = Math.multiplyExact((long) quantity, unitPriceCents);
    System.out.println("Total = " + total); // I/O side effect
    return total;
}
```

The return value may stay identical, yet the call emits a log line. Calling the function twice produces two log lines, so the function is **impure**.

### 2.1. Referential Transparency

An expression is **referentially transparent** if it can be replaced by its resulting value without changing the observable behavior of the program. For a pure function, if `totalCents(3, 2_500) = 7_500`, we can substitute the call with `7_500` at the call site.

This property unlocks key optimizations for dataflow:

- **Flexible scheduling:** two independent pure nodes can run in either order while preserving the logical result.
- **Memoization:** results can be reused for identical inputs when computation rules and versions match.
- **Retry:** re-invoking a pure calculation causes no extra external mutations.
- **Result sharing:** one pure node can feed its output to multiple branches without being affected by which branch runs first.
- **Isolated testing:** pass deterministic inputs into the node and directly assert expected outputs.

Pure functions make **reasoning about correctness easier**; they do not automatically make a program faster. A CPU-heavy node may benefit from parallel execution, whereas a tiny calculation can be outweighed by scheduling overhead.

### 2.2. Inputs Are Not Just What Sits Inside Parentheses

Consider two functions:

```java
static long shippingCents(long subtotal, long freeShippingThreshold) {
    return subtotal >= freeShippingThreshold ? 0 : 3_000;
}

static long shippingUsingClock(long subtotal) {
    int hour = java.time.LocalTime.now().getHour();
    return hour < 18 ? 3_000 : 5_000;
}
```

The first function receives its policy via parameters, so it yields the same result for the same inputs. The second also depends on the **system clock**; calling with the same `subtotal` at two times can produce two different fees. `LocalTime.now()` stops the node from being a function solely of `subtotal`.

A more controllable design passes the decision timestamp as an explicit input:

```java
static long shippingForHour(long subtotal, int hour) {
    if (hour < 0 || hour > 23) {
        throw new IllegalArgumentException("Invalid hour");
    }
    return hour < 18 ? 3_000 : 5_000;
}
```

Similarly, if a node needs exchange rates, policy tables, model states, or random numbers, treat them as **versioned inputs or explicit context** rather than reading implicitly from a constantly changing source. How pure a computation is depends on whether it still reads or mutates hidden state.

## 3. Common Forms of Side Effects

A **side effect** is an observable change outside the computation's return value. Side effects are not inherently bugs; useful systems must read data, persist state, and emit results to the outside world. The issue is where to place side effects and how to control repetition.

| Side effect | Example | Risk when a node reruns or runs concurrently |
| --- | --- | --- |
| Database write | `INSERT`, `UPDATE` | Duplicate records or double-counted values |
| Event emission | Sending messages to a broker | Subscribers receive duplicate events |
| External service call | Charging payment via API | Sending a duplicate charge request |
| Mutating shared variable | `counter++` | Lost updates when multiple threads write together |
| Writing files/logs | `println`, writing audit logs | Unpredictable log order or duplicate writes |
| Reading mutable state | `now()`, dynamic config data | Identical inputs yield different outputs |

Distinguish **reading an unstable source** from **mutating state**: reading a clock does not necessarily mutate external state, yet it makes results environment-dependent and renders the computation impure. In practice, both belong in the controlled zone because they reduce reproducibility.

### 3.1. Separating the Computation Core from I/O Boundaries

An often effective design puts pure transforms in the middle of the graph and makes nodes interacting with the environment explicit:

```mermaid
flowchart LR
    INPUT["Source: read data (I/O)"] --> DECODE["Parse + validate (pure)"]
    DECODE --> CALC["Calculate price (pure)"]
    DECODE --> RISK["Score risk (pure)"]
    CALC --> DECIDE["Decide (pure)"]
    RISK --> DECIDE
    DECIDE --> STORE["Sink: save result (I/O)"]
    STORE --> PUBLISH["Sink: publish event (I/O)"]
```

Here, calling the database and publishing events are intentional actions at the **boundaries** of the pipeline. The inner pure nodes can be tested with sample data, cached, or rerun without altering external systems.

Not every pipeline can make its entire middle pure: buffered `join`, `window`, or `aggregate` operators hold accumulated state. Even then, make the **state update rule** explicit and deterministic from the inputs.

### 3.2. Data Immutability Prevents Unintended Side Effects

One node can alter another node's data if both hold references to a *mutable object*:

```java
java.util.List<Integer> prices = new java.util.ArrayList<>();
prices.add(100);

// Branch A reads prices while branch B concurrently modifies prices:
prices.add(200);
```

Branch A's result depends on when branch B modifies the list. Instead of sharing mutable objects, prefer immutable values or unmodifiable copies:

```java
java.util.List<Integer> snapshot = java.util.List.copyOf(prices);
```

`List.copyOf` creates a list disallowing mutation through the `snapshot` reference, yet this is only **shallow immutability**: if elements are mutable objects, their internals can still change. Ensure critical elements are immutable as well, or deep-copy when needed.

## 4. Determinism: Do Identical Inputs Always Yield Identical Outputs?

A computation is **deterministic** when identical inputs and identical specified context yield the same observable outcome. In dataflow, clarify what is being **observed**:

- **Final value:** total amount or business decision.
- **Result set:** all emitted records, ignoring order.
- **Result sequence:** records and their exact order of appearance.
- **External changes:** number of database writes, number of charges, notification order.

A DAG can produce a **deterministic final value** despite a **nondeterministic execution schedule**. For instance, `Calculate price` and `Score risk` may finish in different orders; `thenCombine` still takes the two values properly to produce the exact same result.

Conversely, if a sink writes a log as soon as each branch finishes, the **log line order** can vary. Calling a pipeline "deterministic" without clarifying whether log order counts as output causes confusion.

```mermaid
flowchart LR
    S["Immutable input"] --> A["Function f: pure"]
    S --> B["Function g: pure"]
    A --> JOIN["Keyed join"]
    B --> JOIN
    JOIN --> OUT["Deterministic result value"]
```

If `f`, `g`, and the join are deterministic with no hidden state and valid inputs, whether `A` finishes first or `B` finishes first does not alter the logical result.

### 4.1. Purity, Determinism, and Idempotency Are Three Distinct Concepts

| Concept | Core question | Example |
| --- | --- | --- |
| **Pure function** | Derived solely from inputs with no side effects? | `subtotal = quantity × price` |
| **Determinism** | Do identical inputs and context yield identical observable outcomes? | Rule updating a state machine over an ordered event sequence |
| **Idempotency** | Does repeating the operation leave the same final state as executing once? | `set status = APPROVED` with a unique request key |

Pure functions are normally deterministic. However, a **stateful node** can still be deterministic given its initial state, event order, update rule, and code version. A database write can be **idempotent** without being pure; writing always modifies or accesses an external system. Idempotency also only guarantees the final observable state within a defined scope—not that repeated calls skip I/O or produce no extra audit logs.

### 4.2. Common Sources of Nondeterminism

1. **Time and randomness:** `now()`, `Math.random()`, or reading random sources inside nodes. If reproducibility is needed, pass timestamps/seeds as part of data and control seed consumption order.
2. **Shared mutable state:** multiple workers mutating variables or collections unsafely; thread scheduling changes outcomes.
3. **Message arrival order:** `merge` of two sources may emit elements in an order governed by network and scheduler.
4. **Unsuitable aggregation nodes:** if addition is non-associative under actual arithmetic semantics, changing grouping alters results.
5. **External sources:** exchange rates, configs, or HTTP data changing across retries.
6. **Failures and retries:** how many times a side effect executes depends on timeouts, network state, and where crashes happen.
7. **Runtime environment config:** differing timezones, locales, library versions, rounding modes, and data sources.

In distributed systems, determinism is usually evaluated over **a fixed snapshot of data and committed state**, rather than assuming external sources remain static.

## 5. Order, Parallelism, and Aggregations

### 5.1. Reordering Execution Can Be Safe or Unsafe

Two independent pure computations `f(x)` and `g(y)` can run in any order. But if `g`'s output depends on `f`, the edge `f → g` must be preserved. If two nodes both write to a variable, reordering can change results even when the graph looks like two independent branches.

Example updates:

```text
balance = 100
Event A: balance = balance + 20
Event B: balance = balance * 2
```

Processing `A` before `B`: `(100 + 20) × 2 = 240`. Processing `B` before `A`: `100 × 2 + 20 = 220`. **Both schedules are valid without an ordering constraint**, yet the two outcomes differ. This is an event-semantics problem, not fixable merely by adding threads.

For consistent results, establish ordering by `sequenceNumber` per `accountId`, route same-key events into the same sequential lane, or design commutative updates if business rules allow. Globally sorting all data at all times is usually expensive and often infeasible on unbounded streams.

### 5.2. How Associativity and Commutativity Affect `reduce`

Suppose `reduce` combines partial results from multiple workers. Flexible regrouping preserves expected results only when the operation has suitable algebraic properties:

- **Associative:** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
- **Commutative:** `a ⊕ b = b ⊕ a`.
- **Identity element:** `e ⊕ a = a ⊕ e = a`.

For mathematical integers, addition is both associative and commutative, so worker groups can sum chunks and sum those totals. However, **floating-point numbers** involve rounding and do not guarantee associativity:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

If a parallel engine alters how `double` additions are grouped, results can diverge slightly even when every compute node has zero side effects. Pick a strategy suited to requirements: fixed grouping order, compensated summation, integer smallest-denomination units for money, or `BigDecimal` with an explicit rounding policy.

**Pure computations can still yield different outputs across runs if data grouping, processing order, or context is not held fixed.** Node-level purity and system-wide determinism are two separate levels to evaluate.

### 5.3. Stateful Operators Can Be Deterministic Under Explicit Conditions

A state update function can be written purely as:

\[
s_{k+1} = update(s_k, e_k)
\]

Where `s_k` is the prior state and `e_k` is the next event. For example:

```java
record Balance(long cents) {}
record Deposit(long cents) {}

static Balance apply(Balance current, Deposit event) {
    return new Balance(Math.addExact(current.cents(), event.cents()));
}
```

`apply` is a pure transformation: given the same `Balance` and `Deposit`, it returns the same new state. The operator running it is still **stateful** because it must remember `s_k`, decide the next event `e_k`, and persist the result. Only with **deterministic initial state, event sequence, ordering, and replay rules** is the entire stream's output reproducible.

## 6. Java `CompletableFuture`: Pure Core, Clear I/O Boundaries

The following Java 17 example executes two independent compute nodes, joins them with `thenCombine`, and outputs via a sink node. Each order is an immutable record, letting both branches read the same input values safely.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PureDataflowExample {
    record Order(String orderId, int quantity,
                 long unitPriceCents, int riskScore) {}

    record Decision(String orderId, long totalCents,
                    boolean approved) {}

    // Pure node A: depends only on input data
    static long subtotalCents(Order order) {
        if (order.quantity() < 0 || order.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        return Math.multiplyExact(
            (long) order.quantity(), order.unitPriceCents()
        );
    }

    // Pure node B: business rule explicitly declared
    static boolean acceptableRisk(Order order) {
        return order.riskScore() >= 0 && order.riskScore() < 50;
    }

    // Pure join: combine both results for the same Order
    static Decision decide(Order order, long totalCents,
                           boolean riskAccepted) {
        return new Decision(order.orderId(), totalCents, riskAccepted);
    }

    public static void main(String[] args) {
        Order order = new Order("O-101", 3, 2_500, 12);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Long> price =
                CompletableFuture.supplyAsync(
                    () -> subtotalCents(order), pool
                );

            CompletableFuture<Boolean> risk =
                CompletableFuture.supplyAsync(
                    () -> acceptableRisk(order), pool
                );

            CompletableFuture<Decision> decision = price.thenCombine(
                risk,
                (total, accepted) -> decide(order, total, accepted)
            );

            // Side-effect boundary: external output happens only here
            decision.thenAccept(d -> System.out.println(d)).join();
        } finally {
            pool.shutdown();
        }
    }
}
```

Run:

```bash
javac PureDataflowExample.java
java PureDataflowExample
```

Illustrative output:

```text
Decision[orderId=O-101, totalCents=7500, approved=true]
```

```mermaid
flowchart LR
    ORDER["Immutable Order"] --> PRICE["subtotalCents: pure"]
    ORDER --> RISK["acceptableRisk: pure"]
    ORDER --> DECIDE["decide: pure"]
    PRICE --> DECIDE
    RISK --> DECIDE
    DECIDE --> SINK["println: side effect"]
```

Points to note:

1. The two `supplyAsync` calls may be scheduled by the executor in different orders; that does not change the results of pure functions.
2. `thenCombine` combines only after both futures complete normally. The combiner needs not care which branch finished first.
3. `thenAccept` returns no new business value; it performs the `println` side effect at the graph boundary. Here the sink runs once; when scaling to a replay or retry system, duplicate writes must be handled explicitly.
4. If `subtotalCents` throws an exception, the success path emits no result. In production, define error branches, retries, and cancellation of related work.
5. Immutability of a `record` applies to its reference fields and does not deep-copy nested objects; here only `String` and primitives are used, making it straightforward to keep safe.

This example illustrates **dependencies and semantics**. For trivial arithmetic, using two threads usually costs more than running directly. `CompletableFuture` is meant for composing meaningful asynchronous tasks, especially involving I/O or substantial work; using futures does not guarantee efficient parallelism by itself.

## 7. When Side Effects Repeat: Retries, Replays, and Idempotency

In real processing networks, a task may rerun due to timeouts, worker crashes, partition rebalancing, checkpoint recovery, or message replay. For pure nodes, recomputing merely spends extra compute resources. For sinks, rerunning can have business consequences.

Suppose the system receives payment command `P-502`:

```mermaid
sequenceDiagram
    participant P as Processor
    participant S as Payment service
    P->>S: charge(P-502, 100000)
    S->>S: Record payment
    S--xP: Response lost
    Note over P: Timeout: unknown whether S succeeded
    P->>S: Retry charge(P-502, 100000)
```

If the service cannot recognize duplicate requests, the transaction may be charged twice. The hard part is **you cannot infer the task failed on the server simply because the client never received a response**.

### 7.1. Three Common Delivery/Completion Semantics

| Policy | Simple meaning | Trade-off |
| --- | --- | --- |
| **At-most-once** | An operation may be skipped, without redelivery to guarantee receipt | Potential loss of data/tasks |
| **At-least-once** | System may re-execute to improve completion likelihood | May see duplicates or run side effects multiple times |
| **Exactly-once effect** | Final business effect is applied once within a defined scope | Requires coordinating checkpoints, transactions, idempotency, and specific sink support |

You cannot claim the entire system has **exactly-once** semantics merely from using a DAG, `CompletableFuture`, Reactive Streams, or a broker with a specific delivery mode. End-to-end guarantees depend on sources, state, sinks, and transaction boundaries.

### 7.2. Designing Idempotent Sinks

Common approaches:

- **Idempotency key:** send a stable `paymentId` or `operationId`. The receiver records this key and returns the same business outcome for repeated requests within its supported window.
- **Unique constraint + transaction:** insert the result record with a unique key; if it already exists, fetch the existing result instead of creating another record.
- **Conditional upsert:** update state while checking version or valid state transitions.
- **Transactional outbox:** when updating business state, write the event record to an outbox table in the same database transaction; a separate publisher reads the outbox to emit. Since the publisher can still emit duplicates, consumers still need dedup/idempotency.
- **Compatible transactional sink/checkpoint:** when supported by the technology, coordinate processing-progress commits with result commits for consistent recovery within the guaranteed scope.

Note that `SET status = 'PAID'` repeated multiple times may yield the same **final state**, yet if each run also sends an email, *the overall workflow* is not idempotent. Define the **observable boundary** of idempotency, not just one database column.

### 7.3. Where Should Retries Live?

Retrying pure functions is straightforward because there are no side effects. Retrying I/O should have bounded attempts, backoff, transient-vs-permanent error classification, timeouts, and idempotency keys. If one task both **writes a database** and **publishes a message**, retrying between the two steps can leave inconsistent state. In that case, use an outbox, transaction, or compensating mechanism depending on the business model.

A crucial test scenario is a failure occurring **right after the sink succeeded but before the processor recorded success**. This is the window most prone to producing duplicates.

## 8. Determinism in Reactive Streams and Distributed Systems

In Reactive Streams, a `Publisher` emits multiple elements; a `Subscriber` uses `Subscription.request(n)` to request a data volume matching its capacity. **Backpressure** prevents the source from pushing too many items into the consumer, yet it **does not dictate** map values, multi-source merge order, or sink idempotency.

Logical pipeline example:

```mermaid
flowchart LR
    SOURCE["Publisher<Order>"] --> VALIDATE["filter: validate"]
    VALIDATE --> MAP["map: pure compute"]
    MAP --> GROUP["aggregate by orderId"]
    GROUP --> SINK["Subscriber: save result"]
    SINK -.->|"request(n)"| SOURCE
```

The `request(n)` arrow only illustrates **demand flowing back along subscription chains**, not that a subscriber calls directly back to the source bypassing operators. Each intermediate operator must forward or adjust demand per execution contract; `java.util.concurrent.Flow` supplies the base interfaces, while concrete `filter/map/group` operators require libraries or custom implementations.

Scenarios needing clear semantic definitions:

| Scenario | Determinism question | Approach |
| --- | --- | --- |
| Multi-threaded `map` | Does each item yield the same result? | Pure functions, immutable inputs |
| Multi-source `merge` | Is result order stable? | If order matters, use keys and sorting/resequencing policies |
| API-calling `flatMap` | Do slower items alter order? | Bound concurrency, tag outputs with ID, choose order-preserving operators when needed |
| Time `window` | Which window counts a late event? | Explicit event time, watermarks, and late-data rules |
| Keyed `aggregate` | Do updates per key stay ordered? | Partition by key, serialize updates, or use commutative rules |
| Sink with retries | Can the same record be saved/sent twice? | Idempotency, checkpoints, and suitable transactions |

### 8.1. Event Time and Reproducibility

Two events with `eventTime` 10:00:02 and 10:00:01 may arrive reversed if the network lags. If windowed by **processing time**, they can fall into different windows on a rerun. Windowing by **event time** via payload timestamps makes results more consistent, yet still requires agreeing on watermarks, allowed lateness bounds, updates to emitted results, and state recovery.

In distributed systems, do not infer **global order** from arrival order at one worker. Determinism may only hold **per key or partition**. If strict global order is required, design explicit ordering mechanisms and accept the accompanying cost and latency.

### 8.2. Checkpoints and Replay

A checkpoint is used to restore operator state and data read positions at a consistent point. After a failure, the engine can reread some events and recompute. If compute nodes are pure functions or have deterministic state-update rules, replay is **easier to reproduce logical values**. Still, to prevent sink side effects from repeating, you must check whether the sink participates in checkpoints, transactions, or supports idempotency.

## 9. Design and Testing Guidelines

### 9.1. Documenting the Semantic Contract for Each Node

When drawing a graph, consider adding a table like:

| Node | Explicit inputs | Hidden state/sources | Side effects | Retry policy |
| --- | --- | --- | --- | --- |
| `Normalize` | `RawOrder`, `schemaVersion` | None | None | Recompute |
| `Price` | `ValidOrder`, `pricePolicyVersion` | None | None | Recompute or cache by version |
| `Score` | `ValidOrder`, `modelVersion` | None if model is a snapshot | None | Recompute with same model |
| `Aggregate` | Events by `orderId` | Per-key state | Mutates internal state | Replay from checkpoint, dedup as required |
| `Persist` | `Decision`, `operationId` | Database | Writes database | Unique key/transaction |
| `Publish` | `DecisionSaved` | Broker | Emits event | Outbox + idempotent consumer |

Questions to answer for each node: **are all inputs fully declared; does it mutate shared data; does rerunning change results or repeat effects; must per-key order be preserved; what happens on mid-flight failure?**

### 9.2. High-Value Testing Strategies

1. **Unit test pure functions:** use diverse inputs including boundaries, negatives, overflows, and policy versions; expect fixed outputs.
2. **Test schedule reordering:** complete two independent futures in reverse order, verifying logical decisions match if the contract requires no ordering.
3. **Test data immutability:** verify one branch cannot mutate another branch's data, especially for nested collections or objects.
4. **Test replay/duplicates:** send the same event twice, verifying business effects keyed by idempotency keys do not double.
5. **Test boundary failures:** simulate a sink committing while the response is lost; ensure retries do not trigger a second payment.
6. **Test late events:** reorder same-key events, apply event-time policies, and verify expected outputs.
7. **Test load and backpressure:** measure queue depth, ingress/processing rates, and wait times; catch unbounded backlog growth or retry storms.

You do not need to force **thread execution order** to stay identical across test runs. Specify what truly must remain invariant: values, per-key order, external effect counts, or post-recovery state.

## 10. Practice Exercises

### Exercise 1: Classify Functions

Given the following snippets:

```java
static int f(int x) { return x * x; }

static long g(long cents) {
    return cents + java.time.Instant.now().getEpochSecond();
}

static int h(java.util.concurrent.atomic.AtomicInteger counter) {
    return counter.incrementAndGet();
}

static String k(String orderId, int score) {
    return orderId + ":" + (score < 50 ? "OK" : "REVIEW");
}
```

Identify which nodes are pure functions, which are not, and why. For impure nodes, propose a redesign to make results reproducible.

### Exercise 2: Execution Schedules and Determinism

Two pure nodes `A(x) = x + 10` and `B(x) = x × 2` both receive `x = 5` and are combined via `max(A(x), B(x))`.

1. If `B` finishes before `A`, does the final result change?
2. If `max` is replaced with "take the result of whichever node finishes first," is determinism still guaranteed?
3. If integer outputs are replaced with a multi-branch `double` sum, what must be considered when changing addition grouping?

### Exercise 3: Retrying a Sink

A processor saves order `O-700` and then publishes `OrderApproved`. The database commit succeeds, but the processor crashes before emitting the event.

1. If the entire step retries by saving and emitting again, what risks arise?
2. Describe how **transactional outbox** and **idempotency keys** narrow those risks.
3. Why does placing a pure function before `Persist` not solve this problem by itself?

### Reference Answers

- **Exercise 1:** `f` and `k` are pure. `g` reads the clock, so identical `cents` can yield different results; pass the timestamp as a parameter. `h` mutates external `counter` and returns state-dependent outputs; replace with `nextCount(currentCount)` returning the new state and manage updates inside an explicit stateful operator.
- **Exercise 2:** `A(5) = 15`, `B(5) = 10`, so `max = 15` regardless of which branch finishes first. If picking "first finished," the output depends on the run schedule and can be either `15` or `10`. Floating-point addition can vary due to rounding when grouping/order changes; pick an aggregation strategy matching requirements.
- **Exercise 3:** May duplicate the order write or duplicate the event, or miss emitting the event if crashing between steps. Use a database transaction to save both order state **and** an outbox record, then have a publisher read the outbox to emit; consumers deduplicate by event ID, and order writes use unique keys. Pure functions only make computation safe to rerun; they do not replace consistent coordination across side effects.

## Summary

In dataflow, **pure functions** turn inputs into results without altering the environment, making branch composition, scheduling, caching, testing, and recomputation easier. **Side effects** remain necessary at sources, sinks, and stateful operators, yet must be declared explicitly and guarded against retries or replays. **Graph-wide determinism** requires more than per-node purity: it demands fixed inputs and policy versions, preserved dependencies and required orderings, controlled aggregations, managed state, and scoped external effects. These principles form the foundation for building reliable pipelines with `CompletableFuture`, Reactive Streams, and distributed dataflow engines.
