# Cumulative Values, Process Lifetime, and Event Occurrence Rates

A Counter in Micrometer is used to count how many times an event occurs. A Counter's value increases over time and does not decrease during the meter's lifecycle. For example, an application can count created orders, failed authentications, or processed messages.

A Counter's value inside a process is the total number of recordings since the meter was created or the registry started operating. When the process restarts, the in-memory counter usually starts over from the beginning. Therefore, the cumulative value at a point in time and the event occurrence rate are two different perspectives: count tells you the total number of events the process has recorded, whereas rate tells you how fast events are occurring over a time interval.

Understanding these two concepts properly helps build meaningful dashboards and alerts, especially when an application runs multiple instances or is frequently redeployed.

## 1. What Does a Counter Represent?

A Counter is a monotonic meter: its value only increases when the application records events. With the Micrometer API, you can increment by one unit or by a positive amount:

~~~java
Counter ordersCreated = meterRegistry.counter("orders.created");

ordersCreated.increment();
ordersCreated.increment(3.0);
~~~

After these two calls, the Counter has increased by a total of four units. The value does not represent the current state of the system; it represents the total number of events recorded over the meter's lifecycle.

Examples well suited for a Counter:

- Number of accepted orders.
- Number of successfully sent messages.
- Number of rejected authentications.
- Number of cache misses.
- Number of completed background jobs.

The event needs a clear definition. For example, `orders.created` might only increment when an order has been successfully created and recorded at the chosen business point. If the Counter increments before the data save operation succeeds, the measurement may include failures.

A Counter is not suitable for representing:

- Number of currently open connections.
- Number of jobs waiting in a queue.
- Number of users currently online at this moment.
- Amount of memory currently in use.
- Number of items currently present in a cache.

These are states that can rise or fall. Use a Gauge to observe current values. If you need to count state transitions—such as the number of times a connection was opened—that is again an event suited for a Counter.

## 2. Cumulative Values Within a Process Lifecycle

A Counter typically accumulates from the moment the meter is registered in the process. For example, one instance of an order processing service might record:

| Point in time | New events | Counter value |
|---|---:|---:|
| When process starts | 0 | 0 |
| After the first order | 1 | 1 |
| After the next three orders | 3 | 4 |
| After the next two orders | 2 | 6 |

A value of six means the instance has recorded six events since the counter started. It does not mean the system only has six orders in the database.

Example of a measurement component:

~~~java
@Component
final class OrderMetrics {
    private final Counter created;

    OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
                .description("Number of orders created successfully")
                .register(registry);
    }

    void recordCreated() {
        created.increment();
    }
}
~~~

The business service calls `recordCreated()` at the exact point where the event is considered to have occurred:

~~~java
@Service
final class OrderService {
    private final OrderRepository repository;
    private final OrderMetrics metrics;

    OrderService(OrderRepository repository, OrderMetrics metrics) {
        this.repository = repository;
        this.metrics = metrics;
    }

    Order create(CreateOrderCommand command) {
        Order saved = repository.save(Order.from(command));
        metrics.recordCreated();
        return saved;
    }
}
~~~

In this example, the Counter increments after the save operation returns successfully. The recording location must reflect the business definition of the event. If the business considers an order created when the transaction commits, consider recording after commit or via an appropriate event mechanism to avoid counting rolled-back transactions.

### Counters Reset When a Process Restarts

Micrometer Counters are typically stored in process memory. When the JVM stops and a new process starts, the new registry creates new meters; the in-memory cumulative value from the previous process is not automatically restored.

For example, an instance may go through these phases:

~~~text
Process A: 0 -> 10 -> 25 -> stopped
Process B: 0 -> 4 -> 9 -> continues running
~~~

The drop from 25 to 0 is a consequence of the new process starting a new lifecycle. It is not a business event reducing the number of created orders.

This matters when reading charts. Looking at a raw Counter series, you may see the value drop after a restart. Backends such as Prometheus detect Counter resets so functions like `rate()` and `increase()` calculate properly across reset points.

An in-application Counter is process telemetry, not a durable ledger. If the application stops abruptly before the next scrape, some in-memory increments may not yet have been observed by the backend. Do not use a Counter as the sole data source for invoicing, payments, auditing, or business reconciliation. That data must be persisted using the business system's durable storage mechanisms.

## 3. Distinguishing Count and Rate

Count and rate answer two different questions:

- **Count:** how many events have been recorded over an interval or over the meter's lifecycle?
- **Rate:** at what speed are events occurring per unit of time?

Suppose an instance records 600 events in 10 minutes. The total count is 600; the average rate over that interval is:

\[
\text{rate} = \frac{600\ \text{events}}{600\ \text{seconds}} = 1\ \text{event/second}
\]

If 600 events occurred in a burst during the first minute and zero events occurred during the remaining nine minutes, the count is still 600, but the rate changes significantly across time windows. Therefore, rate charts are useful for tracking traffic and detecting spikes.

| Quantity | Meaning | Operational question |
|---|---|---|
| Counter count | Total recorded events | How many events has this instance processed since starting? |
| Increase over an interval | Estimated number of events in the window | How many events occurred in the last 15 minutes? |
| Rate | Average number of events per unit of time | How many events per second is the system processing? |

Do not divide the current Counter value by uptime and treat that as the current rate. That division only yields the average rate since the meter started, which can mask recent changes. Use rate over a time window aligned with your observability goal.

## 4. Recording Counters at the Right Time and Exactly Once

A Counter should increment when the event reaches the state required by the measurement definition. Placing the increment in the wrong location will cause metrics to fail to reflect actual behavior.

Example:

~~~java
PaymentResult result = paymentGateway.charge(command);

if (result.isApproved()) {
    approvedPayments.increment();
} else {
    declinedPayments.increment();
}
~~~

In this example, two Counters distinguish business outcomes. If you want to share one meter, you can add an `outcome` tag with a bounded set of values:

~~~java
Counter approved = Counter.builder("payments.processed")
        .tag("outcome", "approved")
        .register(registry);

Counter declined = Counter.builder("payments.processed")
        .tag("outcome", "declined")
        .register(registry);
~~~

Both approaches can be used. Using one name with a tag is often convenient for aggregate queries by outcome; separate names can be easier to read in systems with separate metric conventions. Choose one consistent approach for the same group of metrics.

### Avoiding Double Counting Due to Retries

A request may be retried multiple times. Decide whether you want to count attempts or final successful business outcomes.

- If you want to count every gateway call, increment the Counter on each call.
- If you want to count approved transactions, only increment after receiving an approved result per the business definition.
- If retries can cause multiple processings of the same event, use idempotency or business event mechanisms to ensure the recording location is accurate.

Do not increment Counters in the controller, service, and repository layers for the same event and then add those meters together as if they were three distinct event types. Every measurement must have a clear boundary.

### Counters and Concurrent Processing

Micrometer designs meters to be updated from concurrent threads. Applications can call `increment()` from multiple threads without manually guarding a shared integer variable. However, you must still place the increment at the right business point and avoid duplicate recording caused by retry logic or repeated calls.

## 5. How to Use Counter Alongside Timer

A Timer also has a count: the number of times an operation was recorded. A Timer also stores total duration and can provide distributions or histograms depending on configuration.

If the question is "how many payment calls were made and how long did they take?", a Timer is usually sufficient:

~~~java
Timer authorization = Timer.builder("payment.authorization")
        .register(registry);

authorization.record(() -> paymentGateway.authorize(command));
~~~

There is no need to create an additional Counter just to count the exact same number of `payment.authorization` recordings. A separate Counter is useful when it represents a different event, such as the number of approved transactions, policy rejections, or retries.

| Need | Suitable meter |
|---|---|
| Count the number of created orders | Counter |
| Count service calls and measure call duration | Timer |
| Count approved payments, independent of gateway call count | Counter |
| Measure the number of jobs currently waiting | Gauge |

Avoid recording two meters with the same meaning. Duplicate measurement makes dashboards harder to interpret and can lead operators to double-count metrics by mistake.

## 6. Converting Counters to Rates with Prometheus

With Prometheus, the registry typically exports a Counter as a cumulative time series, usually with a `_total` suffix. For example, the logical Counter `orders.created` may be exported as `orders_created_total`. The final name depends on the naming convention and registry version.

Prometheus scrapes Counter values periodically. Each sample is the cumulative value reported by the instance at scrape time. PromQL provides functions to compute over that series of samples.

### rate(): Average Rate Per Second

~~~promql
rate(orders_created_total[5m])
~~~

`rate()` estimates the average events per second over a five-minute window while handling Counter resets. The window must be long enough to contain multiple scrape samples. If the window is too short relative to the scrape interval, the result may be unstable or lack sufficient data.

To aggregate the rate across all instances:

~~~promql
sum(rate(orders_created_total[5m]))
~~~

This order matters: compute the rate on each time series first, then sum the rates. Each instance may restart at different times; `rate()` needs to see the reset on each individual series to calculate accurately.

### increase(): Event Count in a Window

~~~promql
increase(orders_created_total[1h])
~~~

`increase()` estimates the number of events occurring over one hour. Because Prometheus only samples periodically, the result can be a decimal number as the function extrapolates to the edges of the window. This is an estimated observability metric, not an exact transactional record.

Estimated total events across all instances:

~~~promql
sum(increase(orders_created_total[1h]))
~~~

### Rate by Tag

If the Counter has an `outcome` tag, Prometheus can export the corresponding label:

~~~promql
sum by (outcome) (rate(payments_processed_total[5m]))
~~~

This query shows the processing rate per outcome. Specific metric and label names must be verified at the scrape endpoint because the registry may normalize them.

### Failure Ratio

Suppose the Counter `payments.processed` has two values, `outcome=approved` and `outcome=declined`; you can calculate the declined ratio:

~~~promql
sum(rate(payments_processed_total{outcome="declined"}[5m]))
/
sum(rate(payments_processed_total[5m]))
~~~

If the denominator is zero, the expression does not produce a useful ratio. Dashboards or alerts should handle the no-traffic case, such as displaying no data or using conditional expressions consistent with operations team conventions.

## 7. Scrape Interval and Rate Calculation Windows

Prometheus does not observe every call to `increment()`. It only samples the Counter value during scrapes. Thus, the backend sees cumulative points spaced by the scrape interval, and then estimates the rate between those points.

Example with a 15-second scrape interval:

| Scrape time | Counter value |
|---|---:|
| 10:00:00 | 100 |
| 10:00:15 | 112 |
| 10:00:30 | 121 |
| 10:00:45 | 145 |

The samples show the Counter increased by 12, 9, and 24 over the three 15-second intervals. The corresponding average rates are 0.8, 0.6, and 1.6 events per second. Querying rate over a longer window smooths out short-term fluctuations.

Window selection depends on the goal:

- Short windows react quickly but are sensitive to jitter and low sample counts.
- Long windows are more stable but can delay recognition of sudden changes.
- Windows should align with the scrape interval and dashboard/alert evaluation intervals.

For traffic dashboards, a five-minute window is a common starting point. For alerting, choose a window suited to reaction time while avoiding false alarms caused by a single delayed scrape.

## 8. Multiple Instances and Counter Aggregation

In a multi-replica environment, each process has its own Counter. For example:

| Instance | Current Counter |
|---|---:|
| `orders-1` | 120 |
| `orders-2` | 95 |
| `orders-3` | 210 |

The sum of current sample values is 425, but that number only adds the cumulative values since each instance started. If one new instance was just created and two others have been running for days, this sum does not equal the total orders in the database or the system's entire historical order count.

To track system-wide throughput, calculate the rate per time series and then sum:

~~~promql
sum(rate(orders_created_total[5m]))
~~~

Do not sum raw Counters before applying `rate()`:

~~~promql
rate(sum(orders_created_total)[5m:])
~~~

The calculation above can hide individual instance resets because summing happens before the rate function analyzes the series. Keep each series separate until rate or increase has been calculated.

When `instance`, `pod`, or `service` labels exist, you can group by one dimension to investigate:

~~~promql
sum by (instance) (rate(orders_created_total[5m]))
~~~

This query helps spot an instance with abnormal throughput. However, avoid keeping labels whose values change continuously or generate an excessive number of time series.

## 9. Cardinality and Tags for Counters

Counters are typically categorized using tags with small value sets:

~~~java
Counter processed = Counter.builder("orders.processed")
        .tag("outcome", outcome)
        .tag("channel", channel)
        .register(registry);
~~~

Values like `outcome=success|failure` or `channel=web|mobile|partner` are controllable if the catalog is bounded.

Do not attach the following values to metric tags:

- Order ID or customer ID.
- Request ID, trace ID, or session ID.
- Email, phone number, or username.
- Full URLs with dynamic paths or query strings.
- Exception messages or arbitrary error strings.

If a Counter has 3 outcomes, 4 channels, and 5 regions, the maximum number of time series from these three dimensions can reach 60 per instance. Adding a dimension with millions of values causes the series count to grow out of control. Estimate cardinality from each tag's value count before deployment.

Keep meter names stable and place classification dimensions into tags. Do not create different names for each order or request.

## 10. Testing Counters

You can use `SimpleMeterRegistry` to verify that a Counter increments properly:

~~~java
class OrderMetricsTest {
    private final SimpleMeterRegistry registry = new SimpleMeterRegistry();

    @Test
    void incrementsWhenOrderIsCreated() {
        Counter counter = Counter.builder("orders.created")
                .register(registry);

        counter.increment();
        counter.increment(2.0);

        assertThat(counter.count()).isEqualTo(3.0);
    }
}
~~~

Beyond value checks, test event boundaries:

1. When an order is created successfully, the Counter increments exactly once.
2. When validation fails before order creation, the Counter does not increment.
3. When a transaction rolls back, the measurement is not recorded as if the order were created successfully if the event is defined as post-commit.
4. On retries, the Counter reflects what is meant to be measured: attempts or successful transactions.
5. Tags only use the defined value set.

With a Prometheus registry, integration tests are needed to verify exported names, labels, and Counter formatting. Unit tests with SimpleMeterRegistry do not prove that the backend receives the data properly.

## 11. Alerts and Dashboards Based on Counters

Raw Counters are often useful when investigating cumulative totals over an instance's lifecycle. For operational monitoring, rates and ratios are usually more useful because they reflect trends within a time window.

For example, a dashboard can display:

- Orders created per second.
- Processing failures per second.
- Error ratio out of total processings.
- Estimated events in 1 hour.

Processing rate query:

~~~promql
sum(rate(orders_processed_total[5m]))
~~~

Failure rate query:

~~~promql
sum(rate(orders_processed_total{outcome="failure"}[5m]))
~~~

Error ratio query:

~~~promql
sum(rate(orders_processed_total{outcome="failure"}[5m]))
/
sum(rate(orders_processed_total[5m]))
~~~

If you need to display a percentage, multiply the ratio result by 100. Clearly define whether the denominator includes all outcomes or only completed ones. If the denominator includes in-flight or skipped requests, the ratio will have a different meaning.

Do not alert solely on a Counter not increasing if the system naturally has no traffic at that time. You can combine conditions on expected traffic, health checks, or operating schedules. For services that should continuously receive requests, a period with zero events may warrant investigation, but it must be validated with operational context.

## 12. Common Mistakes

**Using a Counter to represent current state.** A Counter does not decrease when a queue drains or connections close. Use a Gauge for current state.

**Assuming a Counter holds permanent event totals.** In-process values typically reset when the process restarts and unscraped increments may be lost. Use durable business data stores for reconciliation.

**Interpreting count as rate.** A large cumulative value does not mean the current rate is high. Use rate or increase with an appropriate window.

**Summing raw Counters across multiple instances before computing rate.** This can mask individual instance resets. Compute rate per series first, then sum.

**Incrementing a Counter before the event actually occurs.** Place the increment after the business point defined as successful, or record attempts and completions separately.

**Double counting across multiple layers.** Define a single instrumentation boundary for each event to avoid one business action producing multiple unintended increments.

**Creating high-cardinality tags.** Do not put dynamic IDs or user data into metric labels.

**Creating a Counter that duplicates Timer count.** If a Timer already counts the occurrences of an operation, only create another Counter when it represents a different business event.

## 13. Counter Design Checklist

Before adding a Counter, check yourself:

- [ ] The counted event has a clear definition and a specific recording point.
- [ ] The value only increases; if you need to observe state that can rise or fall, use a Gauge.
- [ ] The meter is registered once and reused.
- [ ] The Counter is not treated as durable business data.
- [ ] Dashboards distinguish between count, increase, and rate.
- [ ] With Prometheus, rate is computed per series before aggregating across instances.
- [ ] Retries and transaction rollbacks do not distort measurement semantics.
- [ ] Tags have small, stable value sets and contain no dynamic identifiers.
- [ ] Counts are not duplicated with Timer count if they share the same meaning.

## 14. Conclusion

A Counter provides the cumulative value of events recorded within a meter's or process's lifecycle. This value grows over time and usually restarts when a new process is created. To understand the event occurrence rate, use rate over a time window; to estimate event counts in an interval, use increase.

In multi-instance systems, compute rate or increase for each Counter series before aggregating to handle resets properly. Choose the Counter increment point along business boundaries, keep tags low-cardinality, and use durable data stores for data requiring audit accuracy. With that, Counters become reliable operational signals for tracking throughput, errors, and processing trends.
