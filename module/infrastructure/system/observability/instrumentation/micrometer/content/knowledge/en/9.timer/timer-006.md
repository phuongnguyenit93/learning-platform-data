# Selecting Outcome Tags After an Operation Completes

When measuring the duration of an operation, sometimes the outcome is only known after the operation finishes. A request may succeed, be rejected by business rules, time out, or fail due to a technical error. If you want to analyze latency by outcome, you need to record the duration into a meter with the corresponding tag once the outcome has been determined.

Micrometer provides `Timer.Sample` for this scenario. You start the sample before performing the work, classify the outcome when the work completes, and then stop the sample with a `Timer` carrying the appropriate tag. As a result, durations for different outcomes are recorded into separate meters while sharing the same metric name and tag convention.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this approach helps analyze success and failure latency, track timeouts, test instrumentation, and interpret operational metrics. The key rule is that tags must describe classified outcomes using a bounded set of values.

## 1. Why Select Tags After the Operation Completes?

If you create a timer with an `outcome` tag right before calling a service, the application does not yet know how the operation will end at that moment. Setting a default `outcome=success` upfront and measuring can misclassify requests that throw exceptions or time out.

For example, a payment operation has these outcomes:

| Operation Outcome | `outcome` Tag Value | Meaning |
| --- | --- | --- |
| Payment accepted | `success` | Transaction completed as expected |
| Rejected by business rules | `rejected` | Operation finished normally but was not accepted |
| Timed out waiting | `timeout` | No result received within the allowed time limit |
| Other technical error | `error` | Operation failed due to a non-timeout error |
| Cancelled | `cancelled` | Processing flow was cancelled before completion |

These values are examples of a controlled vocabulary. The application should select categories suited to its domain and use them consistently everywhere the timer is recorded. Do not put exception messages, stack traces, request IDs, order IDs, or response payloads into tags.

## 2. Using Timer.Sample to Stop the Timer After Knowing the Outcome

`Timer.Sample` stores the start timestamp using the registry's clock. When the operation ends, call `sample.stop(timer)` to record the elapsed duration into the selected timer. The timer can be retrieved from the registry after determining the tag:

```java
Timer.Sample sample = Timer.start(registry);

String outcome = "error";
try {
    PaymentResult result = paymentGateway.charge(command);
    outcome = result.approved() ? "success" : "rejected";
    return result;
} catch (TimeoutException ex) {
    outcome = "timeout";
    throw ex;
} finally {
    sample.stop(registry.timer(
            "payment.processing",
            "outcome", outcome));
}
```

The example above defaults `outcome` to `error`. When the operation returns successfully, the code replaces the value with `success` or `rejected`; on timeout, the code sets `timeout`. If another exception or error occurs before the outcome is determined, the default `error` value remains. The `finally` block always stops the sample once for this execution flow, even when the exception is rethrown to the caller.

`registry.timer(name, key, value)` retrieves or registers the timer with the given name and tag. When the same name and tag set are reused, measurements accumulate into the same meter. Thus, successful payments are recorded into `payment.processing{outcome="success"}`, while rejected ones go into `payment.processing{outcome="rejected"}`.

Do not call `sample.stop(...)` multiple times for the same sample. Choose a single completion point to record the duration—typically `finally` for synchronous operations or the completion callback for asynchronous operations.

## 3. Encapsulating Classification Rules for Reuse

When multiple operations need outcome-based timing, you can encapsulate the measurement logic in a metrics component. The following example accepts a `Callable` to execute the work and a `Predicate` to distinguish successful outcomes from business rejections:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.TimeoutException;
import java.util.function.Predicate;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class PaymentMetrics {
    private final MeterRegistry registry;

    public PaymentMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(
            Callable<T> operation,
            Predicate<T> isSuccessful) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            T result = operation.call();
            outcome = isSuccessful.test(result) ? "success" : "rejected";
            return result;
        } catch (TimeoutException ex) {
            outcome = "timeout";
            throw ex;
        } catch (CancellationException ex) {
            outcome = "cancelled";
            throw ex;
        } finally {
            sample.stop(registry.timer(
                    "payment.processing",
                    "outcome", outcome));
        }
    }
}
```

Callers can pass the business method and the success-detection rule:

```java
PaymentResult result = paymentMetrics.record(
        () -> paymentGateway.charge(command),
        PaymentResult::approved);
```

In this example, `PaymentResult::approved` returns `true` when the transaction is accepted. If it returns `false`, the timer is tagged with `outcome=rejected`. Timeouts and cancellations are classified separately; remaining exceptions keep the default `error` group and are rethrown. The metrics component neither swallows exceptions nor alters business results.

If the operation has multiple business states, replace the predicate with a classifier function returning an enum or a fixed set of values. For instance, a search API might distinguish `found`, `not_found`, `timeout`, and `error`. Avoid turning arbitrary strings supplied by services or users directly into tags.

## 4. Distinguishing Business Outcomes from Technical Errors

Not every non-successful result is an exception. For example, a payment declined for insufficient limit is a valid business outcome; the gateway does not necessarily throw an exception. If you lump all such cases into `error`, dashboards will conflate normal rejections with infrastructure incidents.

Establish clear boundaries:

- `success`: the operation completed and achieved the expected result.
- `rejected`: the operation completed normally, but business rules rejected the request.
- `timeout`: did not complete within the allowed time limit.
- `error`: technical failure or exception outside the specifically classified groups.
- `cancelled`: the operation was cancelled and the system needs to track that case separately.

Not every application needs all five values. If the domain has no concept of rejection or cancellation, omit unnecessary groups. What matters is defining meaningful, bounded tags that are consistent across instances.

## 5. Keeping Outcome Tag Cardinality Low

Each tag value combined with the meter name produces a distinct meter ID. In Prometheus, each label combination corresponds to a separate time series. Therefore, the `outcome` tag should have a small number of predefined values.

Appropriate example:

```java
registry.timer("payment.processing", "outcome", "success");
registry.timer("payment.processing", "outcome", "rejected");
registry.timer("payment.processing", "outcome", "timeout");
registry.timer("payment.processing", "outcome", "error");
```

Inappropriate example:

```java
// Do not use exception messages as tags.
registry.timer("payment.processing", "error", exception.getMessage());

// Do not use transaction IDs or request IDs as tags.
registry.timer("payment.processing", "transaction", transactionId);
```

Exception messages and IDs typically have a huge number of values, often nearly unique. Putting them into tags can create vast numbers of time series, increasing memory usage and storage costs. If you need to investigate specific errors, log the exception alongside a correlation ID in logs or traces; metrics should only store aggregated outcome categories.

Use the same `outcome` key and the same vocabulary for timers with the same meaning. Do not let one instance record `failure`, another record `error`, and a third record the exception class name, because aggregation will end up with inconsistent groups.

## 6. Reading Timers by Outcome in the Receiving System

With the Prometheus registry, a Micrometer timer is typically published as `_count` and `_sum` series; when histograms are enabled, `_bucket` series are added. Exact names depend on the naming convention and base unit, so inspect the `/actuator/prometheus` endpoint before writing queries.

For example, a `payment.processing` timer with an `outcome` tag may be published as:

```text
# HELP payment_processing_seconds Duration of payment processing
# TYPE payment_processing_seconds histogram
payment_processing_seconds_bucket{outcome="success",le="0.1"} 80
payment_processing_seconds_bucket{outcome="success",le="0.5"} 115
payment_processing_seconds_bucket{outcome="success",le="+Inf"} 120
payment_processing_seconds_count{outcome="success"} 120
payment_processing_seconds_sum{outcome="success"} 18.4
payment_processing_seconds_bucket{outcome="timeout",le="0.1"} 0
payment_processing_seconds_bucket{outcome="timeout",le="0.5"} 1
payment_processing_seconds_bucket{outcome="timeout",le="+Inf"} 3
payment_processing_seconds_count{outcome="timeout"} 3
payment_processing_seconds_sum{outcome="timeout"} 9.0
```

The lines above only illustrate format and meaning. You can use `rate()` to compute completions per second by outcome:

```promql
sum by (outcome) (
  rate(payment_processing_seconds_count[5m])
)
```

You can estimate the average duration in the window by dividing the rate of total time by the rate of executions:

```promql
sum by (outcome) (
  rate(payment_processing_seconds_sum[5m])
)
/
sum by (outcome) (
  rate(payment_processing_seconds_count[5m])
)
```

The resulting unit is seconds per execution. If an outcome has no recordings in the window, the denominator may be 0 or absent; dashboards should handle missing data rather than interpreting it as zero duration.

When histograms are enabled, you can compute p95 separately for each outcome:

```promql
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(payment_processing_seconds_bucket[5m])
  )
)
```

Splitting by outcome helps detect cases where failed or timed-out requests have markedly different durations from successful ones. However, do not assume timeouts are always slower if a timeout is returned early due to a circuit breaker or internal limit; understand the actual timeout policy and execution path.

## 7. Testing Tag Selection After Completion

You can use `SimpleMeterRegistry` to verify that the timer is recorded under the right outcome without starting Prometheus. Example testing both success and rejection:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class PaymentMetricsTest {
    @Test
    void recordsTimerWithOutcomeAfterOperationCompletes() throws Exception {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            PaymentMetrics metrics = new PaymentMetrics(registry);

            boolean approved = metrics.record(() -> true, Boolean::booleanValue);
            boolean rejected = metrics.record(() -> false, Boolean::booleanValue);

            assertThat(approved).isTrue();
            assertThat(rejected).isFalse();
            assertThat(registry.get("payment.processing")
                    .tag("outcome", "success")
                    .timer()
                    .count()).isEqualTo(1L);
            assertThat(registry.get("payment.processing")
                    .tag("outcome", "rejected")
                    .timer()
                    .count()).isEqualTo(1L);
        }
    }
}
```

You should write separate tests for timeouts and technical errors to ensure exceptions are still rethrown and the timer is recorded with the corresponding outcome:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeoutException;

@Test
void recordsTimeoutAndPropagatesException() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        PaymentMetrics metrics = new PaymentMetrics(registry);

        assertThrows(TimeoutException.class, () ->
                metrics.record(() -> {
                    throw new TimeoutException("gateway timed out");
                }, Boolean::booleanValue));

        assertThat(registry.get("payment.processing")
                .tag("outcome", "timeout")
                .timer()
                .count()).isEqualTo(1L);
    }
}
```

These unit tests verify tag selection and recording counts. They do not verify Prometheus format or exported metric names; that requires integration tests with the actual registry adapter.

## 8. Measuring Asynchronous Operations

For synchronous operations, the `finally` block runs after the call returns or throws an exception. For asynchronous operations, the method may return a `CompletableFuture` immediately while the work is still running. If you stop the sample in the `finally` block of the future-creating method, the timer only measures future creation time, not work completion time.

Stop the sample inside the completion callback:

```java
Timer.Sample sample = Timer.start(registry);

return paymentGateway.chargeAsync(command)
        .whenComplete((result, error) -> {
            String outcome = "error";
            try {
                if (error != null) {
                    if (causedByCancellation(error)) {
                        outcome = "cancelled";
                    } else if (causedByTimeout(error)) {
                        outcome = "timeout";
                    }
                } else {
                    outcome = result.approved() ? "success" : "rejected";
                }
            } finally {
                sample.stop(registry.timer(
                        "payment.processing",
                        "outcome", outcome));
            }
        });
```

`causedByTimeout` and `causedByCancellation` are application exception-classification functions; in practice, they may need to unwrap `CompletionException` or `ExecutionException` to inspect the root cause. The `whenComplete` callback executes when the stage completes, whether normally or exceptionally. The default value is `error`, and `finally` guarantees the sample is still stopped if reading the result raises an error. Ensure the sample is stopped only once.

If the future is cancelled, check how the asynchronous library represents cancellation and map it to the `cancelled` group if you want to track it separately. Do not treat returning a future as the moment the operation finished.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting `outcome=success` before calling the service | Exceptions and timeouts are miscounted as successes | Determine outcome after the operation returns or fails |
| Recording the timer only when no exception occurs | Error and timeout durations are lost | Record inside `finally` or the completion callback |
| Merging business rejections into technical errors | Dashboards misrepresent the system error rate | Separate `rejected` from `error` if business needs the distinction |
| Using exception messages as tags | Uncontrolled cardinality growth | Map to a bounded error set; put details in logs/traces |
| Using multiple vocabularies for the same outcome | Data fragments into inconsistent series | Standardize tag keys and value sets |
| Stopping the sample right after receiving a future | Timer only measures future creation time | Stop the sample when the future actually finishes |
| Stopping one sample multiple times | Duplicate duration recordings or logic errors | Pick a single completion point per sample |

## 10. Implementation Workflow

When you need to analyze duration by outcome, follow this sequence:

1. Identify the start and end boundaries of the operation to measure.
2. Define a small, clear set of outcomes, such as `success`, `rejected`, `timeout`, `error`.
3. Start `Timer.Sample` immediately before the operation.
4. Determine the outcome from the return value or error type when the operation finishes.
5. Stop the sample with the timer carrying the corresponding `outcome` tag in `finally` or the completion callback.
6. Preserve exceptions and business results so instrumentation does not alter application behavior.
7. Test each outcome branch using `SimpleMeterRegistry`.
8. Check registry output and backend queries to confirm metrics are properly split.

Selecting the outcome tag after the operation completes ensures the timer accurately reflects both duration and outcome. Using `Timer.Sample` together with a controlled tag vocabulary lets operations teams compare latency across successes, rejections, timeouts, and technical errors without unintentionally inflating cardinality.
