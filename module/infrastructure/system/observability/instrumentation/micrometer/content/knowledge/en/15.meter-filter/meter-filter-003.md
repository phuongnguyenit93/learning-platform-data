# Filter Ordering and the Impact of Early Acceptance Decisions

## Objectives

MeterFilter lets you control meters before they are registered into a MeterRegistry. A filter can deny a meter, accept a meter, remain neutral so the next filter can examine it, rename or change tags, or adjust distribution configuration such as histograms and percentiles.

Filter registration order directly affects the outcome. In particular, when accept() returns ACCEPT, the acceptance evaluation loop ends early: subsequent accept() filters no longer have an opportunity to deny that meter. If a broad allow filter is placed before a cardinality-limiting filter or a deny filter, the protective policy can be bypassed.

After this lesson, you will be able to:

- Distinguish between ACCEPT, NEUTRAL, and DENY.
- Order filters following the principle of specific denials, resource limits, selective allowances, and then defaults.
- Recognize the impact of early ACCEPT and avoid placing it before filters that must execute.
- Separate the registration decision phase from transforming Meter.Id and configuring statistics.
- Test filter ordering using SimpleMeterRegistry.

## How Does MeterFilter Participate in Meter Registration?

A MeterFilter has three main responsibilities:

| Hook | Role | Example |
|---|---|---|
| accept(Meter.Id) | Decide whether the meter is registered | Deny debug metrics or allow only business metrics |
| map(Meter.Id) | Transform the meter identity | Rename, drop, or normalize tags |
| configure(Meter.Id, DistributionStatisticConfig) | Adjust distribution statistics | Enable histograms or set percentiles for a group of timers |

Meter.Id contains the meter name, tags, base unit, and description. Filters use this information to make decisions or transform configuration.

MeterFilter is attached to the registry configuration:

~~~java
registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("internal.debug"));
~~~

Configure filters immediately after creating the registry and before registering the first meters. Filters are applied during meter registration; do not expect adding a filter later to delete or retroactively transform existing meters.

## The Three Decisions in accept()

The accept() method returns one of three MeterFilterReply values:

| Outcome | Meaning | What happens next? |
|---|---|---|
| NEUTRAL | Filter has no opinion | Continue checking accept() on the next filter |
| ACCEPT | Accept the meter | End the acceptance check loop early; subsequent accept() filters are not consulted |
| DENY | Deny the meter | End the acceptance check loop early; the meter is not registered normally |

If all filters return NEUTRAL, the meter is accepted under the registry's default policy.

The key point is that both ACCEPT and DENY are terminal decisions for the accept() evaluation loop. Only NEUTRAL allows checking to continue. Therefore, a filter returning ACCEPT can prevent a later filter from executing a DENY decision.

### Example of three chained filters

Suppose a registry has the following order:

1. Filter A: deny names starting with internal.
2. Filter B: accept names starting with business.
3. Filter C: deny all remaining meters.

Evaluation process:

| Meter Name | Filter A | Filter B | Filter C | Result |
|---|---|---|---|---|
| internal.debug.events | DENY | Not called | Not called | Denied |
| business.orders.created | NEUTRAL | ACCEPT | Not called | Accepted early |
| jvm.memory.used | NEUTRAL | NEUTRAL | DENY | Denied |

Decision diagram:

~~~text
New meter
   |
   v
Filter A: internal.* ?
   | DENY ----------------------> Denied
   | NEUTRAL
   v
Filter B: business.* ?
   | ACCEPT --------------------> Accepted, stop checking accept
   | NEUTRAL
   v
Filter C: deny all
   |
   v
Denied
~~~

This is how ordering expresses policy: certain meters are strictly prohibited, one group is explicitly allowed, and the rest are denied.

## Impact of Early ACCEPT

### A broad allow filter can disable downstream filters

The following configuration allows all meters whose names start with business:

~~~java
registry.config()
        .meterFilter(MeterFilter.acceptNameStartsWith("business."))
        .meterFilter(MeterFilter.deny());
~~~

For the meter business.orders.created, the first filter returns ACCEPT. The deny() filter after it is not called during the acceptance loop. For jvm.memory.used, the first filter returns NEUTRAL, and then deny() returns DENY.

This can be used intentionally to build an allow-list. However, if there are filters downstream that cap meter counts, cap tag values, or deny a special case, placing ACCEPT too early can render those decisions ineffective.

### Place specific DENY and limits before broad ACCEPT

For example, an application wants to:

- Deny internal debug metrics.
- Cap the number of tenant tag values on business metrics.
- Allow the remaining business metrics.
- Deny all other groups.

Register them in this order:

~~~java
registry.config()
        .meterFilter(
                MeterFilter.denyNameStartsWith("internal.debug")
        )
        .meterFilter(
                MeterFilter.maximumAllowableTags(
                        "business.",
                        "tenant",
                        20,
                        MeterFilter.deny()
                )
        )
        .meterFilter(
                MeterFilter.acceptNameStartsWith("business.")
        )
        .meterFilter(MeterFilter.deny());
~~~

For the metric business.orders.created with a tenant tag:

- While under 20 tenant values, the limiting filter returns NEUTRAL; the allow-list filter after it returns ACCEPT.
- Once the limit is exceeded, the limiting filter returns DENY; the allow-list filter is not called.
- internal.debug.* metrics are denied immediately at the first filter.
- Metrics outside the two groups above reach the final filter and are denied.

If you swap the order and put acceptNameStartsWith("business.") before maximumAllowableTags(...), business meters will be accepted early and the limiting filter will no longer be checked in the accept() loop. This is why filters capable of denying or limiting must be placed before broad allow filters.

## Using NEUTRAL to Coordinate Multiple Policies

A filter should return NEUTRAL when it is not responsible for the final decision on that meter. For example:

- Filter A only cares about names internal.debug.*.
- Filter B only cares about metrics business.*.
- Filter C is the default policy for remaining meters.

When a meter is outside a filter's scope, return NEUTRAL so subsequent filters can examine it. Do not return ACCEPT just because the current filter sees no issue; doing so turns a local observation into a final decision and blocks downstream filter policies.

Custom filter example:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.config.MeterFilterReply;

public final class InternalMetricFilter implements MeterFilter {
    @Override
    public MeterFilterReply accept(Meter.Id id) {
        if (id.getName().startsWith("internal.debug.")) {
            return MeterFilterReply.DENY;
        }

        return MeterFilterReply.NEUTRAL;
    }
}
~~~

This filter is only responsible for denying debug metrics. Other names are passed along to the next filter.

## Separating accept from map and configure

Do not collapse every MeterFilter behavior into an ACCEPT/DENY decision.

### accept decides registration

accept() answers whether the meter is registered. Ordering and short-circuiting of ACCEPT/DENY apply to this decision evaluation loop.

### map transforms identity

map() can modify Meter.Id, such as renaming or removing tags. If the goal is normalizing names/tags, use dedicated mapping filters rather than returning ACCEPT to try bypassing other policies.

An example of dropping sensitive tags from metrics:

~~~java
registry.config()
        .meterFilter(MeterFilter.ignoreTags("sessionId", "requestId"));
~~~

Final names and tags should be designed consistently with dashboards. When renaming or removing tags currently queried, update the dashboards and alerts that depend on them.

### configure adjusts distribution statistics

configure() is used to change a meter's distribution configuration, such as percentile histograms, SLA boundaries, or statistical windows. This is a separate responsibility from acceptance decisions.

Example of enabling percentile histograms for HTTP timers:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;

MeterFilter httpHistogram = new MeterFilter() {
    @Override
    public DistributionStatisticConfig configure(
            Meter.Id id,
            DistributionStatisticConfig config) {
        if (id.getName().startsWith("http.server.requests")) {
            return DistributionStatisticConfig.builder()
                    .percentilesHistogram(true)
                    .build()
                    .merge(config);
        }

        return config;
    }
};

registry.config().meterFilter(httpHistogram);
~~~

The snippet above only illustrates how to configure statistics by meter name. Choose buckets/bounds suited to the latency domain and backend. Histograms increase the number of time series; do not enable them indiscriminately without accounting for cost.

The map() and configure() hooks are distinct responsibilities of the filter pipeline. Do not use an ACCEPT outcome as a substitute for mapping or statistics configuration; place each policy in the right hook and test against the Micrometer version the project uses.

## Cardinality Limits and Filter Ordering

maximumAllowableTags(...) is a filter that typically needs to be placed before a broad allow-list. For example:

~~~java
MeterFilter tenantLimit = MeterFilter.maximumAllowableTags(
        "business.orders",
        "tenant",
        20,
        MeterFilter.deny()
);

registry.config()
        .meterFilter(tenantLimit)
        .meterFilter(MeterFilter.acceptNameStartsWith("business."));
~~~

The limiting filter allows tag values within the budget. When a new value exceeds the threshold, the onMaxReached branch returns DENY and the new meter is not registered normally.

This limit does not automatically normalize unknown tenants to other. It only blocks meters exceeding the threshold. If you want to group values into a fixed set, normalize in instrumentation before creating the meter, then use MeterFilter as an extra safeguard.

Similarly, maximumAllowableMetrics(...) can cap the total number of registered meters. Place limiting filters before broad ACCEPT filters so limit decisions have a chance to be evaluated.

## Testing Filter Ordering

You should test policies at the registry level to verify actual ordering. SimpleMeterRegistry is well suited for unit tests because it requires no backend connection.

### Early ACCEPT blocks downstream DENY

~~~java
import io.micrometer.core.instrument.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class MeterFilterOrderTest {
    @Test
    void earlyAcceptPreventsLaterDenyFromRejectingMeter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            registry.config()
                    .meterFilter(MeterFilter.acceptNameStartsWith("business."))
                    .meterFilter(MeterFilter.deny());

            registry.counter("business.orders.created");

            assertThat(registry.find("business.orders.created").counter())
                    .isNotNull();
        } finally {
            registry.close();
        }
    }
}
~~~

This test proves that ACCEPT from the first filter terminates the acceptance loop; the deny filter after it does not exclude the business meter.

### Placing DENY before ACCEPT

~~~java
@Test
void earlierDenyCannotBeOverriddenByLaterAccept() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        registry.config()
                .meterFilter(MeterFilter.deny())
                .meterFilter(MeterFilter.acceptNameStartsWith("business."));

        registry.counter("business.orders.created");

        assertThat(registry.find("business.orders.created").counter())
                .isNull();
    } finally {
        registry.close();
    }
}
~~~

Because the first filter already returned DENY, the allow-list filter after it is not called. This is why registration order must reflect policy priority.

### Testing tag limits before an allow-list

With maximumAllowableTags(...), create meters with the same name but many distinct tag values. Verify that values within the limit are registered and new values past the threshold are denied. Then reverse the order to verify that placing a broad allow-list filter first can prevent the limit from being checked in the accept loop.

Do not test only the happy path. Include tests for:

- Names in a specifically denied group.
- Names accepted early by an allow-list.
- Names matching no filter and reaching default deny.
- Meters with tags exceeding the threshold.
- Name/tag mapping and histogram configuration still matching intent after reordering.

## Filter Ordering Guidelines in Applications

A readable and testable order is typically:

1. **Specific denials:** block internal, debug, or disallowed metrics.
2. **Resource limits:** apply maximum metrics, maximum tags, and cardinality guardrails.
3. **Selective allowances:** accept approved metric prefixes or groups.
4. **Default policy:** accept or deny the remainder depending on deployment goals.
5. **Mapping/configuration:** organize renaming/tag rules and distribution statistics separately; test them as independent behaviors.

If a registry needs to export all metrics by default and only block certain groups, a default deny may not be needed. In that case, specific filters return DENY for prohibited groups and NEUTRAL for the rest.

No single order fits every application. What matters is documenting the policy explicitly, understanding which filters can return terminal results, and testing cases susceptible to short-circuiting.

## Pre-Production Filter Checklist

1. Each filter has one clear responsibility: accept, map, or configure.
2. Filters that do not make a final decision return NEUTRAL.
3. Specific DENY conditions are placed before broad ACCEPT.
4. Cardinality and meter-count limits are placed before allow-lists that could short-circuit.
5. There is an explicit default policy for meters matching no group.
6. Filters are configured before the first meter is registered.
7. Impact of mapping on names/tags used by dashboards has been checked.
8. Histograms/percentiles are enabled only for needed metrics with a cardinality budget.
9. Unit tests verify early ACCEPT, early DENY, and continuing NEUTRAL.
10. Integration tests confirm the export endpoint contains only expected meters.

## Conclusion

MeterFilter order determines meter acceptance policy. NEUTRAL lets the next filter inspect; DENY rejects immediately; ACCEPT accepts early and prevents downstream accept() filters from deciding. Therefore, place specific denials and cardinality limits before broad allow-lists, and apply default policies afterward. Keeping accept, map, and configure responsibilities separate while testing ordering with SimpleMeterRegistry prevents an early acceptance decision from inadvertently bypassing critical guardrails.

## References

- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): accept/deny decisions, meter ID mapping, and distribution configuration.
- [Micrometer - MeterFilter API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/config/MeterFilter.html): filter factories and accept, map, configure hooks.
- [Micrometer - MeterFilterReply API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/config/MeterFilterReply.html): semantics of ACCEPT, NEUTRAL, and DENY.
