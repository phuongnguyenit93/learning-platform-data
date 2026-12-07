# Updating Data Contract Tests and Measurement Documentation After Changes

Metrics act as a data interface between the application and the components that consume that data: dashboards, alerts, recording rules, SLOs, operational reports, and analytics systems. When you change a meter name, meter type, unit, tag, or bucket, Java code may still run without errors while downstream queries break or lose data. Therefore, an instrumentation change must update both metric contract tests and measurement documentation.

A metrics contract describes the meaning and shape of the data an application commits to emitting. A contract is more than just the metric name. It also includes meter type, unit, the meaning of one increment/recording, tag keys and value domains, expected cardinality, aggregation method, histogram distribution, and recording timing. These attributes must be tested at the appropriate level and documented in a catalog so operators interpret the data accurately.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, contract governance makes instrumentation changes safe to review and deploy. A measurement change is complete only when code, contract tests, dashboards/alerts, and measurement documentation all reflect a unified semantics.

## 1. Why Do Metrics Need a Contract?

Suppose an application exports:

```text
business.order.results{outcome="success"}
business.order.processing.duration
```

A dashboard uses `business.order.results` to calculate the order success rate. An alert uses `business.order.processing.duration` to monitor p95 below 500 ms. A seemingly minor change can break both consumers:

- Changing `outcome=success` to `result=ok`: existing queries no longer match the tag.
- Changing Counter to Gauge: `rate()` queries no longer carry the same meaning.
- Changing duration units from milliseconds to seconds while keeping the name: dashboards may be off by a factor of 1000.
- Removing the percentile histogram: `histogram_quantile()` queries lose buckets to compute against.
- Adding `customerId` as a tag: time series count can scale with the number of customers.
- Moving recording from each attempt to a single final outcome: the count changes semantics even though the metric name stayed the same.

A contract helps reviewers catch such changes before deployment. It also clarifies for operations teams which metrics are valid for throughput, error rates, latency, or SLOs.

## 2. What Makes Up a Metrics Contract

For every important meter, document the following attributes:

| Element | Question to answer | Example |
| --- | --- | --- |
| Name | What is the stable name of the meter? | `business.order.results` |
| Type | Counter, Gauge, Timer, DistributionSummary, or LongTaskTimer? | Counter |
| Unit | What unit does the value represent? | `orders`, `seconds`, `bytes` |
| Description | What does the meter describe? | Number of final outcomes of order placement commands |
| Semantics | What event does one increment/record represent? | One logical command reaching a final outcome |
| Tag keys | Which categorization dimensions are exported? | `outcome` |
| Tag values | What vocabulary does each key allow? | `success`, `rejected`, `timeout`, `error` |
| Cardinality | Expected number of values and series combinations? | 4 outcomes |
| Distribution | Are percentiles, histograms, or SLO buckets configured? | Buckets 100 ms, 300 ms, 1 s |
| Lifecycle | At what point is the meter updated? | Once when the command completes |
| Consumers | Which dashboards, alerts, SLOs, or teams consume it? | Order success rate, latency SLO |
| Owner | Who is responsible when the contract changes? | Order Platform team |

Not every meter requires equally lengthy documentation. Meters used in alerts, SLOs, or service-level reporting require stricter contracts than temporary debug meters.

## 3. Distinguish Implementation Changes from Contract Changes

Some changes do not affect emitted data; others are contract changes requiring a compatibility plan.

| Change | Potential breaking change? | Why? |
| --- | --- | --- |
| Refactor meter-recording class while keeping name/type/tags/semantics | Usually no | Consumers still read the same data |
| Rename metric | Yes | Dashboards and alerts reference the old name |
| Change Counter to Gauge or Timer | Yes | Data type and query operations change |
| Change unit or value scale | Yes | Comparisons and alert thresholds break |
| Change tag key or vocabulary | Yes | Series identity and filters change |
| Add a high-cardinality tag | Yes, even if existing queries still run | Cost and series counts spike |
| Add a mandatory tag key across all series | Potentially | Series schema and downstream queries change |
| Change bucket/SLO boundaries | Potentially | Quantile or SLO query accuracy may shift |
| Change recording timing or count semantics | Yes | Measurements no longer represent the same event |
| Change description only | Usually no | Machine-readable meaning is unchanged, though docs still need updates |

A metric name should preserve stable semantics throughout its lifetime. Never reuse an old name for a different measurement merely because that name already exists in a dashboard.

## 4. Write Contract Tests for Meter Name, Type, and Unit

Unit tests can use `SimpleMeterRegistry` to verify that instrumentation creates the expected meters. Test registries should be independent, avoiding reliance on Spring Boot auto-configured meters or external backends.

Example service recording result counts and processing duration:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

enum OrderOutcome {
    SUCCESS("success"),
    REJECTED("rejected"),
    TIMEOUT("timeout"),
    ERROR("error");

    private final String tagValue;

    OrderOutcome(String tagValue) {
        this.tagValue = tagValue;
    }

    String tagValue() {
        return tagValue;
    }
}

public final class OrderMetrics {
    private final Counter accepted;
    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.accepted = Counter.builder("business.order.commands.accepted")
                .description("Number of newly accepted order commands")
                .baseUnit("orders")
                .register(registry);
    }

    public void recordAccepted() {
        accepted.increment();
    }

    public void recordResult(OrderOutcome outcome) {
        registry.counter("business.order.results", "outcome", outcome.tagValue()).increment();
    }

    public void recordDuration(long amount, TimeUnit unit, OrderOutcome outcome) {
        Timer.builder("business.order.processing.duration")
                .description("Time spent processing one logical order command")
                .tag("outcome", outcome.tagValue())
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1))
                .register(registry)
                .record(amount, unit);
    }
}
```

Contract test asserting names, types, base units, tag keys, and values:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsContractTest {
    @Test
    void exposesExpectedOrderMetricContract() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);
            metrics.recordAccepted();
            metrics.recordResult(OrderOutcome.SUCCESS);
            metrics.recordDuration(120, TimeUnit.MILLISECONDS, OrderOutcome.SUCCESS);

            assertThat(registry.find("business.order.commands.accepted").counter())
                    .isNotNull();
            assertThat(registry.find("business.order.commands.accepted")
                    .counter().getId().getType()).isEqualTo(Meter.Type.COUNTER);
            assertThat(registry.find("business.order.commands.accepted")
                    .counter().getId().getBaseUnit()).isEqualTo("orders");
            assertThat(registry.find("business.order.commands.accepted")
                    .counter().count()).isEqualTo(1.0);

            Meter result = registry.find("business.order.results")
                    .tag("outcome", "success")
                    .meter();
            assertThat(result).isNotNull();
            assertThat(result.getId().getType()).isEqualTo(Meter.Type.COUNTER);

            var timer = registry.find("business.order.processing.duration")
                    .tag("outcome", "success")
                    .timer();
            assertThat(timer).isNotNull();
            assertThat(timer.getId().getType()).isEqualTo(Meter.Type.TIMER);
            assertThat(timer.getId().getBaseUnit()).isEqualTo("seconds");
            assertThat(timer.count()).isEqualTo(1L);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(120.0);
            assertThat(timer.getId().getTags())
                    .extracting(tag -> tag.getKey())
                    .containsExactly("outcome");
        }
    }
}
```

The example uses `var` to keep test code concise; if the project uses a Java version without local variable type inference, declare `Timer` explicitly. `Timer` exposes time using the base unit supported by the registry; in the application's contract, document seconds as the standard unit and pass `TimeUnit` when recording.

Do not merely assert that a meter exists. Check `Meter.Type`, base unit, tag keys, and actual recorded measurements. If a metric name accidentally changes from `Timer` to `Gauge`, a test checking only the name will miss the semantic change.

## 5. Test Tag Vocabulary and Cardinality

Tag values are part of the contract. An `outcome` tag should have a documented finite domain such as `success`, `rejected`, `error`. Never let exception messages, user IDs, or free-form inputs become tag values.

Example verifying the set of outcome values after exercising scenarios:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderOutcomeTagContractTest {
    @Test
    void usesOnlyDocumentedOutcomeValues() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            OrderMetrics metrics = new OrderMetrics(registry);
            metrics.recordResult(OrderOutcome.SUCCESS);
            metrics.recordResult(OrderOutcome.REJECTED);
            metrics.recordResult(OrderOutcome.TIMEOUT);
            metrics.recordResult(OrderOutcome.ERROR);

            Set<String> outcomes = registry.getMeters().stream()
                    .filter(meter -> meter.getId().getName()
                            .equals("business.order.results"))
                    .map(meter -> meter.getId().getTag("outcome"))
                    .collect(Collectors.toSet());

            assertThat(outcomes)
                    .containsExactlyInAnyOrder("success", "rejected", "timeout", "error");
            assertThat(outcomes).hasSizeLessThanOrEqualTo(4);
        }
    }
}
```

Tests only observe values triggered in the executed scenarios. To verify the full vocabulary, exercise all business branches or verify the constants/enums used to map tags. Unemitted values cannot be inferred from an empty registry alone.

You can set a defensive limit with `MeterFilter.maximumAllowableTags(...)`, but filters do not replace vocabulary design. Once the cap is reached, new meters may be rejected and data lost; contract tests should catch such issues before production.

Example capping `outcome` tag values:

```java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(MeterFilter.maximumAllowableTags(
        "business.order.results",
        "outcome",
        4,
        MeterFilter.deny()));
```

Verify the API for your Micrometer version and register the filter before meters are registered. For a high-cardinality tag like `customerId`, even a cap of 1000 values may be excessive; the proper fix is dropping that dimension from metrics or moving details to logs/traces.

## 6. Test Histograms and SLO Buckets at the Registry Layer

Unit tests with `SimpleMeterRegistry` do not validate Prometheus bucket formatting. When a contract includes percentile histograms, inspect raw exposition using `PrometheusMeterRegistry`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderLatencyHistogramContractTest {
    @Test
    void exportsDocumentedSloBuckets() {
        try (PrometheusMeterRegistry registry =
                new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {
            Timer timer = Timer.builder("business.order.processing.duration")
                    .publishPercentileHistogram()
                    .serviceLevelObjectives(
                            Duration.ofMillis(100),
                            Duration.ofMillis(300),
                            Duration.ofSeconds(1))
                    .register(registry);

            timer.record(80, TimeUnit.MILLISECONDS);
            timer.record(250, TimeUnit.MILLISECONDS);
            timer.record(700, TimeUnit.MILLISECONDS);

            String exposition = registry.scrape();
            assertThat(exposition)
                    .contains("business_order_processing_duration_seconds_bucket")
                    .contains("le=\"0.1\"")
                    .contains("le=\"0.3\"")
                    .contains("le=\"1.0\"")
                    .contains("business_order_processing_duration_seconds_count");
        }
    }
}
```

The `io.micrometer.prometheusmetrics` package belongs to the Prometheus Java Client 1.x adapter. If your project uses the legacy adapter, adjust the package and registry type to match your actual dependency. Contract tests should pin the SLO thresholds that dashboards and alerts rely on; you do not necessarily need to lock every automatically generated Micrometer bucket since those can vary across versions or range configurations.

If an SLO shifts from 300 ms to 500 ms, update the bucket test, measurement catalog, PromQL, dashboards, and alerts in the same change. A test asserting only the presence of `_bucket` will miss the removal of a critical threshold.

## 7. Choose the Right Testing Layer

Do not rely on a single test to verify the entire pipeline. Separate tests by responsibility:

| Test layer | Component | What to verify |
| --- | --- | --- |
| Unit/contract test | `SimpleMeterRegistry` | Name, type, base unit, description, tag keys/values, count, and total time |
| Distribution test | Corresponding registry | Percentiles, histogram config, SLO boundaries, and expected value ranges |
| Exposition test | `PrometheusMeterRegistry.scrape()` or target registry output | Normalized names, units, buckets, labels, and metric families |
| Spring integration test | Application context and Actuator endpoint | Properties, auto-configuration, customizers, filters, and export endpoint |
| Dashboard/query test | Recording rule or query validation | Queries still return data with accurate semantics and units |
| Operational test | Test backend/collector | Scrape, ingest, retention, alerts, and access permissions |

Unit tests should be fast and require no backend. Integration tests verify adapters and Spring wiring. Dashboard/alert tests can run against exposition fixtures or staging environments. There is no need to spin up the entire backend on every unit test run.

## 8. Contracts Must Verify Semantics, Not Just Shape

Two meters can share the same name/type/tags while carrying different semantics. For example, `business.order.results` previously incremented once per completed logical command; after refactoring, it increments once per dependency attempt. The meter shape did not change, yet the count no longer answers the same question.

Document semantics explicitly:

| Attribute | Description to record |
| --- | --- |
| Start boundary | When is a command considered newly accepted? |
| Record boundary | Does the Counter increment per delivery, per attempt, or per logical command? |
| Completion boundary | Does the Timer stop on method return, transaction commit, or workflow completion? |
| Failure semantics | Which exceptions count as `error`, `rejected`, or `timeout`? |
| Retry semantics | Do retries increment business counters or only dependency counters? |
| Async semantics | Does the Timer end when creating a Future or when CompletionStage finishes? |
| Deduplication | Are redelivered requests/messages counted again? |

If semantics change, rename the metric or provide a new metric during a transition period. Never keep the same name solely because the code still uses the same builder.

## 9. Measurement Documentation Should Be a Structured Catalog

A metrics catalog helps developers, SREs, and analytics teams share a common understanding of the data. It can live inside module documentation or an internal documentation system, provided it has an owner and an update process.

Example catalog entry:

```yaml
name: business.order.processing.duration
type: timer
unit: seconds
description: Time spent processing one logical order command
semantics:
  record_boundary: one completed logical command
  includes_retry_backoff: true
tags:
  outcome:
    values: [success, rejected, timeout, error]
cardinality:
  max_series_per_instance: 4
distribution:
  histogram: true
  slo_buckets: [100ms, 300ms, 1s]
consumers:
  - order-processing-dashboard
  - order-latency-slo
owner: order-platform
```

This is an illustrative structure for a measurement catalog, not a Micrometer auto-parsed configuration format. Do not paste this into `application.yml` expecting Spring Boot to create meters automatically. The catalog documents the contract for reviewers and validation tools.

At minimum, a catalog entry should answer:

- Which event or quantity does the metric represent?
- What are the standard unit and meter type?
- Which tags are allowed, what are their value domains, and what is the expected cardinality?
- Which histogram/percentile/SLO boundaries are configured?
- At which boundary is the metric recorded, and does it include retries?
- Which consumers depend on it, and who owns the contract?
- When the metric changes, which dashboards/alerts/runbooks must be updated?

## 10. Update Documentation When Code Changes

Every instrumentation change must update its corresponding artifacts:

| Artifact | When to update? | What to update |
| --- | --- | --- |
| Metrics catalog | Name/type/unit/tags/semantics/distribution change | New contract definition and deprecation status |
| Code comments/Javadoc | Instrumentation API or method meaning changes | Recording boundaries and measurement purpose |
| Dashboard | Names, tags, or queries change | Panels, legends, filters, units, and groupings |
| Alert/recording rule | Metrics or thresholds change | Queries, windows, thresholds, and no-data behavior |
| SLO document | Latency boundaries or denominators change | Targets, buckets, and compliance calculations |
| Runbook | New metrics/alerts or changed incidents | How to read signals and investigation steps |
| Release note | Breaking change or migration | Impact, dual-publish window, and old metric removal date |

Do not update only code and assume dashboards will adapt automatically. Consumers are often managed in other repositories or platforms, so PRs should explicitly list coordinated updates and responsible owners.

## 11. Migrating When Names, Tags, Units, or Semantics Change

Metrics have no automatic versioning mechanism for consumers. When a contract is already used by dashboards or alerts, follow a compatible change process:

1. **Inventory:** find all dashboards, alerts, recording rules, SLOs, and reports using the old metric.
2. **Classify:** determine whether the change is purely implementation or alters semantics/schema.
3. **Define new contract:** if name/type/unit/semantics change, define the new metric with a clear name and documentation.
4. **Dual-publish:** during transition, record both old and new metrics if cost permits and both measurements share equivalent semantics or are clearly explained.
5. **Migrate consumers:** update queries, dashboards, alerts, runbooks, and documentation.
6. **Compare:** compare both metrics in staging/production to catch unexpected differences.
7. **Deprecate:** announce the upcoming removal of the old metric with a target date and owner.
8. **Remove:** delete the old metric only once consumers have migrated and the compatibility window has closed.

Never dual-publish the same metric name with two different units or two different semantics. If the new metric is the same data under a new name, both names can be recorded during transition. If semantics differ, document both metrics clearly and do not pretend they are equivalent.

When changing a tag key, dual publishing may require creating both the old and new meters or temporarily maintaining both tag schemas. Check cardinality and avoid introducing redundant tag dimensions unnecessarily. When changing buckets, keep old thresholds during the transition if legacy dashboards/alerts depend on them; new buckets cannot retroactively regenerate historical data.

## 12. Enforcing Contract Checks in CI

A CI pipeline can validate changes in sequence:

1. Run unit tests for instrumentation and meter contracts.
2. Run tests verifying tag vocabulary and cardinality.
3. Run exposition tests for officially supported registries.
4. Run Spring integration tests for properties and endpoints if auto-configuration changed.
5. Verify the catalog is updated whenever the contract snapshot changes.
6. Run dashboard/alert fixture checks or query linters if the repository manages them.
7. Require owner review on breaking changes.

Avoid creating huge exposition snapshots that lock every implementation detail. Large snapshots break easily when a registry adds metadata or adjusts formatting. Focus assertions on critical contract elements: metric family name, type, unit, tag keys, vocabulary, and SLO boundaries.

If using snapshot tests, normalize series order and strip timestamps or unstable metadata. When a snapshot diff appears, reviewers should inspect it to confirm an intentional contract change.

## 13. Review Checklist for a Metrics Change

Before merging an instrumentation change, reviewers can check:

- [ ] Metric name reflects the measured quantity and is stable.
- [ ] Meter type matches the semantics.
- [ ] Unit is declared and consistent from code to dashboard.
- [ ] Description explains accurately what one observation represents.
- [ ] Tag keys are stable; tag values belong to a finite vocabulary.
- [ ] No IDs or free-form data appear in metric tags.
- [ ] Expected cardinality and series count are evaluated.
- [ ] Percentiles/histograms/SLO buckets are configured intentionally.
- [ ] Contract tests check name, type, unit, tags, and values.
- [ ] Exposition tests confirm the exact format consumed by the backend.
- [ ] Dashboards, alerts, SLOs, recording rules, and runbooks are updated.
- [ ] Breaking changes have a migration plan, owner, and deprecation window.
- [ ] A mechanism exists to compare pre- and post-deployment data.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only that a meter exists | Misses changes in type, unit, or tags | Assert the full critical contract |
| Renaming a metric without finding consumers | Dashboards/alerts lose data | Inventory consumers and run a time-bounded migration |
| Keeping the name while changing semantics | Queries run yet return misleading results | Create a new metric or version the name per convention |
| Adding dynamic tags | Cardinality and cost spike | Use a finite vocabulary or move details to traces/logs |
| Changing SLO buckets without updating queries | Wrong compliance rates or missing data | Synchronize config, exposition tests, and PromQL |
| Testing Prometheus histograms only with SimpleMeterRegistry | Misses adapter failing to emit expected buckets | Add Prometheus exposition tests |
| Snapshotting entire raw exposition | Tests break on unrelated metadata/formatting | Assert critical contract fields |
| Docs state milliseconds while Timer exports seconds | Dashboards mis-scale values | Document standard units clearly and verify conversions |
| Dual-publishing semantically different metrics without notes | Users compare two non-equivalent numbers | Separate contracts and explain differences |
| Deleting old metrics as soon as new code merges | Consumers have not migrated yet | Use a deprecation window and monitor usage |

## 15. Process for Updating Contracts and Measurement Documentation

When modifying instrumentation, follow this sequence:

1. Identify affected meters and consumers.
2. Record the current contract: name, type, unit, semantics, tags, cardinality, and distribution.
3. Classify whether the change is compatible or contract-breaking.
4. Update instrumentation and add contract tests for the new schema.
5. Verify raw exposition using the appropriate registry adapter.
6. Update the measurement catalog, dashboards, alerts, SLOs, and runbooks.
7. If breaking, execute the planned dual-publish/deprecation flow.
8. Run CI and review the contract diff with the owner.
9. After rollout, compare old/new metrics and verify real consumers.
10. Remove the old metric once the compatibility window ends and no consumers remain.

Metric contract tests protect data meaning when code evolves. Measurement documentation ensures consumers understand and use the data properly. When both are updated alongside instrumentation, Micrometer changes can be deployed in a controlled manner without silently skewing dashboards, alerts, or SLOs.

## References

- [Micrometer: Meter Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer: Meters and Meter Types](https://docs.micrometer.io/micrometer/reference/concepts/meters.html)
- [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer: Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Prometheus: Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
