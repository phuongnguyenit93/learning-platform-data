# Meaning of ACCEPT, DENY, NEUTRAL, and Meters That Do Not Record Data

`MeterFilter` lets you control meters before `MeterRegistry` registers and exports them. A filter can accept a meter, deny a meter, or let the next filter decide. The three outcomes `ACCEPT`, `DENY`, and `NEUTRAL` therefore directly affect whether a meter is created in the registry.

An important distinction is that an **accepted meter** is not synonymous with a **meter that has recorded observations** or a **backend that has received data**. `ACCEPT` only allows the meter to be registered; the application must still update the meter or provide a valid data source, the exporter must export the data, and the backend must ingest it. Conversely, `DENY` causes the meter to be rejected, and recording operations on the returned meter typically become no-ops.

## The Three Decision Outcomes of MeterFilter

When the registry evaluates a meter, a filter's `accept(Meter.Id)` method returns one of three values:

| Outcome | Meaning | What happens next? |
|---|---|---|
| `ACCEPT` | Accept the meter | Ends accept-filter evaluation for that meter; subsequent accept filters are not consulted |
| `DENY` | Deny the meter | Stops evaluation and does not register the meter into the registry |
| `NEUTRAL` | No decision made yet | Continues asking the next filter; if all are neutral, the registry accepts the meter by default |

You can visualize the process as follows:

```mermaid
flowchart TD
    A[Meter requested for registration] --> B[First filter]
    B --> C{Result?}
    C -->|DENY| D[Deny, return no-op meter]
    C -->|ACCEPT| E[Accept, stop checking accept filters]
    C -->|NEUTRAL| F[Next filter]
    F --> G{More filters?}
    G -->|Yes| B
    G -->|No| H[Accept by default]
    E --> I[Meter is registered]
    H --> I
```

`NEUTRAL` does not mean ignoring the meter or denying the meter. It simply means the current filter is not making a decision. This is the right outcome for a filter that only governs a specific name group or condition, allowing remaining meters to be evaluated by other filters.

## Using Built-in Filters

Micrometer provides several factory methods for creating common filters:

```java
import io.micrometer.core.instrument.config.MeterFilter;

MeterFilter acceptEverything = MeterFilter.accept();
MeterFilter denyEverything = MeterFilter.deny();

MeterFilter denyDebugMeters = MeterFilter.denyNameStartsWith("debug.");
MeterFilter denyHealthMeters = MeterFilter.deny(id ->
        id.getName().startsWith("healthcheck."));
MeterFilter acceptBillingMeters = MeterFilter.accept(id ->
        id.getName().startsWith("billing."));
```

`accept()` always returns `ACCEPT`; `deny()` always returns `DENY`. Variants accepting a predicate only make a decision when the predicate matches: `accept(predicate)` returns `ACCEPT` when true and `NEUTRAL` when false; `deny(predicate)` returns `DENY` when true and `NEUTRAL` when false.

In the example, `denyNameStartsWith("debug.")` denies meters whose names start with `debug.`. Other meters continue to be evaluated. `acceptBillingMeters` accepts meters in the `billing.` group and ends the accept-filter decision chain for those meters.

## Registering Filters and Evaluation Order

Filters are added to the registry configuration with `registry.config().meterFilter(...)`. For example, denying debug meters first, then accepting the billing group:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;

public class MetricsConfiguration {
    public MetricsConfiguration(MeterRegistry registry) {
        registry.config()
                .meterFilter(MeterFilter.denyNameStartsWith("debug."))
                .meterFilter(MeterFilter.accept(id ->
                        id.getName().startsWith("billing.")));
    }
}
```

Accept filters are evaluated in the order they are added to the registry. Once a filter returns `ACCEPT` or `DENY`, the decision is final; only `NEUTRAL` allows evaluation to proceed. Therefore, filters that deny unwanted meters should be placed before broad acceptance filters.

The following example can render a later limit ineffective:

```java
registry.config()
        .meterFilter(MeterFilter.accept())
        .meterFilter(MeterFilter.maximumAllowableMetrics(500));
```

The first `accept()` filter accepts every meter and ends accept-filter evaluation. The meter-count limit filter after it never gets a chance to deny them. If you need to combine deny filters, limits, and conditional acceptance, order them deliberately; avoid a global `accept()` unless you truly intend to bypass subsequent accept-filter decisions.

In a Spring Boot application, you can declare `MeterFilter` as a bean so auto-configuration applies it to the appropriate registry:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsFilterConfiguration {
    @Bean
    MeterFilter denyDebugMeters() {
        return MeterFilter.denyNameStartsWith("debug.");
    }
}
```

Place filters during the registry configuration phase, before binders or business beans register meters. Adding a filter after meters are already registered does not automatically re-evaluate or remove existing meters; filters are applied when the registry handles meter registration.

## DENY and Meters That Do Not Record Data

When a filter returns `DENY`, the registry does not register that meter as an active meter. The registration API may still return a no-op meter so application code can keep calling `increment()`, `record(...)`, or corresponding methods without checking for denial everywhere. Operations on a no-op meter produce no metrics in the registry and are not exported to the backend.

Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();
registry.config().meterFilter(MeterFilter.denyNameStartsWith("debug."));

Counter denied = registry.counter("debug.events");
denied.increment();

assertThat(denied.count()).isZero();
assertThat(registry.find("debug.events").counter()).isNull();

registry.close();
```

The returned Counter can still be called, but it does not store values. `registry.find(...)` finds no registered meter. This is intentional filter behavior, not a bug in `Counter.increment()`.

Do not use `DENY` just to hide a metric with abnormal values if operations still need to investigate it. Denying a meter drops data at the instrumentation source. If you only want to drop certain tags or rename the meter, consider the corresponding mapping filters instead of denying the whole meter.

## NEUTRAL Does Not Drop Data

A filter may only care about one group of meters. For meters outside that group, return `NEUTRAL` so the registry continues evaluating:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.config.MeterFilterReply;

MeterFilter applicationFilter = new MeterFilter() {
    @Override
    public MeterFilterReply accept(Meter.Id id) {
        if (id.getName().startsWith("internal.debug.")) {
            return MeterFilterReply.DENY;
        }
        return MeterFilterReply.NEUTRAL;
    }
};
```

The filter above only denies internal debug meters. For other meters, it makes no decision; if no subsequent filter denies them, the registry accepts them by default. Returning `NEUTRAL` is the safe way for a specialized filter to avoid accidentally blocking all remaining metrics.

If a filter returns `ACCEPT` for a meter, subsequent accept filters are not evaluated for that meter. Therefore, do not use `ACCEPT` as a way of saying "this filter does not object"; that meaning belongs to `NEUTRAL`.

## ACCEPT Does Not Guarantee Observations

`ACCEPT` only confirms that a meter is allowed to be registered. A meter may still record no data for other reasons:

1. Business code has not executed the branch calling `increment()` or `record(...)`.
2. The task has not run or has not completed yet, so a Timer has no observations.
3. A function meter reads a cumulative source that has not changed.
4. A Gauge reflects a current value of 0, or its source object is no longer valid.
5. The meter is registered, but the exporter is not configured, the endpoint is not scraped, or the backend drops data during ingestion.
6. The dashboard queries the wrong metric name, tag, unit, or time window.

Therefore, when seeing a metric at 0 or missing, distinguish three states: the meter was denied by a filter; the meter is registered but has no non-zero/recorded observations yet; and the meter has data in the registry but has not reached the backend.

## Distinguishing a Denied Meter from an Unupdated Meter

You can inspect the registry inside the JVM to narrow down the cause:

```java
Counter counter = registry.find("orders.created")
        .tag("channel", "web")
        .counter();

if (counter == null) {
    // No meter with this name and tag found in the registry.
} else if (counter.count() == 0.0) {
    // Meter exists but has not recorded any increments yet.
} else {
    // Meter has accumulated data in the current process.
}
```

`find(...)` returns a meter matching the specified name and tags, or `null` if no corresponding meter exists in the registry. A `null` result can be caused by a filter denial, code not registering the meter yet, or a mismatched name/tag. Do not immediately conclude that `DENY` is the only cause.

If the meter exists but count is 0, check the `increment()` call site, business conditions, retries, transactions, and task lifecycle. For a Timer, check `count()` rather than only looking at `totalTime()`: a timer with no observations usually has both count and total time equal to 0.

If the meter has data in the registry but the backend does not show it, check the exposition endpoint, exporter configuration, scrape targets, backend relabeling/filtering, and metric name after normalization.

## Combining Decisions with Cardinality Limits

MeterFilter is often used alongside limits on meter counts and tag values:

```java
registry.config()
        .meterFilter(MeterFilter.denyNameStartsWith("debug."))
        .meterFilter(MeterFilter.maximumAllowableMetrics(2_000))
        .meterFilter(MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()));
```

The example denies debug meters, caps accepted meters, and caps `uri` tag values at 100 for the `http.server.requests` meter. When the tag limit is exceeded, the last filter denies new meters whose tag values exceed the threshold. Meters already registered before reaching the threshold continue to exist.

These limits protect the registry from excessive growth in meters or tag combinations. They do not replace low-cardinality tag design. If a metric produces hundreds of valid but unnecessary route values, normalize routes to templates before registering the meter.

Pay attention to order: do not place a global `accept()` filter before limiting filters. For conditional acceptance filters, place important deny and limiting filters before filters that can return `ACCEPT`.

## Testing ACCEPT, DENY, and NEUTRAL

Unit tests can use `SimpleMeterRegistry` to verify decision outcomes:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterFilterTest {
    @Test
    void deniedMeterIsNotRegistered() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        registry.config().meterFilter(MeterFilter.denyNameStartsWith("debug."));

        Counter counter = registry.counter("debug.events");
        counter.increment();

        assertThat(counter.count()).isZero();
        assertThat(registry.find("debug.events").counter()).isNull();

        registry.close();
    }

    @Test
    void neutralMeterIsAcceptedWhenNoOtherFilterDeniesIt() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        registry.config().meterFilter(MeterFilter.denyNameStartsWith("debug."));

        Counter counter = registry.counter("orders.created");
        counter.increment();

        assertThat(registry.find("orders.created").counter()).isNotNull();
        assertThat(counter.count()).isEqualTo(1.0);

        registry.close();
    }

    @Test
    void acceptStopsLaterAcceptanceFilters() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        registry.config()
                .meterFilter(MeterFilter.accept())
                .meterFilter(MeterFilter.denyNameStartsWith("orders."));

        Counter counter = registry.counter("orders.created");
        counter.increment();

        assertThat(registry.find("orders.created").counter()).isNotNull();
        assertThat(counter.count()).isEqualTo(1.0);

        registry.close();
    }
}
```

The three tests illustrate the three cases: `DENY` prevents the meter from being registered; `NEUTRAL` lets subsequent filters decide and defaults to acceptance; `ACCEPT` terminates the accept-filter chain so deny filters added after it are not called. In project tests, you can add a case where a filter returns `DENY` after one or more `NEUTRAL` results to confirm the deny decision is applied.

## Common Pitfalls

| Symptom | Common Cause | How to Check |
|---|---|---|
| Metric does not appear in registry | A filter returned `DENY`, meter was not registered, or query name/tag is wrong | Check filters, `registry.find(...)`, and meter identifier |
| `increment()` is called but count stays 0 | API returned a no-op meter due to denial | Check `DENY` filters and whether the meter appears in the registry |
| Deny filter has no effect | A broader `ACCEPT` filter was added earlier and ended evaluation | Order deny filters before accept filters |
| `NEUTRAL` interpreted as deny | Confusing "no decision" with "deny" | Remember that if all return neutral, the registry accepts by default |
| ACCEPT but backend has no data | No observations yet, or exporter/backend has not received it | Check recording calls, exposition, scrape, and ingestion |
| Filter added but old meters still exported | Filters do not apply retroactively to already-registered meters | Configure filters before binders and beans create meters |
| Some meters disappear after hitting a limit | `maximumAllowableMetrics` or `maximumAllowableTags` denied new meters | Monitor limits and normalize tags |

## Implementation Checklist

- [ ] Each filter has a clear scope and only decides for the group of meters it governs.
- [ ] Return `NEUTRAL` when the filter has no opinion; do not use `ACCEPT` in place of neutral.
- [ ] Place deny and limiting filters before filters that can return `ACCEPT`.
- [ ] Understand that `ACCEPT` only allows meter registration, not observation creation.
- [ ] Understand that `DENY` can return a no-op meter and export no data.
- [ ] Configure filters before meters are registered.
- [ ] Inspect meters with `registry.find(...)` and check count/measurement values in the JVM.
- [ ] Separately verify the exporter endpoint and data in the backend.
- [ ] Test ACCEPT, DENY, NEUTRAL branches and filter ordering.
- [ ] Monitor meter/tag limits to avoid losing critical metrics due to cardinality.

`ACCEPT`, `DENY`, and `NEUTRAL` are decisions about meter registration. `ACCEPT` accepts and ends evaluation, `DENY` excludes the meter from the registry, and `NEUTRAL` delegates the decision to the next filter. When a meter has no data, determine whether it was denied, has not been updated, or has not been collected by the exporter/backend before changing instrumentation.
