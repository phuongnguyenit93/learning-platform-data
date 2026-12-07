# serviceLevelObjectives and Selecting Thresholds That Meet Service Requirements

A Service Level Objective (SLO) is a target for measuring service quality over a defined time span. In metrics, SLOs are commonly expressed as the percentage of successful requests, the percentage of requests completing below a latency threshold, or the percentage of events meeting an operational condition.

Micrometer allows declaring Service Level Objective thresholds on `Timer` and `DistributionSummary`. These thresholds add buckets to the histogram so the backend can count observations falling within the chosen limits. To use SLOs meaningfully, you must first define the right SLI, what events are counted, the acceptable threshold, and the evaluation window.

## 1. Distinguishing SLI, SLO, and SLA

These three terms are related but serve different roles:

- **Service Level Indicator (SLI):** a metric measuring service quality, such as the ratio of successful requests or the ratio of requests with latency not exceeding 300 ms.
- **Service Level Objective (SLO):** a target set for an SLI over a time window, such as at least 99.9% of eligible requests succeeding and completing within 300 ms over 30 days.
- **Service Level Agreement (SLA):** a service commitment between parties, usually tied to contractual terms, responsibilities, or remedies if unmet.

An SLO is the operational target a team uses to manage reliability. An SLA may use an SLO as its foundation, though it does not necessarily share the exact same threshold or calculation method.

Example:

| Type | Example |
| --- | --- |
| SLI | Ratio of payment requests succeeding and completing within 800 ms |
| SLO | At least 99.9% of eligible payment requests meet the SLI over 30 days |
| SLA | Contractual commitment to customers, specifying actions when missed |

Do not call a standalone p95 or p99 value an SLO without defining the target, the set of requests counted, and the evaluation window.

## 2. Building SLIs with good events and total events

A common way to express an SLI is the ratio of good events to total eligible events:

\[
\text{SLI} =
\frac{\text{good events}}{\text{total eligible events}}
\times 100\%
\]

For a latency SLI, a request counts as a good event when it satisfies the defined criteria, such as:

1. The request falls within the scope being measured.
2. The request completes successfully.
3. Processing time does not exceed the chosen threshold.

If you measure latency alone while ignoring outcome, a fast-failing request can mistakenly be counted as a good event. Therefore, clearly specify how latency and business outcome are combined.

Availability and latency can be tracked as two separate SLIs:

- Availability SLI: successful requests divided by total eligible requests.
- Latency SLI: successful requests with latency below the threshold divided by total eligible requests.

Separating them helps clarify whether the system is failing due to errors or slowness. If business goals require a request to count as good only when it is both successful and fast enough, use that combined condition for the SLI.

## 3. Choosing latency thresholds based on user experience and time budgets

SLO thresholds should not be picked merely because that happens to be the percentile currently visible on a dashboard. Start from the user journey and determine the maximum wait time after which the operation remains useful.

A practical selection workflow:

1. **Identify the operation:** e.g., opening an order page, searching, creating an order, or confirming payment.
2. **Identify completion criteria:** response returned, transaction confirmed, or background task accepted.
3. **Define a user-meaningful threshold:** e.g., interactive actions need a response within 300 ms, while large reports may have a multi-second threshold.
4. **Allocate a time budget:** distribute time across the gateway, application, database, and downstream dependencies.
5. **Measure a baseline:** observe p50, p90, p95, p99, and histograms under representative load.
6. **Set an operable target:** choose a threshold and good-event percentage the team can commit to maintaining.
7. **Re-evaluate after major changes:** changes in UX, traffic, architecture, or dependencies may make old thresholds outdated.

For example, a user clicks confirm payment. If the experience requires a response within 800 ms, the budget might be split as follows:

| Component | Example budget |
| --- | ---: |
| Gateway and internal network | 80 ms |
| Application processing | 180 ms |
| Database | 220 ms |
| Downstream payment service | 220 ms |
| Reserve and overhead | 100 ms |
| **Total** | **800 ms** |

This is an allocation for discussion and verification, not a rigid formula. If a dependency consumes most of the time, measure dependency call duration separately to pinpoint where improvements are needed.

### Choosing thresholds by operation type

Do not apply the same threshold to every endpoint:

| Operation category | Illustrative threshold | Reason |
| --- | ---: | --- |
| Simple data read | 200–300 ms | Users expect fast feedback |
| Multi-criteria search | 500–800 ms | May incur higher query cost |
| Transaction confirmation | 800 ms–1 s | May call external dependencies |
| Large report generation | Several seconds or per separate deadline | Heavy work, potentially backgrounded |

These values are only starting points for discussion. Real thresholds must reflect product requirements, load, measured data, and operation criticality.

## 4. SLOs, percentiles, and histograms answer different questions

A percentile describes a position in an observation distribution. For example, p95 = 300 ms means roughly 95% of observations fall at or below 300 ms according to the statistical system's estimate.

An SLO describes the percentage of events required to meet a condition within a time window. For example, 99.9% of successful requests must complete within 300 ms over 30 days.

| Concept | Question answered |
| --- | --- |
| p50, p95, p99 | What is the shape of the latency distribution? |
| Histogram | How many observations fall into each value interval? |
| SLO threshold | How many events meet the committed threshold? |
| SLO target | What percentage of events meeting the threshold must be maintained? |

An SLO cannot be replaced by percentiles exported from individual instances. Client-side percentiles typically cannot be accurately aggregated across multiple instances. Histogram buckets can be summed on the backend to calculate ratios or estimate service-wide percentiles.

When the goal is checking a specific threshold such as 300 ms, declare an SLO bucket directly at 300 ms. When the goal is analyzing the overall distribution, enable histograms and use appropriate percentiles. Both configurations serve related yet distinct purposes.

## 5. Declaring SLO buckets with Timer

`Timer.Builder` can accept one or more thresholds via `serviceLevelObjectives(Duration...)`. These thresholds serve as additional buckets in distribution statistics:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;

@Component
public class CheckoutMetrics {

    private final Timer paymentDuration;

    public CheckoutMetrics(MeterRegistry registry) {
        this.paymentDuration = Timer.builder("checkout.payment.duration")
            .description("Payment processing duration")
            .tag("operation", "authorize")
            .serviceLevelObjectives(
                Duration.ofMillis(300),
                Duration.ofMillis(800),
                Duration.ofSeconds(1)
            )
            .register(registry);
    }

    public void record(Runnable paymentOperation) {
        paymentDuration.record(paymentOperation);
    }
}
~~~

This example creates thresholds at 300 ms, 800 ms, and 1 second. The backend can use the corresponding buckets to count observations at or below each threshold. Exact ordering and bucket representation depend on the registry.

The `CheckoutMetrics` class in this example illustrates a `Timer` when categorizing outcomes by tag is not needed. If the SLI must exclude failed requests from good events, use the pattern that selects a `Timer` by `result` in the next example. These are two design choices; do not register the same metric name with inconsistent tag key sets within the same application.

For `DistributionSummary`, thresholds are declared as numeric values in the base unit recorded by the application via `serviceLevelObjectives(double...)`. For example, if the summary records payload size in bytes:

~~~java
DistributionSummary payloadSize = DistributionSummary
    .builder("uploads.payload.size")
    .baseUnit("bytes")
    .serviceLevelObjectives(
        64 * 1024,
        256 * 1024,
        1024 * 1024
    )
    .register(registry);
~~~

These thresholds correspond to 64 KiB, 256 KiB, and 1 MiB. Keep units consistent when calling `record(value)`, set `baseUnit` to describe the quantity, and never mix bytes with kilobytes in the same meter.

If categorization by outcome is needed, register separate Timers by a `result` tag or use `Timer.Sample` to select the Timer once the outcome is known. Do not record every request into a Timer tagged `result=success` when some requests can fail.

Example recording outcomes:

~~~java
Timer.Sample sample = Timer.start(registry);

try {
    paymentGateway.authorize(command);
    sample.stop(paymentTimer("success"));
} catch (PaymentGatewayException ex) {
    sample.stop(paymentTimer("failure"));
    throw ex;
}
~~~

The `paymentTimer` helper creates or looks up a Timer by outcome and applies the same SLO buckets to all outcomes:

~~~java
private Timer paymentTimer(String result) {
    return Timer.builder("checkout.payment.duration")
        .tag("operation", "authorize")
        .tag("result", result)
        .serviceLevelObjectives(
            Duration.ofMillis(300),
            Duration.ofMillis(800),
            Duration.ofSeconds(1)
        )
        .register(registry);
}
~~~

In a real application, configure identical SLO buckets for meters sharing the same goal and interpretation. Keep tags low-cardinality.

## 6. Configuring SLOs in Spring Boot

With Spring Boot Actuator, SLO thresholds can be configured per meter name in `application.properties`:

~~~properties
management.metrics.distribution.slo.checkout.payment.duration=300ms,800ms,1s
management.metrics.distribution.percentiles-histogram.checkout.payment.duration=true
management.metrics.distribution.percentiles.checkout.payment.duration=0.5,0.95,0.99
~~~

The three settings serve different purposes:

- `distribution.slo` declares the SLO boundaries to include in the histogram.
- `distribution.percentiles-histogram` enables histograms suited for backend aggregation.
- `distribution.percentiles` instructs Micrometer to export client-side percentiles if supported by the registry.

You do not need to enable all three. If you only need the ratio meeting defined thresholds and the backend supports SLO buckets, configuring SLO buckets may suffice. Enabling additional histograms or percentiles increases data volume and cost, so choose based on query requirements.

The property name must match the meter name registered in the application. When using a registry's naming convention, the name shown on the backend may differ from the name in code.

## 7. Calculating threshold compliance ratio from histograms

With Prometheus classic histograms, each bucket has an `le` (less than or equal) label. The bucket at `le=0.3` counts observations with values not exceeding 0.3 seconds. Buckets are cumulative: a bucket at a larger threshold includes observations from smaller thresholds as well.

Suppose the Timer metric is exported as `checkout_payment_duration_seconds` and a `result` tag distinguishes `success`/`failure`. The ratio of successful requests within 300 ms can be calculated with:

~~~promql
sum(rate(checkout_payment_duration_seconds_bucket{le="0.3", result="success"}[30m]))
/
sum(rate(checkout_payment_duration_seconds_count[30m]))
~~~

The numerator is the rate of successful requests with duration not exceeding 300 ms; the denominator is the rate of all eligible requests in the same window. Multiply by 100 to display a percentage.

Queries must be adapted to actual series names, labels, and export format. If the metric uses `operation` or `service` tags, filter to the same scope in both numerator and denominator. Do not filter the denominator by `result=success` if failed requests are intended to count as bad events.

If using a different histogram type or native histograms, query syntax may differ. Inspect the exposition output and histogram type received by the backend before placing queries into dashboards or alerts.

### Error budget calculation example

Suppose an SLO requires 99.9% of eligible requests to meet the threshold. The allowable failure ratio is:

\[
100\%-99.9\%=0.1\%
\]

If there are 1,000,000 eligible requests in the evaluation window, the corresponding error budget is:

\[
1{,}000{,}000 \times 0.1\%=1{,}000
\]

The team can have at most 1,000 bad events in this example before violating the target. When the error budget is being consumed rapidly, prioritize service stability and reduce release risk.

## 8. Choosing evaluation windows and tracking error budgets

An SLO always requires an evaluation window. Two common types:

- **Rolling window:** e.g., the trailing 30 days, continuously updated. This reflects current status and fits many operational dashboards.
- **Calendar window:** e.g., a calendar month or quarter. This fits periodic reporting or contracts requiring fixed date boundaries.

Choose the window according to how the team makes decisions. Too short a window fluctuates easily under low traffic; too long a window can allow good historical performance to mask a recent degradation.

An error budget is the allowed fraction of non-compliant events within the SLO window. If the SLO is 99.9%, the error budget is 0.1%. You can track:

- Remaining budget.
- Budget consumption rate (burn rate).
- Projected time until the budget exhausts at the current rate.
- Number of bad events and their primary causes.

Do not alert only after an SLO has already been breached. Burn-rate alerts help detect when the system is consuming budget unusually fast so the team can intervene before exhausting the budget.

## 9. Choosing SLO buckets and managing cardinality

Every SLO threshold adds a bucket to the metric. Declaring too many thresholds across thousands of tag combinations significantly increases time series counts and storage cost.

Best practices:

- Choose only thresholds tied to operational decisions or product commitments.
- Use a few meaningful thresholds instead of creating buckets for every conceivable value.
- Use route templates, `operation`, and `result` with finite value sets.
- Do not put user ID, request ID, order ID, or raw URLs in tags.
- Avoid creating per-customer SLOs unless there is a clear requirement and bounded cardinality.

For example, a service might monitor 300 ms and 800 ms thresholds for interactive operations. There is no need to also declare 310, 320, and 330 ms thresholds if they do not correspond to product decisions or alerts.

For multiple operation types with different characteristics, create separate meters or use an `operation` tag with a small value set. Each SLO must clearly define the eligible request set and how outcomes are handled.

## 10. Testing SLO configuration

`SimpleMeterRegistry` can verify that a Timer records counts and durations, but it does not fully represent backend histogram formats. Testing should be split into two layers:

**Unit test:** verify instrumentation records the right meter, tags, and outcomes.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.time.Duration;

import static org.assertj.core.api.Assertions.assertThat;

class CheckoutMetricsTest {

    @Test
    void recordsSuccessfulPaymentDuration() {
        MeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = Timer.builder("checkout.payment.duration")
            .tag("result", "success")
            .serviceLevelObjectives(
                Duration.ofMillis(300),
                Duration.ofMillis(800)
            )
            .register(registry);

        timer.record(Duration.ofMillis(250));

        assertThat(timer.count()).isEqualTo(1L);
        assertThat(timer.totalTime(java.util.concurrent.TimeUnit.MILLISECONDS))
            .isEqualTo(250.0);

        registry.close();
    }
}
~~~

**Integration test:** use the real registry/exporter to verify the endpoint has buckets at the right thresholds and that metric names and tags are translated as intended. For Prometheus, inspect the exposition for the corresponding `le` buckets, then run the SLI query against test data.

Cases to verify:

- Observations smaller than a threshold are counted in the corresponding bucket.
- Observations equal to a threshold are counted in that `le` bucket.
- Observations larger than a threshold are not counted in lower buckets.
- Failed requests are not counted as good events if the SLI requires success.
- Numerator and denominator use the exact same set of eligible requests.
- The meter is exported with finite-cardinality tags.

## 11. Common mistakes when setting SLOs

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking a threshold simply because current p95 is there | Target reflects only a baseline, not required experience | Start from user expectations and latency budgets |
| Using client-side percentiles to aggregate across instances | Overall result is inaccurate | Use aggregable histogram buckets |
| Not declaring a bucket at the SLO threshold | Cannot accurately compute the ratio of observations below that threshold | Add `serviceLevelObjectives` at the exact threshold |
| Counting fast errors as good events | SLI becomes artificially optimistic | Include the success condition in the good-event definition |
| Using a different denominator scope than numerator | SLI ratio is wrong | Define the exact same eligible request set |
| Creating too many SLO buckets and tags | Cardinality and cost grow | Keep only meaningful thresholds and dimensions |
| Checking dashboards only after deployment | Wrong buckets or tags may be discovered late | Verify exposition and queries in integration tests |

## 12. Workflow for choosing and implementing SLOs

When adding an SLO for a metric:

1. Select the user journey or operation of interest.
2. Define the SLI using good events and total eligible events.
3. Choose latency thresholds based on user experience, time budgets, and baseline data.
4. Choose the target and evaluation window, e.g., 99.9% over 30 days.
5. Declare thresholds with `serviceLevelObjectives` on `Timer` or Spring Boot's `distribution.slo` configuration.
6. Enable histograms if the backend needs to aggregate buckets or compute percentiles.
7. Write queries to calculate threshold compliance ratio and error budget.
8. Create appropriate dashboards and burn-rate alerts.
9. Verify cardinality, exposition, and behavior for successful/failed requests.
10. Periodically review SLOs when user experience, traffic, or service architecture changes.

A useful SLO must be tied to user experience and how the team responds when the target is threatened. Micrometer supplies the buckets and measurements to compute SLIs; selecting good events, thresholds, targets, and time windows remains a product and operational decision. When these definitions are clear, dashboards and alerts help the team protect reliability rather than just displaying latency numbers.
