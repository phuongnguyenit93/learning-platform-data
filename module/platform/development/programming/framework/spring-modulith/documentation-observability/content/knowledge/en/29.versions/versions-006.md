# Checking Metric Name and Tag Changes During Version Upgrades

When upgrading **Spring Boot**, **Spring Modulith**, or **Micrometer**, an application may keep running fine while observability charts go blank, alerts stop firing, or a single metric splits into two separate lines. A common cause is a change in **metric names**, **tag keys**, **tag values**, or measurement types. This failure mode is dangerous because it rarely breaks startup or API calls: business logic continues normally while operations loses visibility into system health.

This lesson belongs to the **Versions** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. You will use the **application module** model, **module graph** documentation, **Spring Boot Actuator**, Micrometer, event metrics, and traces to verify the **telemetry contract** before and after a version upgrade. The focus is detecting changes that affect dashboards, alerts, and inter-module interaction analysis, then migrating safely to the new contract.

Metric names in this lesson are primarily **illustrative application-defined conventions**. Do not assume Spring Modulith automatically generates meters with these exact names in every version. Framework-emitted meter names, tags, creation timing, and instrumentation scope must be verified against your actual version and configuration.

## 1. The Problem: Upgrade Succeeds but Dashboards Lose Data

A Spring Boot e-commerce application has three modules:

- `orders` confirms orders and publishes `OrderPlaced`.
- `inventory` handles `OrderPlaced` via an asynchronous listener to reserve stock.
- `shared` provides common types and owns no business state.

In the currently running version, operations tracks how often the listener begins processing using a custom metric:

```text
Logical metric (Micrometer): shop.module.event.attempts
Tags:
  consumer.module = inventory
  event.type      = OrderPlaced
```

After updating instrumentation configuration during an upgrade, a developer changes it to:

```text
Logical metric (Micrometer): shop.modulith.listener.attempts
Tags:
  listener.module = inventory
  event           = OrderPlaced
```

The new meter increments properly, yet existing queries/dashboards search for `shop.module.event.attempts` and `consumer.module`, returning **no matching time series**.

| Element | Before upgrade | After upgrade | Consequence |
|---|---|---|---|
| Metric name | `shop.module.event.attempts` | `shop.modulith.listener.attempts` | Dashboards querying the old name go empty. |
| Tag key | `consumer.module` | `listener.module` | Module filters fail to match. |
| Tag key | `event.type` | `event` | Per-event-type alerts fail to match. |
| Unit counted | One listener invocation start | One listener invocation start | Semantics remain identical, yet queries broke. |
| Business outcome | Reservation committed per `orderId` | Unchanged | Correct business behavior does not prove correct telemetry. |

The new names in the table are used solely to **simulate drift**, not as a confirmed default change in Spring Modulith.

### 1.1. Why Is This a Version Management Issue?

An upgrade can change how Spring Modulith creates observations at module boundaries, how Spring Boot configures Actuator, how Micrometer normalizes meter names, or how exporters translate meters into Prometheus/OTLP formats. Additionally, **application code** and `MeterFilter` beans may themselves alter names or tags. Locating the true source of change requires evidence rather than blaming the framework as soon as a new version appears.

An upgrade process should compare **at least**:

1. Active dependencies and configuration.
2. The list of meters/observations appearing under the same test scenario.
3. Each meter's name, type, unit, tag keys, valid tag values, and semantics.
4. Actual representation in the exporter and consuming queries.
5. Impact on dashboards, alerts, trace correlation, and event retry counts.

## 2. Distinguishing Five Naming Layers in Telemetry

A single measurement can take different shapes across layers. Never compare a Prometheus series name directly against a Micrometer name and conclude the framework changed the meter.

| Layer | Example | What to verify |
|---|---|---|
| Application/framework Observation | `inventory.reserve` | Observation name, key-values, and whether handlers emit meters/spans. |
| Micrometer logical meter | `shop.module.event.duration` | `Meter.Id`: name, type, base unit, tags. |
| Actuator metrics | `/actuator/metrics/shop.module.event.duration` | Logical name and exposed metadata/measurements. |
| Prometheus exporter | `shop_module_event_duration_seconds_count` | Naming convention, unit suffix, `_count`/`_sum`/`_bucket` patterns. |
| Dashboard/alert query | `rate(shop_module_event_duration_seconds_count[5m])` | Exported series name and filtered labels. |

For example, a **Micrometer Timer** named `shop.module.event.duration` can export to Prometheus as multiple series:

```text
shop_module_event_duration_seconds_count{consumer_module="inventory",...}
shop_module_event_duration_seconds_sum{consumer_module="inventory",...}
```

If histograms are enabled, `_bucket` series may also appear. Dots in Micrometer names and tag keys are typically normalized to underscores in Prometheus metric and label names; `seconds` and suffixes reflect meter type and exporter rules. Exact output must be verified at the live endpoint because registry/client versions and naming conventions can vary.

**Example of a Counter:** logical name `shop.module.event.attempts` typically appears in Prometheus as `shop_module_event_attempts_total`. **Do not** treat `shop.module.event.attempts` ↔ `shop_module_event_attempts_total` by itself as a compatibility break; they may simply be two representations of the exact same meter.

### 2.1. Meter Type Is Also Part of the Contract

- **Counter**: number of occurrences observed by a process; typically resets on instance restart. Used for attempts, errors, retries.
- **Timer**: invocation count and total/distribution of durations; verify units and histograms/percentiles.
- **Gauge**: point-in-time state, such as pending publication count; values can rise or fall.
- **LongTaskTimer/DistributionSummary**: measures different data than a standard timer; changing types can drastically break queries and alerts.

Changing a timer to a counter—even while keeping the name identical—breaks the contract because `_sum`, `_count`, and latency semantics change. Switching the base unit from milliseconds to seconds in data or representation without updating queries causes severe misreporting.

## 3. Naming Metrics Around Business Semantics and Module Boundaries

In a Spring Modulith application, the module graph reveals dependencies **in source code**. Metrics should describe **runtime interactions**; the two complement each other but must not be conflated.

```mermaid
flowchart LR
    subgraph Architecture["Application module boundaries"]
        O["orders"]
        E["orders :: events"]
        I["inventory"]
        O --> E
        I -->|"consumes OrderPlaced"| E
    end
    subgraph Runtime["Operational signals"]
        A["listener attempts"]
        D["listener duration"]
        P["publication pending"]
        B["reservation confirmed"]
    end
    I -. "counts executions" .-> A
    I -. "measures latency" .-> D
    E -. "observes delivery" .-> P
    I -. "committed data source" .-> B
```

Do not create individual metrics for every helper method in `shared` merely because `shared` appears in the module graph. Instrumenting every tiny call explodes series/span counts and can obscure business latency. Prioritize operations meaningful to operators: event receipt, event handling, publication queue delay, reservation creation, and external calls.

### 3.1. Minimal Metric Contract for the Lab

| Illustrative logical metric | Type | Unit | Required tag keys | What it counts |
|---|---|---|---|---|
| `shop.module.event.attempts` | Counter | attempts | `consumer.module`, `event.type` | One listener invocation **start**. |
| `shop.module.event.terminations` | Counter | attempts | `consumer.module`, `event.type`, `termination` | One listener body exit (`returned` or `threw`). |
| `shop.module.event.duration` | Timer | duration | `consumer.module`, `event.type`, `termination` | Duration of one attempt. |
| `shop.module.event.publications.pending` | Gauge | publications | `consumer.module` | Incomplete publications at measurement time. |
| `shop.inventory.reservations.confirmed` | Gauge/DB query | reservations | `business.module` | Reservations in `CONFIRMED` state in durable storage. |

These metrics represent the **example design**, not names guaranteed to be emitted by Spring Modulith itself. When using `@ApplicationModuleListener` and the event publication registry, check which meters the framework already emits to avoid overwriting or double-counting.

**Distinguish retries clearly:** `attempts` and `duration` may increment across multiple attempts for the same `OrderPlaced`. `reservations.confirmed` must reflect committed state protected by an idempotency key such as `UNIQUE(order_id)`. Never name an attempt metric "orders completed" and then try to subtract retries in a dashboard; fix the definition and measurement point instead.

### 3.2. Stable Tag Conventions

A consistent tag set might look like:

```text
consumer.module = inventory | billing | notifications
event.type      = OrderPlaced | OrderCancelled | PaymentCaptured
termination     = returned | threw
```

Align this list with active modules; if a module does not handle an event type, do not emit dummy series to fill out dashboards.

Never use `orderId`, `eventId`, `correlationId`, `traceId`, user emails, dynamic URLs, or exception messages as **metric tags**. These have high cardinality, causing time-series counts to scale with business volume. Diagnostic IDs belong in access-controlled logs or span attributes.

### 3.3. Tag Keys Must Have Clear Ownership

Define `consumer.module` as the **module executing the listener**, and `source.module` (if added) as the **module publishing the event**. Do not reuse a generic `module` key to mean "publisher" on one meter and "consumer" on another. If a module is renamed, establish a compatibility plan because charts filtering on tag values also break even when metric names and tag keys remain intact.

## 4. Illustrative Instrumentation and Controlling Names/Tags in Code

The example below defines explicit measurement points in `inventory`. It uses Micrometer directly and centralizes names/tags as constants so changes are reviewed like API changes.

```java
package com.acme.shop.inventory;

public final class MetricContract {
    private MetricContract() {}

    public static final String ATTEMPTS = "shop.module.event.attempts";
    public static final String TERMINATIONS = "shop.module.event.terminations";
    public static final String DURATION = "shop.module.event.duration";

    public static final String CONSUMER_MODULE = "consumer.module";
    public static final String EVENT_TYPE = "event.type";
    public static final String TERMINATION = "termination";
}
```

Create a recorder wrapped around event handling:

```java
package com.acme.shop.inventory;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class InventoryAttemptMetrics {

    private final MeterRegistry registry;

    public InventoryAttemptMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordAttempt(Runnable handler) {
        Counter.builder(MetricContract.ATTEMPTS)
            .tag(MetricContract.CONSUMER_MODULE, "inventory")
            .tag(MetricContract.EVENT_TYPE, "OrderPlaced")
            .register(registry)
            .increment();

        Timer.Sample sample = Timer.start(registry);
        String termination = "returned";

        try {
            handler.run();
        } catch (RuntimeException | Error ex) {
            termination = "threw";
            throw ex;
        } finally {
            Counter.builder(MetricContract.TERMINATIONS)
                .tag(MetricContract.CONSUMER_MODULE, "inventory")
                .tag(MetricContract.EVENT_TYPE, "OrderPlaced")
                .tag(MetricContract.TERMINATION, termination)
                .register(registry)
                .increment();

            sample.stop(
                Timer.builder(MetricContract.DURATION)
                    .tag(MetricContract.CONSUMER_MODULE, "inventory")
                    .tag(MetricContract.EVENT_TYPE, "OrderPlaced")
                    .tag(MetricContract.TERMINATION, termination)
                    .register(registry));
        }
    }
}
```

A Spring Modulith listener invoking the recorder:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryEventListener {

    private final InventoryAttemptMetrics metrics;
    private final ReservationService reservations;

    public InventoryEventListener(InventoryAttemptMetrics metrics,
                                  ReservationService reservations) {
        this.metrics = metrics;
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        metrics.recordAttempt(
            () -> reservations.reserveIdempotently(event.orderId()));
    }
}
```

`OrderPlaced` and `ReservationService` are business components implemented by the project. `reserveIdempotently` must rely on transactions and a durable idempotency key; metrics instrumentation does not itself guarantee exactly-once business effects.

**Metric limitation:** `returned` only means `handler.run()` did not throw. With `@ApplicationModuleListener` and transaction advisors, transaction commit or publication completion recording may occur **after** this block returns. Therefore, do not rename `terminations{termination="returned"}` to `business.committed`. Moreover, if the process crashes mid-flight, `attempts` may have incremented while `terminations` never did; this is operational telemetry, not a durable ledger.

### 4.1. Small Changes That Must Be Reviewed as Breaking Changes

In pull requests, flag changes like these clearly:

```diff
- public static final String ATTEMPTS = "shop.module.event.attempts";
+ public static final String ATTEMPTS = "shop.modulith.listener.attempts";

- public static final String CONSUMER_MODULE = "consumer.module";
+ public static final String CONSUMER_MODULE = "listener.module";
```

Java still compiles, yet every consumer relying on the old meter or tag must adapt. A change to a `MeterFilter`, `ObservationConvention`, or `MeterRegistryCustomizer` bean can produce the exact same breakage without touching the listener.

## 5. Preparing a Baseline Before Upgrading

Measure a **before** and **after** deployment in two comparable environments. Record the versions of Spring Boot, Spring Modulith, Micrometer core, tracing bridge, registry/exporter, and settings such as sampling, histograms, tag filters, and endpoint exposure.

Sample release record for review:

| Property | Baseline | Candidate |
|---|---|---|
| Spring Boot | Running version | Target version |
| Spring Modulith | Running version | Target version |
| Micrometer / registry | Resolved version in dependency tree | Upgraded version |
| Java runtime | Same runtime or note change | Actual recorded value |
| Metrics backend | Prometheus/OTLP or other system | Same backend for comparison |
| Configuration | Exposure, common tags, filters, sampling | Note intentional differences |
| Test dataset | Same events and business flows | Replay identical scenario |

Do not assume compatibility merely because versions come from a BOM. A BOM reduces dependency conflicts, but does not prove dashboard queries remain valid.

### 5.1. Generating the Same Event Flow Before Snapshotting

A meter is often registered **the first time its instrumented code path executes**. Consequently, calling `/actuator/metrics` right after startup and seeing `shop.module.event.attempts` absent does not prove the meter was deleted.

Fixed test scenario for both builds:

1. Emit a valid `OrderPlaced` and process it successfully.
2. Trigger a transient failure so the listener throws an exception.
3. Let the same event retry and succeed.
4. Send a duplicate for an already-committed `orderId` to verify idempotency.
5. Create an incomplete publication if the system uses a persistent event publication registry.
6. Send a request across instrumented module boundaries to observe corresponding traces.

These scenarios populate both `returned` and `threw` tag values. Testing only the happy path leaves `threw` absent from `availableTags`, which does not prove the new version dropped that tag value.

### 5.2. Capturing Logical Meter Names via Actuator

Test environment configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,applicationmodules
```

`prometheus` requires the Prometheus registry; `applicationmodules` requires the matching Spring Modulith Actuator support. Expose only installed endpoints, and restrict access via management networks and authorization; never use this lab configuration to expose production metadata and metrics publicly.

Example on a test host with `curl` and `jq`:

```bash
# Run the meter-generating scenario before capturing the baseline.
curl -fsS http://localhost:8080/actuator/metrics \
  | jq -r '.names[] | select(startswith("shop.module."))' \
  | sort > baseline.names.txt

# Metadata for a single metric: name, baseUnit, statistic, tag keys.
curl -fsS http://localhost:8080/actuator/metrics/shop.module.event.terminations \
  | jq '{
      name,
      baseUnit,
      statistics: ([.measurements[]?.statistic] | sort),
      tagKeys: ([.availableTags[]?.tag] | sort),
      tagValues: (.availableTags | map({
        tag,
        values: (.values | sort)
      }) | sort_by(.tag))
    }' > baseline.terminations.json
```

Repeat the exact scenario and tooling against the candidate, saving `candidate.names.txt` and `candidate.terminations.json`. The example commands output comparison files during **lab execution**; these files are comparison artifacts, not Spring Modulith configuration files.

Compare:

```bash
diff -u baseline.names.txt candidate.names.txt
diff -u baseline.terminations.json candidate.terminations.json
```

**Interpreting results:** differences in `name`, `tagKeys`, or the `statistics` set are significant; differences in `tagValues` require distinguishing legitimate new values from renamed values that break queries. Do not compare raw counter values across builds, because traffic, uptime, restarts, and scrape intervals vary.

### 5.3. Capturing the Exporter Format

With the Prometheus registry and endpoint enabled:

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^(# (HELP|TYPE) shop_module_event_|shop_module_event_)' \
  > baseline.prometheus.txt
```

Capture an equivalent snapshot on the candidate. Inspect series names, labels, `# TYPE`, unit suffixes, and `_count`/`_sum`/`_bucket` presence. Raw scrape files contain changing sample counts and timestamps; to validate the contract, compare normalized structure rather than diffing numeric values.

If using a non-Prometheus exporter, verify metric names and attributes in that protocol/backend. Seeing a metric on `/actuator/metrics` does not guarantee the backend received it; exporters, credentials, endpoints, and collectors can still fail.

## 6. Reading and Classifying Discrepancies

Once you have baseline and candidate outputs, classify every difference to choose the right remediation.

| Change category | Example | Common impact | How to verify |
|---|---|---|---|
| **Metric rename** | `shop.module.event.attempts` → `shop.modulith.listener.attempts` | Old dashboards return empty data. | Compare `Meter.Id.name` and exporter. |
| **Tag key rename** | `consumer.module` → `listener.module` | Filters/aggregations stop matching. | Compare tag key sets on the same meter. |
| **Tag value rename** | `inventory` → `stock` | Queries selecting that module lose series. | Compare tag values under the same scenario. |
| **Tag removed/added** | Presence/absence of `event.type` | Changes breakdown dimensions, aggregation, or cardinality. | Compare key sets and series counts. |
| **Meter type changed** | Counter → Gauge | `rate()` or old query logic becomes invalid. | Inspect `Meter.Type` / `# TYPE`. |
| **Unit or suffix changed** | Timer exported in seconds, query assumes milliseconds | Latency charts misreport magnitude. | Compare `baseUnit` and exporter series. |
| **Distribution changed** | `_bucket` added/removed | `histogram_quantile` queries lose data. | Compare histogram configuration and scrapes. |
| **Instrumentation changed** | A module boundary stops creating observations | Traces/metrics vanish while app keeps running. | Replay flow; compare traces and meter registry. |
| **Collection path changed** | Metrics filtered out or endpoint unexposed | Meter exists in JVM but is absent in backend. | Inspect Actuator, exporter, and collector. |

**Tag value renames** matter just as much as tag key renames. For instance, `termination="threw"` changing to `outcome="error"` alters both key and value set, silently disabling alerts filtering on `termination="threw"`.

### 6.1. Distinguishing "Meter Disappeared" from "Meter Not Yet Created"

Check in order:

1. **Did the scenario execute?** Did any event actually reach the listener?
2. **Is the metric in the JVM's `MeterRegistry`?** A meter could be filtered out on registration.
3. **Does Actuator expose `metrics` and include the meter name?** If not, check exposure, dependencies, and registration timing.
4. **Does the exporter emit the series?** Check registry, naming conventions, batch/scrape settings, and histogram config.
5. **Does the backend receive the data?** Check collector/remote write/OTLP and credentials.
6. **Do queries use the exact exported name/tags?** Inspect series directly in the backend.

A metric present in the registry yet absent in Prometheus is a pipeline/exporter problem; do not rename metrics in code until the root cause is confirmed.

## 7. Testing the Meter Contract at the Java Layer

Runtime snapshots reveal deployed configuration, while targeted tests catch name/tag changes early in **application-owned code**.

JUnit 5 + AssertJ + `SimpleMeterRegistry` example, assuming `MetricContract` and `InventoryAttemptMetrics` from section 4:

```java
package com.acme.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class InventoryMetricContractTest {

    @Test
    void attemptsNameTypeAndTagsStayStable() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new InventoryAttemptMetrics(registry);
            metrics.recordAttempt(() -> {});

            var attempts = registry
                .find(MetricContract.ATTEMPTS)
                .tags("consumer.module", "inventory",
                      "event.type", "OrderPlaced")
                .meter();

            assertThat(attempts).isNotNull();
            assertThat(attempts.getId().getType())
                .isEqualTo(Meter.Type.COUNTER);
            assertThat(attempts.getId().getName())
                .isEqualTo("shop.module.event.attempts");

            Set<String> tagKeys = attempts.getId().getTags().stream()
                .map(Tag::getKey)
                .collect(Collectors.toSet());

            assertThat(tagKeys)
                .containsExactlyInAnyOrder(
                    "consumer.module", "event.type");
        }
    }

    @Test
    void terminationTagHasStableValues() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new InventoryAttemptMetrics(registry);

            metrics.recordAttempt(() -> {});
            assertThatThrownBy(() -> metrics.recordAttempt(
                () -> { throw new IllegalStateException("test"); }))
                .isInstanceOf(IllegalStateException.class);

            var successful = registry
                .find(MetricContract.TERMINATIONS)
                .tags("consumer.module", "inventory",
                      "event.type", "OrderPlaced",
                      "termination", "returned")
                .counter();

            var failed = registry
                .find(MetricContract.TERMINATIONS)
                .tags("consumer.module", "inventory",
                      "event.type", "OrderPlaced",
                      "termination", "threw")
                .counter();

            assertThat(successful).isNotNull();
            assertThat(failed).isNotNull();
            assertThat(successful.count()).isEqualTo(1.0);
            assertThat(failed.count()).isEqualTo(1.0);
        }
    }
}
```

**Key point:** these tests protect contracts **controlled by application code**. They do not cover framework-emitted Spring Modulith meters, Prometheus registry naming rules, Actuator endpoints, or exporters. To catch framework/registry changes, run **integration or smoke tests against a booted application** and compare snapshots at the end of the export pipeline.

### 7.1. Tests Should Not Depend on Tag Order or Arbitrary Counts

Micrometer identifies series by name and tag set; comparing tag keys as a **set** is generally better than relying on ordering. Still, some exporters apply label normalization rules, so verify at the exporter endpoint as well.

Do not assert absolute counter values in integration environments with uncontrolled traffic. In a fresh isolated `SimpleMeterRegistry` unit test, 1.0 is deterministic; in staging/production, measure deltas over a window tied to an explicit scenario.

### 7.2. Guarding Cardinality

Beyond asserting exact tag keys, verify dynamic tags such as `orderId` are absent. Emit multiple events with distinct order IDs and confirm the series count for that meter stays constant. When using `Observation`, distinguish `lowCardinalityKeyValue` (which can become a metric tag) from `highCardinalityKeyValue` (typically for traces, handler-dependent); never promote a request ID to a low-cardinality key-value.

Be especially cautious with `MeterFilter.commonTags` and global filters: a dynamic tag added at the platform layer can explode cardinality across every module's meters.

## 8. Dashboard, PromQL, and Alert Compatibility

While the logical metric remains `shop.module.event.attempts`, the Prometheus series name in a common setup looks like:

```promql
sum(
  rate(
    shop_module_event_attempts_total{
      consumer_module="inventory",
      event_type="OrderPlaced"
    }[5m]
  )
)
```

This query returns the **attempt rate** over 5 minutes, including retries. It is not the rate of "successfully confirmed orders." Also avoid filtering Prometheus series by `traceId` or `correlationId` labels.

If the application renames the meter and tags as in section 1, candidate queries may need updating to:

```promql
sum(
  rate(
    shop_modulith_listener_attempts_total{
      listener_module="inventory",
      event="OrderPlaced"
    }[5m]
  )
)
```

Labels `consumer_module`, `listener_module`, and `event_type` reflect common Prometheus tag normalization; always verify actual names in live scrapes.

### 8.1. Safe Transition Plan

1. **Document the old contract:** meter names, tags, queries, dashboard IDs, alert owners, and thresholds.
2. **Verify the new contract:** run the candidate under an equivalent scenario and confirm type, unit, and semantics remain intact.
3. **Update queries in staging:** update metric names/tag keys/tag values and cross-check results against business data or observed attempt counts.
4. **Transition window:** if old and new names coexist, define which series covers each time window to avoid double-counting.
5. **Test live alerts:** simulate failure conditions and verify alerts fire, rather than only checking that a chart plots a line.
6. **Rollout/rollback:** prepare query behavior for canary, rolling deployment, and rollback phases.

An intentional fallback query can bridge the transition:

```promql
sum(rate(shop_modulith_listener_attempts_total[5m]))
or
sum(rate(shop_module_event_attempts_total[5m]))
```

`or` prefers the left-hand side when output label sets match, but is safe only if both sides **share the same measurement definition**, identical semantic filters, and clear conventions when multiple versions run concurrently. This is an illustrative pattern, not a permanent solution; for multi-tag metrics, design fallbacks carefully around specific labels/aggregations so series groups are neither dropped nor duplicated.

**Never sum** old and new metrics when they measure **the same attempt** recorded twice. Dual-emitting two metric names for one measurement as a temporary compatibility shim must have a defined sunset date, cardinality budget, and cleanup rule.

### 8.2. Alerts Can Be Wrong Even When Data Still Appears

Suppose an alert uses a 30-second threshold, yet an upgrade changes the unit or time series to milliseconds. Charts still draw lines, yet the threshold is now wrong. Your checklist should verify:

- Do series names and labels match?
- Do `rate`/`increase`/`histogram_quantile` semantics still hold?
- Have histogram units or buckets changed?
- Does the alert actually fire under simulated faults?
- During a rolling deploy, do old and new instances emit different series that fragment totals?

## 9. Spring Modulith Observability, Actuator, and Tracing Across Versions

Spring Modulith helps document application modules and observe their interactions. However, **module documentation**, **Actuator module metadata**, **metrics**, and **traces** are distinct mechanisms and must be verified individually.

| Component | What it can verify | What it cannot prove alone |
|---|---|---|
| `ApplicationModules.verify()` | Source dependencies and module boundary rules. | Runtime meters have expected names/tags. |
| `Documenter` / module graph | Modules, dependencies, and published APIs. | Spans and metrics are exported to backends. |
| `/actuator/applicationmodules` (if present) | Runtime application module metadata. | Metric names/tags remained unchanged. |
| `/actuator/metrics` | Registered logical meters and measurement metadata. | External backends received the series. |
| `/actuator/prometheus` (if present) | Prometheus representation after naming/exporter rules. | Dashboards/alerts use matching queries. |
| Tracing backend | Exported spans, parent–child links, and attributes. | Business outcomes are free from retry double-counting. |

With asynchronous events, trace parenting can change or break when executors do not propagate context, brokers do not inject/extract headers, or publications replay after restarts. During upgrades, test **context propagation** and **trace correlation** alongside the metric contract; do not mistake a changed `traceId` for a renamed metric.

A business `correlationId` should travel in event payloads/metadata when correlating multiple processing attempts. `correlationId` may appear in logs or span attributes under security policy; **never** attach it as a metric tag to avoid cardinality explosion.

### 9.1. Verifying the Module Interaction Baseline

Example call path:

```text
HTTP POST /orders
  -> orders.placeOrder()
  -> publish OrderPlaced
  -> inventory listener (async)
  -> inventory.reserveOnce()
```

After upgrading, verify:

- Module diagram remains valid and the `orders :: events` API remains accurate.
- Listener is still invoked and event publications reach expected states.
- `attempts`/`terminations`/`duration` meters retain consistent names, tags, and definitions.
- Traces contain spans along supported paths, with `eventId`/`correlationId` sufficient to link retries.
- Business metrics remain grounded in committed state rather than scaling with retry counts.

If the module graph is valid yet metrics vanish, do not alter module structure before verifying the instrumentation/registry/exporter pipeline.

## 10. Pre- and Post-Upgrade Compatibility Testing

For an upgrade to count as **preserving the telemetry contract**, prove that existing measurements remain identifiable or that all consumers have been verified against the migrated contract.

| ID | Scenario | Acceptance criterion |
|---|---|---|
| VER-01 | Record Boot, Modulith, Micrometer, exporter versions | Accurate baseline/candidate record managed by matching BOMs. |
| VER-02 | Run identical smoke traffic on both builds | All key instrumentation paths execute. |
| VER-03 | Compare logical meter list via Actuator | All renames/additions/removals documented. |
| VER-04 | Compare `Meter.Id`: type, baseUnit, tag keys | Zero unapproved drift outside reviewed changes. |
| VER-05 | Compare tag values for `returned` and `threw` | Value sets and semantics align; error paths covered. |
| VER-06 | Compare `/actuator/prometheus` scrape | Series names, suffixes, labels, histograms match queries. |
| VER-07 | Test dashboards/alerts on candidate | Accurate data plotted and alerts trigger under simulated faults. |
| VER-08 | Retry the same `OrderPlaced` multiple times | Attempts increment per execution; business effect records once. |
| VER-09 | Vary `orderId`/`correlationId` across many events | Series count does not grow with dynamic IDs. |
| VER-10 | Pass events through executors, retries, and replays | Traces/logs correlate via correlation ID; `traceId` not used as a tag. |
| VER-11 | Run old and new instances concurrently | No double-summing and no dropped series groups in queries. |
| VER-12 | Disable exporter or filter out a meter | Diagnostics isolate the failing layer; missing-data alerts fire properly. |
| VER-13 | Check `ApplicationModules.verify()` and graph docs | Module boundaries remain intact across the upgrade. |
| VER-14 | Verify Actuator security configuration | Metadata and metrics accessible only via authorized management paths. |

### 10.1. A Quantitative Test with Retries

Prepare one `OrderPlaced(eventId=E1, orderId=O1)`. Force the listener to fail on the first attempt, succeed on retry attempt two, and receive a duplicate delivery on attempt three.

Assuming no telemetry loss from crashes or exporter failure on a fresh test instance:

```text
shop.module.event.attempts:
  3 attempts

shop.module.event.terminations{termination="threw"}:
  1 attempt

shop.module.event.terminations{termination="returned"}:
  2 attempts

CONFIRMED reservations in database for orderId=O1:
  1
```

This scenario validates both **accurate metric semantics** and exercises sufficient tag values to catch a `termination` tag rename. In production, counters reset on restarts and processes can crash before exporting metrics; never use in-memory counter values as an authoritative transaction ledger.

### 10.2. A "Metric Renamed Without Breaking Dashboards" Test

Execute across two simulated branches:

1. Baseline uses `shop.module.event.attempts` with tags `consumer.module`, `event.type`.
2. Candidate intentionally renames the metric and tags to the section 1 example.
3. Run identical smoke traffic; inspect diffs via Actuator/Prometheus.
4. Update PromQL, dashboards, and alerts in staging.
5. Simulate a rolling deploy with both versions; verify query behavior during overlap.
6. Set a sunset schedule for the old names and re-verify alerts after rollout.

If tests only assert HTTP 200 on business APIs and `ApplicationModules.verify()`, they will **miss** all of these changes. Include at least one check verifying actual data returned by the registry/exporter.

## 11. Playbook When Breaking Changes Are Detected

| Situation | Response | Watch out for |
|---|---|---|
| App intentionally renames metric/tag | Keep old name until consumers migrate, or update dashboards/alerts in lockstep. | Publish changelog and migration deadline. |
| Library/framework changed meter name | Check release notes/exact version; update contract tests and queries. | Never guess metric names from version numbers alone. |
| Exporter changed formatting rules | Update queries to match actual series names; verify units, types, labels. | Do not rename logical meters in code if base meters are unchanged. |
| Meter disabled by config/conditional bean | Restore dependency/config/flow if required measurement. | Avoid emitting fake zero meters just to populate charts. |
| Metric double-counted via dual instrumentation | Pick a single telemetry owner; remove duplicate instrumentation. | Verify attempt counts vs. business effects. |
| New tag causes high cardinality | Block/fix at source; move IDs into logs/traces. | Estimate series growth and storage cost. |
| Rolling upgrade with two active versions | Compatible queries with explicit series selection; monitor entire canary. | Never sum both if both measure the same action. |
| Compatibility cannot be maintained | Declare breaking change, version the contract, plan migration. | Add missing-data alerts and clear rollback steps. |

Do not abuse `MeterFilter` to paper over every change. A filter can rename meters/tags in `MeterRegistry` or deny meters, yet it cannot fix broken semantics; an `attempts` metric cannot become `business.committed` merely through a rename. If dual-emitting two metric formats during migration, strictly manage emitters to avoid duplicate instrumentation and cardinality explosions.

## 12. Comprehensive Capstone Exercise

You are responsible for upgrading a Spring Modulith application containing `orders` and `inventory` modules. Deliver an evidence package allowing reviewers to confirm telemetry stays operational after the upgrade.

### Part A — Recording Baseline and Contract

Build a table recording exact Spring Boot/Spring Modulith/Micrometer/exporter versions. Lock the critical meter list, types, units, tag keys, valid tag value sets, measurement intent, and active dashboard/alert names. Exercise success, failure, and retry paths and capture snapshots from Actuator/Prometheus.

### Part B — Upgrading and Diffing

Run the candidate under the exact same scenario. Use the classification table in section 6 to explain every difference: framework instrumentation, app rename, naming convention, exporter, configuration, or tag value change. Run `InventoryMetricContractTest` and inspect live `/actuator/metrics`. Never blame the framework for a "missing" metric before confirming traffic and registry state.

### Part C — Migrating Dashboards, Alerts, and Docs

Update PromQL queries to verified series names, confirm values/units, simulate alert thresholds, and test a canary scenario. Update metric contract documentation with owners and record changes in the changelog. If migration cannot complete yet, plan compatibility shims or rollback.

### Part D — Verifying Events and Tracing

Send an `OrderPlaced` sharing `eventId`/`orderId` across multiple attempts; demonstrate `attempts=3` while only one reservation exists in the database. Correlate the correlation ID across logs and traces during async execution and replay. Run `ApplicationModules.verify()` and check the module graph, without treating them as substitutes for runtime metrics verification.

**Deliverables:** version/dependency table, metric contract inventory, normalized baseline/candidate snapshots, explained diffs, contract tests, retry test results, updated PromQL/dashboards/alerts, and a compatibility/rollback sign-off record.

### Self-Check Questions

1. Why can `shop.module.event.attempts` in Actuator and `shop_module_event_attempts_total` in Prometheus represent the exact same meter?
2. If a metric name stays identical while `consumer.module` changes to `listener.module`, how are dashboards affected?
3. Why must you check tag **values** as well as tag **keys** after an upgrade?
4. How do you distinguish a deleted meter from a meter not yet created because its listener has not run?
5. Can an event-attempt counter serve as the sole count of successful business completions? Why or why not?
6. Why can `ApplicationModules.verify()` never detect a broken Prometheus query?
7. Which queries break when a Timer changes units or toggles histograms?
8. Why should `correlationId` or `orderId` never be attached as metric tags?
9. When dual-emitting old and new meters, when will summing the two series double-count?
10. Why must failure scenarios run to verify the `termination="threw"` tag value?
11. When Actuator shows a meter yet the backend lacks series, which layers must you investigate?
12. If only the exporter changed while the logical meter did not, should you edit application code or queries/dashboards first?

**Passing criteria:** each upgrade carries **clear evidence of names, types, units, tags, and semantics** for critical measurements. Dashboards and alerts continue working on real series; event retries do not distort business counts; and module graphs and traces are verified at their respective layers. This enables Spring Modulith to support both **modular architecture verification** and **reliable operational observability** as the application evolves across versions.
