# Verifying count, totalTime, mean, and max Using Known Durations

Micrometer `Timer` measures the duration of executions of an operation and the number of times the operation is recorded. Four basic statistics help answer four different questions: how many executions occurred, how much total time was spent, what the average duration was, and what the longest execution within the statistics window was.

To understand these statistics precisely, start with a dataset of known durations. By recording fixed `Duration` values directly into a Timer, you can calculate the results by hand and verify them against the API. This verification approach separates statistical semantics from clock jitter and machine execution time.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. The module teaches how to instrument Java applications with Micrometer using counters, gauges, timers, distribution summaries, and controlled tags; integrate Spring Boot, export metrics to monitoring systems, control cardinality, test instrumentation, and interpret operational metrics.

## Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of `count`, `totalTime`, `mean`, and `max` in a Timer.
- Manually calculate all four statistics from a set of known durations.
- Record fixed `Duration` values into a Timer and read results using `TimeUnit`.
- Write tests comparing expected results against the values returned by Micrometer.
- Distinguish `mean` from `median` and percentiles.
- Understand the time-window limitation of `max` and how to aggregate data across multiple instances.

## 1. Four Statistics Answer Four Questions

A Timer records executions of the same type of operation. Each recording contributes to the execution count and total duration.

| Statistic | Question | Meaning |
| --- | --- | --- |
| `count()` | How many times was it recorded? | Total number of executions recorded by the Timer within the registry's statistical scope |
| `totalTime(unit)` | How long did all executions take combined? | Total duration of recorded executions, converted to the requested unit |
| `mean(unit)` | How long did one execution take on average? | Total duration divided by the number of recordings |
| `max(unit)` | How long did the longest one take? | Largest duration observed within the max statistics window |

These four values are related but cannot replace one another. High `count` does not imply high latency. Large `totalTime` can result from many requests, slow individual requests, or both. `mean` indicates the average level, whereas `max` indicates an extreme observed within the max window.

## 2. Using a Dataset with Known Durations

Suppose a payment operation is recorded four times with these durations:

| Execution | Duration |
| ---: | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 300 ms |
| 4 | 400 ms |

From this data, you can calculate manually:

**Count**

There are four executions, so:

`count = 4`

**Total time**

Sum all durations:

`totalTime = 100 + 200 + 300 + 400 = 1,000 ms`

**Mean**

Divide total duration by the count:

`mean = 1,000 / 4 = 250 ms`

**Max**

The largest duration among the four runs is:

`max = 400 ms`

Expected results:

| Statistic | Result |
| --- | ---: |
| count | 4 |
| totalTime | 1,000 ms |
| mean | 250 ms |
| max | 400 ms |

A fixed dataset lets you know the exact results to expect. If you use `System.nanoTime()` or measure a real service call, the duration depends on CPU, thread scheduling, GC, and environment, making it unsuitable for verifying basic calculations.

## 3. Recording Known Durations into a Timer

You can create a Timer from a `MeterRegistry` and record each `Duration` directly:

```java
import java.time.Duration;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.MeterRegistry;

public final class PaymentMetrics {

    private final Timer paymentDuration;

    public PaymentMetrics(MeterRegistry registry) {
        this.paymentDuration = Timer.builder("checkout.payment.duration")
                .description("Payment processing duration")
                .register(registry);
    }

    public void recordKnownSamples() {
        paymentDuration.record(Duration.ofMillis(100));
        paymentDuration.record(Duration.ofMillis(200));
        paymentDuration.record(Duration.ofMillis(300));
        paymentDuration.record(Duration.ofMillis(400));
    }

    public Timer paymentDuration() {
        return paymentDuration;
    }
}
```

Each `record(Duration)` call logs one observation. After four recordings, the Timer holds four duration samples. When reading statistics, specify the desired unit explicitly:

```java
long count = paymentDuration.count();
double totalMillis = paymentDuration.totalTime(TimeUnit.MILLISECONDS);
double meanMillis = paymentDuration.mean(TimeUnit.MILLISECONDS);
double maxMillis = paymentDuration.max(TimeUnit.MILLISECONDS);
```

In this code snippet, you also need to import:

```java
import java.util.concurrent.TimeUnit;
```

Micrometer stores durations at the implementation's internal precision and converts them to `TimeUnit` when reading or exporting. Using the same unit for `totalTime`, `mean`, and `max` allows direct comparison and avoids confusion between nanoseconds, milliseconds, and seconds.

## 4. Testing and Verifying the Four Statistics

`SimpleMeterRegistry` lets you test a Timer without starting a monitoring backend. Create a new registry, record four fixed `Duration` values, and verify the results.

```java
import static java.util.concurrent.TimeUnit.MILLISECONDS;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class TimerStatisticsTest {

    @Test
    void calculatesCountTotalMeanAndMaxFromKnownDurations() {
        var registry = new SimpleMeterRegistry();

        Timer timer = Timer.builder("checkout.payment.duration")
                .description("Payment processing duration")
                .register(registry);

        timer.record(Duration.ofMillis(100));
        timer.record(Duration.ofMillis(200));
        timer.record(Duration.ofMillis(300));
        timer.record(Duration.ofMillis(400));

        assertThat(timer.count()).isEqualTo(4L);
        assertThat(timer.totalTime(MILLISECONDS)).isEqualTo(1000.0);
        assertThat(timer.mean(MILLISECONDS)).isEqualTo(250.0);
        assertThat(timer.max(MILLISECONDS)).isEqualTo(400.0);
    }
}
```

The test above verifies four distinct properties. If `count` is right but `totalTime` is wrong, check the units or how durations are recorded. If `totalTime` is right but `mean` is wrong, check the number of recordings and how the average is computed. If `max` differs from expectations, inspect the max window configuration and read timing.

### Querying Through MeterRegistry

If you want to verify looking up a Timer by name and tags from the registry, you can use:

```java
Timer timer = registry.get("checkout.payment.duration")
        .tag("provider", "card")
        .timer();
```

The name and tags in the query must match the registered `Meter.Id`. If there are multiple providers, each tag combination corresponds to a separate meter and statistics are calculated independently for each meter.

## 5. Formulas and Interpretation

Given recorded durations `d1, d2, ..., dn`, the statistics can be interpreted as follows:

**Count**

`count = n`

Count is the number of observations the Timer has recorded. It is not the number of threads, users, or expected calls. An execution only contributes when instrumentation code actually records a duration into the Timer.

**Total time**

`totalTime = d1 + d2 + ... + dn`

Total time sums the durations of every recorded execution. If a single Timer measures request processing, total time is the sum of processing times across recorded requests, not the wall-clock time the process has been alive.

**Mean**

`mean = totalTime / count`

Mean is the arithmetic average. If there are no observations yet, `count` is 0 and there is no meaningful average duration to interpret. Avoid dividing by 0 in queries or analysis code.

**Max**

`max = max(d1, d2, ..., dn)`

Max is the largest duration currently retained by the max statistics mechanism. In Micrometer, a Timer's max is usually a time-window max rather than the largest value since application startup.

## 6. Distinguishing Time-Window Max from Lifetime Max

An important detail when reading a Timer is that `max` can be managed using a time window. Micrometer uses a time-window mechanism for max statistics; expiration duration and buffer window count depend on `DistributionStatisticConfig` and registry configuration.

This means:

- Max reflects the largest value still inside the current statistics window.
- When older observations expire and no larger new samples arrive, max can decrease or return to 0 once the window expires.
- Max should not be interpreted as the highest peak since process startup.
- Different registries and configurations can exhibit different window behaviors.

For example, a 2-second request is recorded and becomes max. After the window containing that observation expires, if only 100–200 ms requests are recorded in the new window, max may reflect 200 ms. That does not mean the 2-second request never occurred; it has simply aged out of the max window.

If you need to retain peak history over long periods, rely on your metrics storage system and appropriate query intervals. Do not treat a single `timer.max()` read as a historical archive.

## 7. Mean Is Not Median or Percentile

Mean is the arithmetic average, whereas median (p50) and percentiles describe positions within a distribution. They can diverge widely when data is skewed or when a few requests are very slow.

For example, given durations:

`10 ms, 10 ms, 10 ms, 10 ms, 950 ms`

We have:

- Count = 5.
- Total time = 990 ms.
- Mean = 198 ms.
- Median = 10 ms.
- Max = 950 ms.

Mean is pulled upward by one very large observation. It does not indicate how quickly most requests finish. If you need to analyze latency distributions, configure histograms or percentiles tailored to your backend and observability goals. Percentiles have specific calculation and aggregation rules; you cannot accurately reconstruct a distribution from `count`, `totalTime`, `mean`, and `max` alone.

## 8. Aggregating Data Across Multiple Instances

When a service runs across multiple instances, do not take the simple average of individual means if each instance handles a different number of requests.

Suppose:

| Instance | Count | Total time | Mean |
| --- | ---: | ---: | ---: |
| A | 100 | 10,000 ms | 100 ms |
| B | 10 | 5,000 ms | 500 ms |

The simple average of the two means is 300 ms, which does not reflect the true average across all 110 requests.

The proper aggregated mean is calculated from total duration divided by total count:

`global mean = (10,000 + 5,000) / (100 + 10) ≈ 136.36 ms`

Therefore, when querying metrics across multiple instances, sum `totalTime` and `count` first, and then compute the ratio. This preserves proper weighting by each instance's observation count.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing `totalTime` with process uptime | Misjudging time consumption | Understand `totalTime` is the sum of recorded durations |
| Using `count` as successful request count | Includes every recorded run, potentially including failed requests | Classify outcomes using tags or separate meters |
| Reading `mean` without checking `count` | Interpreting an average when no observations exist | Check `count` before drawing conclusions |
| Comparing durations in different units | Off by thousands or millions of times | Use the same `TimeUnit` |
| Treating `max` as peak since startup | Overlooking time-window semantics | Check expiry and buffer configuration |
| Using `mean` instead of p95 or p99 | Missing latency tails | Configure histograms/percentiles |
| Averaging per-instance means | Low-traffic instances get excessive weight | Sum `totalTime` and `count` first |
| Using real wall time to test calculations | Tests depend on environment and load | Record fixed, known `Duration` values |

## 10. Timer Verification Checklist

When building or reviewing instrumentation, verify:

1. Does each operation to measure call Timer `record` exactly once?
2. Does the test dataset have known durations?
3. Does `count` equal the number of recorded samples?
4. Does `totalTime` equal the sum of samples after converting to the same unit?
5. Does `mean` equal `totalTime` divided by `count`?
6. Does `max` equal the largest sample in the current max window?
7. Is the registry's time-window configuration clearly understood?
8. Is `mean` distinguished from median and percentiles?
9. When aggregating multiple instances, are `count` and `totalTime` summed before calculating `mean`?

## Conclusion

Count shows how many times an operation was recorded; `totalTime` is the total duration; `mean` is `totalTime` divided by `count`; `max` is the largest value currently held by the max statistic within its window. Using fixed `Duration` values such as 100, 200, 300, and 400 ms allows exact verification of `count = 4`, `totalTime = 1,000 ms`, `mean = 250 ms`, and `max = 400 ms`.

When reading production metrics, pay attention to units, statistical scope, and window configuration. `mean` does not fully describe latency distributions, and `max` is not necessarily a lifetime peak. Combining `count`, `totalTime`, `mean`, and `max` with histograms or percentiles when needed enables more accurate performance interpretation.
