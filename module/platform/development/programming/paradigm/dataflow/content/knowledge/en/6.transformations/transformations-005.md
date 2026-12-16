# Conditional Branching and Routing in Dataflow

In **dataflow** programming, a node can receive data from upstream and decide to route it to different downstream branches. Instead of sending every record through the exact same processing chain, **conditional routing** (*branching* or *demultiplexing*) lets each kind of data follow appropriate logic: normal orders go to automated payment, high-value orders go to manual review, and invalid data goes to an error stream.

This lesson belongs to the **Transformations** chapter of the **DATAFLOW_PROGRAMMING** module. We will design branching based on graphs, activation rules, and data contracts, then apply it to asynchronous pipelines with `CompletableFuture` and stream processing with Reactive Streams (`java.util.concurrent.Flow`). Examples emphasize correct results, clear routing paths, scheduling, backpressure, and distributed processing.

## 1. What Is Conditional Routing?

**Conditional routing** is a transformation that takes an input value or event, evaluates one or more conditions, and decides which **output port or processing branch** receives the data.

Consider an `OrderCreated` event with `orderId`, `amountMinor`, and `suspicious`:

```mermaid
flowchart LR
    I["OrderCreated"] --> V["Validate"]
    V --> D{"Select processing route"}
    D -->|"Valid, needs review"| R["Manual Review"]
    D -->|"Valid, fast priority"| F["Fast Lane"]
    D -->|"Valid, normal"| S["Standard"]
    V -->|"Invalid data"| E["Reject / Error"]
    R --> O["Processing Result"]
    F --> O
    S --> O
```

An event arrives at the routing node. The condition outcome determines which downstream branch is activated. Key points:

- **Routing** selects a path based on data or current state.
- **Branch** is a downstream path with its own contract and work.
- **Predicate/guard** is a logical expression determining which branch an event belongs to.
- **Default/fallback branch** handles cases matching no specific rule or a predefined fallback scenario.
- **Error branch** receives invalid data or failing results according to policy.
- **Merge/join after branching** is a separate transformation with specific combining rules; multiple branches converging with arrows do not automatically mean they wait for one another.

Keep in mind that some runtimes treat each edge as a token channel, while others represent branches as tasks or futures. The logical meaning of branching remains **deciding which data goes to which step**.

### 1.1. Difference from Splitting One Value into Multiple Values

Two transformations that are easily confused:

- **Routing:** one event is directed to branch `A`, `B`, or `C` based on conditions.
- **Structural split (`flatMap`):** one event is transformed into **multiple events** (e.g., splitting an order into line items), which may travel along the same channel.

An order containing three items can be `flatMap`ped into three `OrderItem`s, and each item then routed to a warehouse branch by `warehouseId`. These are **two distinct operations**.

## 2. Distinguishing Filter, Route, Broadcast, and Partition

Graphs may look similar visually, yet their data emission semantics differ greatly.

| Transformation | One Input Can Produce | Example |
| --- | --- | --- |
| **Filter** | 0 or 1 output on a single stream | Drop events outside the domain of interest |
| **Exclusive route** | At most one branch receives an input | Order goes to `review` **or** `fast` **or** `standard` |
| **Multicast / broadcast** | Multiple branches simultaneously receive an input | Order sent to both Pricing and Risk |
| **Conditional multicast** | A subset of branches receives the input | Severe error events sent to Audit **and** Alert |
| **Partition / key routing** | Selects one partition based on key | Same `customerId` goes to same partition |
| **FlatMap** | 0, 1, or many output records | One order split into line items |
| **Merge** | Multiple inputs into one event stream | Combine `fast` and `standard` results |

### 2.1. Exclusive Route: Exactly One Branch per Input

```mermaid
flowchart LR
    I["Input x"] --> R{"Route(x)"}
    R -->|"A"| A["Branch A"]
    R -->|"B"| B["Branch B"]
    R -->|"C"| C["Branch C"]
```

If the contract requires **exactly one branch**, the system must guarantee:

1. A route is chosen for every valid input (**exhaustive**).
2. The same input is never emitted to two routes in a single decision (**exclusive**).
3. If no business branch applies, a default or error route is defined.

In exclusive routing, for `N` input events processed once with no drops and no duplicate retries, we expect:

\[
N = N_A + N_B + N_C + N_{\mathrm{fallback}}
\]

This is the **logical count invariant** for one decision pass. In distributed systems with replay or at-least-once delivery, physical counters may exceed `N`; accurate reconciliation requires counting by unique event key or per processing attempt.

### 2.2. Conditional Multicast: One Input Can Reach Multiple Branches

```text
if (highValue(order)) -> emit(review)
if (needsAudit(order)) -> emit(audit)
```

If an order has both high value and requires auditing, it can be emitted to **both branches**. This is valid for multicast, but violates an **exactly-one-branch** contract. Output count may exceed input count, and duplication, ordering, and branch synchronization must be clearly specified.

**Do not equate** "both conditions are true" with "one winning condition must be chosen". Whether the rule is *first match*, *all matches*, or *best score* must be explicitly stated in the contract.

### 2.3. Key Partitioning Differs from Business Routing

`hash(customerId) mod P` can select a partition across `P` workers. The goal is typically load distribution and grouping same-key events, not business decision-making. Meanwhile, `amountMinor ≥ threshold` sends an order to `manual-review` for business logic.

In one system, you may route by business logic first, then partition by `orderId` **inside** each branch to increase throughput.

## 3. Designing Predicates and Priority Order

A **predicate** is a function taking an input and returning a boolean or classification decision. Example:

```text
invalid(order)      = empty id OR amountMinor < 0
review(order)       = suspicious OR amountMinor >= 1_000_000
fast(order)         = channel == "mobile" AND amountMinor < 100_000
standard(order)     = remaining valid orders
```

Here `amountMinor` is an integer representing the **smallest currency unit** per contract. The thresholds are illustrative, not real payment policies.

### 3.1. Prioritized Rules: First-Match

```text
if invalid(order):
    REJECT
else if review(order):
    MANUAL_REVIEW
else if fast(order):
    FAST_LANE
else:
    STANDARD
```

**Order matters.** A `mobile` order with `amountMinor=2_000_000` and `suspicious=false` matches the `fast` channel condition, yet must go to `MANUAL_REVIEW` because the review condition is checked first. For consistency in the example, the `fast` predicate above also requires an amount under 100,000.

When two predicates can simultaneously be true, choose one of these approaches:

- **Ordered priority:** evaluate top-down and pick the first matching branch.
- **No overlap allowed:** treat two simultaneously matching predicates as a configuration error.
- **Emit to multiple branches:** intentionally multicast to every matching branch.
- **Decision table:** define condition combinations and outcomes in a tested table.

### 3.2. Decision Table for the Example

| Valid Order? | Needs Review? | Qualifies for Fast? | Route |
| --- | --- | --- | --- |
| No | Any | Any | `REJECT` |
| Yes | Yes | Any | `MANUAL_REVIEW` |
| Yes | No | Yes | `FAST_LANE` |
| Yes | No | No | `STANDARD` |

This is a **complete and non-overlapping** table under priority order. It is more reliable than a scattered list of `if` statements because every combination can be verified to yield a defined outcome.

### 3.3. Default Branch: When Should It Be Used?

Default is the route taken when **no other rule matches**, such as `STANDARD`. However, a default must not silently turn invalid data into valid data.

For example, an event with `amountMinor=-500` is a data error; skipping validation would let it fall into `STANDARD`. Therefore:

1. Validate schema and business invariants before routing.
2. Route only events that are **already valid** under business rules.
3. Send invalid events to `REJECT/QUARANTINE` with reason details.
4. If the routing table has no fallback, treat "no matching rule" as a **configuration error / rule mismatch**, rather than guessing a route.

There may be a valid **unknown business route**, such as uncategorized customers. In that case, name and document the default clearly so `unknown` is never confused with `invalid`.

## 4. Contract of a Routing Node

The `RouteOrder` node should clearly document inputs, outputs, and routing conditions.

```yaml
# Illustrative DSL: not a universal syntax across all dataflow frameworks
node: RouteOrder
input:
  name: order
  schema: ValidatedOrderV1
  cardinality: stream
policy:
  mode: exclusive
  ruleVersion: "2026-12-01"
  evaluation: first-match
  onUnmatched: STANDARD
  onInvalid: REJECT
outputs:
  review:
    schema: RoutedOrderV1
    predicate: suspicious_or_large_amount
  fast:
    schema: RoutedOrderV1
    predicate: eligible_fast
  standard:
    schema: RoutedOrderV1
    predicate: otherwise
  rejected:
    schema: RejectedOrderV1
delivery:
  ordering: per-order-key
  maxInFlight: 100
```

The YAML above merely illustrates **the decisions to record**. `ruleVersion`, `evaluation`, `ordering`, and `maxInFlight` are not universal fields across every engine. Map them to the API/framework in use and test the actual behavior.

Items that should be agreed upon:

| Component | Decision Needed |
| --- | --- |
| Input schema | What fields and units does the event have? Which fields are required? |
| Output schema | Does each branch share the same payload or use distinct types? |
| Exhaustiveness | Must every valid input go to exactly one branch? |
| Overlap | If multiple conditions are true, how is selection resolved? |
| Priority | Which condition is evaluated first? |
| Purity | Do predicates have side effects or read external state? |
| Ordering | Must order be preserved per `orderId` / `customerId`? |
| Slowness and overload | Which buffers are bounded? How does a slow branch affect others? |
| Errors | Where do predicate errors, schema violations, and target branch failures go? |
| Observability | Record chosen branch, rule version, trace/correlation ID? |

### 4.1. Designing Different Outputs per Branch

Two common patterns:

**Preserve payload + route metadata:**

```json
{
  "eventId": "evt-1001",
  "orderId": "A42",
  "route": "MANUAL_REVIEW",
  "routeRuleVersion": "2026-12-01",
  "amountMinor": 2500000,
  "currency": "VND"
}
```

This is simple when consumers share the same schema. Each consumer processes messages matching its route.

**Use specialized types per output:**

- `ReviewRequest` holds the reason and data needed by a manual reviewer.
- `FastOrder` holds data needed by the fast lane.
- `RejectedOrder` holds `eventId`, error code, and reason.

The second approach enforces each branch's contract more strongly, though it requires explicit mappers and separate output schema validation for each port.

## 5. Emission Rules and Fan-Out: Avoiding Confusion Between One Branch and Many

Consider the pseudocode:

```java
if (order.suspicious()) emit(review, order);
if (order.amountMinor() >= 1_000_000) emit(audit, order);
```

This is **conditional multicast**: an order satisfying both properties goes to both `review` and `audit`. For exclusive routing, use an `if/else if/else` chain or return a single `Route` first and then dispatch.

A safe approach is separating **decision** from **side effect**:

```text
classify(order) -> Route enum (pure function)
dispatch(route, order) -> forward to exactly one port (emission effect)
```

Benefits of this separation:

- `classify` can be unit-tested using pure data tables.
- The decision can be logged/traced prior to emission.
- When dispatch fails, **which branch was chosen** is preserved for retries.
- Rule versions are easier to manage independently of the event-sending mechanism.

If predicates must call external APIs, classification is no longer pure and may become asynchronous. Then timeout, retry, and failure-state policies must be defined **before deciding the route**.

## 6. Execution Graph and Scheduling After Branching

Routing changes the set of nodes eligible to fire. In **exclusive routing**, for a given event `A42`, only the node on the chosen branch receives that event. The remaining branches receive no input and thus **do not fire for `A42`**.

```mermaid
flowchart TD
    A["Input A42"] --> R{"Route"}
    R -->|"REVIEW"| B["Review(A42)"]
    R -.->|"FAST: not selected"| C["Fast(A42)"]
    R -.->|"STANDARD: not selected"| D["Standard(A42)"]
    B --> O["Output(A42)"]
```

Dashed lines illustrate **unselected** branches. They do not represent actual messages traveling on those edges.

### 6.1. When Selected Branches Run Asynchronously

`Route` can send data to a `CompletableFuture` task or an actor/subscriber. When a branch takes a long time:

- The input event **has already been classified**, while downstream results are still pending.
- Other branches can keep processing other events, if runtime and resources permit.
- The system must cap the number of in-flight events awaiting results, or enforce backpressure.
- **Completion** order may differ from **arrival** order, especially when branches have different latencies.

### 6.2. How Can Branches Recombine Afterward?

There are two cases:

**Merging independent results**: each event was sent to only one branch. Once that branch produces a result, result streams can flow into a `Merge` node:

```mermaid
flowchart LR
    I["Input stream"] --> R{"Route"}
    R --> F["Fast"]
    R --> S["Standard"]
    R --> M["Review"]
    F --> O["Merge outputs"]
    S --> O
    M --> O
```

`Merge` does not wait for a result from **every** branch for each event, because in exclusive routing only one branch received that event. Using `zip` or `allOf` to wait for all three branches per event can deadlock the pipeline forever.

**Joining branches that concurrently received the same event**: in multicast, if the same event was sent to both `Price` and `Risk`, a `Join` node may need to wait for both results sharing the same `orderId`. This is a different case, with an AND contract and correlation keys.

## 7. Java 17 Example: Asynchronous Branching with `CompletableFuture`

The following code classifies a list of orders. `validate` checks data first, `classify` selects **exactly one route**, and `thenCompose` chains onto the asynchronous work of the chosen branch.

The example uses a single `ExecutorService` for learning purposes. In a real system, the review branch might call an external API and the fast branch might write to a DB, each with its own executor/resource limits.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ConditionalTaskRouting {
    record Order(
        String id, long amountMinor, String channel, boolean suspicious
    ) {}

    enum Route {
        MANUAL_REVIEW, FAST_LANE, STANDARD
    }

    record Result(String orderId, Route route, String action) {}

    static Order validate(Order order) {
        if (order.id() == null || order.id().isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        if (order.amountMinor() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (!"web".equals(order.channel())
                && !"mobile".equals(order.channel())) {
            throw new IllegalArgumentException("Invalid channel");
        }
        return order;
    }

    static Route classify(Order order) {
        if (order.suspicious() || order.amountMinor() >= 1_000_000) {
            return Route.MANUAL_REVIEW;
        }
        if ("mobile".equals(order.channel())
                && order.amountMinor() < 100_000) {
            return Route.FAST_LANE;
        }
        return Route.STANDARD;
    }

    static CompletableFuture<Result> dispatch(
            Order order, ExecutorService executor) {
        Route route = classify(order);
        return switch (route) {
            case MANUAL_REVIEW -> CompletableFuture.supplyAsync(
                () -> new Result(order.id(), route, "Request manual check"),
                executor
            );
            case FAST_LANE -> CompletableFuture.supplyAsync(
                () -> new Result(order.id(), route, "Process quickly"),
                executor
            );
            case STANDARD -> CompletableFuture.supplyAsync(
                () -> new Result(order.id(), route, "Process normally"),
                executor
            );
        };
    }

    static CompletableFuture<Result> process(
            Order order, ExecutorService executor) {
        return CompletableFuture
            .supplyAsync(() -> validate(order), executor)
            .thenCompose(valid -> dispatch(valid, executor));
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            List<Order> orders = List.of(
                new Order("A42", 2_000_000, "mobile", false),
                new Order("B51", 50_000, "mobile", false),
                new Order("C63", 200_000, "web", false),
                new Order("D77", 20_000, "web", true)
            );

            List<CompletableFuture<Result>> futures =
                orders.stream()
                    .map(order -> process(order, executor))
                    .toList();

            CompletableFuture
                .allOf(futures.toArray(new CompletableFuture<?>[0]))
                .orTimeout(5, TimeUnit.SECONDS)
                .join();

            // Print in input order; execution order may differ.
            for (CompletableFuture<Result> future : futures) {
                System.out.println(future.join());
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Expected output:

```text
Result[orderId=A42, route=MANUAL_REVIEW, action=Request manual check]
Result[orderId=B51, route=FAST_LANE, action=Process quickly]
Result[orderId=C63, route=STANDARD, action=Process normally]
Result[orderId=D77, route=MANUAL_REVIEW, action=Request manual check]
```

**Reading the graph from the code:**

1. `validate` is the predecessor node of routing. If input is invalid, the future completes exceptionally and `dispatch` is not called.
2. `classify` returns exactly one `Route`. The `switch` covers all three enum values exhaustively.
3. `dispatch` creates **one** future for the chosen branch; the other branches have no task for that order.
4. `thenCompose` is appropriate when the next step already returns `CompletableFuture<Result>`. Using `thenApply` here would create nested futures.
5. `allOf` is a barrier waiting for **all orders in the list**, not waiting for all branches for **one** order.
6. Results are printed in input order because the `futures` list is iterated; that is not a completion-order guarantee.

**Practical limitations:** the example does not route errors to `REJECT` but instead represents invalid data as an exceptionally completed future. For pipelines ingesting from multiple sources, build a `ValidationResult` or error channel so valid orders continue processing. `orTimeout` bounds waiting on the barrier, yet does not guarantee cancelling running I/O tasks. `CompletableFuture` does not provide backpressure by itself; do not spawn unbounded tasks if the source emits continuously.

## 8. Java 17 Example: Splitting Tokens Across Outputs with Reactive Streams

For long-lived event streams, we can build a `Flow.Subscriber<Order>` node that receives from an input publisher and sends each token to one of three output `SubmissionPublisher<Order>` instances.

The example performs **exclusive routing**: each input goes to `review`, `fast`, or `standard`. For observation, each output has its own subscriber. Each subscriber requests one element at a time; the router requests another upstream token only after submitting the current token to the target publisher.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class ConditionalStreamRouting {
    record Order(
        String id, long amountMinor, String channel, boolean suspicious
    ) {}

    static final class Router implements Flow.Subscriber<Order>,
            AutoCloseable {
        final SubmissionPublisher<Order> review =
            new SubmissionPublisher<>();
        final SubmissionPublisher<Order> fast =
            new SubmissionPublisher<>();
        final SubmissionPublisher<Order> standard =
            new SubmissionPublisher<>();

        private Flow.Subscription upstream;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            upstream = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Order order) {
            try {
                if (order.id() == null || order.id().isBlank()
                        || order.amountMinor() < 0
                        || (!"web".equals(order.channel())
                            && !"mobile".equals(order.channel()))) {
                    throw new IllegalArgumentException("Invalid order");
                }
                if (order.suspicious() || order.amountMinor() >= 1_000_000) {
                    review.submit(order);
                } else if ("mobile".equals(order.channel())
                        && order.amountMinor() < 100_000) {
                    fast.submit(order);
                } else {
                    standard.submit(order);
                }
                upstream.request(1);
            } catch (RuntimeException failure) {
                upstream.cancel();
                onError(failure);
            }
        }

        @Override
        public void onError(Throwable failure) {
            review.closeExceptionally(failure);
            fast.closeExceptionally(failure);
            standard.closeExceptionally(failure);
        }

        @Override
        public void onComplete() {
            close();
        }

        @Override
        public void close() {
            review.close();
            fast.close();
            standard.close();
        }
    }

    static Flow.Subscriber<Order> printTo(
            String route, CountDownLatch finished) {
        return new Flow.Subscriber<>() {
            private Flow.Subscription subscription;

            @Override
            public void onSubscribe(Flow.Subscription s) {
                subscription = s;
                s.request(1);
            }

            @Override
            public void onNext(Order order) {
                System.out.println(route + ": " + order.id());
                subscription.request(1);
            }

            @Override
            public void onError(Throwable failure) {
                failure.printStackTrace();
                finished.countDown();
            }

            @Override
            public void onComplete() {
                finished.countDown();
            }
        };
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(3);

        try (SubmissionPublisher<Order> source =
                    new SubmissionPublisher<>();
             Router router = new Router()) {

            router.review.subscribe(printTo("REVIEW", finished));
            router.fast.subscribe(printTo("FAST", finished));
            router.standard.subscribe(printTo("STANDARD", finished));
            source.subscribe(router);

            source.submit(new Order("A42", 2_000_000, "mobile", false));
            source.submit(new Order("B51", 50_000, "mobile", false));
            source.submit(new Order("C63", 200_000, "web", false));
            source.submit(new Order("D77", 20_000, "web", true));
            source.close();

            if (!finished.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Stream did not complete");
            }
        }
    }
}
```

The output contains four lines with the expected routes:

```text
REVIEW: A42
FAST: B51
STANDARD: C63
REVIEW: D77
```

**Print order across branches is not guaranteed** because different subscribers run asynchronously. Within one subscription, the `Flow` protocol requires serialized signals, but it provides no global ordering across multiple publishers.

### 8.1. What the Example Guarantees and Does Not Guarantee

- Router selects **one of three outputs** for every valid order.
- `request(1)` illustrates input-side demand; `submit` may **block** when an output publisher's buffer fills up.
- The example lacks an isolation branch for invalid events. A negative amount causes the router to close all outputs with an error signal. For pipelines that must continue after one invalid record, use a dedicated error output.
- `SubmissionPublisher` has bounded buffering and scheduling overhead; the code illustrates in-process routing logic, **not** a system with durable transactions/acks.
- `submit` only indicates the token was accepted into the publisher's emission mechanism, **not** that the consumer has successfully persisted to a DB. When business guarantees are required, design explicit acks/commits.
- In production systems, consider releasing resources on subscription cancellation, closing the router when upstream completes, and handling changing subscriber counts.

### 8.2. Should the Error Branch Be a Data Event or a Terminal Error?

Two concepts must be separated:

- **Per-record error:** missing field, invalid value, schema mismatch. It can become a `RejectedOrder` message on an error channel so the stream continues.
- **Stream/subscription failure:** the source cannot continue or a component is broken. In Reactive Streams, `onError` is a terminal signal.

If you want to receive 10,000 events and isolate just 3 bad ones, do not invoke `onError` on every corrupted record. Route bad events as error data carrying `eventId`, rejection reason, and diagnostic trace.

## 9. Backpressure When Branches Have Different Speeds

Conditional branching creates multiple processing paths with different loads. For example, in one second:

- Source emits 1,000 orders.
- 100 orders go to `review`, 300 to `fast`, and 600 to `standard`.
- The `review` branch can process only 40 orders/second.

At steady rates with no throttling, the `review` branch backlog grows by roughly:

\[
(100 - 40)\times60 = 3{,}600\text{ orders/minute}
\]

Spare capacity on the other branches does not automatically help `review` drain the 3,600 queued orders.

```mermaid
flowchart LR
    I["Shared Source"] --> R{"Router"}
    R -->|"10% input"| Q1["Review queue: growing backlog"]
    R -->|"30% input"| Q2["Fast queue"]
    R -->|"60% input"| Q3["Standard queue"]
    Q1 --> A["Review consumer: slow"]
    Q2 --> B["Fast consumer"]
    Q3 --> C["Standard consumer"]
    Q1 -.->|"Full / low demand signal"| R
```

### 9.1. Does Backpressure Spill Over to Other Branches?

**It depends on the design:**

- If the router uses **a single input stream, a single processing thread, and `submit` blocks when the review queue is full**, later tokens destined for `fast` can also be delayed even though the fast queue has room. This is head-of-line blocking.
- If the router uses independent queues and separate workers, branches can progress more independently; yet the router must still specify behavior when one target queue fills up.
- If the router **drops** some tokens when the review queue is full, a permitting business policy and metrics tracking are required.
- If the source experiences backpressure over a shared channel, a full review branch can slow down the entire pipeline.

### 9.2. Operational Options

| Policy | Benefit | Trade-off |
| --- | --- | --- |
| Block upstream when a target branch is full | No silent data loss | Can slow all branches sharing the router |
| Bounded per-branch buffer | Absorbs short bursts | Must handle full-buffer case; monitor memory |
| Durable broker/queue for slow branch | Decouples producer from consumer | Adds ops, retries, storage, and acks |
| Cap active tasks per branch | Protects downstream | Increases wait latency under high load |
| Intentional drop/coalesce | Reduces backlog | Valid only when business rules tolerate dropped events |
| Scale hot-branch consumers | Increases processing capacity | Bounded by CPU/I/O, ordering, and partitions |

For orders, payments, or mandatory audit events, never arbitrarily apply `drop` just to boost throughput. For dashboard metrics where dropping intermediate updates is acceptable, that option may fit if explicitly published in the contract.

### 9.3. Preserving Order After Branching

Suppose order A42 goes to `review` (slow) and B51 goes to `fast` (fast). If results are later `merge`d in completion order, B51 may appear before A42 even though A42 arrived first.

Distinguish guarantee levels:

- Ordering **within a single subscription or partition**.
- Ordering of **events sharing the same key**, if routed consistently.
- **Global ordering after merge:** generally not preserved naturally when branches run concurrently.

If downstream strictly requires global ordering, the system needs sequence numbers and a resequencing mechanism, trading off buffering, latency, and stall risk when one result arrives late.

## 10. Stateful Predicates or Predicates Calling External Services

Simple conditions like `amountMinor >= threshold` compute quickly without side effects. Sometimes, however, routing needs to:

- Read customer status from a database.
- Call a fraud-detection service.
- Check daily transaction limits.
- Read routing configs by region or time window.
- Branch based on windowed or accumulated state.

Then the routing decision itself becomes an **asynchronous task** or a **stateful operator**. Additional requirements:

1. **Deadline/timeout:** how long to wait for the classification service?
2. **Fallback when dependency fails:** route to `REVIEW`, fail, or retry? Never default to `APPROVE` when risk assessment is missing.
3. **Rule version:** should reprocessed events use the historical rule version or the current rule?
4. **Consistency:** do two events with the same `customerId` observe state in the required order?
5. **In-flight limit:** if every event triggers an HTTP request, how many concurrent requests are safe?

Limit-based routing example:

```text
Order(A42) -> FetchCustomerLimit(A42)
           -> EvaluateRule(Order, Limit)
           -> Route(FAST / REVIEW / REJECT)
```

Do not use `thenApply` for a function returning `CompletableFuture<Route>` if you want to avoid nested futures; use `thenCompose` to chain asynchronous steps.

## 11. Correctness Under Retries and Distributed Processing

In distributed systems, an event may be redelivered after a worker crash or lost ack. Even if the router picks the right branch, the system can still emit duplicates without proper controls.

Example:

```text
Receive evt-1001
  -> route = MANUAL_REVIEW
  -> successfully sent to review queue
  -> worker crashes before acking input
  -> broker redelivers evt-1001
  -> router may send it a second time to review queue
```

Common safeguards:

- **Idempotency key:** use a stable `eventId` to identify duplicate events.
- **Decision record:** persist `route`, `ruleVersion`, and decision timestamp if consistent replay is needed.
- **Transactional outbox:** combine state storage and outgoing records when suitable transactions are available.
- **Ack at the right boundary:** acknowledge input only after processing/durable output meets target guarantees.
- **Dead-letter/quarantine:** isolate unprocessable events to avoid infinite retries on permanent failures.
- **Replay monitoring:** track processing attempts, redeliveries, and deduplicated outputs.

### 11.1. Rule Changes Between Two Deliveries

Suppose at 10:00 the rule sends `amountMinor >= 1_000_000` to `REVIEW`. At 10:05 the threshold changes to `500_000`; an event with value `800_000` is redelivered.

If the router re-evaluates against the active rule, the same `eventId` can switch **from `STANDARD` to `REVIEW`**. That may or may not be desirable depending on business rules. When stable decisions are required, version rules and/or store the chosen decision; when re-evaluation is desired, accept and manage branch-switching behavior.

### 11.2. Exactly-Once Is Not the Default

Drawing an arrow from router to review in a graph does not guarantee "delivered exactly once" over a network. Exactly-once should only be claimed within the scope proven by the corresponding protocol, state, checkpoint, transaction, and sink. In many situations, **at-least-once + idempotent handling** is a more practical and verifiable choice.

## 12. Observing and Verifying Branching Invariants

To verify a router is working properly, monitor:

- Total inputs received, total valid inputs, total rejected inputs.
- Event counts per `route`, `ruleVersion`, and event type; avoid using `orderId` as a metric label due to high cardinality.
- Predicate error or timeout counts, and unmatched event counts.
- Queue depth and wait time per branch.
- Input/output rates, in-flight event counts, and latency per branch.
- Dropped, retried, deduplicated, and dead-lettered event counts.
- Time from input receipt to committed output per branch, if required by SLOs.

### 12.1. Measurement Invariants

For **exclusive routing**, in a closed event window with no in-flight events, we expect:

```text
total_valid_inputs
    == routed_review
     + routed_fast
     + routed_standard
```

If there is a rejection path:

```text
total_unique_inputs
    == unique_valid_routed
     + unique_rejected
```

However, note whether counters sit **before or after** acks, retries, buffers, and drops, and exclude in-flight events. In a truly asynchronous system, comparing counters at a single instant may show temporary discrepancies due to pending events.

### 12.2. Decision Tracing

Emit a structured event log:

```json
{
  "eventId": "evt-1001",
  "orderId": "A42",
  "route": "MANUAL_REVIEW",
  "ruleVersion": "2026-12-01",
  "reasonCode": "AMOUNT_GE_THRESHOLD",
  "attempt": 1
}
```

A concise reason code answers "Why did this order go to review?" without logging full sensitive payloads.

## 13. Testing Conditional Routing

### 13.1. Testing the Rule Table

Use boundary values and overlapping conditions:

| ID | `amountMinor` | `channel` | `suspicious` | Expected Outcome |
| --- | ---: | --- | --- | --- |
| A | 0 | mobile | false | `FAST_LANE` |
| B | 99,999 | mobile | false | `FAST_LANE` |
| C | 100,000 | mobile | false | `STANDARD` |
| D | 999,999 | web | false | `STANDARD` |
| E | 1,000,000 | web | false | `MANUAL_REVIEW` |
| F | 1,500,000 | mobile | true | `MANUAL_REVIEW` |
| G | 20,000 | web | true | `MANUAL_REVIEW` |
| H | -1 | web | false | `REJECT` / validation error |
| I | 50,000 | unknown | false | `REJECT` / validation error |

Value 0 in case A is valid under the illustrative rule `amountMinor >= 0`; a real application may have specific rules for zero-amount orders.

### 13.2. Testing Exclusivity and Exhaustiveness

For every valid event:

1. Call `classify`.
2. Assert the result belongs to the defined set of routes.
3. Call dispatch and verify **only one** output is emitted.
4. If using multicast, verify the exact set of outputs matches the rules, including when no output matches.
5. Ensure rejected inputs never fall into `STANDARD`.

Property-based testing over the input domain can uncover missing or unintentionally overlapping cases.

### 13.3. Testing in a Running Pipeline

| Scenario | What to Verify |
| --- | --- |
| Review branch slow, fast branch idle | Does backpressure cause head-of-line blocking? Is there an accepted policy? |
| Multiple branches complete out of order | Does merge preserve order within the required scope? |
| Branch receives event then crashes | Is the event redelivered and processed idempotently? |
| Rule changes while events remain in queue | Which rule version do queued events use? |
| Classification service connection lost | Do timeout/retry/fallback behave safely? |
| Input missing required field | Goes to error channel, not silently defaulted |
| Stream contains one malformed event | Does the whole stream halt or is only that event isolated? |
| Source completes | Does router close or release outputs at the right time? |

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using two `if`s when exclusive route is needed | One event goes to two branches when both conditions match | Use `if/else if/else`, route enum, or decision table |
| No fallback | Valid event goes nowhere, hard to trace | Define `STANDARD` or `UNMATCHED` clearly |
| Using fallback to mask invalid events | Corrupted data enters business processing | Validate first, then route |
| Ignoring threshold boundaries | Wrong route at `threshold-1` or `threshold` | Write boundary tests |
| Treating route outputs as a join input | Waits forever on unactivated branches | Merge independent outputs per routing type |
| Key-routing with unstable hash | Breaks partitioning and per-key order | Fix partitioning strategy or plan migration |
| Unbounded queue for slow branch | Rising RAM and latency | Bounded buffers, backpressure, in-flight caps |
| Assuming `request(1)` equals commit | Events may be lost/duplicated on crash | Design explicit acks and durable processing |
| Rule calls API without timeout | Events stall inside router | Deadlines, bounded retries, fallbacks |
| Changing rules without versioning | Replay can switch branches | Version rules and persist decisions as needed |
| Using mutable data in multicast | One branch mutates data read by another | Immutable payloads/snapshots |
| Equating raw output count to input count under retries | Reports spurious shortage or excess | Reconcile by unique key or attempt |

## 15. Practice Exercises

**Exercise 1 — Exclusive or multicast?**

An event must email the customer if `notifyCustomer=true` and write an audit log if `requiresAudit=true`. When both conditions are true, should exclusive routing be used?

*Hint:* No, if both actions are required. This is conditional multicast; define how each branch independently receives input and handles its own errors.

**Exercise 2 — Condition order**

Rules assign `FAST` when `channel=mobile`, then `REVIEW` when `amountMinor >= 1_000_000`. Which branch does a mobile order of 2,000,000 take under `if/else if`? What should be changed if large orders must always go through review?

*Hint:* It takes `FAST` because the first condition is true. Place `REVIEW` first, or use a decision table and define explicit priorities.

**Exercise 3 — Merge problem**

A valid event enters only one of three branches `A`, `B`, `C`. After each branch finishes processing, all results should enter one shared stream. Should you use `merge` or `zip`?

*Hint:* Use `merge` or an equivalent stream-union operation. `zip` waits for an element from every source to pair up and will stall because unselected branches emit no corresponding result.

**Exercise 4 — Calculating backlog**

10% of 1,500 events/second enter the review branch; the review consumer processes 90 events/second. At constant rates with no throttling, how much does the backlog grow after 30 seconds?

*Hint:* Input to review is `150 events/s`. Backlog grows by `(150-90)×30 = 1,800` events.

**Exercise 5 — `CompletableFuture`**

Suppose `classifyAsync(Order)` returns `CompletableFuture<Route>`, and `processByRoute(Route)` returns `CompletableFuture<Result>`. Write how to chain them without creating a nested future.

```java
CompletableFuture<Result> result =
    classifyAsync(order).thenCompose(this::processByRoute);
```

*Explanation:* `thenCompose` chains the dependency from the classification result to the selected branch's asynchronous task.

**Exercise 6 — Distributed systems and redelivery**

An event is successfully sent to `REVIEW`, but the router crashes before acking input. When the event is redelivered, what can happen and how should downstream be protected?

*Hint:* The event may be sent twice; use `eventId`/idempotency keys, appropriate deduplication, persist route/ruleVersion if decisions must remain stable, and use platform-supported acks/transactions.

**Exercise 7 — Practical model design**

A sensor system has three event types: `NORMAL`, `WARNING`, and `CRITICAL`. All events go to storage, `WARNING` and `CRITICAL` go to the dashboard, and `CRITICAL` alone triggers alerts. Design the outputs and state whether to use exclusive routing or multicast.

*Hint:* Use **conditional multicast**: all events to `storage`; `WARNING`/`CRITICAL` to `dashboard`; `CRITICAL` to `alert`. Alternatively, exclusive-route by severity first and broadcast within each branch. Specify separate backpressure handling if alerting is slow.

## Conclusion

**Conditional routing** is a transformation that uses predicates or rule tables to decide where each event flows in a dataflow graph. Executing it properly requires distinguishing **exclusive routing, conditional multicast, filtering, and partitioning**, deciding whether conditions have priority, building safe default or error branches, and defining how branches recombine later.

With `CompletableFuture`, a classification step selects the next asynchronous task; with Reactive Streams, an actor receives tokens and forwards them to output publishers per contract. When sources are continuous or systems are distributed, routing conditions are only part of the problem: **buffer bounds, backpressure, ordering, acknowledgements, retries, rule versioning, and observability** are what keep pipelines running reliably.
