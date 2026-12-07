# maximumAllowableTags for Capping Tag Value Counts Within Budget

Micrometer uses tags to split metrics into analytical dimensions. Each new tag value can create an additional meter identity and time series. If a tag accepts free-form data such as full URLs, user IDs, or file names, series counts can grow with request volume and consume backend memory, storage capacity, and query cost.

`MeterFilter.maximumAllowableTags` sets a limit on the number of distinct values for a tag key on meters whose names match a prefix. When the limit is exceeded, the `onMaxReached` filter decides how to handle the new meter; a common choice is `MeterFilter.deny()`. This is a cardinality protection layer at meter registration time and should be paired with tag normalization right at the source.

## 1. Why Do Tag Value Counts Need a Budget?

In Micrometer, a meter name together with its set of tag key/value pairs forms the meter's identity. For example:

~~~text
jobs.completed{worker_pool="mail"}
jobs.completed{worker_pool="report"}
jobs.completed{worker_pool="export"}
~~~

Three `worker_pool` values create three different meter identities. The time-series backend stores each label combination as a separate data series.

A tag with a finite value set is usually easy to control:

- method: GET, POST, PUT, DELETE.
- outcome: success, failure, rejected.
- worker_pool: mail, report, export.
- region: preconfigured region codes.

A tag with nearly unbounded values easily creates high cardinality:

- `user_id` or `order_id`.
- `request_id` or `trace_id`.
- Full URL with query string.
- Arbitrary file names or tenant names.
- Exception contents or free-form error messages.

For example, if every request has its own `request_id` and `request_id` is put into a tag, each request can create a new time series. In a system receiving thousands of requests per second, the series count will explode rapidly.

## 2. What Does maximumAllowableTags Limit?

The API has the signature:

~~~java
MeterFilter.maximumAllowableTags(
    String meterNamePrefix,
    String tagKey,
    int maximumTagValues,
    MeterFilter onMaxReached
)
~~~

Meaning of parameters:

| Parameter | Meaning |
|---|---|
| meterNamePrefix | Meter name prefix to which the filter applies |
| tagKey | Tag key whose value count is limited |
| maximumTagValues | Maximum number of distinct values accepted |
| onMaxReached | Filter deciding how to handle when the limit is exceeded |

Example:

~~~java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "jobs.completed",
        "worker_pool",
        3,
        MeterFilter.deny()
    )
);
~~~

With the configuration above, meters whose names start with `jobs.completed` and have the `worker_pool` tag are limited to at most three distinct values. When a fourth value arrives, `MeterFilter.deny()` rejects registering the over-limit meter.

Note: `maximumAllowableTags` limits the number of distinct values of one tag key within the scope of meter names matching the prefix. It does not limit the total number of tag keys on a meter, does not limit every other tag, and does not set a global budget for the entire registry.

## 3. Example of Limiting Tags for a Worker Pool

Suppose the system has three allowed worker groups: `mail`, `report`, and `export`. Configure the filter before meters are registered:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {
    @Bean
    MeterFilter workerPoolTagLimit() {
        return MeterFilter.maximumAllowableTags(
            "jobs.completed",
            "worker_pool",
            3,
            MeterFilter.deny()
        );
    }
}
~~~

Register meters by group:

~~~java
registry.counter(
    "jobs.completed",
    "worker_pool", "mail"
).increment();

registry.counter(
    "jobs.completed",
    "worker_pool", "report"
).increment();

registry.counter(
    "jobs.completed",
    "worker_pool", "export"
).increment();
~~~

These three values are within budget. If the code subsequently registers:

~~~java
registry.counter(
    "jobs.completed",
    "worker_pool", "unknown-pool"
).increment();
~~~

the filter will apply `onMaxReached` and deny the new meter because the three-value limit has been exceeded.

As a result, metrics for already-registered values continue operating; the meter with the threshold-exceeding tag value is not added to the registry. Data for the denied value is not automatically added into an `"other"` group. If you want to retain metrics for unrecognized inputs, normalize them to a valid value before registering the meter.

The filter only limits the count of values; it does not know which values are business-allowed. The first registered values consume the budget; under concurrent registration, which set of values gets accepted can depend on arrival order. Therefore, do not use `maximumAllowableTags` in place of an allowlist. Validate and normalize inputs first, then use the filter to block unexpected cases.

## 4. Blocking Over-Threshold Meters Does Not Mean Grouping Values

A common misconception is thinking that when the limit is exceeded, `MeterFilter` automatically replaces new values with `"other"`. This is not true when `onMaxReached` is configured as `deny`.

Suppose the limit is two values:

~~~text
worker_pool=mail
worker_pool=report
worker_pool=export
worker_pool=other
~~~

If `mail` and `report` were registered first, `export` and `other` will be denied when the filter is configured with `MeterFilter.deny()`. They are not automatically converted into `worker_pool=other`.

If the goal is to keep a fallback group, normalize input before calling the registry:

~~~java
private String normalizeWorkerPool(String rawValue) {
    return switch (rawValue) {
        case "mail", "report", "export" -> rawValue;
        default -> "other";
    }
}

public void recordCompleted(String rawWorkerPool) {
    registry.counter(
        "jobs.completed",
        "worker_pool",
        normalizeWorkerPool(rawWorkerPool)
    ).increment();
}
~~~

In this case, there are only four valid values: `mail`, `report`, `export`, and `other`. The filter can set a limit of four values as an extra protective layer.

Normalizing at the source also helps govern data before a meter is created. If input is identifying or sensitive data, do not put it into a tag and expect the filter to block it afterward. The initial value may already have been processed in code, logs, or other systems; filters are not a sensitive-data protection mechanism.

## 5. Choosing the Exact Prefix and Tag Key

`meterNamePrefix` determines which group of meters the limit applies to. Choosing too broad a prefix can affect unrelated meters; choosing too narrow a prefix can miss meters needing protection.

Example:

~~~java
MeterFilter.maximumAllowableTags(
    "http.server.requests",
    "uri",
    100,
    MeterFilter.deny()
)
~~~

This filter targets the HTTP server requests meter group whose names start with `http.server.requests` and have the `uri` tag.

When choosing a prefix, verify the actual meter name registered by the registry. Some frameworks or versions may alter meter names or how names are normalized when exported to a backend.

The tag key must match the exact key in `Meter.Id`. If the application uses `uri` but the filter limits `path`, the filter will not apply to the `uri` tag. Inspect actual meter IDs and tags rather than guessing from display names on dashboards.

If you need to protect multiple meter names or multiple tag keys, register separate filters with corresponding prefixes and keys. Do not use one broad filter for the whole registry if different metric groups have different budgets.

## 6. Limiting Tag Values Differs from Limiting Total Meters

`maximumAllowableTags` limits the number of distinct values of one tag key. Micrometer also has another filter, `maximumAllowableMetrics`, to limit the number of meters matching a prefix.

Example:

~~~java
registry.config()
    .meterFilter(
        MeterFilter.maximumAllowableMetrics(
            "jobs.",
            200,
            MeterFilter.deny()
        )
    )
    .meterFilter(
        MeterFilter.maximumAllowableTags(
            "jobs.completed",
            "worker_pool",
            4,
            MeterFilter.deny()
        )
    );
~~~

These two limits solve two different problems:

| Filter | Limit |
|---|---|
| maximumAllowableMetrics | Number of registered meters whose names match the prefix |
| maximumAllowableTags | Number of distinct values of one tag key on meters matching the prefix |

One meter can have multiple tag keys and many value combinations. Limiting each tag key individually does not automatically guarantee a low total number of meter combinations.

For instance, if there are four `worker_pool` values, five `outcome` values, and three `region` values, the maximum combinations can reach:

~~~text
4 × 5 × 3 = 60 meter identities
~~~

This is why you must calculate the cardinality budget across the entire combination of tags, not just look at the value count of one tag in isolation.

## 7. Calculating a Cardinality Budget

Suppose the `jobs.completed` metric has these dimensions:

| Tag | Expected values |
|---|---:|
| worker_pool | 4 |
| outcome | 3 |
| region | 5 |

Maximum combinations:

~~~text
4 × 3 × 5 = 60 series
~~~

If the metric has a histogram, each bucket series can multiply the series count many times over. With 20 buckets, estimated bucket series can be `60 × 20 = 1,200`, not counting `count`, `sum`, and other statistical series.

Therefore, the budget must account for:

1. Value counts of each tag key.
2. Combinations across tags.
3. Number of meter names.
4. Number of buckets if histograms are enabled.
5. Number of registries/backends receiving metrics.
6. Number of application instances exporting data.

`maximumAllowableTags` helps protect one specific dimension. It does not replace metric schema design and does not guarantee an overall series budget.

## 8. Configuring with Spring Boot

In Spring Boot Actuator, you can declare `MeterFilter` as a bean. Spring Boot will apply `MeterFilter` beans to auto-configured registries:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterFilter workerPoolTagLimit() {
        return MeterFilter.maximumAllowableTags(
            "jobs.completed",
            "worker_pool",
            4,
            MeterFilter.deny()
        );
    }
}
~~~

If the application has multiple `MeterRegistry` instances, verify that the filter is applied to each registry needing protection. Registries can have different lifecycles or configurations; do not assume every manually created registry receives the same filter bean.

For a manually created registry, attach the filter directly via `registry.config().meterFilter(...)`. Ensure filters are configured before binders, auto-configuration, or business code register meters.

## 9. Application Timing and Filter Order

`MeterFilter` takes effect during meter registration. Once meters already exist, adding a new filter does not automatically rescan and remove previously registered meters.

Therefore:

1. Create the registry.
2. Configure filters and common tags.
3. Register binders and custom meters.
4. Begin receiving traffic or processing work.
5. Monitor accepted and denied meters.

If a filter is added after a group of meters was already registered, old meters may remain even if they exceed the new budget. To change policies, plan registry re-initialization or migration suited to the application lifecycle.

When there are multiple filters, the order and behavior of each filter must be verified. One filter may rename the meter or tag before the limiting filter inspects the identity. Keep configuration simple, order filters deliberately, and verify outcomes against the actual registry.

## 10. Testing maximumAllowableTags

You can use `SimpleMeterRegistry` to test that the filter rejects values exceeding the threshold:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class MaximumAllowableTagsTest {

    @Test
    void deniesNewTagValuesAfterLimit() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            registry.config().meterFilter(
                MeterFilter.maximumAllowableTags(
                    "jobs.completed",
                    "worker_pool",
                    2,
                    MeterFilter.deny()
                )
            );

            registry.counter(
                "jobs.completed",
                "worker_pool", "mail"
            ).increment();

            registry.counter(
                "jobs.completed",
                "worker_pool", "report"
            ).increment();

            assertNotNull(
                registry.find("jobs.completed")
                    .tag("worker_pool", "mail")
                    .counter()
            );

            assertNotNull(
                registry.find("jobs.completed")
                    .tag("worker_pool", "report")
                    .counter()
            );

            registry.counter(
                "jobs.completed",
                "worker_pool", "export"
            ).increment();

            assertNull(
                registry.find("jobs.completed")
                    .tag("worker_pool", "export")
                    .counter()
            );
        }
    }
}
~~~

The test verifies that the first two values are registered and the third value has no meter in the registry. For the project's specific Micrometer version, run tests to confirm exact API and runtime behavior.

You can add cases for:

- Meter names not matching the prefix are not limited by this filter.
- Tag keys other than the configured tag key are not limited by this filter.
- Re-registering a meter with the same identity does not consume another tag value slot.
- Multiple threads concurrently registering new values do not exceed the set budget.
- Filters configured before versus after meter registration demonstrate the lifecycle difference.

## 11. Handling Budget Exceedance

When a filter denies a new meter, you need a way to detect and investigate it. If it only silently denies, dashboards may miss data without operations knowing why.

You should:

- Log in a controlled manner where normalization happens or where invalid inputs are detected.
- Track known tag values and how often inputs fall into the `other` group.
- Check actual series counts in the backend.
- Set alerts if a group of metrics suddenly disappears or drops abnormally.
- Adjust the budget only after identifying the source of cardinality growth.

Do not log malicious or sensitive tag values just for diagnostics. You can log the metric name, tag key, and normalized category information without storing raw identifier values.

If you need to count how many times inputs were routed to `other`, create a separate Counter with a finite tag such as `reason=unknown_worker_pool`. Do not create a counter with a tag containing raw input.

## 12. Common Mistakes

- **Interpreting maximumAllowableTags as a limit on tag key count:** The API limits the number of distinct values of a single tag key.
- **Thinking over-threshold values automatically become other:** With `MeterFilter.deny()`, the new meter is denied, not grouped.
- **Using filters instead of data normalization:** Free-form values can still be sensitive data and must not be put into tags.
- **Choosing too broad a prefix:** Can block meters belonging to unrelated groups.
- **Choosing too narrow a prefix:** Misses meters needing limitation.
- **Configuring filters after meters are registered:** Old meters are not automatically deleted or re-evaluated.
- **Limiting only one tag while ignoring other tags:** Multi-dimensional combinations can still produce high cardinality.
- **Forgetting histogram buckets:** Histograms multiply series counts per tag combination.
- **Using maximumAllowableMetrics instead of maximumAllowableTags:** The two filters serve different purposes.
- **Not monitoring denied meters:** Dashboards miss data with no explanatory signal.

## 13. Implementation Checklist

- [ ] Identify the metric name prefix needing protection.
- [ ] Pick the exact tag key at high cardinality risk.
- [ ] Set `maximumTagValues` based on a realistic budget.
- [ ] Choose `onMaxReached` explicitly, typically `MeterFilter.deny()`.
- [ ] Normalize free-form data to a finite value set before registering meters.
- [ ] Use `other` for unrecognized inputs if business needs to retain counts.
- [ ] Configure filters before binders and meters are registered.
- [ ] Calculate cardinality from the product of tags and histogram bucket counts.
- [ ] Use `maximumAllowableMetrics` when needing to limit overall meter count by prefix.
- [ ] Test both accepted and denied values.
- [ ] Monitor missing metrics and investigate when the budget is hit.
- [ ] Never put IDs or sensitive data into tags or logs.

`maximumAllowableTags` is a useful guardrail at meter registration time: it caps the number of distinct values of one tag key in a specified metric group. Use it after designing a finite tag set and normalizing data at the source. By combining per-tag limits, an overall series budget, and registry testing, an application can control cardinality while preserving necessary analytical dimensions.
