# Avoiding Business Loops Caused by Observability

## 1. Objective

Application observability helps development teams understand which modules a request traverses, which events are published, how long processing takes, and where errors occur. In Spring Boot, Micrometer, Spring Modulith, logging, and tracing provide many extension points to collect runtime data.

However, instrumentation is also code running inside the application. If a listener meant only to record a metric publishes another domain event, invokes a use case, or triggers a retry, the observability path can alter business behavior. One published event can trigger a second event, which triggers the first listener again, and the chain continues. The system can emit extra events, amplify load, repeat side effects, or make transactions and retries hard to control.

**Avoiding business loops caused by observability** means designing telemetry to be passive: recording information about behavior that already occurred without creating new business behavior to prove it was observed. The metrics/logs/traces path must stay decoupled from command and domain event flows.

This lesson belongs to the **Performance** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** course. The course uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Distinguish domain events, telemetry signals, and business commands.
2. Identify direct and indirect loops introduced by observability.
3. Use Micrometer, the Observation API, logging, and tracing without publishing extra domain events.
4. Design listeners that only record metrics and trigger no business logic.
5. Separate retry/failure handling from the telemetry pipeline.
6. Verify the impact of instrumentation on event counts, transactions, latency, and cardinality.
7. Write tests confirming an event is not republished by the observation path.
8. Use module boundaries and runbooks to investigate signs of a feedback loop.

> **Core principle:** observing an event is an action of reading/recording telemetry. It must never turn itself into a new business request. If a business action is needed, it must have its own use case and business conditions.

## 2. Distinguishing Business Flow and Observability Flow

### 2.1. Domain Events Describe What Happened

A domain event expresses something meaningful in the business model, for example:

- `OrderPlaced`: an order has been placed.
- `StockReserved`: inventory has been reserved for the order.
- `PaymentAuthorized`: payment has been authorized.
- `ShipmentDispatched`: the shipment has been handed to the carrier.

Domain events are typically published after a business action completes. Other modules can listen to perform business reactions such as reserving stock, sending invoices, or updating delivery status.

A business listener may produce a follow-up domain event when that is a valid step in the workflow. For example, `OrderPlaced` leads to `StockReserved`. This chain must be defined in the business process with clear termination conditions.

### 2.2. Telemetry Signals Describe How the System Runs

A telemetry signal is data used for observation, for example:

- A counter incremented when an event is published.
- A timer measuring listener execution duration.
- An Observation recording an operation and its context.
- A span describing a unit of work in a trace.
- A log record capturing execution details and a correlation ID.

Telemetry signals do not represent business requests. Users do not place orders because the system emitted a metric; the inventory module does not reserve stock because a span ended.

### 2.3. Business Commands Ask the System to Do Something

Commands like `PlaceOrder`, `ReserveStock`, or `AuthorizePayment` request a use case to perform a state change. Commands may result in events once the action succeeds.

A component whose sole responsibility is observation should not issue commands. If a dashboard or alert needs to trigger an action, route that decision through an operational workflow with its own permissions, conditions, and audit trail.

### 2.4. Comparison Table

| Concept | Question It Answers | Example | Mutates Business State? |
| --- | --- | --- | --- |
| Domain event | What happened? | `OrderPlaced` | The event itself is informational; listeners may create side effects |
| Business command | What should the system do? | `ReserveStock` | Can mutate state |
| Metric | How often/how long did it happen? | Counter `module.events.published` | No |
| Log | What details occurred? | "Order placed" with trace ID | No |
| Span/trace | Which steps did the work pass through? | Span `orders.place` | No |
| Alert | Which operational condition needs attention? | Event rate drops below threshold | Does not execute business actions without a separate workflow |

An event listener may record metrics, but a metric handler should not publish domain events. The distinction lies in the side effects the handler produces.

## 3. How Do Business Loops Form?

### 3.1. Direct Loops Between Listeners

A listener receives event A and publishes event B. Listener B then publishes event A or an event that re-triggers the first listener. Without a stopping condition, the chain can run indefinitely.

```mermaid
flowchart TD
    A["OrderPlaced"] --> L1["Listener A"]
    L1 --> B["OrderObserved"]
    B --> L2["Listener B"]
    L2 --> A2["OrderPlaced"]
    A2 --> L1
    A2 -. "repeat" .-> A
```

If `OrderObserved` was created only to count events or write logs, putting it onto the application event bus introduces a new trigger path that telemetry does not need.

### 3.2. Indirect Loops via Retries

A telemetry listener calls a monitoring endpoint from inside a transaction. Endpoint timeouts cause the listener to fail. The Event Publication Registry may record the publication as incomplete/failed; if the application is configured for resubmission or retries, the next attempt calls the endpoint again, times out again, and amplifies load.

Here, the loop is not necessarily event A re-emitting event A. The feedback loop comes from a telemetry side effect failing the listener, causing retries to re-execute the entire listener.

### 3.3. Loops Through Logging/Error Handling

An appender or error handler writes logs. When the log sink fails, the handler logs a new error about the log sink failing. Without recursion protection, the system can generate infinite logs or saturate worker threads.

Similarly, a listener writing an audit record by publishing an audit event causes the audit listener itself to emit another audit event.

### 3.4. Loops from Monitoring Triggering Business Actions

An alert detects a drop in event rate and automatically invokes a use case to emit a test event. That test event gets counted in the same metric, making the dashboard appear recovered even though real traffic is still absent. The alert ends up triggering the very signal it monitors.

If automated remediation is required, strictly separate synthetic checks from business traffic, use separate metrics, and never spoof business events.

### 3.5. Loops from Overly Broad Listeners

A listener subscribes to all events or many unrelated events and publishes an aggregate event. A small change in another module can trigger the listener unexpectedly.

Avoid `@EventListener(Object.class)` style listeners for observability. Subscribe to the exact event type and module scope, or use Observation/MeterRegistry to measure operations directly at execution points.

## 4. Safe Architecture: Telemetry as a Passive Observation Branch

A clean flow can be represented as follows:

```mermaid
flowchart LR
    CMD["Business command"] --> UC["Use case"]
    UC --> TX["Commit transaction"]
    TX --> EVT["Domain event"]
    EVT --> L["Business listeners"]
    L --> NEXT["Business effects / next events"]

    UC -. "observation context" .-> OBS["Micrometer Observation"]
    EVT -. "publication measurement" .-> MET["Micrometer Counter"]
    L -. "duration / outcome" .-> MET
    UC -. "diagnostic context" .-> LOG["Structured logs"]
    OBS --> TRACE["Tracing backend"]
    MET --> PROM["Metrics backend"]
    LOG --> LOGS["Log backend"]
```

The dashed lines represent the observation branch. They record activity from the business flow without publishing new commands or domain events.

An observability handler may be invoked when an event is published or a listener finishes. That handler can update meters or write logs. Keep the logic brief, never invoke use cases, never mutate business data, and never emit other events.

## 5. Design Principles

### 5.1. Observe at Operation Boundaries

Wrap Observations/Timers around use cases, request handlers, or listeners you need to measure. Use stable operation names such as `orders.place`, `inventory.reserve`, and `payments.authorize`.

Do not create an event merely to signal that an operation started or finished when the system has no business need for that event. The Observation API already provides start/stop lifecycles for telemetry.

### 5.2. Do Not Use ApplicationEventPublisher for Telemetry

Do not inject `ApplicationEventPublisher` into a module just to publish `MetricRecorded`, `TraceCreated`, or `OperationObserved`. Use `MeterRegistry`, `ObservationRegistry`, or a logging API directly.

When telemetry needs to be shipped to another backend, use an appropriate exporter/collector. Never turn metric data into domain events for business modules to consume.

### 5.3. Keep Observability Handlers Free of Business Side Effects

An observation-only handler should limit itself to:

- Incrementing a counter or recording a timer.
- Attaching low-cardinality tags.
- Writing structured logs.
- Attaching trace/span context.
- Dispatching telemetry via a dedicated exporter.

Do not perform:

- Creating orders, reserving inventory, or authorizing payments.
- Updating business databases.
- Sending customer emails/SMS.
- Publishing domain events or commands.
- Calling business modules to query state.
- Retrying business actions when an exporter fails.

### 5.4. Separate Failure Domains

Failures in an exporter, log collector, or trace backend should not fail business use cases unless system policy dictates otherwise. Use registries/exporters with appropriate buffering and failure handling; never call remote telemetry endpoints synchronously inside a transaction.

### 5.5. Keep Cardinality Bounded

Use module identifiers, event types, operations, and outcomes with bounded value sets. Never attach order IDs, customer IDs, request IDs, or trace IDs as metric tags. Correlation IDs belong in logs/traces, not high-cardinality metric dimensions.

### 5.6. Single Owner for Business Decisions

If an event fails and needs retrying, the retry decision belongs to the listener/use case or configured event publication infrastructure. Telemetry only records attempts, durations, and failures. Never let a metrics listener re-emit an event because a counter did not increment.
## 6. Examples: Safe Instrumentation

### 6.1. Measuring a Use Case with the Observation API

You can wrap an Observation around an operation without publishing extra application events:

```java
@Service
class OrderApplicationService {

    private final ObservationRegistry observationRegistry;
    private final OrderService orderService;

    OrderApplicationService(
            ObservationRegistry observationRegistry,
            OrderService orderService
    ) {
        this.observationRegistry = observationRegistry;
        this.orderService = orderService;
    }

    Order place(PlaceOrderCommand command) {
        return Observation.createNotStarted(
                    "orders.place",
                    observationRegistry
                )
                .lowCardinalityKeyValue("module", "orders")
                .observe(() -> orderService.place(command));
    }
}
```

Observation has a start/stop lifecycle and can bridge to metrics/tracing via configured handlers. Operation names and low-cardinality key-values must be stable. Never add order IDs or customer IDs to low-cardinality tags.

The Observation wraps the use case to measure timing and establish trace context. It does not need to publish `OrderObserved` or invoke another listener.

### 6.2. Counting Domain Events with a Counter

If you need a custom application metric counting committed events, use a listener that only updates a Counter:

```java
@Component
class OrderPlacementMetrics {

    private final Counter orderPlacedCounter;

    OrderPlacementMetrics(MeterRegistry registry) {
        this.orderPlacedCounter = Counter.builder("orders.placed")
                .description("Number of committed order placement events")
                .tag("module", "orders")
                .register(registry);
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void record(OrderPlaced event) {
        orderPlacedCounter.increment();
    }
}
```

This listener only increments a meter. It does not inject `ApplicationEventPublisher`, call `OrderService`, or write to a business database.

Because it uses `AFTER_COMMIT`, the event must be published within an active transaction for the listener to fire under this lifecycle. If events may be published outside a transaction, define the semantics explicitly and select an appropriate listener phase.

This counter measures how many times the listener receives the event after commit in the running process. It does not guarantee unique order counts if events are redelivered or listeners re-run; nor is it a durable accounting source. If Spring Modulith already provides a suitable publication counter, consider using that framework metric instead of creating a redundant meter.

### 6.3. Using Built-in Spring Modulith Metrics

Spring Modulith records event publication metrics. The aggregate `module.events.published` metric can be used to observe event types/modules without creating a new telemetry event.

This metric reflects publication. It does not prove a listener completed successfully. When you need to track listener completion/failure, use the Event Publication Registry and appropriate lifecycle measurements; do not turn that state into a new domain event solely for dashboards to read.

### 6.4. Writing Structured Logs

Log directly at the operation or listener:

```java
private static final Logger log =
        LoggerFactory.getLogger(OrderApplicationService.class);

void logOrderPlaced(OrderPlaced event) {
    log.info(
        "Order placed: orderType={}, module={}",
        event.orderType(),
        "orders"
    );
}
```

If tracing is configured, trace/span context can be included in the logging correlation pattern or MDC per Spring Boot conventions. Avoid writing payloads, emails, access tokens, or sensitive IDs into logs without explicit justification and policy compliance.

Logging does not require publishing `LogWritten`. The log appender is responsible for shipping records to the log sink.

### 6.5. Customizing Spring Modulith Metrics Without Publishing Events

Spring Modulith provides the `ModulithEventMetricsCustomizer` extension point to add tags to individual event metrics:

```java
public record OrderPlaced(
        String orderNumber,
        String orderType,
        SalesChannel channel
) {
}

public enum SalesChannel {
    WEB,
    STORE,
    PARTNER
}

@Bean
ModulithEventMetricsCustomizer eventMetricsCustomizer() {
    return metrics -> metrics.customize(
        OrderPlaced.class,
        (event, meter) -> meter.tags(
            "sales.channel",
            event.channel().name().toLowerCase()
        )
    );
}
```

The customizer only adds dimensions to the meter via the extension point. Pick values from bounded sets such as `web`, `store`, `partner`. Do not publish events, call use cases, or add tags by order ID.

Note: this customizer applies to individual event metrics. Do not assume custom tags automatically appear on the aggregate `module.events.published` metric.

## 7. Loop Examples and Fixes

### 7.1. Wrong: Telemetry Listener Publishes a New Event

```java
@Component
class OrderTelemetryListener {

    private final ApplicationEventPublisher publisher;

    OrderTelemetryListener(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @EventListener
    void on(OrderPlaced event) {
        publisher.publishEvent(
            new OrderObserved(event.orderNumber())
        );
    }
}
```

If `OrderObserved` exists solely to record metrics or logs, this new event adds no business value. It inflates event publications, adds listener dispatch overhead, and risks triggering unintended reaction chains.

### 7.2. Wrong: Telemetry Event Loops Back into Business Flow

```java
@Component
class OrderObservedListener {

    private final ApplicationEventPublisher publisher;

    OrderObservedListener(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @EventListener
    void on(OrderObserved event) {
        // Anti-pattern example: republishing a business event from a telemetry event.
        publisher.publishEvent(
            new OrderPlaced(event.orderNumber())
        );
    }
}
```

This chain can create an endless loop if the first listener keeps emitting `OrderObserved`. In a real system, the loop may cross multiple modules, making it harder to spot right away.

### 7.3. Fix: Remove the Telemetry Event and Write Directly to a Meter

```java
@Component
class OrderTelemetryListener {

    private final Counter counter;

    OrderTelemetryListener(MeterRegistry registry) {
        this.counter = Counter.builder("orders.observed")
                .tag("module", "orders")
                .register(registry);
    }

    @EventListener
    void on(OrderPlaced event) {
        counter.increment();
    }
}
```

`orders.observed` in this example is an application metric. If a metric is meant to count how many times an event is published, pick the right measurement point and semantics; a receiving listener counts listener deliveries, which does not necessarily equal publisher call count.

### 7.4. Wrong: Calling a Monitoring Service Synchronously in a Listener

```java
@EventListener
void on(OrderPlaced event) {
    monitoringClient.sendEvent(
        "order-placed",
        event.orderNumber()
    );
}
```

If the monitoring endpoint slows down or times out, the listener can stall or fail. When the listener participates in a transaction or event publication lifecycle, telemetry failures can affect processing latency and retries.

### 7.5. Fix: Use a Registry/Exporter

Write metrics to the in-process MeterRegistry. The registry/exporter handles shipping data via the configured pull or push mechanism. Never call remote backends directly from business listeners.

If a telemetry exporter fails, report exporter health via dedicated health/metrics signals and let the telemetry pipeline's failure policy handle it. Never retry a business command just because a metric failed to send.

## 8. Common Sources of Feedback Loops

| Source | How It Creates a Loop | How to Prevent It |
| --- | --- | --- |
| Event listener | Observing listener publishes a new event | Record meters/logs directly |
| Observation handler | Handler publishes an application event when a span ends | Handler only records telemetry |
| Metrics exporter | Each scrape triggers a domain event | Exporter only reads the registry |
| Logging appender | Logs errors about the appender itself endlessly | Separate fallback, bound/suppress recursive logs |
| Retry handler | Retries entire listener because telemetry endpoint timed out | Isolate telemetry errors from business retries |
| Alert remediation | Alert emits business events to boost metrics | Use separate synthetic metrics and controlled workflows |
| Broad event listener | Captures all events and emits summary events | Subscribe to exact type, module, and purpose |
| Audit listener | Audit events get audited as business events | Classify audit pipeline and exclude self-emitted events |

### 8.1. Observation Handlers Must Only Handle Telemetry

The Observation API can register handlers notified when an observation starts, stops, or errors. Custom handlers are an easy place to introduce side effects accidentally.

Never call `ApplicationEventPublisher.publishEvent` from a handler just to persist an observation as an event. Record data to meters, tracing exporters, or log sinks instead. If legal/business audit records must be saved, model that as an explicit use case with clear retry policies and ownership.

### 8.2. Exporters Must Not Drive Business Flow

Prometheus normally scrapes a metrics endpoint. Scraping is a read operation and should never emit events or mutate state. With push exporters, dispatching batches likewise stays inside the telemetry pipeline.

Never implement `/actuator/prometheus` with logic that calls business services, queries individual orders, or publishes events on scrape. Metrics endpoints should serve snapshots of the meter registry.

### 8.3. Alerts and Auto-Remediation Must Stay Separate

Alerts can notify on-call operators. If auto-remediation exists, design a dedicated automation/workflow with:

- Clear triggers and loop prevention.
- Execution count limits.
- Idempotency.
- An audit trail.
- Stop conditions and rollback.
- Clear separation between synthetic traffic and business traffic.

Never let an alert fabricate business events just to turn a dashboard green again.
## 9. Transactions, Retries, and Idempotency

### 9.1. Place Measurement Points at the Right Lifecycle Phase

An event can be published before a transaction commits. If a metric increments immediately at publish time, it measures publication attempts/registrations per meter semantics. If it increments only after commit, it measures event notifications reaching the post-commit phase in the current process.

Do not reuse the same metric name for two different lifecycle points. Your catalog must specify whether a metric increments when the publisher calls publish, when the transaction commits, when the listener starts, when the listener completes, or when the listener fails. These are distinct measurements. Dashboards should not lump them into one generic "event success count."

### 9.2. Retries Belong to Business Processing

Retries may be necessary when a listener invokes downstream services or writes business state. Retry policies need maximum attempts, backoff, error classification, and terminal states.

Telemetry must never govern business listener retries. If an exporter fails, that is a telemetry error. If a listener fails to update inventory, that is a business processing error. The two failure classes require separate metrics, alerts, and retry policies.

### 9.3. Listeners Must Be Idempotent Under Redelivery

An event may be redelivered due to crashes, retries, or the publication registry mechanism. Business listeners must enforce idempotency suited to the use case. Incrementing a metric does not make a handler idempotent.

If a counter increments each time a listener is invoked, the number reflects processing/delivery attempts, not necessarily unique events. To measure unique events, you need an identifier and a data source with deduplication semantics; do not put event IDs into metric tags.

### 9.4. Do Not Replay Events to Fix Metrics

If a counter misses counts due to a process restart or exporter data loss, never replay domain events to "make up the numbers." In-memory counters and durable event data have different lifecycles.

When exact numbers are needed for business reconciliation, query business data sources or an appropriate event store/publication registry. Metrics primarily serve trend observation and operations.

## 10. Async Processing and Context Propagation

### 10.1. Async Does Not Turn Telemetry into Business Events

A listener may run on a different executor thread. Observation/tracing context must propagate across async boundaries so spans and correlation contexts stay linked. Context propagation transfers context—it does not publish domain events.

For example, configure an executor with a task decorator to propagate context properly:

```java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(200);
    executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
    executor.initialize();
    return executor;
}
```

Use executors and context propagation aligned with your running Spring Boot/Micrometer version. Never invent an extra event merely to carry a trace ID across threads.

### 10.2. Do Not Hold Transactions Open Waiting for Telemetry

Never call a log backend, trace collector, or monitoring HTTP endpoint synchronously inside a business transaction. Network waits increase latency and can turn observability outages into transaction failures.

Prefer writing to the in-process MeterRegistry/ObservationRegistry and letting exporters ship data through their designed mechanisms. If the telemetry backend pauses temporarily, buffering/dropping/retrying belongs to the telemetry pipeline.

### 10.3. Context Is Not Business Payload

Trace IDs, span IDs, and correlation IDs link logs and traces. They should not become domain event fields unless there is an explicit integration reason and a defined contract.

Never use trace IDs as metric tags. Trace context can be attached to logs or span links per tracing configuration.

### 10.4. Avoid Meaningless Nested Spans

If Observation/HTTP instrumentation already creates a span for an operation, do not add numerous near-identical spans just to "count" every callback. Pick meaningful span boundaries: use cases, listeners, or outbound calls. Spans should represent real work performed.

## 11. Testing to Catch Loops

### 11.1. Unit Testing Telemetry Listeners

Verify that a listener only updates meters:

```java
class OrderPlacementMetricsTest {

    @Test
    void recordsCounterWithoutCallingBusinessServices() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderPlacementMetrics listener =
                new OrderPlacementMetrics(registry);

        listener.record(new OrderPlaced("order-42", "STANDARD", SalesChannel.WEB));

        assertThat(
            registry.get("orders.placed").counter().count()
        ).isEqualTo(1.0);
    }
}
```

This test verifies the counter increments. The class design also checks dependencies: the telemetry listener needs no `ApplicationEventPublisher`, business repository, or state-mutating service.

### 11.2. Integration Testing Event Counts

With Spring Test, you can record application events in the test context and assert domain event publication counts:

```java
@SpringBootTest
@RecordApplicationEvents
class OrderObservabilityIntegrationTest {

    @Autowired
    ApplicationEvents applicationEvents;

    @Autowired
    OrderApplicationService orderService;

    @Test
    void placingAnOrderDoesNotPublishTelemetryBusinessEvents() {
        orderService.place(new PlaceOrderCommand("order-42"));

        assertThat(applicationEvents.stream(OrderPlaced.class))
                .hasSize(1);

        assertThat(applicationEvents.stream(OrderObserved.class))
                .isEmpty();
    }
}
```

`OrderObserved` is an anti-pattern event used to demonstrate that telemetry does not need to emit dedicated business events. If your system does not define that event, replace the second assertion with a check for whatever telemetry event type the team wants to forbid.

### 11.3. Checking Module Structure

You can run Spring Modulith module verification:

```java
ApplicationModules.of(Application.class).verify();
```

This check catches structural dependency violations between application modules and certain dependency cycles. It does not prove runtime event flows cannot loop. You still need integration or scenario tests for actual event chains.

### 11.4. Testing Telemetry Backend Failures

Simulate a slow or stopped exporter or log sink and verify:

- Use cases still complete according to chosen policy.
- Transactions are not held open waiting on telemetry.
- Business listeners do not retry merely because an exporter failed.
- No new domain events are published due to telemetry failures.
- Metrics/logs may be lost or delayed according to the documented failure policy.

### 11.5. Testing Processing Counts and Publication Counts Separately

Track event publication counts separately from listener start/completion/failure counts. Never infer listener success from publication counters. Under retries, listener invocation counts can exceed published event counts.
## 12. Investigating Feedback Loop Signs in Operations

### 12.1. Common Symptoms

- Event publication rate rises rapidly without an increase in user traffic.
- An event type appears repeatedly in traces/logs with the same correlation context.
- Listener invocation count far exceeds publication count.
- Queue backlogs or pending event publications grow.
- CPU/thread pools stay busy running listeners or exporters.
- The database repeatedly writes the same business state.
- Log volume spikes suddenly, especially logs from the error handler itself.
- Retry counts climb alongside telemetry backend timeouts.

A single symptom does not prove a loop exists. Correlate event types, modules, traces, deployment timing, and queue state.

### 12.2. Diagnostic Workflow

1. Identify the event type with an abnormal growth rate using the aggregate metric.
2. Group by `module.identifier` to locate the publishing module.
3. Open sample traces and look for repeating span chains.
4. Correlate logs by trace ID/correlation ID.
5. Inspect which listener publishes new events or invokes use cases.
6. Check retry policies and Event Publication Registry state.
7. Check whether exporters/log sinks have timeouts or backlogs.
8. Temporarily disable the suspected instrumentation/handler in a test environment to compare.
9. Fix the feedback path and add a regression test.

### 12.3. Distinguishing Valid Business Cascades from Loops

A chain like `OrderPlaced → StockReserved → PaymentAuthorized` can be a valid business process when each step has clear conditions, state transitions, and an endpoint.

A chain like `OrderPlaced → OrderObserved → OrderPlaced` created solely to record telemetry is a design loop. Inspect each event's purpose and module owner before concluding.

### 12.4. Using the Module Graph and Event Publication Registry Properly

The module graph shows which modules depend on which modules. The Event Publication Registry inspects publication lifecycles and listener completion/failure. Metrics reveal counts and rates; traces reveal the path of an operation; logs reveal step-by-step details.

Combine these sources to isolate root causes. Do not expect a single publication dashboard to answer both listener completion and business outcome questions on its own.

## 13. Performance and Reliability of the Observation Path

### 13.1. Keep Telemetry Operations Short

Incrementing an in-process counter or adding an observation key-value is usually much lighter than calling a remote service. Still, meter counts, tags, histogram buckets, and spans all incur CPU, memory, and network costs.

### 13.2. Avoid Creating Meters per Event Instance

Never create metric names or tags using order IDs, customer IDs, event UUIDs, or request IDs. Use event type/module as bounded dimensions; use traces/logs to investigate individual instances.

### 13.3. Do Not Log Full Payloads

Logging large payloads increases I/O, storage cost, and data exposure risk. Record only necessary diagnostic fields, normalized and compliant with security policies.

### 13.4. Configure Sampling Intentionally

Tracing can use sampling to bound overhead. Never work around sampling by publishing fake business events to "keep" a trace. Configure samplers according to your telemetry backend policy so important traces have the right chance of being retained.

### 13.5. Monitor the Telemetry Pipeline Itself

Monitor exporter queues, dropped spans, scrape failures, and log shipping errors using metrics dedicated to the telemetry pipeline. These metrics must remain telemetry; they must never trigger domain commands or events.

## 14. Lab: Eliminating an Order Observation Loop

### 14.1. Scenario

An application has three modules: `orders`, `inventory`, and `payments`. When an order is placed, `orders` publishes `OrderPlaced`. `inventory` reserves stock and publishes `StockReserved`. `payments` authorizes payment and publishes `PaymentAuthorized`.

The team wants to measure event counts per type, listener processing durations, and logs with trace IDs. One developer proposes emitting an `OrderObserved` event after each event so an analytics module can receive it and increment metrics.

### 14.2. Analyzing the Initial Design

```mermaid
flowchart TD
    OP["OrderPlaced"] --> O["Order listener"]
    O --> OO["OrderObserved"]
    OO --> A["Analytics listener"]
    A --> OP2["OrderPlaced"]
    OP2 --> O
```

This is a loop because the analytics listener republishes a domain event and re-triggers the original listener. Counting metrics does not require a new event.

### 14.3. Redesigning the Flow

- Keep domain events dedicated to the business flow.
- Use `module.events.published` to observe publications by event type/module.
- Use Observation around use cases and listeners to measure duration.
- Use structured logs carrying trace/correlation context.
- Where a custom metric is needed, have the listener only update MeterRegistry.
- Never call monitoring services synchronously inside transactions.
- Do not publish `OrderObserved`.

```mermaid
flowchart LR
    OP["OrderPlaced"] --> INV["Inventory listener"]
    INV --> SR["StockReserved"]
    SR --> PAY["Payment listener"]
    PAY --> PA["PaymentAuthorized"]

    OP -.-> MET["Event metrics"]
    INV -.-> OBS["Listener observation"]
    PAY -.-> OBS
    OBS --> TRACE["Trace backend"]
    MET --> PROM["Prometheus"]
```

### 14.4. Completion Criteria

1. Every business event step has a clear purpose and owner.
2. No telemetry events appear in the event chain.
3. Publication metrics increment with real events.
4. Listener duration is measured separately.
5. Traces link steps across async boundaries where present.
6. Exporter timeouts do not cause business listeners to retry.
7. Module verification and integration tests pass.
8. Dashboards distinguish publications, listener outcomes, and scrape health.

## 15. Common Mistakes

1. **Creating an event just to record a metric.** Use MeterRegistry or the Observation API.
2. **Telemetry listener calling back into a use case.** Keep handlers limited to reading the event and writing telemetry.
3. **Putting remote monitoring calls inside a transaction.** Record telemetry in-process and export separately.
4. **Retrying business events due to exporter errors.** Separate failure domains and retry policies.
5. **Treating publication counters as listener success.** Measure publication and completion separately.
6. **Using catch-all event listeners.** Subscribe to the exact type and scope.
7. **Using trace IDs as metric tags.** Keep correlation IDs in logs/traces.
8. **Letting an error handler log its own errors infinitely.** Add fallbacks and recursion guards.
9. **Using synthetic events to push dashboard metrics back up.** Separate synthetic telemetry from business traffic.
10. **Assuming an acyclic module graph means runtime event flows cannot loop.** Test runtime event chains separately.
11. **Measuring unique events via listener invocation counts.** Redelivery/retries can inflate invocation counts.
12. **Adding numerous spans for every callback.** Choose meaningful operation boundaries.

## 16. Self-Assessment Questions

1. How do domain events, business commands, and telemetry signals differ?
2. Why must instrumentation be treated as code executing inside the application?
3. How does a direct loop between two listeners form?
4. How can an exporter timeout trigger listener retries?
5. Why should you not publish `OrderObserved` solely to record a metric?
6. How does the Observation API measure operations without requiring application events?
7. When should `@TransactionalEventListener(AFTER_COMMIT)` be used to record a counter?
8. Does that counter measure unique events or listener invocation count?
9. Why should you not call a monitoring HTTP endpoint synchronously inside a transaction?
10. Which metric family does Spring Modulith's customizer add tags to?
11. Why does `module.events.published` not prove listener completion?
12. Should trace IDs live in metrics, logs, or traces?
13. Does module verification prove runtime event flows cannot loop?
14. What should you test when the telemetry backend stops responding?
15. Which symptoms suggest an event feedback loop is occurring?
16. How do you distinguish a valid business event cascade from an observability loop?
17. Why should you not replay events to make up for missing metrics?
18. During an investigation, how should you combine the module graph, metrics, traces, logs, and publication registry?

## 17. Official References

- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, listener lifecycles, and event processing.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): event publication metrics and observability support.
- [Spring Modulith — Application Module Verification](https://docs.spring.io/spring-modulith/reference/verification.html): checking module structure and dependency cycles.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Observation, metrics, tracing, and context propagation.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle, conventions, and handlers.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): recording event occurrence counts.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): listeners bound to transaction phases.
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): publishing and handling application events.

> **Key takeaway:** The observability path should be a passive branch: read operations/events and record metrics, logs, or traces. Never publish domain events, call use cases, or retry business actions just because an exporter failed. Measure publication, listener completion, and business outcomes as distinct measurements; test runtime event chains even after the module graph passes verification.
