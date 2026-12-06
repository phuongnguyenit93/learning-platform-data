# Global metrics config vs. per-meter distribution config

A Spring Boot application typically emits metrics from many sources: HTTP, JVM, connection pools, downstream clients, and business code. These measurements all flow through Micrometer, yet they do not necessarily need the same distribution policy, the same business labels, or the same level of detail.

When customizing Spring Boot Actuator, separate three questions: which common conventions apply across the application's observability data, how each meter group should be measured, and how data is published to the monitoring system. Choosing the right scope keeps configuration easy to understand, prevents cardinality inflation, and avoids altering unrelated measurements.

## 1. Starting from two configuration levels

**Global configuration** describes properties meaningful across most of the application's observability data. Examples: application name, deployment environment, region, meter registration policies, or export targets.

**Per-meter configuration** describes the needs of one measurement or a group of measurements sharing the same semantics. Examples: a checkout duration histogram, an SLO bucket at `200 ms`, a queue-type label, or bytes as the unit for payload sizes.

You can visualize it as:

```mermaid
flowchart TD
    A[HTTP, JVM, and business code] --> B[Instrumentation conventions]
    B --> C[Register meters into MeterRegistry]
    D[Global policies: tags, filters] --> C
    E[Per-meter policies: meter name, SLO, histogram] --> C
    C --> F[Registry and export format]
    F --> G[Actuator Prometheus endpoint]
    G --> H[Monitoring backend and queries]
```

This diagram illustrates the metrics flow. If the application also uses Observation and tracing, a single operation may emit both metrics and spans via corresponding handlers; the two signal types do not share every configuration option.

| Item | Appropriate scope | Example |
|---|---|---|
| Application identity and environment | Global | `application=checkout-service`, `environment=production` |
| Deployment location | Global if truly stable and useful | `region=ap-southeast-1` |
| Checkout processing duration buckets | Meter or meter group | `50 ms`, `200 ms`, `1 s` |
| Payload size thresholds | Size-measuring meter | `64 KiB`, `1 MiB` |
| Queue type | Specific to meters with that business meaning | `queue=priority` |
| Metrics publishing endpoint | Management and export layer | `/actuator/prometheus` |
| Endpoint access permissions | Security layer | Readable only by the monitoring system |

A global configuration does not mean every option inside it must apply to every meter. Conversely, a globally registered bean can still contain conditions affecting only one group of meters.

## 2. Separating layers that are often conflated

### 2.1. Instrumentation and Observation

Instrumentation determines which activity is measured, when it starts/stops, and what context accompanies it. Spring may provide built-in instrumentation for framework activities; the application adds instrumentation for business logic.

A Micrometer Observation represents an observed activity. Depending on installed handlers, that activity can turn into metrics, tracing, or other processing. Enabling Observation does not mean every application automatically gets the exact same set of metrics and spans.

Observation conventions can influence activity names and key-values. With standard metrics handlers, low-cardinality key-values can become meter tags. High-cardinality key-values are reserved for cases requiring finer detail, typically attached to tracing, and should not be casually promoted into metric labels.

### 2.2. MeterRegistry and meters

`MeterRegistry` manages meters such as `Counter`, `Timer`, `Gauge`, and `DistributionSummary`. A meter is identified primarily by its **name and tag set** in the registry.

For example, the following two meters are two distinct identities:

```text
checkout.processing{operation="place_order"}
checkout.processing{operation="cancel_order"}
```

Same name with different labels produces distinct series. Sharing a name does not eliminate the cost of label combinations.

Properties such as meter type, unit, and description must also align consistently with the name's meaning. Do not register a `Counter` and a `Timer` under the same identity expecting the registry to reconcile their semantics automatically.

### 2.3. Data export and access

The Prometheus registry determines how names, units, and metric structures convert into Prometheus format. Actuator provides endpoints for collectors to read the data.

Exposing the endpoint does not automatically enable histograms on individual timers. Enabling histograms also does not automatically grant access permissions to the endpoint. Configuring common tags does not configure tracing sampling.

These layers work together, yet must be checked separately when troubleshooting.

## 3. Using global configuration for identity and stable context

A baseline configuration:

```yaml
spring:
  application:
    name: checkout-service

management:
  metrics:
    tags:
      application: ${spring.application.name}
      environment: production
```

`management.metrics.tags` declares common tags for meters managed via Spring Boot's auto-configuration. These two labels help dashboards filter and aggregate data by application and environment.

Common tags should have these properties:

- Finite, controlled values that remain stable across an instance's lifetime.
- Uniform meaning across meters.
- A concrete query need.
- No personal data or secrets.

Never use user IDs, transaction IDs, request IDs, or full URLs as common tags. They do not merely inflate cardinality on one business metric—they multiply it across many meters simultaneously.

Identity labels must also align with labels added by the scraping system. Prometheus may already attach `job`, `instance`, `cluster`, or `namespace`. Adding a colliding label name inside the application can cause conflicts and scrape-config-dependent behavior. Pick one owner for each label.

If region is resolved in configuration code, you can use `MeterRegistryCustomizer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CommonMetricsConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonRegionTag() {
        return registry -> registry.config()
                .commonTags("region", "ap-southeast-1");
    }
}
```

Here YAML manages `application` and `environment`; the customizer only adds `region`. Do not declare the same key in multiple places relying on implicit override assumptions.

Common tags must be established before relevant meters are registered. Spring Boot's customizer mechanism applies policy during registry initialization. Instantiating a separate registry with `new` and registering meters into it can leave meters without policies expected from auto-configuration.

## 4. Using per-meter configuration for distributions

An HTTP timer and a minute-long job timer both measure time yet require different value ranges. Histograms and SLOs therefore generally fit per-meter configuration better than a blanket rule.

Example enabling a histogram solely for checkout processing duration:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        checkout.processing: true
      minimum-expected-value:
        checkout.processing: 5ms
      maximum-expected-value:
        checkout.processing: 5s
      slo:
        checkout.processing: 50ms,200ms,1s,5s
```

Each configuration entry has a distinct purpose:

| Option | Purpose |
|---|---|
| `percentiles-histogram` | Exports a histogram suitable for backend percentile computation |
| `minimum-expected-value` | Bounds the expected lower range of the distribution |
| `maximum-expected-value` | Bounds the expected upper range of the distribution |
| `slo` | Adds boundaries supporting evaluation of specific thresholds |

Keys like `checkout.processing` use the Micrometer meter name. Do not replace them with Prometheus-normalized names like `checkout_processing_seconds`.

Spring Boot applies metrics distribution settings by name prefix. When choosing a broad prefix, understand it may affect many meters starting with that prefix. Use an explicit name when customizing only one measurement; verify effective configuration if both broad and narrow rules exist.

Expected ranges do not filter out out-of-range values. The timer still records an `8 s` execution even with a `5 s` expected upper bound; this setting does not replace business timeouts. It primarily governs distribution representation and the auto-generated bucket set.

The YAML snippet in this section extends the earlier configuration. When combining into one file, merge under a single `management` tree; do not create multiple top-level `management` keys in one YAML document expecting every parser to merge them properly.

## 5. Separating policy from where measurements are recorded

With distribution policy placed in YAML, business code can simply create meters with the right names and record values:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer processing;
    private final Counter completed;

    public CheckoutMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("checkout.processing")
                .description("Time spent processing checkout")
                .tag("operation", "place_order")
                .register(registry);

        this.completed = Counter.builder("checkout.completed")
                .description("Successfully completed checkouts")
                .tag("channel", "api")
                .register(registry);
    }

    public void observeCheckout(Runnable action) {
        processing.record(action);
        completed.increment();
    }
}
```

In this example, the timer measures `action` duration; the counter increments after `action` returns normally. If `action` throws an exception, the timer still records execution time while the counter increment is skipped. This only illustrates where measurements are recorded; defining "completed" in a real application must align with business outcomes and proper transaction boundaries.

Once configurations combine, the checkout meter carries:

```text
Micrometer name: checkout.processing
Common tags: application, environment, region
Specific tag: operation
Per-meter policy: histogram, 5ms–5s range, SLO buckets
```

The `checkout.completed` counter also receives common tags, but does not receive a duration histogram merely because it belongs to the checkout domain. Choosing the right meter type and configuration name prevents this.

Registering and reusing meters is a clean pattern for fixed tags. If different tag values are required, keep the value set bounded and manage resulting combinations; never generate dynamic tags per order.

## 6. When to place policy directly in the builder?

A specialized meter can declare its own distribution policy:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class PartnerLatencyMeter {
    public static Timer create(MeterRegistry registry) {
        return Timer.builder("partner.call.duration")
                .description("Duration of calls to the payment partner")
                .tag("partner", "payment")
                .minimumExpectedValue(Duration.ofMillis(10))
                .maximumExpectedValue(Duration.ofSeconds(3))
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(500),
                        Duration.ofSeconds(3))
                .publishPercentileHistogram()
                .register(registry);
    }
}
```

Placing policy in the builder fits when policy is tightly coupled to an instrumentation library or a small, stable measurement clearly owned by code. Placing policy in application configuration fits when operators need centralized management per environment or meter group.

Pick one owner for each option. If a builder, Spring Boot config, and multiple `MeterFilter`s all set histograms or SLOs, the final configuration can result from merging `DistributionStatisticConfig` objects and filter ordering. There is no universal rule that "YAML always wins" or "builder always wins" across every combination.

A maintainable convention is:

- Instrumentation code owns names, semantics, units, and finite business tags.
- Application config owns histogram selection, expected ranges, and operational environment SLO thresholds.
- Registry policy owns common tags and agreed-upon guardrails or normalization rules.

If one layer already owns an option, avoid repeating it in another layer unless intentional and explicitly verified.

## 7. A global bean can still target only a specific meter group

`MeterFilter` is installed on the registry, yet its impact depends on its condition.

Example denying a group of test meters whose names start with `demo.`:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MeterRegistrationPolicy {
    @Bean
    MeterFilter denyDemoMeters() {
        return MeterFilter.denyNameStartsWith("demo.");
    }
}
```

This filter is a global policy at the registry registration point, yet it only rejects meters matching the prefix. It does not mean all application metrics are disabled.

Spring Boot also supports enabling/disabling metrics by name or prefix, for example:

```yaml
management:
  metrics:
    enable:
      demo: false
```

The two examples express the same broad intent; you do not need both simultaneously to block the same group. The YAML prefix `demo` is broader than the `demo.` string in the Java filter example, so choose name boundaries fitting the actual system.

Meter registration rules and distribution configuration should be ready before meters are created. Adding a filter after the application has already registered meters is not a reliable way to retroactively fix old meters. When changing policies, deploy or reinitialize via the application's lifecycle and verify output.

Also exercise caution with filters that rename or drop tags. If two previously distinct meters map to the same name and tags, they can collide on identity. For instance, stripping `queue` from two gauges tracking two queue objects does not mean the system automatically sums both gauges into a meaningful total.

## 8. Global Observation config does not replace meter config

Suppose a partner-call operation is modeled as an Observation and converted by handlers into both a timer and a span. Requirements might be:

- The operation is named per organizational convention.
- Partner type has a small value set for metrics aggregation.
- A request ID may need to appear in traces for investigation.
- The operation's timer needs a `500 ms` SLO.

These requirements belong in different places:

| Requirement | Primary place handled |
|---|---|
| Standardize operation semantics | Appropriate instrumentation or Observation convention |
| Select low-cardinality key-values | Observation convention or instrumentation |
| Attach detailed info for traces | Tracing/Observation context per data policy |
| Choose histogram and SLO for timer | Meter configuration or distribution filter |
| Choose trace sampling | Tracing configuration |
| Attach common tags for metrics | Metrics/registry configuration |

`MeterRegistry` common tags do not automatically become attributes on every span. Trace sampling also must not be interpreted as the proportion of requests counted in metrics: the two signals have different collection mechanics and depend on installed handlers.

If you only create a manual `Timer` like in the `CheckoutMetrics` example, the application does not automatically create an extra span for that timer. If the framework already instruments the same operation, adding another timer or Observation needs a clear purpose to avoid double-counting and misleading dashboard scope.

Before customizing, determine whether you are changing **the observed operation**, **the meter receiving data**, or **how data is exported**. Answering this helps select the right mechanism instead of stuffing everything into one customizer.

## 9. Configuration scope directly affects cost

A classic histogram typically generates many bucket series per tag combination in addition to `_count` and `_sum`. Enabling histograms very broadly while adding global tags can multiply impact across numerous meters.

Example timer with:

```text
4 operation types
× 3 outcomes
× 8 instances
= up to 96 combinations in the assumed scope
```

If each combination exports `40` buckets, that single timer already produces around `3,840` bucket series. Adding `_count`, `_sum`, and auxiliary series increases the total further. This is an estimate; only combinations that actually occur generate corresponding series.

A global tag with a fixed value per instance does not necessarily multiply active series by a theoretical value count everywhere. However, if the tag changes frequently per deployment, many historical values accumulate within retention, increasing churn and storage cost. Consider both active combinations and changes over time.

Instead of enabling histograms on every meter "just in case we need it later," pick timers or summaries serving concrete queries. Instead of adding a global tag merely because it is available, identify which dashboard or alert requires it.

## 10. Verifying effective configuration from two perspectives

### 10.1. Actuator metrics view

If the metrics endpoint is exposed and the caller has proper permissions, you can inspect meter names and tags:

```text
GET /actuator/metrics
GET /actuator/metrics/checkout.processing
GET /actuator/metrics/checkout.processing?tag=operation:place_order
```

This endpoint is useful for confirming the meter exists, the Micrometer name is correct, and actual tags are attached. Data may aggregate across unfiltered tags, so pay attention to query scope.

If a meter is missing, first check whether registration code ran, whether a filter blocked it, and whether the meter was registered into the Actuator-managed registry. Do not jump immediately to blaming Prometheus.

### 10.2. Prometheus view

With the Prometheus registry dependency and endpoint exposed, read:

```text
GET /actuator/prometheus
```

An excerpt of the output may look like:

```text
checkout_processing_seconds_count{application="checkout-service",environment="production",region="ap-southeast-1",operation="place_order"} 120
checkout_processing_seconds_sum{application="checkout-service",environment="production",region="ap-southeast-1",operation="place_order"} 18.4
```

This is illustrative; label ordering and number formatting may vary. If histograms are enabled and the registry exports classic histograms, look for the `_bucket` series and matching `le` labels.

The metrics endpoint does not replace checking export format. It is not the definitive place to verify that every Prometheus bucket is exported as expected.

Example configuration exposing endpoints for testing:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Exposure only determines which endpoints are published over web. Authorization, authentication, management ports, and network restrictions must follow environment standards. Use authorized administrative access paths when testing; do not open every endpoint just to troubleshoot one metrics issue.

## 11. Verifiable configuration change workflow

Suppose you need to add a region label to all metrics and enable histograms specifically for checkout:

1. Identify the registry receiving data and the actual Micrometer meter name.
2. Record current tags, series count, and buckets in a representative environment.
3. Add `region` in one global management place, avoiding collision with scraper labels.
4. Configure histogram and SLO under `checkout.processing`, avoiding a broader prefix than needed.
5. Keep measurement-recording code consistent; do not instantiate a separate registry outside application config.
6. Redeploy so policy is active before meters are registered.
7. Generate some checkout operations and some unrelated operations.
8. Verify both common tags and per-meter buckets in the output.
9. Confirm unrelated meters did not get histograms unexpectedly enabled.
10. Evaluate series counts and dashboard queries once instances stabilize.

When verifying isolation, pick a meaningful control. For example, compare the checkout timer against a background job timer. Comparing a timer against a gauge does not fully prove a broad histogram policy was properly scoped, because gauges do not use timer-like histogram distributions anyway.

## 12. Common pitfalls

| Pitfall or symptom | Understanding and resolution |
|---|---|
| Putting every tag in common tags for convenience | Include only broadly meaningful, cardinality-controlled context; business tags belong on relevant meters |
| Configuring by Prometheus name has no effect | Use the Micrometer meter name in Spring Boot configuration |
| Opening `/actuator/prometheus` shows no buckets | Check meter histogram config, registry, config name, and whether the meter has been created |
| Added `MeterRegistryCustomizer`, yet custom meter did not change | Check whether the meter registers with the Spring-managed registry or a separate registry |
| Multiple places set SLOs, making final values hard to know | Pick one owner for policy and verify output after startup |
| A global filter assumed to affect every meter | Read name, tag, or meter-type conditions inside the filter |
| Added a common tag expecting traces to carry it too | Configure tracing/Observation attributes through their respective mechanism |
| Reduced trace sampling and noticed metrics stayed complete | Check each signal's collection mechanics; trace sampling is not automatically metrics sampling |
| Dropped a tag to cut cardinality and broke a gauge | Check identity collisions and aggregation meaning; dropping a tag does not automatically sum business values |
| New config not reflected on old meters | Set policy before registration and redeploy per registry lifecycle |

## 13. Hands-on exercise

Build a Spring Boot application with Actuator, the Prometheus registry, and two timers: `checkout.processing` and `batch.processing`.

Requirements:

1. All meters carry common tags `application` and `environment`.
2. Checkout has a finite `operation` tag, histogram enabled, and a `200 ms` SLO bucket.
3. Batch has a finite `job_type` tag, using a value range suitable for jobs running longer than checkout.
4. A test meter prefixed with `demo.` is blocked by registry policy.
5. Never use request IDs, arbitrary filenames, or customer IDs as metric tags.

Perform the checks:

- Read `/actuator/metrics` to verify meter names.
- Read individual meters to inspect common tags and per-meter tags.
- Read `/actuator/prometheus` to verify checkout and batch buckets differ as intended.
- Verify the `demo.` meter does not appear even though code creating it executed.
- Change only the checkout SLO, redeploy, and verify batch policy stays unchanged.

After completing the exercise, explain why `environment` fits at the global level while `job_type` fits only on the batch meter. State which layer owns meter names, labels, SLOs, data export, and endpoint access control.

## 14. Completion criteria

A configuration design meets requirements when:

- Instrumentation/Observation, registry, meter, export, and endpoint security are clearly separated.
- Common tags are meaningful across meters and do not introduce unbounded dynamic data into metrics.
- Histograms, value ranges, and SLOs are scoped strictly to the needed meters or meter groups.
- There is a clear single owner per policy, avoiding configuration conflicts.
- Meters register into the expected registry after policies are ready.
- Results are verified from actual output and proper dashboard query scope.

Keep global configuration for conventions truly shared across the application, and specify per-meter configuration for what makes each measurement meaningful. Organizing configuration this way lets you evolve observability for one business domain while keeping full visibility into its impact on the whole application.
