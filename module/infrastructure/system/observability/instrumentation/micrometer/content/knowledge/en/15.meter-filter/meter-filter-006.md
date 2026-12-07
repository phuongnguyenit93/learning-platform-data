# maximumAllowableMetrics for Limiting the Number of Registered Meters

## Limiting the Number of Meters in a Registry

Micrometer allows applications to create meters dynamically by name and tags. This is flexible when metrics need to be broken down by HTTP method, outcome, queue, region, or operation type. However, if every tag combination creates a new meter, the number of meters in the registry can grow rapidly. Unbounded tag values such as request ID, user ID, order ID, or full URLs can cause meter counts to grow with traffic and uptime.

**MeterFilter.maximumAllowableMetrics(...)** provides a cap on the total number of meters allowed to be registered in a registry. Once the meter count reaches the threshold, new meter identities are denied. Meters that have already been accepted continue to operate.

This filter is a registry-level guardrail. It helps curb uncontrolled growth in meter counts, but it does not replace low-cardinality tag design. When the threshold is reached, some new metrics may be dropped, even if they are operationally useful.

## Why Limit the Number of Meters?

### Tags create distinct meters

Micrometer identifies a meter by name, type, and tag set. The same name with different tags can create distinct meters.

For example:

~~~java
registry.counter("http.requests", "method", "GET");
registry.counter("http.requests", "method", "POST");
registry.counter("http.requests", "method", "DELETE");
~~~

The three calls above create separate meters because each has a different `method` tag value. With a tag that has a finite value set like HTTP method, the number of meters is predictable.

If a request ID is used:

~~~java
registry.counter("http.requests", "request_id", requestId);
~~~

Each request can generate a new `request_id` value and thus create another meter. As traffic increases, the registry can accumulate thousands or millions of meters. Every meter consumes memory in the application and can generate additional data when exported to a backend.

### Consequences of unbounded meter growth

A large number of meters can cause many problems:

- Increased memory consumed by the registry to hold meters and metadata.
- Increased collection or scrape time because many meters must be iterated and exported.
- Increased time series count and storage volume in the backend.
- Slower queries and dashboards.
- Increased ingestion cost or cardinality-based billing on the monitoring platform.
- Making critical metrics harder to observe amidst noisy data.

Limiting the number of meters places a ceiling on accepted meter identities. However, if the root cause is an uncontrolled tag, the filter only blocks what exceeds the threshold; meters created before hitting the threshold still exist and may already consume substantial resources.

## How maximumAllowableMetrics Works

### Declaring the limit

You can install the filter directly on a registry:

~~~java
registry.config()
    .meterFilter(MeterFilter.maximumAllowableMetrics(1000));
~~~

In the example, the registry accepts at most 1,000 meter identities through this filter. After reaching the limit, new meters not in the already-accepted set will be denied.

The limit applies to the registry on which the filter is installed. It does not automatically create a shared budget across all registries in the process. If an application has multiple independent registries, you must understand which registry the filter is attached to and how each registry is configured.

### Already-accepted meters continue to function

Once a meter is successfully registered, subsequent lookups with the same identity continue using that meter. The filter does not reject every `increment` or `record` call; it controls the registration of new meter identities.

For example, if the meter `http.requests` with `method=GET` has already been accepted, subsequent calls:

~~~java
Counter requests = registry.counter("http.requests", "method", "GET");
requests.increment();
~~~

will continue updating the existing meter. Reaching the threshold does not stop the already-registered `GET` meter from working.

Conversely, if `method=PATCH` has never been registered and the limit is already reached, registering the meter for `PATCH` will be denied. Application code may still receive a no-op meter object and call `increment`, but measurements are not stored in the registry.

### New identities consume the budget

Different combinations of names and tags create different identities. For example, two meters with the same name `http.requests` but `method=GET` and `method=POST` count as two separate meters.

Calling a builder or registry multiple times with the same identity should not be thought of as creating multiple new meters. What needs controlling is the number of distinct registered identities, especially dynamic tag combinations.

The filter caps the total number of meters passing through it, not each meter name individually. If you need separate budgets by meter group or name, combine it with selective filters or a custom `MeterFilter`.

## How Does a Denied Meter Behave?

When a meter is denied by a filter, Micrometer does not register that meter into the registry. Typically, the meter creation call returns a corresponding no-op implementation so application code can continue calling methods like `increment` or `record` without handling exceptions on every recording site.

This lets the filter act as a guardrail, but it also means denied metrics can disappear silently from the backend. Applications should not rely on a meter call succeeding to conclude that measurements were stored.

Therefore, you need a strategy to observe threshold saturation:

- Track the number of registered meters in the registry.
- Check logs or diagnostic mechanisms when configuring filters.
- Test meters expected to be kept and meters that may be denied.
- Choose a threshold with enough headroom for valid new meters.
- Avoid setting the threshold so low that essential startup metrics are lost.

Do not assume `maximumAllowableMetrics` automatically emits business alerts when the threshold is reached. The filter primarily decides whether registration is allowed; monitoring threshold saturation must be designed separately.

## Limiting Meters Does Not Equal Limiting Time Series

One Micrometer meter can be represented by the backend as multiple time series. For example, a Timer or DistributionSummary can export count, sum, max, histogram buckets, and percentiles depending on the registry and configuration.

Therefore, a limit of 1,000 meters does not mean the backend is guaranteed to have only 1,000 time series. One meter with a histogram can generate many time series; the number of buckets, tags, and exporter type affect the total number of stored series.

You need to distinguish:

| Concept | Meaning | Control mechanism |
|---|---|---|
| Meter | One measurement identity registered in Micrometer | maximumAllowableMetrics |
| Tag value | One value of a classification dimension | maximumAllowableTags or tag rules |
| Time series | One data series stored by the backend after the exporter maps the meter | Tag design, histograms, backend, and ingest policies |
| Sample/observation | One value recording or one collection | Recording frequency, scrape/push, and data lifecycle |

`maximumAllowableMetrics` limits registered meter counts. It does not directly limit sample counts, does not set a per-tag value-count cap, and does not guarantee backend time series count equals meter count.

## Comparison with maximumAllowableTags

Micrometer also has **MeterFilter.maximumAllowableTags(...)** to limit the number of distinct values of a tag key across a group of meters by name.

The two filters address two different scopes:

~~~java
registry.config()
    .meterFilter(
        MeterFilter.maximumAllowableTags(
            "http.requests",
            "tenant",
            20,
            MeterFilter.deny()
        )
    )
    .meterFilter(MeterFilter.maximumAllowableMetrics(1000));
~~~

In the example:

- `maximumAllowableTags` limits the number of `tenant` values for meters whose names start with `http.requests`.
- `maximumAllowableMetrics` sets a ceiling on the total number of meters accepted through the filter on the registry.

If you only use `maximumAllowableMetrics`, a high-cardinality tag can still exhaust the budget with the first registered meters. If you only use `maximumAllowableTags`, other meter names or tag combinations can still drive up the total number of meters.

Combining appropriate filters provides multi-layer control. However, do not view filters as an excuse to put unique identifiers into tags. Good design remains choosing dimensions with finite value sets and meaningful aggregation.

## Filter Configuration Order and Timing

### Register filters before creating meters

`MeterFilter` is applied when the registry handles meter registration. If some meters were already created before installing `maximumAllowableMetrics`, the new filter does not automatically delete old meters or reclaim the memory they occupy.

Therefore, configure filters early during registry initialization, before business components, libraries, or auto-configuration begin dynamically registering meters.

For example:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.config()
    .meterFilter(MeterFilter.maximumAllowableMetrics(500));

startApplicationComponents(registry);
~~~

If a registry already has meters, review the current meter count before enabling a limit. Do not expect adding a filter later to bring an already over-limit registry back under the limit.

### Watch the order between filters

Filters are applied in configuration order. A filter returning an `ACCEPT` decision can end the acceptance check and prevent downstream filters from being called. A filter returning `DENY` rejects the meter; `NEUTRAL` lets subsequent filters continue evaluating.

If you need a filter to deny noisy meters before they consume budget, configure the selective filter before the global cap. At the same time, avoid an early `ACCEPT` filter placed before `maximumAllowableMetrics` if you want all meters to pass through this limit.

Example of the ordering idea:

~~~java
registry.config()
    .meterFilter(MeterFilter.denyNameStartsWith("debug."))
    .meterFilter(MeterFilter.maximumAllowableMetrics(1000));
~~~

`debug.*` meters are denied before reaching the limiting filter. Remaining meters continue to be evaluated and consume budget if accepted.

Check the actual filter ordering in the Micrometer version you use, especially when custom filters or filters provided by frameworks and other libraries exist.

## Choosing an Appropriate Threshold

Do not pick an arbitrary number without measuring actual meter scale. The threshold should be based on:

1. Fixed meters registered when the application starts.
2. Maximum valid tag combinations.
3. Meters created by libraries or auto-configuration.
4. Dynamic meters permitted to appear over a lifecycle.
5. Headroom for features or components added later.
6. Memory, ingestion, and cost limits of the backend.

For example, if an application has 300 fixed meters and at most 200 meters from finite tag combinations, a threshold of 700 can provide headroom. However, measure using a real registry and deployment environment, rather than inferring solely from lines of meter registration code.

Too low a threshold can drop critical metrics at startup because registration order dictates which meters get accepted first. Too high a threshold fails to protect memory and the backend from abnormal cardinality. Observe actual meter counts across deployment releases and adjust the threshold in a controlled manner.

## Budget Is a Blocking Mechanism, Not a Priority Policy

`maximumAllowableMetrics` applies a total limit. It does not understand which meters are more important from a business perspective. If dynamic or less-important meters are registered first and exhaust the budget, critical meters registered later can be denied.

To protect essential metrics:

- Deny unnecessary or risky high-cardinality meter groups early.
- Register core meters during initialization.
- Reserve headroom for meters that appear later.
- Use per-tag limits or custom filters when group-level policies are needed.
- Test registration order across realistic startup paths.

Do not rely entirely on incidental initialization order among beans or libraries. If you need to guarantee a group of meters is always kept, express that policy with explicit conditional filters and test it.

## Integrating MeterFilter in Spring Boot

In Spring Boot, you can declare a `MeterFilter` bean to apply limits to auto-configured registries:

~~~java
@Configuration
public class MetricsConfiguration {

    @Bean
    MeterFilter maximumMetricsFilter() {
        return MeterFilter.maximumAllowableMetrics(2000);
    }
}
~~~

Spring Boot collects `MeterFilter` beans and applies them to auto-configured registries according to the version's mechanism. If the application manually creates registries or has multiple custom registries, verify that the filter is actually attached to each registry needing protection.

You can use `MeterRegistryCustomizer` to configure a registry when direct customization is needed:

~~~java
@Bean
MeterRegistryCustomizer<MeterRegistry> metricsCustomizer() {
    return registry -> registry.config()
        .meterFilter(MeterFilter.maximumAllowableMetrics(2000));
}
~~~

Do not install the same filter concurrently through multiple configuration paths without understanding the lifecycle and application order. Choose one configuration point suited to how the registry is created and check actual meter counts after application startup.

## Testing the Meter Count Limit

You can use `SimpleMeterRegistry` to verify that the registry stops registering new meters after reaching the threshold:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.config()
    .meterFilter(MeterFilter.maximumAllowableMetrics(2));

Counter first = registry.counter(
    "jobs.completed",
    "queue",
    "fast"
);
Counter second = registry.counter(
    "jobs.completed",
    "queue",
    "slow"
);
Counter overflow = registry.counter(
    "jobs.completed",
    "queue",
    "bulk"
);

first.increment();
second.increment();
overflow.increment();

assertThat(registry.getMeters()).hasSize(2);
~~~

The first two identities are registered. The third identity exceeds the threshold, so it is not added to the registry; the handle returned for that call does not record data.

You can test additional cases:

1. Calling an already-registered meter again does not consume a new slot.
2. Changing a tag creates a new identity and requires a new slot.
3. New meters after reaching the threshold are denied.
4. Already-accepted meters continue recording.
5. A filter denying a meter group runs before the total limit if configured that way.
6. Filters are installed before components create meters.
7. Spring Boot applies the filter to the exact registry needing protection.
8. Critical meters still get registered under the actual initialization order.

Testing with `SimpleMeterRegistry` confirms filter behavior at the Micrometer layer. With an actual exporter, inspect the endpoint or payload to confirm denied meters do not appear and accepted meters still reach the backend.

## Monitoring Threshold Saturation in Operations

A limit is only useful when operations teams know whether the registry is approaching the threshold. You can observe the count of registered meters and compare it against the configured budget. Distinguish the number of meters in the registry from the number of time series received by the backend.

When meter counts grow abnormally, investigate:

- Which meter name is growing rapidly?
- Which tag key generates many combinations?
- Does any tag contain IDs or free-form values?
- Which library registers dynamic meters?
- Are meters registered repeatedly per request or per object?
- Are histograms generating more time series than expected?

Do not merely raise the threshold to treat the symptom. If a tag has a unique value per request, raising the limit only delays when the registry and backend run into trouble.

If you need alerts when the registry nears its threshold, you can expose an internal Gauge for the current meter count or use an appropriate diagnostic mechanism. Any meter monitoring the budget must be registered in a way that does not consume too many slots itself and creates no recursion while measuring the registry.

## Common Mistakes

**Treating maximumAllowableMetrics as a time series limit.** The filter limits meter registration in Micrometer. One Timer can export multiple series due to count, sum, max, and histograms.

**Using only a global cap to handle tag cardinality.** Uncontrolled tag values still occupy the first slots. Use finite tags and `maximumAllowableTags` when needed.

**Installing the filter after the application has created meters.** Filters do not automatically remove already-registered meters. Install before instrumentation starts creating meters.

**Assuming a denied meter throws an exception.** The registry typically returns a no-op meter. Code can still run, but data is not saved; inspect the registry and exporter.

**Setting the threshold too low.** Essential meters registered later may be denied. Base it on actual meter counts and leave headroom.

**Setting the threshold too high.** The guardrail no longer protects effectively against abnormal growth. Measure memory and backend cardinality to choose the limit.

**Assuming the filter prioritizes important meters automatically.** The filter has no understanding of business meaning. Control ordering, deny noisy groups, and register core meters early.

**Registering meters per request or short-lived object.** Identity counts grow with workload and can exhaust the budget. Register meters by stable groups.

**Assuming multiple registries share one budget.** A filter belongs to the configured registry. Inspect each registry independently in multi-backend applications.

## maximumAllowableMetrics Implementation Checklist

Before enabling the limit, verify:

1. Have fixed meters and maximum dynamic meters been estimated?
2. Does the threshold leave enough room for essential meters and headroom?
3. Is the filter installed before instrumentation registers meters?
4. Do filters denying noisy meters precede the global limit?
5. Is there any early `ACCEPT` filter that might bypass the limit?
6. Do tags have finite value sets and contain no unique identifiers?
7. Are `maximumAllowableTags` or name-based filters needed additionally?
8. Have meter counts been distinguished from backend time series counts?
9. Have existing meters, new meters, and denied meters been tested?
10. Has it been confirmed that the filter applies to all registries needing protection?
11. Is there a way to track meter counts and detect approaching the threshold?
12. When the threshold is hit, do operations know which metrics could be lost?

## Conclusion

`MeterFilter.maximumAllowableMetrics` caps the total number of meter identities registered through the filter in a registry. Once the threshold is reached, new meters are denied while already-accepted meters continue operating. This mechanism helps limit registry growth and reduces risks from excessive dynamic meter creation.

Install the filter before instrumentation registers meters, choose the threshold based on real meter counts and headroom, and govern tags with appropriate rules. Distinguish meters from time series, check filter ordering, and protect essential meters so the limit does not drop critical measurements.
