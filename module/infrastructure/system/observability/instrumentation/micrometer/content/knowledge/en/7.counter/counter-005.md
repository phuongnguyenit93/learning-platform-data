# Counting Succeeded, Failed, or Rejected Outcomes

A Micrometer Counter is used to count events that have occurred. In business processing, a Counter can record how many times an operation completes successfully, fails due to a technical error, or is rejected according to business rules. These three outcomes must be categorized clearly so dashboards accurately reflect application behavior.

A common design uses a single meter name, such as **orders.process**, together with a **result** tag having the values **success**, **failure**, and **rejected**. Each processing execution records only one final outcome. This organization makes it easy to compare outcomes within the same metric group, calculate success ratios, and detect error trends while keeping the tag key set stable.

## 1. Counters Measure Cumulative Events

A Counter is a meter whose value increases as events are recorded. Each call to **increment()** increases the count by one. A Counter's value must not decrease; a Counter is suited for how many times something happened, for example:

- Number of orders successfully created.
- Number of times order processing encountered a technical error.
- Number of requests rejected due to invalid data.
- Number of messages consumed or calls made to a dependency.
- Number of records processed if each update represents completed records.

A Counter is typically stored as a cumulative value over the process lifecycle. When the application restarts, the in-memory value in the new process starts over with the new registry. The monitoring system must handle this reset when calculating rates or increases over a time interval.

~~~java
Counter completedOrders = Counter.builder("orders.created")
    .description("Number of orders successfully created")
    .register(meterRegistry);

completedOrders.increment();
~~~

This snippet increments the counter once after an order is successfully created. The meter name describes the counted event; the description helps operators understand the metric when inspecting the registry or backend metadata.

A Counter can be incremented by a positive amount when a single update represents multiple events, such as a batch successfully processing 20 records. In that case, name and describe the meter so readers understand the counting unit is records, not batches. Do not use a Counter to subtract existing counts or represent current state.

## 2. Categorizing Business Outcomes

To count outcomes, first agree on the meaning of each outcome. A common classification is:

| Outcome | Meaning | Example |
|---|---|---|
| **success** | Operation completed as requested | Order created and persisted successfully |
| **failure** | Operation did not complete due to a technical or execution error | Timeout calling payment service, database error |
| **rejected** | Request rejected according to business rules or policies | Missing required information, quota exceeded, disallowed state |

**rejected** must be distinguished from **failure**. An invalid request being rejected can be an expected business outcome, not necessarily a system incident. Lumping all rejections into failure inflates the technical error rate and makes alerts fail to accurately reflect service health.

The three outcomes must have clear definitions and be mutually exclusive at the measured boundary. For an order processing operation, the application should record exactly one of the three outcomes. If an additional status such as **cancelled** is needed, decide whether it is a separate outcome or belongs to a different business group before adding it to the schema.

Distinguish the subject being counted:

- **Request**: each HTTP request records one outcome.
- **Attempt**: each execution attempt is recorded, including retries.
- **Operation**: one logical business operation may consist of multiple attempts.
- **Item**: each record or data unit processed.

Do not use a single meter with multiple interpretations. If you need to count both attempts and the final operation, create meters with distinct names, such as **orders.process.attempts** and **orders.process**, so readers do not confuse the units.

## 3. Using One Counter Name with a result Tag

You can use a single meter name and a **result** tag to classify outcomes. All outcomes share the same set of tag keys; only the value of **result** changes.

~~~java
public enum OrderOutcome {
    SUCCESS("success"),
    FAILURE("failure"),
    REJECTED("rejected");

    private final String tagValue;

    OrderOutcome(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
~~~

The instrumentation component pre-registers the required Counters:

~~~java
public final class OrderMetrics {

    private final Counter success;
    private final Counter failure;
    private final Counter rejected;

    public OrderMetrics(MeterRegistry registry) {
        this.success = Counter.builder("orders.process")
            .description("Number of order processing outcomes")
            .tag("result", OrderOutcome.SUCCESS.tagValue())
            .register(registry);

        this.failure = Counter.builder("orders.process")
            .description("Number of order processing outcomes")
            .tag("result", OrderOutcome.FAILURE.tagValue())
            .register(registry);

        this.rejected = Counter.builder("orders.process")
            .description("Number of order processing outcomes")
            .tag("result", OrderOutcome.REJECTED.tagValue())
            .register(registry);
    }

    public void record(OrderOutcome outcome) {
        switch (outcome) {
            case SUCCESS -> success.increment();
            case FAILURE -> failure.increment();
            case REJECTED -> rejected.increment();
        }
    }
}
~~~

The Counters share the name **orders.process** and the key **result**. The registry distinguishes each meter by its tag value. Pre-registration helps the schema appear consistently right from startup, even when an outcome has not yet occurred within the observation interval.

In a Spring Boot application, **MeterRegistry** is typically configured and managed as a bean. Inject the registry into the instrumentation component via constructor injection. Do not create a separate registry in each service or request, because data can become scattered across multiple registries and fail to be scraped by the backend as expected.

## 4. Recording Exactly One Final Outcome

The Counter recording point should sit at the boundary where the application can determine the operation's outcome. For example, an order processing service can record success when the business operation completes, rejected when business rules reject the request, and failure when execution encounters an error.

~~~java
public Order create(CreateOrderCommand command) {
    try {
        Order order = orderService.create(command);
        orderMetrics.record(OrderOutcome.SUCCESS);
        return order;
    } catch (OrderRejectedException exception) {
        orderMetrics.record(OrderOutcome.REJECTED);
        throw exception;
    } catch (RuntimeException exception) {
        orderMetrics.record(OrderOutcome.FAILURE);
        throw exception;
    }
}
~~~

This example illustrates outcome classification at a single handling point. In a real application, adapt exception types and catch boundaries to the service contract. If the business layer returns a rejection result as an object instead of throwing an exception, inspect that result and record **REJECTED** in the corresponding branch.

Several rules help prevent miscounting:

- Record exactly one outcome for each chosen processing unit.
- Record success only after the operation has actually completed according to the business definition.
- Do not record failure and then also record success for the same logical operation if the failure was just an attempt that succeeded on retry.
- If measuring attempt counts, use a separate meter for attempts and record each attempt according to that definition.
- Do not record the Counter in both the controller and the service if both describe the same event; this causes double counting.
- Ensure rejection and error branches pass through the common recording point, even when exceptions propagate upward.

### Retries and Final Outcome

Suppose an order is attempted three times: two timeouts, and the third succeeds. If the Counter **orders.process** describes the final outcome of a logical operation, increment **success** only once. If you want to know how often a dependency times out, record a separate Counter for attempts or dependency errors.

| Meter meaning | Events counted in the retry example |
|---|---:|
| **orders.process** with **result=success** | 1 successful operation |
| **orders.process.attempts** | 3 attempts |
| **orders.dependency.errors** with **dependency=payment** | 2 timeouts if both attempts timed out |

The meter name and description should clearly state whether they count operations, attempts, or items. Otherwise, metrics across dashboards will be difficult to reconcile.

## 5. Keeping Tag Keys Uniform and Values Bounded

For a single meter name, every outcome must use the same set of tag keys. For example, if **orders.process** uses **result** and **channel**, then success, failure, and rejected must all include both keys. Do not add an **exception** tag only on the failure branch.

Tag values should be constrained to a finite set:

| Key | Allowed values |
|---|---|
| **result** | **success**, **failure**, **rejected**, optionally **unknown** if a fallback is needed |
| **channel** | **web**, **mobile**, **batch**, **unknown** |

Do not use exception messages, request IDs, order IDs, or URLs containing identifiers as tags. These values can generate a very large number of time series. If you need to analyze the detailed root cause of a specific execution, traces or structured logs are more suitable.

Example of recording a Counter with two tags:

~~~java
registry.counter(
    "orders.process",
    "result", outcome.tagValue(),
    "channel", normalizeChannel(channel)
).increment();
~~~

**normalizeChannel** must map every input value into the defined value set. Even when **channel** is missing, the meter must still have the **channel** key with a value such as **unknown**. This rule keeps a consistent schema across all meters with the same name.

## 6. Counter, Timer, and Gauge Have Different Roles

A Counter is suited for counting events, a Timer is suited for measuring duration and how many times an activity occurs, and a Gauge is suited for reading a current value.

| Question | Meter to use | Example |
|---|---|---|
| How many times did processing succeed? | Counter | **orders.process{result="success"}** |
| Is the failure rate rising or falling? | Counter combined with a rate query | Failures per second over 5 minutes |
| How long does one processing execution take? | Timer | **orders.process.duration** |
| How many orders are currently waiting? | Gauge | **orders.pending** |
| How many times has the Timer recorded? | **Timer.count()** | Number of timed executions |

A Timer already provides the number of recordings via **count()** alongside duration data. If the goal is solely to count how many times a timed activity ran, there is no need to add a duplicate Counter without a reason. A separate Counter remains useful when counting an event with different semantics from the Timer call, such as the final business outcome.

Do not use a Counter to track in-flight requests or current connections, because those values can rise and fall. Use a Gauge or a specialized meter for current state.

## 7. Reading count, rate, and increase

A Counter's **count()** value is the total number of increments since the meter started in the current process. In operations, you usually need the event rate rather than looking only at the cumulative total.

With a Prometheus backend, a registry may convert the name **orders.process** into an exported name such as **orders_process_total**. The exact name depends on NamingConvention and exporter configuration. The following query examples assume it is exported that way:

~~~promql
sum by (result) (
  rate(orders_process_total[5m])
)
~~~

This expression calculates the average rate of increase over a 5-minute window and groups by outcome. You can use **increase** to estimate the total number of events over an interval:

~~~promql
sum by (result) (
  increase(orders_process_total[1h])
)
~~~

To calculate the failure ratio out of total outcomes:

~~~promql
sum(rate(orders_process_total{result="failure"}[5m]))
/
sum(rate(orders_process_total[5m]))
~~~

If total traffic is 0, the ratio expression may not produce a useful value; dashboards should handle the case of missing samples or a zero denominator. With multiple instances, aggregate series before computing the ratio so it reflects the whole service. Do not average per-instance ratios when traffic differs significantly between instances.

**rate** and **increase** handle Counter resets caused by process restarts within the scrape data Prometheus observes. They help analyze cumulative metrics, but they do not turn an in-memory Counter into a durable transaction ledger.

## 8. A Counter Is Not a Transaction Ledger

Counters serve operational observability. Values can be lost when a process stops, when a registry is replaced, or when data has not yet been exported. Therefore, do not use a Counter as the sole data source for accounting, payment reconciliation, or business reports requiring long-term storage accuracy.

Also consider when a Counter increments during a database transaction. If a Counter increments before the transaction commits and the transaction later rolls back, metrics can record a successful operation even though the business data was not persisted. If the metric needs to describe committed results, record it after commit using an appropriate transaction synchronization mechanism. Even so, metrics can still miss updates if the process crashes between commit and the Counter increment; strict consistency requirements must be solved with durable business data or the outbox pattern, not by relying on Counters.

## 9. Testing Counters per Outcome

Use SimpleMeterRegistry to verify counts and tags for each outcome without connecting to an external backend.

~~~java
@Test
void recordsEachOrderOutcomeWithTheExpectedTag() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        OrderMetrics metrics = new OrderMetrics(registry);

        metrics.record(OrderOutcome.SUCCESS);
        metrics.record(OrderOutcome.SUCCESS);
        metrics.record(OrderOutcome.FAILURE);
        metrics.record(OrderOutcome.REJECTED);

        assertEquals(
            2.0,
            registry.get("orders.process")
                .tag("result", "success")
                .counter()
                .count()
        );

        assertEquals(
            1.0,
            registry.get("orders.process")
                .tag("result", "failure")
                .counter()
                .count()
        );

        assertEquals(
            1.0,
            registry.get("orders.process")
                .tag("result", "rejected")
                .counter()
                .count()
        );
    }
}
~~~

This test verifies that each outcome branch increments the right Counter. You can expand tests to verify:

- Each operation records only one final outcome.
- A retry does not increment the final outcome multiple times.
- Tag values always belong to the specified set.
- Meters with the same name share the same set of tag keys.
- A rejected branch is not counted as a technical failure.
- The Counter-recording component does not create a new registry or close the injected registry.

When running integration tests with Prometheus or another backend, also verify the exported metric names, tags/labels, and how the backend handles resets. Testing with SimpleMeterRegistry only confirms in-memory registration and increment logic.

## 10. Common Pitfalls

| Mistake | Impact | Fix |
|---|---|---|
| Counting success before business logic finishes | Reports success even though the operation may still fail | Record after the final outcome is determined |
| Merging rejected into failure | Technical error rate is inaccurate | Separate outcomes by business meaning |
| Recording the same event across multiple layers | Counter increments multiple times | Choose a single instrumentation boundary |
| Counting every retry into the final outcome Counter | Inflates failure count even when the operation succeeded | Separate attempts and operations |
| Using a Counter for current quantities | Cannot decrease when state changes | Use a Gauge |
| Putting exception messages into tags | Cardinality grows rapidly | Use bounded error categories |
| Using the same name for events with different meanings | Dashboards and alerts become misleading | Name meters separately by counting unit |
| Using a Counter as durable transaction data | Data loss or drift when the process stops | Store business state in durable storage |

## 11. Implementation Checklist

Before introducing outcome Counters into an application, confirm:

- [ ] The counting unit is clearly defined as request, attempt, operation, or item.
- [ ] **success**, **failure**, and **rejected** have clear business definitions.
- [ ] Outcomes are mutually exclusive at the measurement boundary and one operation records one final outcome.
- [ ] Counters increment only when the event actually occurs.
- [ ] The same meter name uses the same set of tag keys across all branches.
- [ ] Tag values form a finite set and contain no individual identifiers or free-form messages.
- [ ] Retries are measured separately if attempt counts need analysis.
- [ ] Counters are not duplicated with Timers or instrumentation at other layers.
- [ ] Dashboard queries use rate/increase aligned with the goal.
- [ ] Metrics are not used in place of transaction data requiring durable storage.

Counters help applications answer how many events succeeded, failed, or were rejected. To keep metrics trustworthy, define outcomes and counting units first, record once at the business boundary, keep tags stable, and use rate queries to read trends. When done this way, Counters become useful operational signals for tracking traffic, processing quality, and service health.
