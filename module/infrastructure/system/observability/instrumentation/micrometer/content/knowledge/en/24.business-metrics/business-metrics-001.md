# Choosing Business Questions Answerable with Aggregated Metrics

Micrometer is not only used for tracking CPU, memory, request latency, or connection pools. An application can also publish metrics that reflect business activity: paid order count, payment processing rate, payment failure rate, order value, or the number of tasks waiting to complete.

A business metric is useful when it answers a specific question and supports an operational decision. For example, "How many orders are paid per minute by sales channel?" can be answered with a Counter. "What range do order values typically fall into?" can use a DistributionSummary. "How many orders are waiting to be shipped?" can use a Gauge if the application has a reliable current state.

Not every business question is suited for metrics. Metrics are aggregated data over time and a bounded set of dimensions. They do not replace a financial ledger, analytical data warehouse, transaction history, or individual customer identifying data.

## 1. Start from the decision, not from the metric name

Before creating a meter, identify who will use the data and what decision they need to make.

For example:

| Business question | Decision it can support | Suitable data form |
|---|---|---|
| How many orders are successfully paid per minute? | Monitor demand and detect abnormal drops in sales volume | Counter and rate |
| Is the payment failure rate increasing? | Investigate payment gateways or checkout flow changes | Counter by outcome |
| What is a typical order value? | Track cart value trends and changes by channel | DistributionSummary |
| How long does checkout take? | Detect slow purchase workflows | Timer and percentiles |
| How many orders are waiting to be packed? | Allocate staff or handle backlog | Gauge |
| Which specific customer was charged twice? | Investigate a single transaction | Logs, traces, and transaction data |

A question suitable for metrics typically has these characteristics:

- Can be expressed as a clear quantity or ratio.
- Data can be aggregated over time.
- Analysis dimensions have a bounded set of values.
- A person or system will take action when the numbers change.
- Individual records do not need to be retrieved to understand the result.

If a question requires looking up a specific order, customer, or event, put that ID in logs, traces, or business data systems. Do not put that ID into a metric tag.

## 2. Turn the question into a measurable definition

A business metric needs a consistent definition so teams do not interpret it differently. Before writing code, describe:

1. **Entity being counted:** order, payment attempt, delivery attempt, or checkout session?
2. **Start event:** when the order is created, when the payment request is sent, or when the status is confirmed?
3. **End event:** when payment succeeds, fails, or times out?
4. **Unit:** orders, attempts, VND, seconds, or tasks.
5. **Numerator and denominator:** if it is a ratio, which set of events does each side represent?
6. **Time window or cohort:** the last 5 minutes, a day, or a group of sessions started on the same day?
7. **Analysis dimensions:** sales channel, payment provider, region, or a bounded product category.
8. **Source of truth:** committed state in the database, confirmed event, or temporary counter?
9. **Owner:** who is responsible for explaining and acting when the metric is abnormal?

For example, the definition of "paid order" must state clearly that it is counted only once when the order transitions to the PAID state. If the system replays events or retries a consumer, the same order must not be counted as multiple paid orders.

## 3. Choose the meter based on the nature of the question

| Meter type | Suitable for questions like | Business examples |
|---|---|---|
| **Counter** | How many events occurred? Is the event rate increasing or decreasing? | Paid orders, payment attempts, refund count |
| **Timer** | How long does a workflow take? | Checkout duration, payment confirmation duration, order processing duration |
| **DistributionSummary** | How are numerical values distributed? | Order value, items per cart, batch import size |
| **Gauge** | What is the current state value right now? | Orders waiting to be packed, active processing sessions |
| **LongTaskTimer** | Which long-running business tasks are still in progress and how long have they been running? | Running revenue report, active reconciliation batch |

Do not choose a Gauge to count cumulative events. A Gauge only reads the current value and can decrease when state changes. Do not choose a Counter for a quantity that needs to rise and fall with current state. Use the meter whose semantics match the question.

## 4. Count paid orders with a Counter

Suppose the question is: "How many orders are successfully paid per minute by sales channel?"

Define the event as an order transitioning to the PAID state after the transaction is confirmed. Each order is counted only once. The `channel` tag accepts only bounded values such as `web`, `mobile`, and `store`.

You can create a Counter by channel:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void orderPaid(String channel) {
        registry.counter(
            "business.orders.paid",
            "channel", channel
        ).increment();
    }
}
```

In production code, `channel` must come from an enum or a controlled allowlist. Do not take an arbitrary string from a request and use it directly as a tag.

A Counter is a cumulative count over the meter's lifetime. When viewing the order rate, use `rate` or `increase` in the backend instead of reading the raw count as if it were the number of orders in the current minute.

PromQL example if the Prometheus series is exported with the standard counter suffix:

```promql
sum by (channel) (
  rate(business_orders_paid_total[5m])
)
```

The result is the paid order rate per second over a 5-minute window, broken down by channel. Multiply by 60 if the dashboard needs to display orders per minute.

Actual series names depend on the naming convention and registry version; verify the export endpoint before using the query.

## 5. Measure revenue and order value

The following two questions look similar but require different measurement approaches:

- What is the total monetary value of paid orders?
- What level does an order's value typically fall into?

To track total paid amount over time, you can use a Counter incremented by the positive amount of each order. To observe the distribution and compute average order value or percentiles, use a DistributionSummary.

Example using VND:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class RevenueMetrics {

    private final MeterRegistry registry;

    public RevenueMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void orderPaid(String channel, long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException(
                "Paid order amount must be positive"
            );
        }

        registry.counter(
            "business.revenue.vnd",
            "channel", channel
        ).increment(amountVnd);

        DistributionSummary.builder("business.order.value.vnd")
            .tag("channel", channel)
            .register(registry)
            .record(amountVnd);
    }
}
```

Counter `business.revenue.vnd` sums the paid amounts. DistributionSummary `business.order.value.vnd` records each order's value to track count, sum, and distribution. The channel tags must have a bounded set of values.

PromQL example to calculate the revenue recording rate:

```promql
sum by (channel) (
  rate(business_revenue_vnd_total[5m])
)
```

This rate is in VND per second. You can multiply by 60 to display VND per minute.

Average order value over a 5-minute window can be computed from the sum and count of the DistributionSummary:

```promql
sum by (channel) (
  rate(business_order_value_vnd_sum[5m])
)
/
sum by (channel) (
  rate(business_order_value_vnd_count[5m])
)
```

If you need p95 order value, enable histograms for the DistributionSummary and use `histogram_quantile()` over compatible buckets. Do not compute p95 by averaging per-instance p95 values.

Metrics use floating-point numbers and can reset when the process restarts. Therefore, a revenue Counter is only an operational signal for tracking trends. The ledger or committed transaction system is the source of truth for financial reporting, reconciliation, and auditing. Do not use metrics for monetary settlement.

If the system supports multiple currencies, do not add different currencies into a single meter as if they shared the same unit. You can split metrics by currency with a bounded set of currency codes or convert according to a defined reporting policy. Refunds and chargebacks should be recorded in separate meters; net revenue can be derived from gross paid minus refunds, but official reporting must still come from the ledger.

## 6. Calculate payment failure rate

Question: "Among payment attempts, what percentage fail?"

First, define whether the unit is a *payment attempt* or a *payment intent*. If a customer tries to pay three times for the same order, that may be three attempts but only one intent. The two ways of counting answer two different questions.

You can use a Counter with an outcome/result tag:

```java
public void paymentAttemptFinished(
        String provider,
        boolean successful
) {
    String result = successful ? "success" : "failure";

    registry.counter(
        "business.payment.attempts",
        "provider", provider,
        "result", result
    ).increment();
}
```

The `provider` tag must come from a controlled provider list; `result` has only two values. Querying the failure rate:

```promql
sum(
  rate(business_payment_attempts_total{result="failure"}[5m])
)
/
sum(
  rate(business_payment_attempts_total[5m])
)
```

Multiply the result by 100 to display a percentage. When there are no attempts in the window, the denominator is 0, and the dashboard should show "no data" or handle it separately instead of interpreting it as a 0% error rate.

To break down by provider:

```promql
sum by (provider) (
  rate(business_payment_attempts_total{result="failure"}[5m])
)
/
sum by (provider) (
  rate(business_payment_attempts_total[5m])
)
```

The denominator must include both success and failure under the same attempt definition. If a retry branch is counted in the numerator but omitted from the denominator, the ratio will be wrong.

## 7. Checkout conversion rate and the cohort problem

A common question is: "How many checkouts lead to a successful payment?"

You can record two Counters:

- `business.checkout.started`: number of checkouts started.
- `business.checkout.completed`: number of checkouts completed with payment.

The ratio between completion rate and start rate within the same window can serve as an operational indicator:

```promql
sum(rate(business_checkout_completed_total[15m]))
/
sum(rate(business_checkout_started_total[15m]))
```

However, this ratio is not necessarily a cohort conversion rate. A checkout started before the window can complete inside the window; a checkout started inside the window might only complete afterward. Therefore, the numerator and denominator do not necessarily belong to the same group of sessions.

If the exact question is "Among checkouts started yesterday, what percentage paid successfully within 24 hours?", you must correlate events by checkout/session and start timestamp. This is cohort analysis, which typically requires an event store, warehouse, or analytics system capable of maintaining join keys and handling late-arriving events. Pure aggregated Counters cannot reconstruct that cohort.

When using metrics for operational dashboards, clearly name and describe this as a *rolling throughput ratio* or windowed completion ratio, and avoid calling it cohort conversion without actual cohort correlation.

## 8. Measure business workflow duration with a Timer

Another question: "How long does it take from when a customer starts checkout until they receive a result?"

If the entire operation occurs synchronously within a single call, you can use a Timer around the processing block. For workflows spanning multiple requests or services, duration must be calculated from persisted business timestamps and recorded only when an outcome is reached.

Example measuring elapsed time from order creation until payment completes:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public class CheckoutDurationMetrics {

    private final Timer checkoutCompletion;

    public CheckoutDurationMetrics(MeterRegistry registry) {
        this.checkoutCompletion = Timer.builder(
                "business.checkout.duration"
            )
            .description("Elapsed time from checkout start to completion")
            .register(registry);
    }

    public void recordCompleted(Duration elapsed) {
        if (elapsed.isNegative()) {
            throw new IllegalArgumentException(
                "Checkout duration cannot be negative"
            );
        }

        checkoutCompletion.record(elapsed);
    }
}
```

When checkout finishes, the business layer calculates `Duration` from two reliable timestamps and calls `recordCompleted`. If percentiles are needed, enable histograms per operational requirements and choose buckets around important thresholds.

For tasks running within the same process that need accurate elapsed time measurement, `System.nanoTime()` is more suitable than wall-clock time. For workflows spanning multiple instances or restarts, use persisted business timestamps and clearly define how to handle clock skew, late events, and retries.

## 9. Track current backlog with a Gauge

Question: "How many orders are currently waiting to be packed?"

This is a current state, not the number of orders ever created. A Gauge is appropriate if the application has a reliable source of state and updates the value when orders enter or leave the queue.

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.concurrent.atomic.AtomicInteger;

public class FulfillmentQueueMetrics {

    private final AtomicInteger waitingOrders = new AtomicInteger();

    public FulfillmentQueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "business.fulfillment.waiting",
                waitingOrders,
                AtomicInteger::get
            )
            .description("Orders currently waiting for packing")
            .register(registry);
    }

    public void orderEnteredQueue() {
        waitingOrders.incrementAndGet();
    }

    public void orderLeftQueue() {
        waitingOrders.updateAndGet(value -> Math.max(0, value - 1));
    }
}
```

Keep the `AtomicInteger` object in a field so the Gauge can read its value throughout the meter's lifetime. In a distributed application, each instance may only know its local queue; if a system-wide backlog is needed, obtain the value from a broker or centralized state store and clearly define how to aggregate it.

Do not increment a Gauge whenever an order arrives without decrementing when it leaves the queue. If the goal is the total number of orders that entered the queue, use a separate Counter. A Gauge represents the number currently waiting at observation time.

## 10. Choose tags for analysis without exploding cardinality

Tags allow slicing business metrics along meaningful dimensions, but each tag combination creates a separate meter/time series.

Commonly controllable dimensions:

- `channel`: web, mobile, store.
- `payment_provider`: integrated providers.
- `result`: success, failure, timeout.
- `region`: defined deployment regions.
- `order_type`: standard, express, subscription.

Values to avoid using as tags:

- `order_id`, `customer_id`, `checkout_id`.
- Email, phone number, or personal data.
- URLs containing order IDs or user IDs.
- Error messages, filenames, or free-form strings.
- SKUs if the catalog can be very large and change frequently.

If you need to investigate a specific order, record the ID in logs or traces with appropriate data protection policies. Metrics should keep aggregate dimensions with small, stable value sets that someone actually uses.

## 11. Choose time windows and aggregation methods

Business metrics must be read in a time context. The same Counter can answer different questions depending on the window:

- `rate(...[5m])`: short-term rate to detect recent changes.
- `increase(...[1h])`: estimated increase over one hour.
- `rate(...[1d])`: longer trend, if scrape interval and retention are suitable.

Example of paid orders over one hour:

```promql
sum by (channel) (
  increase(business_orders_paid_total[1h])
)
```

Daily metrics can be affected by time zones, sales schedules, holidays, and seasonality. If a dashboard needs business days in a local time zone, define that in the query or analytics layer; Prometheus stores timestamps in UTC.

When aggregating across multiple instances, `sum` is typically used for throughput Counters and compatible histogram buckets. For a Gauge, choose the aggregation according to its meaning: `sum` if each instance owns a non-overlapping slice of the backlog; `max` if you want to see the instance with the largest queue. Do not use the same aggregation for every meter.

## 12. Record metrics at the right event moment

A business metric is only meaningful if it is incremented at the exact moment the business outcome is confirmed.

For example, if `orders.paid` is incremented before the transaction saving the PAID state commits, the transaction could roll back while the Counter still increments. One approach in Spring is to publish a domain event inside the transaction and process the metric after commit:

```java
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

record OrderPaidEvent(String channel) {}

@Component
public class PaidOrderMetricsListener {

    private final MeterRegistry registry;

    public PaidOrderMetricsListener(MeterRegistry registry) {
        this.registry = registry;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderPaid(OrderPaidEvent event) {
        registry.counter(
            "business.orders.paid",
            "channel", event.channel()
        ).increment();
    }
}
```

The listener only processes the event when the transaction containing the event has committed. The `channel` value must still be normalized to a bounded set of values before being used as a tag.

The publisher must emit `OrderPaidEvent` inside an active transaction after determining the PAID transition. If the event is published outside a transaction, `@TransactionalEventListener` will not process that event by default.

This approach avoids counting a rolled-back order. However, a metric is not a durable ledger: the process can stop after commit but before the listener updates the Counter; or an event may be redelivered and double-counted. If the figures must be complete for reconciliation, use a transactional outbox or an idempotent event pipeline and a durable data store. Metrics should only serve as aggregated observability signals.

## 13. Handle retries, duplicates, and late-arriving events

A business event can be replayed when a consumer retries, a broker delivers at-least-once, or a service recovers from an outage. A Counter does not know whether an event has already been processed.

Be explicit about:

- Counting per event delivery or per business state transition?
- Is a payment retry a new attempt or a continuation of the same attempt?
- Are duplicate events deduplicated by event ID or business key in the processing layer?
- Is the metric recorded where the event is emitted or where the consumer confirms the result?
- Are late-arriving events attributed to occurrence time or processing time?

If the goal is counting payment attempts, each valid attempt should be recorded once. If the goal is counting paid orders, multiple retry events for the same order must not increase the order count. Idempotency is required in the business or consumer layer before updating the metric.

Counters are updated in memory and can reset on process restarts. Prometheus can handle counter resets when using `rate` or `increase`, but it cannot recover an event that was never scraped or was lost before export. Therefore, do not use raw Counters as audit data.

## 14. How do business metrics differ from technical metrics?

The two groups of metrics complement each other:

| Business metrics | Technical metrics |
|---|---|
| Paid orders | HTTP request rate |
| Payment failure rate | HTTP 5xx rate |
| Order value | CPU and memory |
| Checkout duration | Server request latency |
| Orders waiting to be packed | Executor queue and thread pool |
| Operational revenue over time | Database connection pool |

For example, if paid orders drop, technical metrics help locate the cause:

- Did the HTTP request rate drop as well?
- Did the 5xx rate increase?
- Did payment provider latency increase?
- Does the database pool have pending connections?
- Did checkout latency cross a threshold?

Business metrics show the impact on business operations; technical metrics help identify the system conditions that may be causing that impact.

## 15. Questions that should not be solved with metrics alone

| Question | Why aggregated metrics are insufficient | Appropriate source |
|---|---|---|
| Which customer was charged twice? | Requires identity and specific transaction history | Ledger, payment records, logs/traces |
| What is the exact net revenue for an accounting period? | Requires handling refunds, adjustments, taxes, reconciliation, and accounting rules | Ledger and financial systems |
| How many unique customers purchased this month? | Counters count events, not deduplicated users per cohort | Warehouse or analytics with identity resolution |
| Why did a group of customers abandon checkout? | Requires correlating user journeys and context | Event analytics, user research |
| Which orders are stuck? | A Gauge only shows aggregate count | Database, queue inspection, traces |
| What steps did a specific customer go through? | Metrics do not store individual event sequences | Event store or audit log |

Metrics can still provide high-level indicators for these areas, but they do not contain enough data to answer record-level or cohort-level questions.

## 16. Design actionable business metrics dashboards

A useful dashboard should group panels by operational decision:

- **Demand:** paid orders per minute, checkouts started, orders by channel.
- **Transaction quality:** payment failure rate, timeouts, and refunds.
- **Value:** average order value, p95 order value, revenue recording rate.
- **Workflow performance:** checkout duration p50/p95/p99.
- **Backlog:** orders waiting to be packed, backlog age, or active fulfillment tasks.

Each panel should state the metric description, unit, time window, and tags used. Alerts should only be created when there is a concrete action, such as payment failure rate exceeding a threshold while traffic is sufficiently high. Do not alert on every small fluctuation in revenue or order count because business activity often has hourly and daily cycles.

## 17. Test definitions and instrumentation

Testing business metrics requires verifying both counts and event semantics.

Example with a Counter:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderMetricsTest {

    @Test
    void countsPaidOrdersByChannel() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        OrderMetrics metrics = new OrderMetrics(registry);

        metrics.orderPaid("web");
        metrics.orderPaid("web");
        metrics.orderPaid("mobile");

        assertThat(
            registry.get("business.orders.paid")
                .tag("channel", "web")
                .counter()
                .count()
        ).isEqualTo(2.0);

        assertThat(
            registry.get("business.orders.paid")
                .tag("channel", "mobile")
                .counter()
                .count()
        ).isEqualTo(1.0);

        registry.close();
    }
}
```

This test verifies grouping by channel. In production code, use an enum or validation to ensure tag values are valid.

Beyond meter tests, test the business flow:

- A transaction rollback does not increment paid orders.
- An order transitioning to PAID is counted only once.
- Duplicate events do not increment the Counter again if the definition is unique orders.
- Refunds are recorded in a separate metric.
- Checkout duration uses the correct start and end timestamps.
- The Gauge decreases when an order leaves the queue.
- Tags do not contain order IDs or customer IDs.

Use `SimpleMeterRegistry` to check instrumentation in unit tests; use integration tests to verify the event lifecycle, transactions, and export schema.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting order created instead of order paid | Numbers do not reflect confirmed revenue | Name and trigger events according to business state |
| Recording Counter before transaction commit | Rollbacks still get counted | Record after commit or via an event pipeline |
| Counting every event delivery | Duplicates inflate metrics | Apply idempotency before recording metrics |
| Using a Counter to represent backlog | Value does not decrease when items complete | Use a Gauge for current state |
| Using customer ID as a tag | Cardinality explodes and poses PII risk | Use logs/traces or analytics |
| Calling a rolling ratio cohort conversion | Numerator and denominator may belong to different groups | Use cohort analytics with event correlation |
| Adding multiple currencies into one Counter | Units lose meaning | Split by currency or convert per policy |
| Using a Counter as a revenue ledger | Can lose counts, reset, or double-count | Use a ledger as source of truth |
| Alerting when traffic is too low | A few events cause wide rate swings | Combine with a minimum sample condition |
| Aggregating Gauges with sum incorrectly | Can double-count state across instances | Clarify ownership and semantics before aggregating |

## 19. Business metric selection checklist

- [ ] Which specific decision does the question support?
- [ ] Is the counted unit an event, entity, attempt, or state?
- [ ] Is the moment the event is confirmed clearly defined?
- [ ] If it is a ratio, do the numerator and denominator share the same semantics?
- [ ] Is this a rolling ratio or a cohort conversion?
- [ ] Did you choose the right Counter, Timer, DistributionSummary, Gauge, or LongTaskTimer?
- [ ] Are units and currency consistent?
- [ ] Do tags have a bounded set of values and contain no identifying data?
- [ ] How are duplicates, retries, rollbacks, and late events handled?
- [ ] Does the time window fit the business cycle?
- [ ] Is there a durable data source for reconciliation when needed?
- [ ] Is there an owner for the dashboard and actions when a metric is abnormal?
- [ ] Have both the meter and the business event flow been tested?

A good business metric starts from a clear business question and definition. Counters answer event counts and rates; Timers measure workflow duration; DistributionSummaries describe value distributions; Gauges reflect current state. Keep tags at an aggregate level, record at the exact moment a business outcome is confirmed, and rely on durable data systems for reconciliation or cohort analysis. When combining business metrics with technical metrics, teams can see both the impact on business operations and the technical causes behind it.

## References

- [Micrometer Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — event counting and interpreting counters.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — measuring duration and timing distributions.
- [Micrometer Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html) — recording distributions of numerical values.
- [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — measuring current state.
- [Prometheus Metric Types](https://prometheus.io/docs/concepts/metric_types/) — semantics of counters, gauges, histograms, and summaries.
