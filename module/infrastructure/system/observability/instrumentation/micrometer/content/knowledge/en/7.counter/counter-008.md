# Verifying Increment Counts and Avoiding Duplicate Event Recording

A `Counter` in Micrometer is only useful when each increment corresponds to a clearly defined event. If the same order is counted in the controller, service, and consumer, or if a message is redelivered after a timeout, the measurement can exceed the actual number of business events. Conversely, if a counter is incremented before a transaction commits and the transaction rolls back, the measurement can record an outcome that was never persisted.

To verify increment counts, define exactly which event is counted, choose a single recording point with stable semantics, handle retries and redeliveries through business idempotency mechanisms, and verify `count()` with tests. A counter is cumulative observability data; it is not a deduplication mechanism, nor does it replace a ledger or durable transactional data.

## Defining What a Single Increment Represents

Before writing `increment()`, express the metric name as a testable sentence. For example:

- `orders.created`: number of orders successfully created and accepted into the system.
- `payments.attempted`: number of times the system initiates a payment attempt, including retries.
- `payments.succeeded`: number of payments completed successfully per the business definition.
- `messages.processed`: number of messages processed successfully for the first time.
- `messages.duplicate`: number of times a consumer receives a message already processed previously.

These names describe distinct events. One checkout can produce three payment attempts yet create only one order. If all of them increment a single counter named `orders.completed`, dashboards will be unable to distinguish retries from business outcomes.

| Question to answer | Event to count | Appropriate recording location |
|---|---|---|
| How many requests were sent to the system? | Request received | Application entry point or HTTP filter |
| How many attempts were made to call the payment service? | Each actual call | Inside the retried operation |
| How many orders were successfully created? | One newly committed order | After the order creation transaction succeeds |
| How many messages were redelivered? | One identified duplicate delivery | Duplicate detection branch in the consumer |

A counter should have one event definition and one clear instrumentation owner. If multiple layers need to observe the same workflow, each layer can have its own metric with its own semantics; do not let multiple layers increment the same counter representing a single outcome.

## How Counter Accumulates Increments

`Counter` represents a monotonically increasing cumulative value. Call `increment()` to add one unit or `increment(amount)` to add a positive amount. `count()` returns the total recorded during the meter's lifecycle in the current registry.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class OrderMetrics {
    private final Counter ordersCreated;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("orders.created")
                .description("Number of orders successfully created")
                .tag("channel", "web")
                .register(registry);
    }

    public void recordCreated() {
        ordersCreated.increment();
    }

    public double count() {
        return ordersCreated.count();
    }
}
```

In a real application, the `channel` tag is usually passed from business context, but it must be normalized to a finite value set such as `web`, `mobile`, or `partner`. The example above fixes `web` to focus on registering and reading the counter.

Do not use a counter to represent current quantities that can increase and decrease, such as open connections or messages remaining in a queue. Those quantities are suited for `Gauge`. Nor is a counter a clock for measuring duration; use `Timer` for operation durations.

## Recording Exactly Once at the Business Boundary

Suppose an order is created through an HTTP controller, an application service, and a repository. If all three layers call `ordersCreated.increment()`, one order can be counted three times. Choose one boundary that represents the event—typically where the application confirms the successful business outcome—and place the counter increment there.

```java
@Service
public class CreateOrderService {
    private final OrderRepository orders;
    private final OrderMetrics metrics;

    public CreateOrderService(
            OrderRepository orders,
            OrderMetrics metrics) {
        this.orders = orders;
        this.metrics = metrics;
    }

    public Order create(CreateOrderCommand command) {
        Order saved = orders.save(Order.from(command));
        metrics.recordCreated();
        return saved;
    }
}
```

The code snippet illustrates placing instrumentation after the repository returns the save result. If `save(...)` fails before returning, the counter does not increment. However, if the method runs inside a larger transaction, `save(...)` returning does not yet mean the transaction has committed. When the transaction can roll back afterward, place the increment after commit as shown in the next section.

A useful principle is to clearly separate stages: *received*, *attempted*, *saved successfully*, and *committed*. Set the counter name and increment location according to the exact stage being measured. That way, a failure after intake is not mistaken for a successfully created order.

## Avoiding Counting an Uncommitted Outcome

Micrometer updates a counter immediately when `increment()` is called. Counter increments do not participate in database transactions. If code increments a counter and the transaction rolls back, the metric does not automatically decrement.

In Spring, you can publish an application event inside the transaction and use `@TransactionalEventListener` in the `AFTER_COMMIT` phase to increment the counter after the transaction commits:

```java
public record OrderCreatedEvent(String channel) {}

@Service
public class CreateOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public CreateOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public Order create(CreateOrderCommand command) {
        Order saved = orders.save(Order.from(command));
        events.publishEvent(new OrderCreatedEvent(command.channel()));
        return saved;
    }
}

@Component
public class OrderMetricsListener {
    private final MeterRegistry registry;

    public OrderMetricsListener(MeterRegistry registry) {
        this.registry = registry;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreatedEvent event) {
        registry.counter("orders.created", "channel", event.channel())
                .increment();
    }
}
```

The listener only runs after the transaction commits successfully, so normal rollbacks do not increment the counter. The event must be published inside an active transaction for the `AFTER_COMMIT` listener to receive it; if there is no transaction, the listener does not run by default unless `fallbackExecution` is intentionally enabled.

There is a limitation to understand: updating a metric after commit is still an in-memory process operation. If the JVM stops right after the database commits but before the listener increments the counter, the metric may be missed. If exact, crash-recoverable counting is required, use transactional data or a transactional outbox as the source of truth, then emit metrics from a process reading durable data. You cannot make an in-JVM `increment()` call an atomic part of a database transaction.

## Retries and Redeliveries Can Cause Repeated Increments

A retry is re-executing an operation after a transient error or timeout. Redelivery is a broker re-sending a message that the consumer has not acknowledged or completed acking. Both can cause the same business request to pass through code multiple times.

For example, the payment service has processed a request, but the response times out. The client resends the request. If every entry into the service increments `payments.succeeded`, the same payment may be counted multiple times even though only one transaction succeeded.

Decide what the metric should count:

- If you need to know actual load and call volume, increment `payments.attempted` for each attempt. Retries must increment this counter further.
- If you need to know successful business payments, increment `payments.succeeded` only when a new outcome is confirmed and has passed the idempotency check.
- If you need to know how often duplicate requests are detected, increment `payments.duplicate` or `messages.duplicate` separately in the duplicate detection branch.

Do not exclude retries from attempt metrics: retries are part of actual load and can increase cost or amplify incidents. What must be avoided is adding a single business outcome multiple times to the success outcome counter.

## Idempotency Is the Mechanism to Prevent Duplicate Processing

Idempotency ensures that receiving the same logical request multiple times does not produce multiple business outcomes. A system typically uses an idempotency key or event ID to identify already-processed requests. Recording that an event has been processed must be durable and coordinated with the business transaction.

Example of a consumer flow:

```java
@Transactional
public void handle(OrderCreatedMessage message) {
    if (processedMessages.existsById(message.eventId())) {
        metrics.recordDuplicateMessage();
        return;
    }

    processedMessages.save(new ProcessedMessage(message.eventId()));
    orderProjection.apply(message);
    events.publishEvent(new OrderProcessedEvent(message.channel()));
}
```

In this example, `processedMessages` needs a unique constraint on `eventId`, and marking it processed along with updating the projection must belong to an appropriate transaction. Simply checking `existsById` and writing separately without a unique constraint or concurrency control can allow two concurrent consumers to process the same event. Unique constraint violation handling must be routed into the appropriate duplicate branch.

The `messages.duplicate` counter should increment when the consumer identifies an already-processed event. The `orders.processed` counter should increment after the new processing commits, such as via an `AFTER_COMMIT` listener. Do not store the event ID in a tag or create a separate counter per event: that makes cardinality grow without bound, and metrics are not a deduplication store.

With a message broker offering at-least-once delivery, idempotency is usually the consumer's responsibility. An exactly-once mechanism in one component or broker does not automatically guarantee that all side effects outside the broker—such as database updates and metric increments—are also exactly-once.

## Avoiding Duplicate Recording Across Multiple Instrumentation Layers

Several common sources of duplication:

1. **Duplicate instrumentation across layers:** controller, service, and repository all increment the same outcome counter.
2. **Retry interceptor:** a method is retried multiple times while the outcome counter sits inside the retried method.
3. **Message redelivery:** a consumer receives an event again after successful processing because the ack was lost or timed out.
4. **Repeated callbacks:** a listener or handler can be invoked repeatedly by a framework, scheduler, or retry logic.
5. **Transaction rollback:** a counter increments before the transaction completes and cannot roll back with the database.
6. **Counting in both producer and consumer:** producer records messages published and consumer records messages processed; both metrics are valid if their names and semantics differ, but they must not both increment one counter named `events.completed`.

Review the entire path of an event and designate exactly one counter ownership point for each outcome. If you need to measure multiple stages, give each stage a separate name so dashboard readers do not mistake them for the same event type.

## Verifying Increment Counts with SimpleMeterRegistry

`SimpleMeterRegistry` allows testing counter values directly in unit tests without an external backend:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {
    private final SimpleMeterRegistry registry = new SimpleMeterRegistry();

    @AfterEach
    void closeRegistry() {
        registry.close();
    }

    @Test
    void incrementsOnceForEachCreatedOrder() {
        Counter counter = registry.counter(
                "orders.created", "channel", "web");

        counter.increment();
        counter.increment();

        assertThat(counter.count()).isEqualTo(2.0);
    }
}
```

This test directly checks counter increment semantics. For business services, also test behavior on success, failure, and redelivery of the same event:

| Scenario | Expected result for success counter | Other counters that may increment |
|---|---|---|
| One new order commits | +1 | `orders.attempted` +1 if attempts are measured |
| Transaction rolls back | +0 | `orders.failed` or `orders.attempted` depending on definition |
| Same event redelivered after already being processed | +0 | `messages.duplicate` +1 |
| One request retries three times then succeeds | +1 | `payments.attempted` +3 |
| Two distinct event IDs create two new orders | +2 | — |

To test idempotency, invoke the consumer twice with the same event ID and verify that business side effects are applied only once. Then verify the success outcome counter incremented once and the duplicate counter incremented once. This test must verify the service/repository's deduplication mechanism; checking `Counter.count()` alone does not prove business deduplication works.

## Concurrency Checks and the Scope of count()

Micrometer meters are designed to be updated from multiple threads within the same registry. However, concurrency tests should verify the expected increment count after all workers complete, rather than reading count while threads are still running.

Simple example to verify total increments:

```java
int workers = 4;
int incrementsPerWorker = 1_000;
ExecutorService pool = Executors.newFixedThreadPool(workers);
Counter counter = registry.counter("test.concurrent.events");

List<Future<?>> tasks = new ArrayList<>();
for (int worker = 0; worker < workers; worker++) {
    tasks.add(pool.submit(() -> {
        for (int i = 0; i < incrementsPerWorker; i++) {
            counter.increment();
        }
    }));
}

for (Future<?> task : tasks) {
    task.get();
}
pool.shutdown();

assertThat(counter.count()).isEqualTo(4_000.0);
```

This snippet requires imports `java.util.ArrayList`, `java.util.List`, `java.util.concurrent.ExecutorService`, `java.util.concurrent.Executors`, and `java.util.concurrent.Future`; in real tests, close the executor in a `finally` block or use an appropriate lifecycle fixture. The purpose of the example is waiting for all tasks to finish before comparing the total.

`count()` is the cumulative total in the current meter, not a per-second rate and not necessarily the historical total across the whole system. A counter in a JVM's registry can start over when the process restarts. For time-series backends, use functions such as `rate()` or `increase()` to process counters over time and per instance.

## Keeping Tags Low Cardinality

Counters are commonly grouped by tags such as `channel`, `result`, `payment_method`, or `region`. Each tag combination produces a distinct meter ID. Do not add `orderId`, `eventId`, `requestId`, email, or exception message as a tag to distinguish individual increments.

Good example:

```java
registry.counter("payments.succeeded", "provider", "bank-a").increment();
registry.counter("payments.succeeded", "provider", "bank-b").increment();
```

Unsuitable example:

```java
registry.counter("payments.succeeded", "orderId", order.id()).increment();
```

If you need to find a specific transaction, use logs or traces with appropriate correlation IDs. Metrics answer aggregate questions such as how many successful transactions occurred per provider, not store lists of individual transaction identifiers.

## Investigation Procedure When Count Does Not Match

When dashboards show a different count than expected, check in order:

1. **Confirm the definition:** is the counter counting requests, attempts, received events, or committed outcomes?
2. **Find all increment sites:** search for every `increment()` call for the meter name and check instrumentation across layers, interceptors, and listeners.
3. **Check retries/redeliveries:** how many times can the same operation pass through the code? Which metric should count every attempt and which should only count new outcomes?
4. **Check transactions:** does the counter increment before commit or inside a branch that can roll back?
5. **Check idempotency:** is the event ID or idempotency key durably persisted and protected against concurrent processing?
6. **Check tags:** is the dashboard filtering on the right `channel`, `result`, `instance`, and other dimensions?
7. **Check time scope:** `count()` in the JVM is the total since meter creation; backend queries may use `rate`, `increase`, or a different time window.

Do not fix discrepancies by decrementing the counter or emitting a negative value. Counters have monotonically increasing semantics; if business figures need correction, fix the authoritative data source and build a separate adjustment metric with a clear name and meaning.

## Completion Checklist

- [ ] Each counter has a clear event definition, such as attempt, accepted, succeeded, or duplicate.
- [ ] Each business outcome has a single instrumentation point owning the counter increment.
- [ ] Retries and redeliveries are measured separately from deduplicated business outcomes.
- [ ] Success counters only increment after the defined success point; metrics requiring committed transactions are handled after commit.
- [ ] Idempotency mechanisms use durable IDs and are protected under concurrent processing.
- [ ] Unit tests verify increment counts with `SimpleMeterRegistry`.
- [ ] Integration tests verify that redelivering the same event does not cause duplicate business side effects or duplicate success counter increments.
- [ ] Tags use only finite value sets and contain no per-transaction identifiers.
- [ ] Dashboards and queries distinguish cumulative totals, rates, and time intervals.

Verifying a counter is not just confirming that `count()` increases properly in a unit test. You must prove that the recording point matches the event definition, transactions and idempotency protect business outcomes, and retries or redeliveries are reflected by separate metrics. When these rules are clear, measurements aid operational interpretation without confusing attempt counts with actual outcomes.
