# Immutable Data and Controlling Side Effects Between Nodes

## Learning Objectives

After this lesson, learners can:

- Explain the role of immutable data passed between nodes in a dataflow graph.
- Distinguish shallow immutability, deep immutability, immutable views, and defensive copies in Java.
- Use records, immutable collections, and appropriate data types to model messages between nodes.
- Design pure transformations so multiple branches can safely read a shared value without contention.
- Manage operator state via ownership, thread confinement, or explicit state transitions.
- Understand safe publication and the risks of sharing mutable objects across CompletableFuture or Reactive Streams.
- Place database, HTTP, payment, and event publication operations at effect boundaries with clear contracts.
- Control retries, idempotency, ordering, concurrency, and cancellation of side effects.
- Test immutability, determinism, and effect behavior under failure conditions.
- Implement a Java 17 pipeline using immutable records and CompletableFuture.

In **Dataflow Programming**, data flows from sources through multiple operators to sinks. Operators may run on different threads or workers; a single value may be read concurrently by multiple branches. If an upstream node emits a mutable object and continues modifying it, downstream nodes can observe data changing mid-processing. Results then depend on scheduling, producing hard-to-reproduce race conditions.

Java provides records, final fields, immutable collections, and concurrency libraries to help design safe messages. However, a record does not automatically make every object inside it immutable. An unmodifiable collection is not necessarily an independent copy. Graph designers must control data ownership, how data crosses threads, and where side effects execute.

This lesson focuses on two principles: **passing immutable values between nodes**, and **placing side effects at controllable boundaries**. Combining these two principles makes pure transformations easy to parallelize, retry, and test; I/O operations are concentrated at nodes with explicit timeouts, idempotency, and error contracts.

## 1. Why Does Immutable Data Matter in Dataflow?

Consider an order-processing pipeline:

```mermaid
flowchart LR
    SRC["Order source"] --> NORMAL["Normalize"]
    NORMAL --> PRICE["Calculate price"]
    NORMAL --> RISK["Risk analysis"]
    NORMAL --> EXPORT["Export details"]
    PRICE --> PAY["Payment boundary"]
    RISK --> DECIDE["Decision"]
    PAY --> SINK["Result sink"]
    DECIDE --> SINK
```

After Normalize, three branches concurrently read the same order. If the order and its line-item list are mutable, the Export branch might modify product names while the Price branch is calculating totals. The same input event could then produce different outcomes depending on thread ordering.

If messages are immutable:

- Branches can read concurrently without needing locks just to protect input data.
- Retrying a pure transformation on the same message produces the same result.
- Logs, traces, and replays are easy to correlate because values do not change after emission.
- The same object reference can be shared instead of copying the entire payload across every edge.
- Ownership between producer and consumer is clearer.

### 1.1. Immutable Messages

An immutable message does not change after creation. Business changes produce a new message, which may link back to the prior message via an ID or version.

Example:

```java
record OrderLine(String sku, int quantity, long unitPriceCents) {}

record OrderPlaced(String orderId, String customerId, long version) {}

record OrderPriced(
    String orderId,
    long subtotalCents,
    long taxCents,
    long totalCents,
    long version
) {}
```

Each step produces a new value:

```text
OrderPlaced
    -> OrderValidated
    -> OrderPriced
    -> PaymentAuthorized
```

There is no need to mutate OrderPlaced to turn it into OrderPriced. Each type represents a distinct event or result with its own meaning, helping both the compiler and readers recognize the data's state.

### 1.2. Immutability Does Not Mean Statelessness

An operator can hold state such as transaction totals per account or event counts within a window. What matters is that state has clear ownership and is not shared arbitrarily.

Two common approaches:

- The operator maintains internal mutable state, but only a single execution context is allowed to access it (thread confinement).
- Each update creates a new state and emits the new state/result (functional state transition).

Data traversing graph edges should still be immutable, even when an operator uses internal mutable structures for performance optimization.

## 2. Shallow Immutability vs. Deep Immutability in Java

### 2.1. final Only Fixes the Reference

A final field prevents reassigning the reference after the constructor completes, but the referenced object itself may still be mutable:

```java
final class Order {
    private final List<String> items;

    Order(List<String> items) {
        this.items = items;
    }

    List<String> items() {
        return items;
    }
}
```

The caller can still modify the original list or modify the list through the getter. The final field does not protect the contents of the list.

### 2.2. Defensive Copy on Data Receipt

A straightforward approach is creating an immutable copy upon receiving a collection:

```java
import java.util.List;
import java.util.Objects;

record Order(String id, List<String> items) {
    Order {
        Objects.requireNonNull(id);
        items = List.copyOf(items);
    }
}
```

List.copyOf creates a collection that cannot be modified via the collection API and detaches the collection structure from the list passed by the caller. If the caller adds or removes elements from the original list, the list structure inside Order does not change.

List.copyOf is a shallow copy. If elements are mutable objects, those elements can still be mutated through another reference. For deep immutability, elements must also be immutable or copied/converted into immutable types.

### 2.3. An Immutable View Is Not a Snapshot

Collections.unmodifiableList(list) creates a view that prevents receivers from calling add/remove, yet the view still reflects modifications to the underlying list:

```java
var mutable = new java.util.ArrayList<String>();
mutable.add("A");
var view = java.util.Collections.unmodifiableList(mutable);

mutable.add("B");
System.out.println(view); // [A, B]
```

In contrast:

```java
var snapshot = List.copyOf(mutable);
mutable.add("C");
System.out.println(snapshot); // [A, B]
```

Use an immutable view when exposing read access over a collection controlled by a single owner and it is acceptable for the view to reflect updates. Use a copy when a stable snapshot is needed to pass through a graph.

### 2.4. Useful Java Types

| Type | Characteristics | Notes |
| --- | --- | --- |
| Record | Final components, auto-generated accessors | Does not deep-freeze nested objects |
| String | Immutable | Suitable for IDs and text |
| BigDecimal | Immutable | Suitable for money and decimal numbers |
| Instant, LocalDate | Immutable | Suitable for timestamps/dates |
| List.of / List.copyOf | Unmodifiable collection | Elements must still be immutable |
| Map.of / Map.copyOf | Unmodifiable map | Values inside can be mutable |
| Enum | Constants | Suitable for finite states |
| UUID | Immutable | Used as identifiers |

Avoid using Date, arrays, or mutable collections as public components without defensive copying in both constructors and accessors.

### 2.5. Arrays Require Two-Way Copying

Arrays are always mutable. If you must hold an array, copy on receipt and on return:

```java
final class Payload {
    private final byte[] bytes;

    Payload(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }
}
```

For large payloads, continuous copying can cost CPU and memory. Another option is using an immutable byte buffer abstraction or ownership transfer: the producer transfers ownership and guarantees not to mutate after publishing. The ownership contract must be respected by all callers.

## 3. Records as Messages Between Nodes

Records are a concise choice for modeling messages/value objects in Java 17. Compact constructors allow validation and defensive copying:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record LineItem(
    String sku,
    int quantity,
    BigDecimal unitPrice
) {
    LineItem {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(unitPrice);
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice cannot be negative");
        }
    }
}

record OrderInput(
    String orderId,
    String customerId,
    List<LineItem> lines
) {
    OrderInput {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("order must contain a line");
        }
    }
}
```

LineItem is also a record and BigDecimal is immutable, so List.copyOf combined with these elements creates a structure that can be safely shared within the scope of this example.

### 3.1. Validate at the Construction Boundary

A message should be in a valid state as soon as it is created. If a message can exist with missing fields or negative quantities, every downstream node must re-check it and the graph can easily end up with inconsistent handling.

Constructor validation fits simple structural invariants. Business rules that depend on external data or current snapshots should be performed in a dedicated validation node.

### 3.2. Distinguishing Command, Event, and Result

- **Command:** requests the system to perform something, e.g., AuthorizePayment.
- **Event:** something that has occurred, e.g., PaymentAuthorized.
- **Result:** the outcome of a calculation or call, e.g., OrderTotal.

Using distinct types prevents the graph from passing around a generic object with many optional fields and ambiguous state.

### 3.3. Version and Correlation ID

Messages in a pipeline should carry necessary IDs and versions:

- Event ID for deduplication.
- Aggregate/entity ID for key-based partitioning.
- Version to detect stale updates or stale results.
- Correlation ID to link traces across multiple nodes.
- Source offset/partition if replay is required.

This metadata should be immutable fields on the message, not stored in ThreadLocal under the assumption that all nodes always run on the same thread.

## 4. Pure Operators and Creating New Values

A pure operator takes a message and returns a new message without modifying the input:

```java
static OrderPriced price(OrderInput order, BigDecimal taxRate) {
    BigDecimal subtotal = order.lines().stream()
        .map(line -> line.unitPrice()
            .multiply(BigDecimal.valueOf(line.quantity())))
        .reduce(BigDecimal.ZERO, BigDecimal::add);

    BigDecimal tax = subtotal.multiply(taxRate)
        .setScale(2, java.math.RoundingMode.HALF_UP);

    return new OrderPriced(
        order.orderId(),
        subtotal,
        tax,
        subtotal.add(tax)
    );
}
```

The input order is not modified. Multiple consumers can read order concurrently, while the output OrderPriced is a new value.

### 4.1. Map and Filter Should Not Hide I/O

Map/filter operators are generally expected only to transform or select records:

```java
orders.stream()
    .filter(order -> order.lines().size() > 0)
    .map(order -> price(order, taxRate));
```

If a predicate makes an HTTP call or map writes to a database, every recomputation of the graph can trigger side effects. Separating reads/writes into dedicated nodes helps both the runtime and operators understand where latency, retries, and failures live.

### 4.2. Creating Updated Copies Instead of Mutating Messages

If a field needs to change, create a new record:

```java
record CustomerProfile(String customerId, String tier) {}
record EnrichedOrder(OrderInput order, CustomerProfile customer) {}

static EnrichedOrder enrich(
    OrderInput order,
    CustomerProfile customer
) {
    return new EnrichedOrder(order, customer);
}
```

Do not attach the customer directly onto OrderInput via a setter. Creating a new type explicitly shows that the enrichment stage has completed.

### 4.3. Do Not Overuse Full-Graph Copying

Immutability does not require copying every object on every edge. If an object and all its nested objects are already immutable, multiple nodes can safely share the same reference. Copying is only necessary when converting mutable data into a snapshot or across ownership boundaries.

Optimize based on:

- Payload size.
- Number of consumers.
- Cost of copying/serialization.
- Object lifetime.
- Whether persistent data structures or immutable buffers can be used.

## 5. Managing Operator State

A stateful operator must update state when receiving a record. An explicit state transition can be used:

\[
(state_{n+1}, output_n)=f(state_n,input_n)
\]

Example:

```java
record AccountState(long balanceCents, long version) {}
record Deposit(String accountId, long amountCents) {}
record Transition(AccountState state, long newBalanceCents) {}

static Transition applyDeposit(AccountState current, Deposit deposit) {
    long nextBalance = Math.addExact(
        current.balanceCents(),
        deposit.amountCents()
    );
    AccountState next = new AccountState(nextBalance, current.version() + 1);
    return new Transition(next, nextBalance);
}
```

The function takes the old state and the input, and returns the new state. It does not mutate the old AccountState. This makes testing, replaying, and comparing states straightforward.

### 5.1. Thread Confinement

In some runtimes, each keyed partition or subtask has a single execution thread that owns the state. Internal mutable maps may be used if only the owner thread accesses them and the runtime guarantees no concurrent callbacks on the same state.

The thread confinement contract must be explicit:

- Who owns the state?
- Which callbacks are allowed to read/write?
- Can the operator be invoked concurrently from multiple threads?
- During rescaling/checkpointing, at what point is state snapshotted?
- Is state shared via static fields or singletons?

If confinement cannot be proven, use synchronized structures or an explicit state transition design.

### 5.2. Concurrent Collections Do Not Solve Every Race

ConcurrentHashMap protects individual map operations, but does not make a multi-step business sequence atomic:

```java
if (!processed.containsKey(eventId)) {
    chargeAccount(accountId, amount);
    processed.put(eventId, true);
}
```

Two threads can both pass containsKey and both charge the account. An atomic operation with appropriate semantics, a transaction, a unique constraint, or idempotency at the target system is required.

### 5.3. State Checkpoints and Immutable Snapshots

When checkpointing state, the runtime needs a snapshot that is not mutated while being written. Options include:

- Pausing the operator during the snapshot interval.
- Using copy-on-write or snapshot-capable structures.
- Using immutable state values and swapping references on update.
- Using a backend with snapshot consistency.

Simply calling Map.copyOf on a map currently being modified by another thread does not automatically create a consistent snapshot without proper synchronization/ownership.

## 6. Safe Publication and the Java Memory Model

An object may be immutable yet still need to be published properly. The Java Memory Model defines happens-before relationships so one thread sees data initialized by another thread.

Mechanisms such as:

- Properly assigning objects to final fields inside constructors.
- Submitting tasks via ExecutorService.
- Completing a CompletableFuture and retrieving results via Future/CompletionStage.
- Using volatile, synchronized, or appropriate concurrent collections.

establish safe handoff paths across threads according to Java's guarantees.

### 6.1. Do Not Mutate After Publishing

Dangerous example:

```java
var values = new java.util.ArrayList<Integer>();
values.add(1);
publisher.submit(values);
values.add(2); // Consumer may observe this modification
```

The consumer may read the list before or after element 2 is added, depending on scheduling. Copy via List.copyOf before publishing, or transfer ownership and refrain from further mutation.

### 6.2. CompletableFuture Does Not Make Mutable Objects Immutable

CompletableFuture passes results between asynchronous steps. It does not prevent another caller from mutating the object:

```java
var list = new java.util.ArrayList<String>();
var future = CompletableFuture.completedFuture(list);
list.add("changed");
```

The future is completed, yet the object inside remains mutable. Complete futures with immutable messages or snapshots with clear ownership.

### 6.3. Avoid Shared Mutable Accumulators

Do not use a shared ArrayList or HashMap across parallel callbacks without synchronization. Prefer:

- Giving each task its own accumulator and merging afterward.
- Partitioning state by key with confinement.
- Using immutable results for merging.
- Using concurrent data structures when operation semantics allow.

## 7. Controlling Side Effects at Boundaries

Pure operators should not call databases, payment providers, or message brokers directly. Place side effects in dedicated nodes to control:

- Input commands and output results.
- Timeouts/deadlines.
- Retryable, permanent, and unknown outcomes.
- Idempotency keys.
- Concurrency/rate limits.
- Transactions/commits.
- Telemetry and auditing.

```mermaid
flowchart TD
    SRC["Source adapter"] --> VALIDATE["Pure validation"]
    VALIDATE --> CALC["Pure calculation"]
    CALC --> COMMAND["Immutable command"]
    COMMAND --> EFFECT["Effect boundary"]
    EFFECT --> RESULT["Immutable effect result"]
    RESULT --> MAP["Pure result mapping"]
    MAP --> SINK["Output adapter"]
```

### 7.1. Immutable Commands

A command can be a record:

```java
record AuthorizePayment(
    String idempotencyKey,
    String orderId,
    java.math.BigDecimal amount
) {}
```

The command is constructed by the pure core. The effect adapter receives the command and calls the provider. Retries of the same business intent must reuse the same idempotency key.

### 7.2. Errors as Structured Data

Do not turn every error into null or a default value. Errors can be modeled as:

| Result type | Meaning | Common action |
| --- | --- | --- |
| Success | Effect completed | Emit result downstream |
| Retryable failure | Transient error, no final outcome yet | Retry with limit/backoff |
| Permanent failure | Invalid input or business rule violation | Route to error branch |
| Unknown outcome | Request may have already executed | Query/reconcile via idempotency key |

An HTTP write timeout does not prove the server never executed the request. If retrying, preserve a stable key or verify the outcome first.

### 7.3. Outbox and Idempotent Consumers

If you update a database and then publish an event, those two separate operations can diverge on a crash. A transactional outbox records business state and event intent within the same database transaction. A publisher emits the event after commit; consumers deduplicate using the event ID.

Messages flowing between nodes should carry an immutable event ID. Consumers store processed IDs alongside business updates in one transaction so redelivered events do not repeat side effects.

### 7.4. Cancellation Does Not Roll Back Effects

Cancelling a CompletableFuture or subscription does not guarantee that an HTTP server, database, or payment provider stops a request it already received. Workflows should persist correlation/idempotency keys, distinguish cancellation before versus after sending a request, and provide reconciliation or compensation when outcomes are unknown.

## 8. CompletableFuture: Passing Immutable Values Between Steps

CompletableFuture fits modeling asynchronous computation chains or branches. Use an appropriate executor for each kind of work:

- CPU-bound transformations use an executor sized close to CPU capacity.
- Blocking I/O uses a separate bounded executor.
- Do not submit blocking database/HTTP calls to the common ForkJoinPool by default.

### 8.1. thenApply and thenCompose

- thenApply transforms a value synchronously inside the continuation.
- thenCompose chains a step returning another CompletionStage, avoiding nested CompletionStages.
- thenCombine merges the results of two independent stages.
- allOf waits for multiple futures to complete without automatically collecting typed results.

For example, two independent read branches can run concurrently and then combine into an immutable record:

```java
record Enrichment(String customerTier, int riskScore) {}

CompletableFuture<Enrichment> combined =
    customerFuture.thenCombine(
        riskFuture,
        (customer, risk) -> new Enrichment(customer.tier(), risk.score())
    );
```

Both customer and risk objects must be immutable or converted to snapshots before combining.

### 8.2. Executors and Backpressure

CompletableFuture does not provide backpressure for an unbounded stream. If a source creates futures faster than I/O completes, pending tasks accumulate and consume memory.

Limit:

- Number of in-flight requests.
- Queue size.
- Connection count.
- Source emission rate.
- Maximum wait time.

Use semaphores, bounded ThreadPoolExecutors, or a stream API supporting demand/backpressure. Do not spawn a future for every record in an unbounded stream hoping the executor will self-balance.

## 9. Reactive Streams and Immutable Messages

Reactive Streams standardizes Publisher, Subscriber, Subscription, and demand. Java includes the Flow API since Java 9; libraries like Reactor or RxJava provide rich operator composition.

When a publisher emits a message:

- Subscribers must not mutate received messages.
- Publishers must not mutate an object after calling onNext.
- Multiple subscribers may receive references to the same object; immutable messages enable safe sharing.
- Backpressure controls how many elements a subscriber is ready to receive, but does not make mutable objects thread-safe.

### 9.1. Side Effects in Stream Operators

Map/filter operators should focus on transformations. Calling APIs inside map can cause call counts to vary on retry/resubscribe or operator replay.

Place effects in flatMap/concatMap or equivalent adapters depending on required semantics:

- flatMap typically allows multiple concurrent effects.
- concatMap preserves ordering by processing inner publishers sequentially.
- Concurrency-bounded operators balance throughput and quotas.

Exact names and semantics depend on the library. Always check retry, cancellation, and ordering behavior of the operators used.

### 9.2. Backpressure Is Not Retry

Backpressure regulates producer speed according to consumer demand. Retry re-executes a failed operation according to policy. The two mechanisms solve different problems:

- Backpressure prevents queues from growing unbounded when downstream is slow.
- Retry recovers from transient failures, but can amplify load without backoff/jitter.

A retry storm can slow downstream further and create a backpressure feedback loop. Coordinate retry budgets with concurrency limits and deadlines.

## 10. Java 17: Immutable Messages and Effect Boundaries with CompletableFuture

The following example models an order-processing pipeline:

1. Receive an immutable OrderInput.
2. Compute subtotal, tax, and total via a pure transformation.
3. Build an immutable ChargeCommand.
4. Invoke PaymentPort at the effect boundary with an idempotency key.
5. Create an immutable OrderPaid event.
6. Publish the event via a deduplicating sink adapter.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ImmutableDataflowDemo {
    record LineItem(String sku, int quantity, BigDecimal unitPrice) {
        LineItem {
            Objects.requireNonNull(sku);
            Objects.requireNonNull(unitPrice);
            if (quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }
    }

    record OrderInput(String orderId, List<LineItem> lines) {
        OrderInput {
            Objects.requireNonNull(orderId);
            lines = List.copyOf(lines);
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("Order must not be empty");
            }
        }
    }

    record TaxPolicy(BigDecimal rate) {
        TaxPolicy {
            Objects.requireNonNull(rate);
            if (rate.signum() < 0 || rate.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException("Invalid tax rate");
            }
        }
    }

    record OrderSummary(
        String orderId,
        BigDecimal subtotal,
        BigDecimal tax,
        BigDecimal total
    ) {}

    record ChargeCommand(
        String idempotencyKey,
        String orderId,
        BigDecimal amount
    ) {}

    record PaymentResult(String paymentId, boolean approved) {}

    record OrderPaid(
        String eventId,
        String orderId,
        BigDecimal amount,
        String paymentId
    ) {}

    interface PaymentPort {
        PaymentResult authorize(ChargeCommand command);
    }

    interface OrderEventSink {
        void publish(OrderPaid event);
    }

    // Pure transformation: input is immutable and no external state is changed.
    static OrderSummary summarize(OrderInput order, TaxPolicy policy) {
        BigDecimal subtotal = order.lines().stream()
            .map(line -> line.unitPrice()
                .multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal tax = subtotal.multiply(policy.rate())
            .setScale(2, RoundingMode.HALF_UP);

        return new OrderSummary(
            order.orderId(),
            subtotal,
            tax,
            subtotal.add(tax)
        );
    }

    // Pure command construction. The key is stable for this business intent/version.
    static ChargeCommand toCommand(OrderSummary summary) {
        String key = "payment:" + summary.orderId() + ":v1";
        return new ChargeCommand(key, summary.orderId(), summary.total());
    }

    static CompletableFuture<OrderPaid> process(
        OrderInput order,
        TaxPolicy policy,
        PaymentPort payment,
        OrderEventSink eventSink,
        Executor cpuExecutor,
        Executor ioExecutor
    ) {
        return CompletableFuture
            .supplyAsync(() -> summarize(order, policy), cpuExecutor)
            .thenApply(ImmutableDataflowDemo::toCommand)
            .thenCompose(command ->
                CompletableFuture
                    .supplyAsync(() -> payment.authorize(command), ioExecutor)
                    .thenApply(result -> {
                        if (!result.approved()) {
                            throw new CompletionException(
                                new IllegalStateException("Payment declined")
                            );
                        }
                        String eventId = "order-paid:" + command.orderId() + ":v1";
                        return new OrderPaid(
                            eventId,
                            command.orderId(),
                            command.amount(),
                            result.paymentId()
                        );
                    })
            )
            .thenApplyAsync(event -> {
                eventSink.publish(event);
                return event;
            }, ioExecutor);
    }

    public static void main(String[] args) {
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(2);
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

        try {
            var mutableLines = new ArrayList<LineItem>();
            mutableLines.add(
                new LineItem("BOOK-01", 2, new BigDecimal("12.50"))
            );
            mutableLines.add(
                new LineItem("PEN-02", 1, new BigDecimal("2.50"))
            );

            // Constructor snapshots the list; later mutation of mutableLines is isolated.
            OrderInput order = new OrderInput("order-482", mutableLines);
            mutableLines.clear();

            TaxPolicy policy = new TaxPolicy(new BigDecimal("0.10"));
            Map<String, PaymentResult> payments = new ConcurrentHashMap<>();
            Set<String> publishedEventIds = ConcurrentHashMap.newKeySet();

            // Demo adapter: production must persist idempotency results durably.
            PaymentPort payment = command ->
                payments.computeIfAbsent(
                    command.idempotencyKey(),
                    key -> new PaymentResult("pay-" + key, true)
                );

            // Demo sink: production needs durable atomic deduplication/outbox semantics.
            OrderEventSink eventSink =
                event -> publishedEventIds.add(event.eventId());

            OrderPaid result = process(
                order,
                policy,
                payment,
                eventSink,
                cpuExecutor,
                ioExecutor
            ).join();

            System.out.println("Order = " + result.orderId());
            System.out.println("Amount = " + result.amount());
            System.out.println("Payment records = " + payments.size());
            System.out.println("Published events = " + publishedEventIds.size());
        } finally {
            cpuExecutor.shutdown();
            ioExecutor.shutdown();
        }
    }
}
```

Run with JDK 17 or later:

```bash
javac ImmutableDataflowDemo.java
java ImmutableDataflowDemo
```

Expected output:

```text
Order = order-482
Amount = 30.25
Payment records = 1
Published events = 1
```

In this example:

- OrderInput snapshots the list via List.copyOf.
- LineItem, TaxPolicy, OrderSummary, ChargeCommand, PaymentResult, and OrderPaid are immutable records; BigDecimal is also immutable.
- summarize and toCommand are pure transformations.
- PaymentPort and OrderEventSink are effect boundaries.
- CPU transformations and blocking I/O use separate executors.
- The payment key and event ID are stable for the business intent in this example.

**Limitations:** the map and set in main only simulate idempotency within a single JVM, and do not replace database transactions or durable provider idempotency. Event production should be recorded via a transactional outbox; the payment adapter must persist results by idempotency key and handle unknown outcomes. This example does not implement retries, timeouts, rate limits, or checkpoints.

## 11. Testing Immutable Data and Effect Boundaries

### 11.1. Testing Defensive Copies

Create a mutable collection, pass it into a message, then mutate the original collection. The message must preserve its snapshot structure.

### 11.2. Testing Deep Immutability

If a record contains nested objects, verify that nested objects cannot be mutated through external references either. List.copyOf does not protect mutable elements.

### 11.3. Testing Pure Transformations

Given the same input and policy, calling summarize repeatedly must yield equal results. Test rounding, overflow, boundary inputs, and invariants.

### 11.4. Testing Concurrency

Send the same immutable message to multiple workers and verify stable outputs. If there are stateful operators, test ownership/thread confinement and concurrent updates.

### 11.5. Testing Effects

- Re-invoke the same command with the same idempotency key.
- Simulate a timeout after the provider has already executed the request.
- Send duplicate events to the consumer.
- Fail the outbox publisher after publishing but before acknowledgement.
- Cancel the workflow after the effect has been dispatched.

Verify the number of observed side effects, final state, and query/reconciliation capability. Unit tests of the pure core cannot replace integration/failure-injection tests at boundaries.

## 12. Operational Observability

Useful metrics:

| Metric | Meaning |
| --- | --- |
| messages_in_total / messages_out_total | Record throughput across nodes |
| operator_processing_duration | Transformation processing time |
| effect_duration_seconds | Latency of API/database effects |
| effect_failures_total | Failure count by effect type |
| effect_retry_total | Retry count |
| effect_inflight | Number of in-flight requests |
| effect_queue_depth | Backlog before the effect boundary |
| backpressured_time_ratio | Time a node is blocked by downstream |
| idempotency_replays_total | Requests returning cached previous results |
| unknown_outcome_total | Operations with undetermined outcomes |
| duplicate_events_total | Duplicate events detected |
| allocation_bytes | Allocation/copy pressure |

These are suggested metric names; actual names depend on the runtime. Do not use order ID, customer ID, event ID, or idempotency key as high-cardinality metric labels. Use controlled tracing/logging to investigate individual requests.

### 12.1. Signals to Investigate

- Sharp increase in allocation after adding defensive copies: check payload sizes and consider sharing immutable values.
- High node latency with low pure CPU: inspect for hidden I/O or blocking calls.
- Retries rising alongside effect queue depth: check timeouts, downstream capacity, and backoff.
- Duplicate effects after restart: check idempotency keys, transactions, and checkpoint/offset coordination.
- Different results across replays: look for shared mutable state, hidden dependencies, clock/random usage, or non-deterministic ordering.

## 13. Common Design Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using a record with a mutable ArrayList component | Consumers can mutate shared data | Defensive copy and use immutable elements |
| Relying only on final references | Object contents can still change | Distinguish shallow vs. deep immutability |
| Treating an unmodifiable view as a snapshot | Changes to the underlying list still appear | Use List.copyOf when a snapshot is needed |
| Publishing an object then mutating it | Race between producer and consumer | Do not mutate after publish or transfer ownership |
| Sharing HashMap/ArrayList across callbacks | Data race or corruption | Thread confinement, immutable state, or synchronization |
| Assuming ConcurrentHashMap makes transactions atomic | Check-then-act sequences still race | Use atomic APIs, transactions, or unique constraints |
| Calling HTTP inside map/filter | Retries/replays may repeat API calls | Separate into an effect boundary |
| Using common pool for blocking I/O | CPU tasks suffer starvation | Dedicated I/O executor, bounded concurrency |
| Spawning unbounded futures | Pending tasks and memory grow | Limit in-flight count and queue size |
| Cancelling a future and assuming request rollback | External effect may still complete | Idempotency, query/reconciliation, or compensation |
| Copying every object on every edge | Increased allocation and GC | Share immutable objects, copy at ownership boundaries |
| Using mutable static accumulators | Results depend on scheduling | Per-subtask/key state or explicit transitions |

## 14. Workflow for Designing Safe Java Nodes

1. **Define messages:** create distinct records/types for inputs, commands, events, and results.
2. **Choose immutable components:** prefer String, BigDecimal, Instant, enums, and immutable value objects.
3. **Copy input collections:** use List.copyOf/Map.copyOf for snapshots; check if elements are mutable.
4. **Inspect arrays/nested objects:** copy or convert to immutable representations.
5. **Isolate pure operators:** validate, map, filter, calculation, and decision logic use only explicit inputs.
6. **Define ownership:** is the object shared, transferred, or single-thread internal?
7. **Manage state:** use thread confinement or versioned explicit state transitions.
8. **Ensure safe publication:** pass via executors/futures/queues with proper concurrency contracts.
9. **Place effect boundaries:** sources, repositories, HTTP, payments, database writes, and sinks.
10. **Design retry/idempotency:** stable keys, error taxonomy, timeouts, backoff, and unknown outcome handling.
11. **Bound concurrency:** dedicated executors, bounded queues, and backpressure.
12. **Test:** defensive copies, replays, races, duplicates, cancellation, and failure injection.
13. **Observe:** allocation, latency, queues, retries, duplicates, and backpressure per node.

## 15. Practice Exercises

### Exercise 1: Shallow or Deep Immutable?

A record holds a String orderId and a List<MutableLine>. Its constructor uses List.copyOf.

1. Can the list structure be modified via add/remove through the accessor?
2. Can MutableLine be modified via an external reference?
3. What must change to make the message deeply immutable?

### Exercise 2: Unmodifiable View or Snapshot?

An operator creates Collections.unmodifiableList from an ArrayList and emits it to two branches. The producer continues adding elements to the ArrayList.

1. Can the two branches see the new elements?
2. Which API should be used to emit a snapshot?
3. When is an immutable view still appropriate?

### Exercise 3: Pure Transformation

A map operator computes total amounts and makes an HTTP call to fetch exchange rates.

1. Which part is a pure transformation?
2. Which part is a read effect boundary?
3. If the map operator retries, what can happen?

### Exercise 4: Ownership and Concurrency

An ArrayList is passed into a CompletableFuture, and the producer keeps modifying the list.

1. Why doesn't CompletableFuture prevent the race?
2. How do you pass a snapshot into the future?
3. If the payload is very large, how can you avoid copying safely?

### Exercise 5: Stateful Operator

An operator updates balances by accountId using a HashMap shared across multiple threads.

1. Describe the risk when two records for the same account arrive concurrently.
2. Propose thread confinement or state transition.
3. Why might ConcurrentHashMap still be insufficient?

### Exercise 6: Retries and Side Effects

A payment provider has charged the card, but the response timed out. The workflow retries the command.

1. Which fields must the command carry to retry safely?
2. Why must the key remain identical across retries?
3. If the provider does not support idempotency, how should the unknown outcome be handled?

### Exercise 7: Reactive Streams

A publisher emits the same mutable record to three subscribers.

1. Why can the first subscriber mutating the record affect the other subscribers?
2. Does backpressure solve the mutation issue?
3. How should messages and effect operators be designed?

### Reference Answers

- **Exercise 1:** List.copyOf prevents structural changes via the returned list and detaches from the original list, but MutableLine can still be mutated. Convert elements into immutable records/value objects or deep-copy into an immutable representation.
- **Exercise 2:** Yes, an unmodifiable view reflects changes to the original list. Use List.copyOf to emit a snapshot. Views are appropriate when a single owner controls mutation and consumers only need read access to current data.
- **Exercise 3:** Computing totals from existing inputs is pure. Fetching exchange rates over HTTP is a read effect. Retries can call HTTP multiple times and receive different rates, making results non-deterministic; separate the lookup, attach the rate/version to the message, and then compute purely.
- **Exercise 4:** Futures pass references without freezing objects. Use List.copyOf before submitting. For large payloads, transfer ownership with a guarantee of no mutation, use immutable buffers, or use shared immutable storage.
- **Exercise 5:** Two threads can read the same balance and overwrite each other's result, causing lost updates. Partition by account with single-owner confinement, or use state transitions/atomic transactions. ConcurrentHashMap only protects map operations, not multi-step business read-modify-write sequences.
- **Exercise 6:** The command needs a stable idempotency key, order ID, amount, and correlation/reference. Reusing the key lets the provider return the prior result instead of charging again. If the provider lacks idempotency, query by business/provider reference, reconcile, and do not create a new operation until the outcome is determined.
- **Exercise 7:** All three subscribers may reference the same object; one subscriber's mutation affects the others. Backpressure only regulates demand, not object protection. Emit immutable messages, do not mutate after onNext, and place I/O in effect operators with clear concurrency/retry policies.

## Summary

Immutable data enables Java nodes to share messages safely, replay reliably, and reduce scheduling sensitivity. Records and final fields help, but do not guarantee deep immutability; defensive copies are needed for collections/arrays and nested objects must be checked. List.copyOf creates a structural snapshot, whereas an unmodifiable view still reflects source mutations. Pure transformations should produce new values and hide no I/O. Stateful operators need ownership/thread confinement or explicit state transitions; safe publication does not turn mutable objects into immutable ones. Side effects belong at source, repository, payment, database, and sink boundaries with timeouts, retries, idempotency, and transactions. CompletableFuture/Reactive Streams handle asynchronous handoff and flow control, but do not automatically solve mutation, duplicates, or rollback. Designing immutable messages alongside explicit effect contracts makes Java dataflows easier to test, scale, and recover.
