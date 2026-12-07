# Registering Filters Before Meters and Verifying Policies with Control Cases

`MeterFilter` lets you apply common policies to meters before they are registered into a `MeterRegistry`. Filters can be used to deny a group of metrics, cap tag value counts, standardize names or tags, and adjust distribution configurations. However, a filter only takes effect as expected when attached to the registry before the meters to be governed are created.

When testing a `MeterFilter` policy, do not only prove that a blocked meter does not appear. You also need a control case: a meter outside the filter's scope must still be registered normally. Without a control case, a misconfiguration that accidentally denies all meters can still pass the test.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, `MeterFilter` is a key mechanism for controlling instrumentation and cardinality. This lesson covers filter registration timing, how Spring Boot configures filters early, filter chain semantics, and how to write tests containing both denied and allowed cases.

## 1. MeterFilter Acts at Meter Registration Time

Micrometer identifies a meter by `Meter.Id`, consisting of a name, tags, and additional metadata. When an application registers a `Counter`, `Gauge`, `Timer`, or `DistributionSummary`, the registry applies configured `MeterFilter` instances to that meter's ID and distribution configuration.

A filter can perform actions such as:

- Denying meters by name or condition.
- Accepting or continuing evaluation of meters.
- Renaming meters or transforming tags.
- Capping the number of distinct tag values.
- Adjusting histograms, percentiles, or distribution statistics configuration.

Filters are not dashboard query filters. They run inside the application when meters are registered into the registry, before the registry exports data to Prometheus, OTLP, or another backend.

For example, a service wants to skip debug meters and cap the number of routes recorded for HTTP metrics. The policy can be expressed as:

1. Metrics whose names start with `debug.` are denied.
2. Metric `api.requests` may have at most two distinct `route` values.
3. Metric `orders.created` falls outside those two rules and continues to be registered.

The third rule is the control case. It confirms the filter only affects the intended scope and the registry continues accepting normal meters.

## 2. Why Must Filters Be Registered Before Creating Meters?

`MeterFilter` is applied when a meter is registered. Therefore, configure filters before calls such as `registry.counter(...)`, `Counter.builder(...).register(registry)`, `Timer.builder(...).register(registry)`, or binders creating meters.

If a meter was already registered beforehand, adding a new filter does not automatically rescan the registry, delete old meters, or transform existing IDs. The new filter is used for subsequent meter registrations.

Example of improper order:

~~~java
Counter requests = registry.counter("api.requests");

// Filter added after the meter already exists.
registry.config().meterFilter(MeterFilter.denyNameStartsWith("api."));
~~~

The `api.requests` Counter was already created before the filter was added. Do not expect the new filter to automatically remove this Counter from the registry.

Proper order:

~~~java
registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("debug."))
        .meterFilter(MeterFilter.maximumAllowableTags(
                "api.requests", "route", 100, MeterFilter.deny()
        ));

// Register meters only after the policy has been attached to the registry.
Counter requests = registry.counter("api.requests", "route", "/orders");
~~~

In production, ensure filters are installed before business components or binders begin registering meters. Do not rely on a late-running method like `@PostConstruct` on an arbitrary component if the registry is already used by other beans.

## 3. Registering MeterFilter in Spring Boot

With Spring Boot Actuator, the common approach is declaring a `MeterRegistryCustomizer` as a bean. Spring Boot applies customizers when configuring the registry, before binders are used to register meters.

Example:

~~~java
import io.micrometer.core.instrument.MeterFilter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsPolicyConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> metricsPolicy() {
        return registry -> registry.config()
                .meterFilter(MeterFilter.denyNameStartsWith("debug."))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "api.requests",
                        "route",
                        100,
                        MeterFilter.deny()
                ));
    }
}
~~~

The policy above has two parts:

- `denyNameStartsWith("debug.")` denies meters whose names start with `debug.`.
- `maximumAllowableTags(...)` limits `route` tag values to at most 100 distinct values for meters whose names start with `api.requests`. When exceeded, `MeterFilter.deny()` denies meters with new route values.

If the application has multiple `MeterRegistryCustomizer` beans or multiple places registering filters, manage order explicitly and test the final configuration. You can use Spring bean ordering when policies depend on application order. Avoid scattering the same policy across multiple configurations, which makes it hard to tell which filter runs first.

For plain Micrometer applications without Spring Boot, register filters directly on the registry right after creating it and before registering meters:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("debug."))
        .meterFilter(MeterFilter.maximumAllowableTags(
                "api.requests", "route", 100, MeterFilter.deny()
        ));

// Register meters only after this point.
~~~

Do not create another registry just to attach filters if business meters use the original registry. Filters must be attached to the exact registry the application uses to register and export meters.

## 4. Understanding Filter Chain Replies

`MeterFilter` can return one of three outcomes via `MeterFilterReply`:

| Outcome | Meaning | Behavior |
|---|---|---|
| NEUTRAL | Current filter makes no decision | Continue evaluating the next filter |
| ACCEPT | Accept meter | End decision process and accept the meter |
| DENY | Deny meter | End decision process and do not register the meter |

A filter can return `NEUTRAL` so subsequent filters can continue checking. `ACCEPT` and `DENY` are terminal decisions. Hence, filter order matters: a filter accepting early can deprive downstream filters of the chance to deny a meter.

Common factory methods:

~~~java
MeterFilter.deny()
MeterFilter.accept()
MeterFilter.neutral()
MeterFilter.denyNameStartsWith("debug.")
MeterFilter.acceptNameStartsWith("business.")
~~~

Only use `acceptNameStartsWith` when you truly want to accept that meter group immediately and understand downstream filters may be skipped. If the goal is letting meters continue through tag-limiting policies, do not return `ACCEPT` too early; let the filter return `NEUTRAL` when there is no final decision yet.

## 5. Blocking Meters by Name

You can deny a group of meters by name prefix:

~~~java
registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("debug."));
~~~

After this configuration, meters such as `debug.cache.refresh` or `debug.internal.calls` are denied at registration. Other meters such as `orders.created` remain allowed.

This is a simple way to exclude temporary metrics or internal metrics that do not need to be exported in production. Choose a prefix specific enough not to accidentally block valid business metrics.

If you want to control exact names or combine complex conditions, create a custom `MeterFilter` and evaluate `Meter.Id`:

~~~java
MeterFilter denyTemporaryMetrics = new MeterFilter() {
    @Override
    public MeterFilterReply accept(Meter.Id id) {
        if (id.getName().startsWith("temporary.")) {
            return MeterFilterReply.DENY;
        }
        return MeterFilterReply.NEUTRAL;
    }
};
~~~

Use factory methods for simple rules; use custom filters when multiple conditions or separately testable logic are required.

## 6. Limiting Cardinality with maximumAllowableTags

A common cause of rapidly growing metrics is tags with too many values. For example, a `route` tag receiving raw URLs like `/orders/1001`, `/orders/1002`, `/orders/1003`. Each distinct URL can create a new meter ID and a new time series.

You can set a limit on distinct values for a tag:

~~~java
MeterFilter.maximumAllowableTags(
        "api.requests",
        "route",
        100,
        MeterFilter.deny()
)
~~~

The parameters are:

- Meter name prefix to which the policy applies.
- Tag key to limit.
- Maximum number of accepted tag values.
- Filter applied when new values exceed the limit.

The example above allows at most 100 distinct `route` values for the `api.requests` meter group. When a new route value exceeds the threshold, `MeterFilter.deny()` denies the corresponding meter.

This limit is a cardinality guardrail. It does not replace route normalization. Convert dynamic URLs into route templates like `/orders/{id}` before recording metrics. If relying solely on the limit, routes appearing earlier can consume all quota; critical routes appearing later may be denied. Under concurrent registration, which set of values is accepted can also depend on registration order.

Never use `userId`, `orderId`, `requestId`, `email`, or URLs containing identifiers as tags. `MeterFilter` can contain the damage, but high-cardinality tags remain poor instrumentation design.

## 7. Verifying Policies with Blocked Cases and Control Cases

A good policy test must prove at least two things:

1. Meters inside the blocked scope are genuinely not registered.
2. Valid meters outside the filter scope continue to be registered normally.

For tag limits, test both the initial allowed values and a threshold-exceeding value that is denied.

Example using `SimpleMeterRegistry`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterFilterPolicyTest {

    @Test
    void appliesDenyAndTagLimitWithoutBlockingControlMeters() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        registry.config()
                .meterFilter(MeterFilter.denyNameStartsWith("debug."))
                .meterFilter(MeterFilter.maximumAllowableTags(
                        "api.requests",
                        "route",
                        2,
                        MeterFilter.deny()
                ));

        // Case blocked by name.
        registry.counter("debug.internal.calls").increment();

        // First two routes are within the limit.
        registry.counter("api.requests", "route", "/orders").increment();
        registry.counter("api.requests", "route", "/payments").increment();

        // Third route exceeds the limit and is denied.
        registry.counter("api.requests", "route", "/customers").increment();

        // Control case: metric outside deny policy is still registered.
        registry.counter("orders.created").increment();

        // Control case for tag cap: different metric name is still allowed.
        registry.counter("billing.requests", "route", "/customers").increment();

        assertThat(registry.find("debug.internal.calls").counter()).isNull();

        assertThat(registry.find("api.requests")
                .tag("route", "/orders").counter()).isNotNull();
        assertThat(registry.find("api.requests")
                .tag("route", "/payments").counter()).isNotNull();
        assertThat(registry.find("api.requests")
                .tag("route", "/customers").counter()).isNull();

        assertThat(registry.find("orders.created").counter()).isNotNull();
        assertThat(registry.find("billing.requests")
                .tag("route", "/customers").counter()).isNotNull();

        registry.close();
    }
}
~~~

This test has explicit cases:

| Meter | Expectation | Reason |
|---|---|---|
| debug.internal.calls | Denied | Name starts with `debug.` |
| api.requests route=/orders | Registered | First route value |
| api.requests route=/payments | Registered | Second route value |
| api.requests route=/customers | Denied | Exceeds limit of two route values |
| orders.created | Registered | Outside blocked prefix or tag limit |
| billing.requests route=/customers | Registered | Tag cap applies only to `api.requests` |

Control cases catch overly broad configuration mistakes. For example, if you accidentally used `MeterFilter.deny()` as a global filter, a test checking only that `debug` was blocked would still pass; asserting that `orders.created` is retained exposes that bug.

Use a fresh registry in every test so meters registered in other tests do not affect results. The registration order of route values in the test should be deterministic so limit-check outcomes are repeatable.

## 8. Checking That Filters Are Attached Early Enough in Spring Boot

Unit tests with `SimpleMeterRegistry` verify the `MeterFilter` policy. However, they do not yet prove that the real Spring Boot application applied the customizer before binders or components registered meters.

You can add a Spring Boot context test:

- Boot the context with the `MeterRegistryCustomizer` bean containing the policy.
- Retrieve the Spring Boot–configured `MeterRegistry`.
- Confirm blocked meters are absent from the registry.
- Confirm a control meter still exists.
- Confirm binder-created meters still work if the policy does not target them.

If a component registers meters in its constructor, ensure the test initializes the context in the same order as production. A customizer configured properly in a unit test yet undiscovered by Spring Boot due to a missing bean or wrong profile can still leave production without the filter.

Also inspect the actual export endpoint. With Prometheus, call `/actuator/prometheus` and confirm denied metrics do not appear while control metrics are present. With OTLP, inspect data received at the Collector or backend. Do not rely solely on dashboards because queries, filters, and time ranges can hide both exported and blocked metrics.

## 9. Common Mistakes When Registering MeterFilter

| Mistake | Consequence | Fix |
|---|---|---|
| Adding filters after meters are registered | Old meters are not automatically re-filtered | Register filters before binders and components |
| Returning `ACCEPT` too early | Downstream filters may not be evaluated | Return `NEUTRAL` if you want the filter chain to continue |
| Testing only blocked meters | May miss a filter accidentally blocking all meters | Add an allowed control case |
| Using `maximumAllowableTags` instead of route normalization | Important routes may be denied once quota runs out | Normalize URLs into route templates |
| Setting global cap too low | Valid new meters may be denied | Pick prefix, tag key, and threshold from real traffic |
| Sharing a registry across tests | Old meters skew test results | Create a fresh registry for each test |
| Checking only dashboards | Queries can mask metrics | Inspect the registry and export endpoint directly |

## 10. Pre-Production Checklist for MeterFilter

Before deploying a policy, confirm:

- The filter is registered on the exact `MeterRegistry` the application uses.
- The filter is installed before components and binders register meters.
- Meter name scope and tag keys are sufficiently specific.
- Filter chain order does not cause `ACCEPT` to skip needed policies.
- Tests cover both denied meters and allowed control meters.
- Tag limits are tested both below and above the threshold.
- Dynamic routes or tag values are normalized before registering meters.
- The impact of denied meters has been evaluated: can missing measurements be detected and explained?
- Export endpoints or backend data have been checked in an integration environment.

`MeterFilter` is a policy enforcement point at the instrumentation layer. Registering filters early ensures meters follow the same rules from the moment they are created; testing with both blocked cases and control cases confirms the policy is both effective and scoped properly. Combining tag limits with input normalization keeps metric cardinality under control while preserving critical operational measurements.
