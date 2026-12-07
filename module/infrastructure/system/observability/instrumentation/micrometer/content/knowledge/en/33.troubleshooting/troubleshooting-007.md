# Counts doubled due to multiple layers measuring the same operation

A dashboard showing 200 paid orders when the business system only has 100 orders is usually a sign to inspect metric semantics and recording sites. The cause may be a controller and service both incrementing one Counter, a domain event being processed repeatedly, retries creating extra recordings, or a backend query summing two data streams that describe the same operation.

Not every figure appearing across multiple layers is double counting. An HTTP request, a use case invocation, a database query, and a domain event are different units. They can all occur within one processing flow and are all worth measuring. The problem arises when multiple layers update the same meter with the same meaning, or a dashboard sums series sharing the same meaning as if they were independent events.

The durable fix is to clearly define the counted unit, pick one authoritative recording point per metric, keep metric names reflecting exact operation boundaries, and verify the full path from code to backend.

## 1. Recognizing signs of double counting

Some common symptoms:

- A Counter nearly doubles after adding instrumentation at the service layer.
- Paid order counts on a dashboard exceed PAID records in the database.
- A single request produces two increments for the same metric name and tag set.
- Timer count is double the expected number of business invocations.
- After adding custom Observations, HTTP metrics or business metrics spike unexpectedly.
- Running a single request increments the metric twice.
- A dashboard aggregates two jobs or two instances scraping the same endpoint.

Do not immediately conclude Micrometer is incrementing Counters twice on its own. Micrometer records the calls the application makes to `increment()`, `record()`, or Observation handler completions. Trace every place capable of producing those recordings.

## 2. First define what "once" means

A single processing flow can involve multiple measurement units:

| Unit | Meaning | Example |
|---|---|---|
| HTTP request | One request entering the server | One call to `POST /orders` |
| Use case invocation | One call to an application service | One run of `PlaceOrder` |
| Dependency call | One call to a database or payment provider | One call to `authorize()` |
| Domain event | One business event emitted | `OrderPaid` |
| Business entity | One unique entity reaching a given state | One order transitioning to PAID once |
| Delivery attempt | One broker delivery of a message to a consumer | One message receipt, including retries |

These units are not interchangeable. One HTTP request may call a service multiple times; one use case may call a payment provider twice due to retries; one domain event may be redelivered by a broker multiple times; one order should only be counted as paid once if the metric is defined per entity state transition.

Before editing code, write the metric definition as a complete sentence. Example:

> `business.orders.paid` increments exactly once per order when the transition to PAID is successfully committed.

This definition specifies the entity, state, and recording timing. It also rules out incrementing the Counter on each HTTP request or each message delivery.

## 3. Multiple layers measuring one flow can be valid or wrong

Consider the flow:

```text
HTTP Controller
    -> OrderApplicationService
        -> PaymentService
            -> PaymentGateway
        -> OrderRepository
        -> DomainEventPublisher
            -> OrderPaidListener
```

Each layer can have a valid measurement:

| Layer | Appropriate metric | Unit |
|---|---|---|
| HTTP controller/server instrumentation | `http.server.requests` | HTTP request |
| Application service | `business.order.process` | Use case execution |
| Payment service | `business.payment.authorize` | Authorization attempt |
| Repository | `repository.calls` or separate Timer | Repository call |
| Domain event listener | `business.orders.paid` | Confirmed event/order per definition |

These metrics do not duplicate each other if they have distinct names and semantics. Double counting happens when the controller and service both increment `business.orders.created` for one order creation, or when the listener and service both increment `business.orders.paid` for the same state transition.

Do not delete instrumentation in other layers just because the dashboard has multiple numbers. Distinguish measurement boundaries and only eliminate repeated recordings of the exact same semantics.

## 4. Anti-pattern: controller and service incrementing the same Counter

Buggy example:

```java
@RestController
class OrderController {

    private final OrderService orderService;
    private final Counter createdOrders;

    OrderController(OrderService orderService, MeterRegistry registry) {
        this.orderService = orderService;
        this.createdOrders = registry.counter("business.orders.created");
    }

    @PostMapping("/orders")
    OrderResponse create(@RequestBody CreateOrderRequest request) {
        createdOrders.increment();
        return orderService.create(request);
    }
}

@Service
class OrderService {

    private final Counter createdOrders;

    OrderService(MeterRegistry registry) {
        this.createdOrders = registry.counter("business.orders.created");
    }

    Order create(CreateOrderRequest request) {
        Order order = persist(request);
        createdOrders.increment();
        return order;
    }
}
```

A single request hits the controller and then calls the service. Both Counters share the same name and tag set, thus representing the same meter identity in the registry. Calling `increment()` in each place adds one each time; total increment is two.

Fix by selecting one owner responsible for the metric. If the definition is the number of successfully created orders, the service should increment after persistence succeeds:

```java
@Service
class OrderService {

    private final MeterRegistry registry;

    OrderService(MeterRegistry registry) {
        this.registry = registry;
    }

    Order create(CreateOrderRequest request) {
        Order order = persist(request);

        registry.counter("business.orders.created").increment();

        return order;
    }
}
```

The controller only coordinates HTTP and does not re-increment the business Counter. If requests need to be counted, use the HTTP server metric already instrumented by the framework or a separate metric such as `api.order.create.requests` with an explicit request definition.

## 5. Same meter identity does not mean Micrometer deduplicates writes

Micrometer identifies meters by name and identifying attributes such as the tag set. When `registry.counter(name, tags...)` is called multiple times with the same identity, the registry typically returns the corresponding registered meter instead of creating an independent Counter per call.

This prevents creating duplicate meters with the same identity, but does not automatically detect two layers measuring the same event.

Example:

```java
Counter first = registry.counter(
    "business.orders.created",
    "channel", "web"
);

Counter second = registry.counter(
    "business.orders.created",
    "channel", "web"
);

first.increment();
second.increment();
```

Both variables point to the same meter identity in the registry; two `increment()` calls still add up to a total increase of 2. The registry has no way of knowing the application only processed one order.

Conversely, if tags differ, those are two separate meter identities:

```java
registry.counter("business.orders.created", "channel", "web");
registry.counter("business.orders.created", "channel", "mobile");
```

These two meters can be valid if `channel` is an intended breakdown dimension. Before hunting for a bug, compare both the name and the entire tag set, not just the metric name.

## 6. Timers can also be double counted

A Timer does not only measure duration. Every time a duration is recorded, the Timer also increments its count. If the same operation is recorded twice into the same Timer identity, both count and total time double.

Buggy example:

```java
Timer orderTimer = registry.timer("business.order.process");

Order process(Order order) {
    return orderTimer.record(() -> {
        return applicationService.process(order);
    });
}

class OrderApplicationService {
    private final Timer orderTimer;

    OrderApplicationService(MeterRegistry registry) {
        this.orderTimer = registry.timer("business.order.process");
    }

    Order process(Order order) {
        return orderTimer.record(() -> performWorkflow(order));
    }
}
```

One call in the controller measures the entire service; the service measures the same workflow using the same name and tags. Timer count increases by two, and total time is the sum of both measurements. Because the two intervals overlap, total time cannot be interpreted as the real duration of two independent operations.

If both boundaries need measurement, use distinct names:

- `http.server.requests` for the request.
- `business.order.process` for the workflow.
- `business.payment.authorize` for the payment call.

If both layers are merely trying to measure the same workflow, keep a single Timer at the chosen boundary.

## 7. Nested Observations are not inherently double counts

Parent and child Observations usually represent distinct operations. For example, `business.order.process` wraps `business.payment.authorize`. When a meter handler creates a Timer per Observation, two differently named Timers measure two distinct boundaries, which is desirable.

Check for the following cases:

- Parent and child accidentally share the same Observation name and same low-cardinality tags.
- The same operation is auto-instrumented by the framework and wrapped again in a custom Observation with identical semantics.
- A meter handler is registered multiple times into the same ObservationRegistry.
- A custom handler manually records a Timer while the default metrics handler also records a Timer with the same name/tags.

Example where parent and child share the same name:

```java
Observation.createNotStarted("business.operation", registry)
    .observe(() ->
        Observation.createNotStarted("business.operation", registry)
            .observe(this::doWork)
    );
```

If both Observations are converted by the meter handler into the exact same Timer identity, one workflow execution can record two samples into that Timer: one for the parent and one for the child. This is not a bug in the Observation API; the instrumentation chose the same metric identity for two boundaries.

Name each level clearly:

```java
Observation.createNotStarted("business.order.process", registry)
    .observe(() ->
        Observation.createNotStarted("business.payment.authorize", registry)
            .observe(this::authorizePayment)
    );
```

Traces still express the parent–child relationship, while metrics are aggregated separately per operation type.

## 8. Distinguishing Observation metrics handlers and tracing handlers

An ObservationRegistry can have multiple handlers. A metrics handler creates Timers or meters; a tracing handler creates spans. They receive the same lifecycle callbacks but produce different signal types.

Do not confuse having both handlers with double counting. One Observation can create one Timer and one span without recording two Counters.

Risk arises when:

- Registering two meter handlers with identical functionality.
- Manually creating a Timer around an operation already measured by an Observation metrics handler with the same name/tags.
- The framework already instruments HTTP server/client while the application adds extra instrumentation at the same boundary with the same meter name.
- A custom handler calls `record()` or `increment()` on the same meter identity as another handler.

In Spring Boot, check which handlers are already auto-configured before manually registering more. Do not manually add `DefaultMeterObservationHandler` if the registry already has the corresponding metrics handler. When a custom handler needs its own metrics, use distinct names and semantics, or replace the configuration intentionally per your framework version.

## 9. Multiple MeterRegistries and CompositeMeterRegistry

A composite registry forwards recordings to attached child registries. When a Counter is recorded via `CompositeMeterRegistry`, child registries receive the same measurements to export to different backends.

That is usually intentional fan-out, meaning one increment does not turn into multiple business events within the same backend.

However, dashboards can double-sum if:

- The same service is scraped by two Prometheus jobs.
- The same metrics are sent to two tenants/projects and then merged on a dashboard.
- A query drops labels distinguishing `job`, `cluster`, `replica`, or export source.
- Both a direct registry and a collector send the same set of metrics into the same destination.

Inspect the data path and source labels before changing instrumentation. Do not remove a child registry just because the same metric appears in two backends if that is the intended fan-out setup.

## 10. Event listeners and message redelivery

A common source of double counting is an event processed multiple times. Brokers can deliver messages with at-least-once semantics; a consumer may finish business processing yet crash before acknowledging. The message is redelivered and the listener runs again.

If the listener increments a Counter on every message receipt:

```java
@KafkaListener(topics = "order-paid")
void onOrderPaid(OrderPaidEvent event) {
    registry.counter("business.orders.paid").increment();
    updateProjection(event);
}
```

The same event can increment the Counter multiple times. If the metric is defined as delivery attempts, this counting may be right, but it should be renamed `messaging.order_paid.deliveries`. If the metric is defined as unique paid orders, the listener must be idempotent before incrementing the Counter.

One pattern:

```java
@KafkaListener(topics = "order-paid")
void onOrderPaid(OrderPaidEvent event) {
    boolean firstProcessing = processedEvents.insertIfAbsent(event.eventId());

    if (!firstProcessing) {
        return;
    }

    updateProjection(event);
    registry.counter("business.orders.paid").increment();
}
```

This is only a sketch. In a real system, recording the event ID and updating state must be protected by a transaction or appropriate durable idempotency mechanism. An in-memory structure like a `Set` is insufficient across multiple instances or restarts.

## 11. Retries do not necessarily create a new entity

A single payment may attempt to call a provider multiple times:

```text
Payment intent P-42
    Attempt 1 -> timeout
    Attempt 2 -> connection reset
    Attempt 3 -> approved
```

The following metrics answer different questions:

| Metric | Expected value | Meaning |
|---|---:|---|
| `business.payment.intents` | 1 | One payment intent |
| `business.payment.attempts` | 3 | Three provider call attempts |
| `business.payment.approved` | 1 | One approved outcome |
| `business.orders.paid` | 1 | One order transitioned to PAID |

If the same `business.orders.paid` Counter is incremented on each attempt, retries inflate the count of paid orders. Count attempts inside the retry loop and count business outcomes where the state is confirmed.

Do not use payment references or order IDs as tags to deduplicate. Deduplication must rely on business keys/event IDs in an appropriate state store; metric tags only serve to group data.

## 12. Transaction rollback and recording timing

If a Counter increments before transaction commit, the transaction can roll back while the Counter does not automatically decrement. This is not strictly double counting, yet it produces numbers exceeding committed entities and is easily mistaken for a counting bug.

Example:

```java
@Transactional
public Order createOrder(CreateOrderRequest request) {
    Order order = repository.save(new Order(request));

    registry.counter("business.orders.created").increment();

    validateSomethingThatMayFail(order);

    return order;
}
```

If `validateSomethingThatMayFail` throws an exception and the transaction rolls back, the Counter has still incremented.

For business events tied to commit, you can publish an event inside the transaction and record the metric after commit:

```java
@Transactional
public Order createOrder(CreateOrderRequest request) {
    Order order = repository.save(new Order(request));
    events.publishEvent(new OrderCreated(order.id()));
    return order;
}

@Component
class OrderMetricsListener {

    private final MeterRegistry registry;

    OrderMetricsListener(MeterRegistry registry) {
        this.registry = registry;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void onCreated(OrderCreated event) {
        registry.counter("business.orders.created").increment();
    }
}
```

This avoids incrementing the metric when the transaction rolls back. However, an in-process post-commit listener can still miss execution if the process stops right after commit; if high reliability is required for business events, use a transactional outbox or durable event pipeline. Metrics remain aggregated operational indicators, not a ledger.

## 13. Do not sum Timer count and Counter count for the same concept

A Timer already has a count indicating how many times duration was recorded. If a `business.order.processed` Counter is also incremented once per Timer recording, summing both values counts the same event twice.

Example:

- `business.order.process` Timer count = 100.
- `business.orders.processed` Counter = 100.

Do not compute `100 + 100 = 200` orders processed. The two meters represent two measurements for the same 100 runs. If only the processing count is needed, pick one clear count source. If both duration and the business event are needed, keep both without having dashboards add them together.

With a Prometheus Timer, the `_count` series typically represents the recording count; `_sum` represents total duration. Actual exported names depend on the registry and naming convention. Inspect exposition before writing queries.

## 14. Checking all write points in code

When double increments appear, locate every place updating the same meter:

- `registry.counter(...).increment()`
- `Counter.builder(...).register(...).increment()`
- `Timer.record(...)`
- `Timer.Sample.stop(...)`
- `DistributionSummary.record(...)`
- Observation handlers and custom handlers
- Event listeners, message consumers, and retry callbacks
- AOP interceptors, servlet filters, and framework auto-instrumentation

Compare meter name, tag keys, tag values, and meter type. Same name with different tags is not the same meter identity; same name and same tags may be merged by the registry into one meter.

You can inspect the registry in a development environment:

```java
registry.getMeters().stream()
    .filter(meter -> meter.getId().getName().startsWith("business.order"))
    .forEach(meter -> System.out.println(
        meter.getId().getName() + " " + meter.getId().getTags()
    ));
```

This inventory reveals registered meter identities. It does not reveal which code paths call increment. To find recording sites, use code search, debuggers, profilers, or custom test handlers; do not log every increment in production under high volume.

## 15. Using tests to reproduce a single operation

A unit test with `SimpleMeterRegistry` can prove one service call increments the Counter exactly once:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderServiceMetricsTest {

    @Test
    void countsOneCreatedOrderOnce() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderService service = new OrderService(registry);

        service.create(new CreateOrderRequest("web"));

        assertThat(
            registry.get("business.orders.created").counter().count()
        ).isEqualTo(1.0);

        registry.close();
    }
}
```

This tests the service. If the controller also increments the same meter, write an integration test calling the HTTP endpoint and asserting the final result is one. Individual layer tests can all pass while the full call chain increments twice.

An additional test can confirm retry counts stay separate from entity counts:

```java
@Test
void countsAttemptsSeparatelyFromPaidOrders() {
    PaymentWorkflow workflow = new PaymentWorkflow(registry, fakeGatewayWithTwoFailuresThenApproval());

    workflow.pay(order);

    assertThat(registry.get("business.payment.attempts").counter().count())
        .isEqualTo(3.0);

    assertThat(registry.get("business.orders.paid").counter().count())
        .isEqualTo(1.0);
}
```

The classes and fake gateway in this example are illustrative components. In a real project, use appropriate fixtures and ensure a fresh registry per test so meter state does not leak across tests.

## 16. Testing duplicate events and transaction semantics

For event consumers, test receiving the same event ID twice and confirm the business metric increments only once:

```java
@Test
void duplicateDeliveryDoesNotCountAnotherPaidOrder() {
    OrderPaidEvent event = new OrderPaidEvent("evt-42", "order-7");

    listener.onOrderPaid(event);
    listener.onOrderPaid(event);

    assertThat(registry.get("business.orders.paid").counter().count())
        .isEqualTo(1.0);
}
```

Tests should use the real idempotency implementation or a test double faithfully reflecting the event ID store's semantics. If idempotency only lives in one instance's memory, multi-instance or restart integration tests will still catch the bug.

For transactions, confirm rollbacks do not increment metrics defined on committed events. If using `@TransactionalEventListener(AFTER_COMMIT)`, integration tests should execute inside real transactions and confirm the listener does not run on rollback.

## 17. Checking dashboards and PromQL

A query can double-count even when code increments once if the dashboard selects multiple series or multiple scrape sources.

Example computing order rate by service:

```promql
sum by (service) (
  rate(business_orders_created_total[5m])
)
```

If the same service is scraped by two jobs, the query can sum both. Inspect source labels:

```promql
sum by (job, instance, service) (
  rate(business_orders_created_total[5m])
)
```

The second query reveals each `job` and `instance` stream. If two jobs scrape the same endpoint, fix discovery/scrape configuration or choose one authoritative source; do not arbitrarily use `max` to hide duplicates because that can discard real counts when multiple instances handle distinct traffic.

When aggregating across replicas, `sum` is generally right if each replica only records events it actually processed. If the same event is broadcast to multiple consumer groups or processed repeatedly across replicas, fix semantics/idempotency at the source before aggregating.

## 18. Distinguishing in-app double counting from backend double counting

| Symptom | Possible cause | How to verify |
|---|---|---|
| One request in a test increments Counter by 2 | Two increment points in the call chain | Find all places writing the same meter identity |
| Timer count doubles after adding Observation | Manual Timer and Observation handler both record | Compare names/tags and handlers |
| Counter increments again after redelivery | Consumer is not idempotent | Replay the same event ID |
| Counter increments despite transaction rollback | Recorded before commit | Test rollback and check listener timing |
| Registry has one meter, backend has two streams | Two scrape jobs or two exporters | Check job, instance, remote-write path |
| Only the summary dashboard doubles | Query sums two label sets or panel adds two metrics | Inspect raw series and expression |
| Doubles only after deploy | Two versions/pods emit events or rollout overlap | Check deployment, consumer groups, and source labels |

Determine where numbers duplicate before modifying code. If the raw meter inside a single instance already increments twice, the bug is before or at the registry. If the raw meter is right while the backend query doubles, focus on export, scrape, labels, and queries.

## 19. Design rules to avoid double counting

- Each business metric has one definition and one responsible owner for recording.
- Count entity/state transitions at the authoritative business point.
- Count HTTP requests in HTTP instrumentation; count use cases at application boundaries; count dependency calls in adapters.
- Use distinct names for different boundaries.
- Do not increment the same business Counter in both controller and service.
- Do not add default meter handlers that duplicate handlers already configured by Spring Boot.
- Use durable idempotency for event consumers and retries.
- Record business events after commit or via outbox when high reliability is required.
- Do not add Timer count and Counter count together if they represent the same set of events.
- Check source labels when aggregating across registries, jobs, or replicas.

## 20. Investigation checklist for double counts

- [ ] Is the metric counting requests, invocations, attempts, deliveries, events, or entities?
- [ ] Has the definition of "once" been written down clearly?
- [ ] Are multiple layers calling `increment()` for the same meter name/tags?
- [ ] Are a Timer and an Observation handler recording the same boundary twice?
- [ ] Do parent and child Observations accidentally share the same name/tags?
- [ ] Is framework auto-instrumentation already measuring the operation?
- [ ] Is a custom handler registered more than once?
- [ ] Are retries or message redeliveries occurring?
- [ ] Does the consumer enforce idempotency by event ID/business key?
- [ ] Is the Counter incremented before transaction commit?
- [ ] Does the dashboard sum a Counter with a Timer count?
- [ ] Is Prometheus scraping the same endpoint from multiple jobs?
- [ ] Does the query omit `job`, `instance`, or cluster labels?
- [ ] Has an integration test exercising the full call chain verified an increment of exactly one?

Double counting is usually a problem of measurement semantics and ownership. Micrometer merges registrations sharing the same meter identity, yet still records every increment or record call made by the application. Clearly define the counted unit, establish one authoritative write point for that metric, and assign distinct names to requests, use cases, dependency calls, attempts, and business events. Then test the full call chain, event retries, transactions, and backend queries to pinpoint exactly where counts are duplicated.

## References

- [Micrometer Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — Counter semantics and how counts increment.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — count, total time, and duration recording.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — Observation lifecycle and handlers.
- [Micrometer Meter Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html) — meter identity and registry behavior.
- [Spring Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — handling events by transaction phase.
- [Prometheus Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/) — label sets and querying series.
