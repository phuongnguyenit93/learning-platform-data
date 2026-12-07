# Observation Counts Already Included in Timer or DistributionSummary

## Objective

When measuring processing duration or data size distribution, Micrometer does not just store an average or a total. Both Timer and DistributionSummary record the number of observations via the count property. This allows answering questions such as:

- How many requests have been timed?
- How many orders have had their size recorded?
- Over the last five minutes, what is the processing rate per second?
- Over the past hour, how many payloads were recorded?

A common point of confusion is that count is neither total time nor the sum of recorded values. Count counts the number of successful calls to record an observation. Observation values are aggregated separately:

- Timer has count and total time.
- DistributionSummary has count and total amount.

Therefore, when each event is already recorded with a Timer or DistributionSummary, the application usually already has the observation count without needing to create an additional Counter just to recount those exact same occurrences.

After this lesson, you will be able to explain the count of both meters, choose the right measurement type, read count metrics from the registry/backend, calculate rates and total observations over a time interval, and write tests to detect undercounting or double counting.

## What Is Count?

In Micrometer, an observation is one instance of a meter receiving data. For a Timer, each recording of a duration is one observation. For a DistributionSummary, each recording of a numeric value is one observation.

For example, an application processes three orders with durations of 120 ms, 180 ms, and 250 ms respectively. If each execution is recorded into the same Timer:

| Recording # | Duration |
|---:|---:|
| 1 | 120 ms |
| 2 | 180 ms |
| 3 | 250 ms |

The Timer has:

- count = 3 observations.
- total time = 550 ms.
- mean = 550 / 3, approximately 183.33 ms.

Count answers "how many times was it recorded?". Total time answers "what is the total recorded duration?". The two quantities have different units and meanings.

Similarly, if the application records the sizes of three payloads—100, 200, and 300 bytes—into a DistributionSummary:

- count = 3 payloads.
- total amount = 600 bytes.
- mean amount = 200 bytes.

Count is still 3, even though the total size is 600. If a payload has a size of 300 bytes, calling record(300) adds only one observation; it does not increment count by 300.

## Built-in Count in Timer

### What Does a Timer Record?

Timer is used to measure the duration of an operation. In addition to time distribution, Timer also tracks:

- Count: number of duration recordings.
- Total time: sum of durations across recordings.
- Max: largest duration within the configured statistical window.
- Percentiles or histogram: duration distribution if enabled and supported by the registry.

Example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

import java.util.concurrent.TimeUnit;

@Service
public class PaymentService {
    private final Timer paymentTimer;

    public PaymentService(MeterRegistry registry) {
        this.paymentTimer = Timer.builder("business.payment.processing")
                .description("Processing duration of a payment")
                .tag("provider", "primary")
                .register(registry);
    }

    public void charge(Payment payment) {
        paymentTimer.record(() -> callPaymentProvider(payment));
    }

    private void callPaymentProvider(Payment payment) {
        // Call the payment system.
    }

    public long recordedPayments() {
        return paymentTimer.count();
    }

    public double totalSeconds() {
        return paymentTimer.totalTime(TimeUnit.SECONDS);
    }
}
~~~

Each call to charge that executes paymentTimer.record(...) produces one recording. After three calls, paymentTimer.count() returns 3. Total duration is retrieved via totalTime(TimeUnit.SECONDS), while count has no time unit.

For operations that need an outcome tag attached after completion, you can use Timer.Sample:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    paymentGateway.charge(payment);
} catch (RuntimeException ex) {
    outcome = "error";
    throw ex;
} finally {
    sample.stop(registry.timer(
            "business.payment.processing",
            "outcome", outcome
    ));
}
~~~

Calling sample.stop(...) records the duration into the selected Timer and increments that Timer's count by one. Selecting the Timer at completion time ensures the outcome tag reflects the final result. The outcome value set must be controlled, such as success and error.

### Timer Count Is Not Necessarily Total System Requests

Count only counts operations that actually pass through the instrumentation point. It equals the request count only when every in-scope request produces exactly one record call.

Situations where count differs from request count include:

- Some requests are rejected or skipped before reaching the instrumentation point.
- An operation is retried and each retry is timed separately.
- One request executes multiple subtasks, but only one Timer wraps the whole request.
- A batch of 100 items is measured by a single Timer for the entire batch.
- An operation has multiple Timers across different layers.

Write the metric definition clearly. For example, business.payment.processing measures provider calls, while http.server.requests measures HTTP requests observed by the server. The two counts can differ, and that is not necessarily a bug.

## Built-in Count in DistributionSummary

### What Does a DistributionSummary Record?

DistributionSummary is used to measure the distribution of a non-time numeric quantity. For example:

- Number of items in an order.
- Payload size.
- Number of records in a batch.
- Number of bytes read or written in an operation.

Each call to record(amount) is one observation. DistributionSummary provides:

- Count: number of values recorded.
- Total amount: sum of recorded values.
- Max: maximum value in the statistical window.
- Percentiles or histogram: value distribution if configured.

Example:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final DistributionSummary itemsPerOrder;

    public OrderMetrics(MeterRegistry registry) {
        this.itemsPerOrder = DistributionSummary
                .builder("business.orders.items")
                .description("Number of items in each order")
                .baseUnit("items")
                .register(registry);
    }

    public void recordOrder(int itemCount) {
        itemsPerOrder.record(itemCount);
    }

    public long observedOrders() {
        return itemsPerOrder.count();
    }

    public double totalItems() {
        return itemsPerOrder.totalAmount();
    }
}
~~~

Suppose three orders have 2, 5, and 8 items respectively. After calling recordOrder for each order:

| Order | Number of items recorded |
|---|---:|
| A | 2 |
| B | 5 |
| C | 8 |

DistributionSummary has count = 3 and totalAmount = 15. Count is the number of observed orders; totalAmount is the total number of items across those orders. The average items per order can be calculated as totalAmount / count = 5.

If the application records a batch containing 100 records with summary.record(100), count increments by one and totalAmount increments by 100. If the question to answer is "how many records were processed?", total amount may be more appropriate than count. If the question is "how many batches were processed?", count is the right metric. If both are needed, clearly define both questions and how they are measured.

## Comparing Count Across Counter, Timer, and DistributionSummary

All three meters can provide a monotonically increasing cumulative value, but their semantics differ:

| Meter | Primary count or value | What each recording means | Additional quantities |
|---|---|---|---|
| Counter | Total incremented events | One event incremented | No total amount or duration |
| Timer | Number of duration measurements | One operation duration recorded | Total time, max, percentiles/histogram |
| DistributionSummary | Number of value recordings | One numeric value recorded | Total amount, max, percentiles/histogram |

Do not create a separate Counter just to count the exact operations that a Timer or DistributionSummary already records. For example, if every payment goes through paymentTimer.record(...), paymentTimer.count() is already the number of measured payments.

A separate Counter remains useful when the event needs to be counted independently of timing or distribution measurements. For example:

- Counting dropped messages, while only processed messages are timed with a Timer.
- Counting user button clicks, even when not every click triggers a timed operation.
- Counting occurrences of a business condition across different code branches.

If the same event is recorded in both a Counter and a Timer, confirm that doing so is intentional. If two meters are expected to have the same scope, timing, and tags yet their counts diverge, check the code paths for omissions or duplicate recordings.

## Reading Count from the Registry

### Querying Inside the Application

Both Timer and DistributionSummary expose count() to query the number of observations:

~~~java
Timer timer = registry.get("business.payment.processing")
        .tag("provider", "primary")
        .timer();

long paymentCount = timer.count();

DistributionSummary summary = registry.get("business.orders.items")
        .summary();

long orderCount = summary.count();
double itemTotal = summary.totalAmount();
~~~

These values are the cumulative totals currently held by the meters. They are useful for tests or internal diagnostics, but you should not read count on the request path to build your own dashboard. Let the registry export data to the monitoring backend.

### Reading Count in Prometheus

With the Prometheus registry, a Timer is exported as metrics with count and sum. Metric names are converted according to Prometheus rules and may include units; for instance, a Timer named http.server.requests usually appears with seconds_count and seconds_sum suffixes. DistributionSummary also exports count and sum; the final name depends on the metric name, base unit, and registry naming rules.

Illustrative example:

~~~text
http_server_requests_seconds_count{uri="/orders/{orderId}",status="200"} 42
http_server_requests_seconds_sum{uri="/orders/{orderId}",status="200"} 3.8

business_orders_items_count{channel="web"} 10
business_orders_items_sum{channel="web"} 27
~~~

In the first example, 42 is the number of requests recorded by the Timer; 3.8 is the total duration in seconds. In the second example, 10 is the number of recorded orders; 27 is the total number of items across those orders.

Actual names must be confirmed at the application's metrics endpoint or in Prometheus. Do not assume every registry uses the same suffixes or representations.

### Cumulative Count, rate, and increase

Exported count values are typically cumulative counters since process startup or meter creation. To analyze over a time interval, use counter-series functions:

- Rate: observations per second within the window.
- Increase: growth in observations within the time window.

PromQL example for a Timer metric exported by Prometheus:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

This query computes the average requests per second over a five-minute window and sums by URI. To see the increase in requests over one hour:

~~~promql
sum by (uri) (
  increase(http_server_requests_seconds_count[1h])
)
~~~

With DistributionSummary, count can be used to count observations:

~~~promql
sum by (channel) (
  increase(business_orders_items_count[1h])
)
~~~

When using Prometheus, rate and increase handle counter resets upon process restart. Apply rate/increase to each series before aggregating across instances to avoid hiding per-process resets. Metric names and labels in examples must be replaced with your system's actual names.

## Avoiding Double Counting or Undercounting

### Double Counting from Recording at Multiple Layers

Suppose a request flows through controller, service, and repository. If all three layers record the same metric with the same meaning ("number of requests"), count will increase three times for one request. Choose one measurement boundary per concept:

- HTTP request count at the server instrumentation layer.
- Business operation count at the business service layer.
- Database call count at the client/repository instrumentation layer.

These metrics can all increment within one processing flow while measuring different types of operations, so names and descriptions must clearly state their scope.

### Counting Retries

If a payment is retried three times, there are two valid questions:

- Number of user payment requests: count once per business operation.
- Number of payment provider calls: count three times for three attempts.

Do not mix both definitions into the same metric. You can define separate metrics such as business.payment.operations and business.payment.attempts, or add an attempt outcome tag with a bounded value set. The Timer must also be scoped properly: wrap the entire operation if you want to know user wait time, or wrap each attempt if you want to know provider latency.

### Counting Batches

For a batch of N items, a Timer wrapping the whole batch has count incremented once and reflects the duration of the entire batch. DistributionSummary.record(N) increments count once and increases totalAmount by N. If you need the total number of items, use totalAmount or a dedicated Counter for processed items. Do not interpret batch count as item count.

### Counting Errors

Timer.record(...) can record duration even if the operation ends with an exception, provided the measured code finishes and stops the Timer. If you only record the Timer on the success branch, count will exclude failed operations. Decide whether the metric should measure all attempts or only successful ones, then place the recording point and outcome tag consistently.

## Testing Count

Tests should verify both the observation count and the recorded quantities. SimpleMeterRegistry is suitable for unit tests because it keeps data in memory:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class ObservationCountTest {
    @Test
    void timerCountsRecordedDurations() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            Timer timer = registry.timer("test.operation.duration");

            timer.record(100, TimeUnit.MILLISECONDS);
            timer.record(200, TimeUnit.MILLISECONDS);
            timer.record(300, TimeUnit.MILLISECONDS);

            assertThat(timer.count()).isEqualTo(3);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(600.0);
        } finally {
            registry.close();
        }
    }

    @Test
    void summaryCountsSamplesSeparatelyFromTheirTotal() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            DistributionSummary summary =
                    registry.summary("test.batch.size");

            summary.record(2);
            summary.record(5);
            summary.record(8);

            assertThat(summary.count()).isEqualTo(3);
            assertThat(summary.totalAmount()).isEqualTo(15.0);
        } finally {
            registry.close();
        }
    }
}
~~~

The first test verifies that three durations produce a count of 3 and a total time of 600 ms. The second test verifies that three sample values produce a count of 3 while totalAmount is 15. Two separate assertions prevent confusing the number of recordings with the sum of values.

Beyond unit tests, integration tests should verify that the export endpoint includes the corresponding count metric, tags are normalized, and each request produces the defined number of observations. With Prometheus, you can scrape the endpoint twice and verify count increases by the number of new operations; in multi-instance environments, distinguish per-instance count from aggregated total count.

## Checklist for Designing Metrics with Count

1. Define which event or operation corresponds to one observation.
2. Use a Timer when measuring duration; the Timer's count is the number of measurements.
3. Use a DistributionSummary when measuring numeric distributions; count is the number of samples and totalAmount is the sum of values.
4. Do not interpret a batch count as the number of items in the batch.
5. Do not add a separate Counter if it merely repeats a count already available with the same scope in a Timer or Summary.
6. If both operation count and attempt count are needed, define two separate metrics.
7. Set instrumentation boundaries to avoid duplicate recording across controller, service, and repository.
8. Decide whether failed requests are recorded in the Timer.
9. Use rate or increase to analyze time intervals; do not directly compare two cumulative count values at different points in time.
10. Test count together with totalTime or totalAmount and inspect the exported data.

## Conclusion

Timer and DistributionSummary already include observation counts via count(). Timer.count() is the number of duration recordings; DistributionSummary.count() is the number of numeric samples recorded. Total duration and total amount are tracked separately, so recording a large value once is still a single observation. Leverage the built-in count when it matches your event definition, use a separate Counter for independent events, and check instrumentation boundaries to avoid double counting. When exporting to Prometheus, use rate or increase on the _count series to analyze rates and observation counts over a time interval.
