# Counting an Event by Confirmed Outcome

Business metrics help answer questions about product operating results: how many orders were confirmed, how many payments were approved, how many registrations completed, or how many requests were rejected by business rules. For these numbers to be meaningful, the application must accurately define when an event is considered to have occurred.

An incoming request does not mean a business outcome has been produced. A command can fail validation, be rolled back, be retried, or be processed repeatedly because a client resent it. If you increment a Counter too early, the dashboard will count unconfirmed outcomes. If you increment a Counter multiple times for the same state transition, the metrics will be inflated.

This guide uses the order-confirmed event as an example. The core rule is to record an event only after the business outcome has been confirmed at the boundary chosen by the system, typically after the transaction commits successfully.

## 1. Define the event before creating a Counter

Before writing instrumentation, define a business event in one verifiable sentence:

> An order is counted as confirmed when its status transitions from an unconfirmed state to CONFIRMED and that change is successfully committed.

This definition answers four questions:

- **Which entity?** An order.
- **Which event?** Transitioning status to CONFIRMED.
- **What condition?** A valid transition according to business rules.
- **When is it counted?** After the transaction persisting the transition has committed.

Without an agreed definition, different components can count different things. For example, an API gateway counts requests, a service counts processing attempts, and a reporting system counts committed orders. All three numbers can be right under their own definitions, but they are not interchangeable.

### Distinguish different types of counts

| Measure | When recorded | Question answered |
| --- | --- | --- |
| Request received | When the system receives a request. | How many requests are entering? |
| Attempted confirmation | When processing of the confirmation command begins. | How many attempts occurred? |
| Confirmed order | When the state transition is committed. | How many orders were actually confirmed? |
| Rejected order | When a business rejection result is determined and persisted if history is needed. | How many orders were rejected by rules? |
| Technical failure | When the operation fails due to a technical error. | How many processing attempts encountered system errors? |

Do not lump technical failures together with business rejections. For example, a card declined by a payment gateway can be a business outcome; a timeout calling the payment gateway is a technical error. The two cases must be counted and alerted on separately.

## 2. Choose Counter for cumulative events

A Counter is appropriate when you need to count how many times an event occurs and the value only increases. Each time the event is confirmed, call increment once.

Example of registering a Counter:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderBusinessMetrics {

    private final Counter confirmedOrders;

    public OrderBusinessMetrics(MeterRegistry registry) {
        this.confirmedOrders = Counter.builder("orders.events")
                .description("Number of confirmed order business events")
                .tag("outcome", "confirmed")
                .register(registry);
    }

    public void orderConfirmed() {
        confirmedOrders.increment();
    }
}
~~~

The meter name describes the event group, while the outcome tag distinguishes results. If there is only one kind of outcome, a specific name such as orders.confirmed can also be used. Choose a consistent naming convention within the module and preserve the meter's semantics across versions.

A Counter should not be used to represent the number of orders currently waiting for confirmation. That is a current state, suited for a Gauge reading the count from a live data source. A Counter represents the number of events that have occurred over the meter's lifetime.

## 3. Do not increment Counter upon receiving a request

The following example easily produces inaccurate numbers:

~~~java
public void confirmOrder(UUID orderId) {
    confirmedOrders.increment();
    orderService.confirm(orderId);
}
~~~

The Counter increments before the business logic finishes. If confirm fails, the transaction rolls back, or the database fails to persist the new state, the metric still records a confirmed order even though it never happened.

Another variant is incrementing the Counter right after calling the repository, but before the transaction commits:

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    Order order = repository.findById(orderId).orElseThrow();
    order.confirm();
    repository.save(order);
    confirmedOrders.increment();
}
~~~

The method can return normally while the transaction still rolls back at commit time due to a constraint violation, flush failure, or connection error. Therefore, incrementing a Counter inside a transactional method does not guarantee the data was committed.

For a metric counting durably persisted outcomes, place the recording point after commit or use a durable event mechanism tied to the transaction.

## 4. Record after transaction commit with Spring

Spring provides TransactionalEventListener to handle events according to transaction phases. You can publish an application event when domain state changes, then increment the Counter only when the transaction commits successfully.

Define an immutable event:

~~~java
import java.util.UUID;

public record OrderConfirmed(UUID orderId) {
}
~~~

The service changes state and publishes the event inside the transaction:

~~~java
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    public OrderService(
            OrderRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = repository.findById(orderId).orElseThrow();

        boolean changed = order.confirm();
        if (changed) {
            events.publishEvent(new OrderConfirmed(order.getId()));
        }
    }
}
~~~

In the example, the domain entity's confirm method returns true only when the status actually transitions to CONFIRMED. If the order was already confirmed previously, do not re-publish the state transition event.

The listener increments the Counter after commit:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderConfirmedMetricsListener {

    private final Counter confirmedOrders;

    public OrderConfirmedMetricsListener(MeterRegistry registry) {
        this.confirmedOrders = Counter.builder("orders.events")
                .description("Number of confirmed order business events")
                .tag("outcome", "confirmed")
                .register(registry);
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        confirmedOrders.increment();
    }
}
~~~

With default configuration, this listener is only invoked when there is an active transaction and the transaction completes commit. If the transaction rolls back, the AFTER_COMMIT callback does not run, so the Counter does not increment. If you need to handle events published outside a transaction, explicitly decide on fallback behavior; do not enable fallback just to avoid missing events without defining the semantics.

This is a suitable approach for in-process telemetry when the event is published in the same transaction as the state change. It reduces the risk of counting a rolled-back outcome, though it does not guarantee durable event delivery across all process crashes.

## 5. Ensure a single state transition emits only one event

Even when the listener runs after commit, the business command can still be invoked multiple times. For example, a client times out after the server has committed and retries the request. If each invocation publishes OrderConfirmed, the Counter can be incremented multiple times for the same order.

The domain operation should express the state transition:

~~~java
public boolean confirm() {
    if (status == OrderStatus.CONFIRMED) {
        return false;
    }

    if (status != OrderStatus.PENDING) {
        throw new IllegalStateException("Order cannot be confirmed");
    }

    status = OrderStatus.CONFIRMED;
    return true;
}
~~~

Publish the event only when the method returns true. This prevents repeated calls on the same state from emitting additional events in a sequential flow.

However, checking status in the entity's memory alone does not resolve all race conditions. Two concurrent transactions can both read PENDING and both attempt to confirm. Protect the invariant at the data layer using optimistic locking, pessimistic locking, atomic conditional updates, or appropriate constraints.

For example, with optimistic locking, the entity can use a version column. If two transactions edit the same version simultaneously, one commits and the other receives a conflict and must re-read the state before deciding whether to emit an event.

If the API supports an idempotency key, persist the key and the processing result transactionally. A retried request with the same key must return the prior result without creating another state transition or business event.

## 6. Retries and event delivery can cause double counting

An event listener or consumer can be invoked multiple times if the system uses retries or at-least-once message delivery. Counter.increment() does not know whether two invocations represent the same event.

Scenarios to distinguish:

- Retry before commit: if the transaction fails, the AFTER_COMMIT listener does not run.
- Request retry after commit: the domain transition must recognize the completed state and not emit a new event.
- Message broker redelivery: a consumer can receive the same event multiple times.
- Consumer succeeds but acknowledgment is lost: the broker may resend.
- Process stops after commit but before the listener updates the Counter: the event may not be counted in the process's registry.

For events that can be redelivered, an idempotent consumer mechanism is needed. You can store processed event IDs in a table with a unique constraint and execute business side effects only when the event ID is recorded for the first time. Do not put event IDs into metric tags; event IDs have nearly unbounded cardinality.

An in-memory Counter does not provide exactly-once counting across crashes, restarts, or distributed retries. If numbers must be exact for revenue reconciliation, commission calculation, or statutory reporting, query durable transaction data or a deduplicated event table. Metrics are operational signals that may drop or slightly drift during failure windows.

## 7. Transactional outbox when durable event delivery is required

If the system needs to forward events to a broker after commit, you can use a transactional outbox:

1. In the same transaction, update the order and insert an outbox record with a unique event ID.
2. After commit, a publisher reads unsent outbox records and publishes them to the broker.
3. The consumer stores processed event IDs to deduplicate.
4. The consumer updates business metrics when the event is accepted under the idempotency policy.

~~~mermaid
flowchart TD
    A[Confirm order] --> B[Database transaction]
    B --> C[Update order state]
    B --> D[Insert outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Idempotent consumer]
    H --> I[Business processing]
    I --> J[Increment telemetry counter]
~~~

An outbox prevents the case where the database commits successfully while the event is recorded nowhere else. However, an outbox typically delivers messages at-least-once; the consumer still needs idempotency. Incrementing the Counter still does not become an atomic transaction spanning the database and the metrics backend.

If the goal is simply a near-real-time operational dashboard, an AFTER_COMMIT listener may suffice. If the goal is exact business figures, obtain counts from a durable source and use the Counter as a complementary indicator.

## 8. Design outcomes and low-cardinality tags

A meter can use an outcome tag to distinguish bounded results:

| outcome | Meaning |
| --- | --- |
| confirmed | Order was confirmed and committed. |
| rejected | Order was rejected by business rules. |
| cancelled | Order was cancelled successfully. |

Do not use values like order_id, customer_id, email, idempotency_key, or exception_message as tags. Each new value can create a separate time series; as order volume grows, cardinality grows without bound.

If breakdown by channel is needed, use a normalized category such as web, mobile, or partner. Do not take free-form strings from requests as tags. Normalize input into an enum or an allowed value set before recording the metric.

Example creating Counters by outcome:

~~~java
Counter confirmed = Counter.builder("orders.events")
        .tag("outcome", "confirmed")
        .register(registry);

Counter rejected = Counter.builder("orders.events")
        .tag("outcome", "rejected")
        .register(registry);
~~~

Two Counters with the same name but different tags are two meter identities. If the number of outcomes is fixed, this allows dashboards to group by outcome.

Do not create a new Counter per order. Meters should be registered once and reused; each event simply calls increment on the corresponding meter.

## 9. Do not miscount technical errors as business outcomes

An operation can finish in several ways:

| Result | Example | How to record |
| --- | --- | --- |
| Confirmed | Order transitions to CONFIRMED and commits. | Increment business counter confirmed. |
| Rejected | Business rules disallow confirmation and the result is persisted if needed. | Increment business counter rejected. |
| Validation failure | Missing information or invalid data before a state transition occurs. | Can record a separate validation failure counter if this is an operational question worth tracking. |
| Technical failure | Database timeout, network error, or dependency unavailable. | Record a separate technical error metric; do not increment confirmed. |
| Retryable failure | Can be retried after a transient error. | Count attempts/failures separately, do not count as a successful outcome. |

If you only have a confirmed Counter, the dashboard does not show how many attempts failed. If funnel tracking is needed, you can have separate meters for attempts, confirmed, and rejected. Define the relationships between these metrics and avoid inferring attempt counts by summing Counters with different semantics.

## 10. Read business Counters in Prometheus

The Micrometer Prometheus registry typically exports Counters with a `_total` suffix. For example, meter orders.events with tag outcome=confirmed may be normalized to orders_events_total.

Order confirmation rate per second:

~~~promql
rate(orders_events_total{outcome="confirmed"}[5m])
~~~

Estimated increase over one hour:

~~~promql
increase(orders_events_total{outcome="confirmed"}[1h])
~~~

Compare rates by outcome:

~~~promql
sum by (outcome) (
  rate(orders_events_total[5m])
)
~~~

Aggregate across multiple instances:

~~~promql
sum by (outcome) (
  rate(orders_events_total{job="orders-api"}[5m])
)
~~~

Rate and increase handle Counter resets caused by process restarts better than manual sample subtraction. However, they only compute over samples Prometheus has collected; if a process loses an event before incrementing or a scrape misses changes between two samples, queries cannot recover data that was never exported.

Do not use the current Counter value on a single pod as the system-wide total order count. Each instance has its own Counter and Counters can reset when an instance restarts.

## 11. Reconcile metrics with business data

A business Counter is in-memory telemetry. It can reset on restart, lose an increment if the process stops at an unfortunate moment, or double-increment if an event is reprocessed. Therefore, dashboards must be reconciled with business data sources when accuracy is required.

Reconciliation sources may include:

- The orders table with status CONFIRMED and state transition timestamps.
- An audit table recording state transitions.
- An outbox table containing unique event IDs.
- Periodic aggregate reports from the data warehouse.

When comparing metrics against database figures, align time zones, time windows, counted statuses, and commit timestamps. A database query by created_at may not match a Counter recorded at confirmed_at.

Do not try to make a Counter the source of truth by resetting its value from the database on every scrape. A Counter is a monotonically increasing meter; if you need to display a current count fetched from a query, consider a Gauge or a separate aggregation pipeline with clear semantics.

## 12. Test Counters and commit boundaries

Unit tests can verify that a listener increments the Counter properly when called:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderConfirmedMetricsListenerTest {

    @Test
    void incrementsConfirmedCounterForConfirmedEvent() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderConfirmedMetricsListener listener =
                new OrderConfirmedMetricsListener(registry);

        listener.on(new OrderConfirmed(java.util.UUID.randomUUID()));

        assertThat(registry.get("orders.events")
                .tag("outcome", "confirmed")
                .counter()
                .count()).isEqualTo(1.0);
    }
}
~~~

The test above verifies listener behavior when receiving an event; it does not test transactions. Add integration tests with Spring transactions to verify:

1. When an event is published inside a committed transaction, the AFTER_COMMIT listener runs and the Counter increments.
2. When an event is published inside a rolled-back transaction, the listener does not run and the Counter does not increment.
3. Repeated confirmation commands do not emit additional events if the state is already CONFIRMED.
4. Retries or duplicate event deliveries do not increment the business count again when the consumer is idempotent.
5. Technical failures do not increment the confirmed Counter.

In transaction tests, use TransactionTemplate or Spring's transaction test mechanisms to explicitly commit or roll back. Do not rely solely on a `@Transactional` test method because the test framework can roll back the transaction at the end of the test, preventing the AFTER_COMMIT listener from running as expected.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Incrementing Counter when receiving request | Counts failed or rolled-back requests too. | Record only after outcome is confirmed. |
| Incrementing Counter inside transaction before commit | Transaction can roll back after Counter already incremented. | Use AFTER_COMMIT or an appropriate durable mechanism. |
| Emitting event on every confirm call | Request retries can count the same order multiple times. | Emit event only on a new state transition and use idempotency. |
| Assuming AFTER_COMMIT listener guarantees exactly-once | Process can crash after commit before updating Counter. | Use outbox/durable events if durable delivery is needed; reconcile with source data. |
| Using event ID as a tag | Creates nearly unbounded cardinality. | Use IDs to deduplicate in storage, not as metric tags. |
| Merging technical errors and business rejections | Dashboard cannot distinguish system failures from business decisions. | Separate outcome and technical failure. |
| Using Counter as exact financial numbers | Resets, lost events, or duplicates can skew numbers. | Use ledger/database as source of truth. |
| Creating meters on every request | Increases overhead and can create extra series. | Register meters once and reuse them. |
| Using Gauge for cumulative event counts | Value can drop and does not represent occurrence count. | Use Counter for event counts. |

## 14. Business event counter design checklist

- [ ] Define the event using a verifiable business condition.
- [ ] Distinguish request, attempt, outcome, and technical failure.
- [ ] Identify the confirmation boundary, typically after transaction commit.
- [ ] Emit an event only when a new state transition occurs.
- [ ] Have idempotency or concurrency control for commands that can be resent.
- [ ] Do not assume an in-memory Counter guarantees exactly-once across restarts.
- [ ] Use an outbox and idempotent consumer if durable event delivery is required.
- [ ] Do not use event ID, order ID, or customer ID as tags.
- [ ] Keep outcome/channel tags to a bounded set of values.
- [ ] Register the Counter once and increment only when the event is confirmed.
- [ ] Use rate/increase to query Counters in Prometheus.
- [ ] Reconcile with the database or audit/outbox when exact figures are needed.
- [ ] Test commit, rollback, retry, and duplicate delivery.

A reliable business Counter starts with a clear event definition. Increment it once the business outcome has been confirmed, keep tags within a bounded value set, and handle retries with idempotency in the business layer or event consumer. When exact counts across all restarts and outages are required, use durable data as the source of truth; Micrometer provides a fast and useful operational view.
