# Evaluating Custom Meter Exportability in Target Systems

Successfully registering a meter in `MeterRegistry` only confirms that Micrometer has accepted the measurement. It does not guarantee that the target registry can translate that measurement into data the monitoring system understands. Each registry has its own rules for metric types, names, units, tags, aggregation behavior, and export protocols.

Micrometer provides the `Meter.builder(...)` API to create a custom meter from one or more `Measurement` instances. Each registry implements the `newMeter(...)` extension point to construct a meter object suited to itself. When exporting data, the registry must map those measurements onto the backend's model. Therefore, you must verify custom meters against the exact registry and version deployed by your application.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, evaluating exportability helps determine when to use a custom meter, when to represent data with standard counter/gauge/timer/summary primitives, and when a separate registry adapter is needed. The goal is to ensure data arriving at the target system preserves its semantics and remains queryable.

## 1. Distinguishing custom meters from custom registries

The two concepts sound similar yet solve two different problems:

| Concept | Role | When needed |
| --- | --- | --- |
| Custom meter | Defines a specialized measurement or set of measurements inside Micrometer | When the measurement model does not fit cleanly into an existing meter primitive |
| Custom registry | Builds an adapter connecting Micrometer to a monitoring system without a suitable registry | When the target backend is not yet supported by Micrometer or requires a custom export protocol |

A custom meter does not create connectivity to a new backend by itself. It only supplies data through the Micrometer API. The target registry still has to know how to read and export that kind of data.

If the backend already has an official registry, inspect that registry first. Micrometer documentation recommends preferring existing implementations; build a custom registry only when no suitable adapter exists. When a registry must be written, you can extend `MeterRegistry`, `PushMeterRegistry`, or `StepMeterRegistry` depending on the collection and export model.

## 2. What components make up a custom meter?

A `Meter` is an object with a name and dimensions (tags), providing one or more `Measurement`s. Each measurement consists of:

- A function that retrieves the value when read.
- A `Statistic` describing the meaning of the value, such as `VALUE`, `COUNT`, `TOTAL`, `MAX`, or `TOTAL_TIME`.

`Meter.Type` describes the metric family the custom meter intends to represent, such as `GAUGE`, `COUNTER`, `TIMER`, `DISTRIBUTION_SUMMARY`, or `OTHER`. Type helps the registry and naming convention understand how to categorize the meter. `Statistic` describes the meaning of each individual measurement inside the meter.

| Component | Question to answer | Example |
| --- | --- | --- |
| Name | What quantity or state is being measured? | `worker.snapshot` |
| Tags | Along which dimensions can it be sliced? | `pool=default`, `region=ap-southeast` |
| `Meter.Type` | Which family does the meter belong to? | `GAUGE` |
| `Measurement` | What value is retrieved when read? | Number of active workers |
| `Statistic` | What does that value mean? | `VALUE` is an instantaneous value |
| `baseUnit` | In what unit is the value expressed? | `tasks` |

A meter should return a stable number of measurements in the same order throughout its lifecycle. The value of each measurement can change with application state. Reading functions should be fast, non-blocking, free of I/O, and never throw exceptions during scraping.

## 3. Creating a custom meter with Meter.builder

The following example creates a gauge-like meter to observe the number of active workers. State is stored in an `AtomicLong`; the measurement reads the current value whenever the registry samples it:

```java
import java.util.Collections;
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Measurement;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Statistic;

public class WorkerSnapshotMetrics {
    private final AtomicLong activeWorkers = new AtomicLong();

    public WorkerSnapshotMetrics(MeterRegistry registry) {
        Measurement active = new Measurement(
                () -> (double) activeWorkers.get(),
                Statistic.VALUE);

        Meter.builder(
                        "worker.snapshot",
                        Meter.Type.GAUGE,
                        Collections.singletonList(active))
                .description("Current number of active workers")
                .baseUnit("tasks")
                .tag("pool", "default")
                .register(registry);
    }

    public void setActiveWorkers(long count) {
        activeWorkers.set(count);
    }
}
```

When the worker count changes, the component simply updates the state:

```java
workerSnapshotMetrics.setActiveWorkers(4);
```

The registry reads the measurement during data collection. `Meter.builder` takes a name, type, and list of measurements, then adds description, base unit, tags, and registers it with the registry.

The example above uses a single measurement, so semantically it could be expressed more simply using `Gauge.builder(...)`. A custom meter is more useful when you need a meter with a specialized measurement structure or need to describe a meter kind not directly represented by existing primitive APIs. Prefer standard meters whenever they already satisfy the requirement accurately.

## 4. Choosing Type and Statistic with accurate semantics

The target registry may rely on `Meter.Type` and `Statistic` to decide how to map data. Choosing the wrong type or statistic can cause the metric to be exported in an unsuitable form or rejected by the backend.

| Type | Common Statistics | Meaning |
| --- | --- | --- |
| `GAUGE` | `VALUE` | Instantaneous value that can go up or down |
| `COUNTER` | `COUNT` | Cumulative value or count rate per registry conventions |
| `TIMER` | `COUNT`, `TOTAL_TIME`, `MAX` | Execution count and duration |
| `DISTRIBUTION_SUMMARY` | `COUNT`, `TOTAL`, `MAX` | Sample count and distribution of numeric quantities |
| `OTHER` | Depends on custom model | Measurements not belonging to a specific standard family |

Registries do not necessarily handle every type/statistic combination identically. The table above suggests semantics, not a guarantee that every backend supports all combinations. Consult the registry documentation and inspect actual output.

If the data is actually a monotonically increasing event count, `Counter` or `FunctionCounter` is usually more compatible than a custom meter. If the data is current state, use `Gauge`. If it is duration, use `Timer`. A custom meter should not imitate a primitive merely to avoid using the standard API.

## 5. The target registry determines export behavior

Micrometer standardizes the recording API, but monitoring systems differ in data models and protocols:

| Aspect | Questions to check |
| --- | --- |
| Dimensionality | Does the backend keep tags as labels/dimensions or flatten tags into metric names? |
| Metric type | Does the backend support gauge, counter, histogram, summary, or only a subset? |
| Statistic | Can the backend represent each measurement such as `VALUE`, `COUNT`, `TOTAL`? |
| Unit | Are units preserved, converted, or reflected in the metric name? |
| Rate aggregation | Does the backend expect cumulative values or per-interval rates? |
| Publishing | Does the backend scrape the application actively or does the application push periodically? |
| Naming | How are names, separators, suffixes, and tag keys normalized? |

For example, Prometheus uses a dimensional, pull-based model: it scrapes each instance, preserves labels, and typically receives cumulative counters to compute `rate()` at query time. Some hierarchical systems like Graphite or JMX represent tag dimensions by flattening them into the name. Some push registries publish periodically and may normalize counts into rates before sending.

Consequently, a custom meter might work in one registry yet not preserve its shape when switching to another registry. Both successful registration and the exported output must be verified.

## 6. Evaluating with the Prometheus registry

The Prometheus registry implements `newMeter(...)` for custom meters and forwards measurements to the Prometheus collector. This indicates that custom meters have an export path in this implementation; the application must still verify the actual metric type, name, labels, and values in the output.

For a Spring Boot application with Actuator and the Prometheus registry, expose the endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

After starting the application and updating worker state, read the endpoint:

```bash
curl http://localhost:8080/actuator/prometheus
```

For the `worker.snapshot` example, expected Prometheus output looks similar to:

```text
# HELP worker_snapshot Current number of active workers
# TYPE worker_snapshot gauge
worker_snapshot{pool="default"} 4.0
```

Exact names and unit rendering depend on the naming convention, registry version, and Prometheus client in use. The output snippet above illustrates the expected meaning; use the actual output as the basis for dashboards and queries.

In code, the custom meter is registered into the `MeterRegistry` injected by Spring. For the endpoint to work, the runtime must have the proper Prometheus registry adapter and Actuator exposure configured. Registering a custom meter only on `SimpleMeterRegistry` will not create a Prometheus endpoint.

## 7. Testing at two levels

Testing with `SimpleMeterRegistry` verifies that the custom meter is created and its measurements return expected values. It does not verify backend exportability.

Example unit test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Collections;
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Measurement;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Statistic;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class WorkerSnapshotMetricsTest {
    @Test
    void exposesCurrentWorkerCountAsMeasurement() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            AtomicLong active = new AtomicLong(3);
            Meter meter = Meter.builder(
                            "worker.snapshot",
                            Meter.Type.GAUGE,
                            Collections.singletonList(new Measurement(
                                    () -> (double) active.get(),
                                    Statistic.VALUE)))
                    .tag("pool", "default")
                    .register(registry);

            assertThat(meter.measure().iterator().next().getValue())
                    .isEqualTo(3.0);

            active.set(5);

            assertThat(meter.measure().iterator().next().getValue())
                    .isEqualTo(5.0);
        }
    }
}
```

This unit test verifies that values are read dynamically from state. It does not verify naming conventions, Prometheus formatting, or backend ingestion.

### Integration tests with the target registry

Create an integration test using the actual registry adapter of the deployment environment. With Prometheus, you can read `scrape()` on `PrometheusMeterRegistry` or call `/actuator/prometheus` in a Spring Boot test. Check at a minimum:

1. The meter appears in the output.
2. The metric name is normalized properly and does not collide with another metric.
3. The type is published accurately for the chosen semantics.
4. Tag keys/values are preserved or transformed according to expected conventions.
5. Values change when the underlying state changes.
6. Description and base unit are rendered properly if supported by the backend.
7. No warnings or registration failure callbacks appear in the logs.

Once the output is right, verify that the real backend has scraped or received the data. An endpoint returning the new metric only proves the application exported it; it does not yet prove the backend stored and can query the series.

## 8. Detecting registration errors and name collisions

Micrometer identifies meters by the combination of name and tags. If the same ID is registered multiple times, the first registration is kept; subsequent attempts do not create an independent meter. Therefore, do not use the same name and tags for two custom meters with different measurement structures or types.

Some backends enforce even stricter rules. Prometheus requires meters sharing a metric name to have the same type. If two meters of different types normalize to the same Prometheus name, registration can fail or be ignored with an error message. Different canonical names can also collide after a naming convention transforms them into the same exported name.

During evaluation:

- Choose semantically clear names and inspect names after normalization.
- Use the same `Meter.Type` for meters in the same metric family.
- Check tag keys/values, especially when the backend flattens tags into names.
- Register meters after registry and filter configuration is complete.
- Monitor `onMeterRegistrationFailed` or registry logs if the adapter provides error notifications.

Do not embed dynamic values into metric names. Use tags with finite value sets and control cardinality just as with standard meters.

## 9. Evaluating cardinality and export cost

Every combination of name and tags can create a separate data series. A custom meter with multiple measurements can also generate multiple series for the same meter ID, depending on how the registry maps them. Estimate the resulting series count before going to production.

Do not use nearly unique values as tags, such as:

- User IDs, order IDs, or request IDs.
- Exception messages, full URLs, or user-supplied input strings.
- Timestamps or random values.

Use only dimensions with finite value sets such as `pool`, `region`, `operation`, or `outcome`. If a custom meter emits multiple measurements, limit the number of measurements and keep their order stable. Each reading function should be lightweight, avoiding database queries or network calls while the backend scrapes.

## 10. When should a custom meter be converted to standard meters?

If a custom meter only provides a single instantaneous value, using `Gauge` is usually more compatible and easier to understand. If it represents cumulative event counts, use `Counter` or `FunctionCounter`. If it has count and total duration, use `Timer` or `FunctionTimer`. If it tracks numeric distributions, use `DistributionSummary`.

Switching to standard meters brings these benefits:

- The registry can apply well-tested export rules.
- Backends understand types and statistics following common conventions.
- Dashboards, alerts, and queries are easy to reuse.
- Behavior when switching registries is usually more predictable.

Keep a custom meter when the measurement model genuinely requires multiple measurements or specialized semantics that primitives cannot represent cleanly. Document each measurement, unit, statistic, and backend mapping.

## 11. When do you need to build your own registry adapter?

If the target system does not yet have a registry in Micrometer, a custom meter will not solve the connectivity part. In that case, you can build an adapter by extending a suitable base registry class:

| Base class | Suitable model |
| --- | --- |
| `MeterRegistry` | Registry that manages how data is collected and exported itself |
| `PushMeterRegistry` | Backend receives data pushed periodically |
| `StepMeterRegistry` | Backend receives measurements over fixed step intervals |

A custom registry must implement how standard and custom meters are created, define the base time unit, naming convention, histogram expiry, rate aggregation rules, connection configuration, retries, timeouts, and publisher lifecycle. You must test each meter type and the export protocol's failure modes.

Before starting, check whether the backend has a standard API or protocol that Micrometer already supports. If a custom adapter serves only a single application, weigh maintenance cost, version compatibility, and reusability before implementing it.

## 12. Exportability evaluation workflow

When introducing a custom meter to a target system, follow this sequence:

1. Determine whether the measurement can be expressed with `Counter`, `Gauge`, `Timer`, `DistributionSummary`, or another standard meter.
2. If a custom meter is needed, clearly define `Meter.Type`, the `Measurement` list, `Statistic`, base unit, and tags.
3. Register the custom meter using `Meter.builder(...)` against the `MeterRegistry` abstraction.
4. Use `SimpleMeterRegistry` to verify ID and measurement values in unit tests.
5. Use the backend's actual registry adapter to verify export in integration tests.
6. Inspect the actual name, type, unit, tags, series count, and values in the exposition or payload.
7. Confirm the backend has received, stored, and can query the metric.
8. If the registry does not support the required structure, fall back to standard meters or build a tested custom adapter.
9. Document the mapping between the canonical Micrometer name and the name/type published on the backend.

## References

- [Micrometer: Meter API and Meter Types](https://docs.micrometer.io/micrometer/reference/concepts/meters.html)
- [Micrometer: Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer: Supported Monitoring Systems](https://docs.micrometer.io/micrometer/reference/concepts/implementations.html)
- [Micrometer: Custom Meter Registry](https://docs.micrometer.io/micrometer/reference/guides/custom-meter-registry.html)
- [Micrometer: Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Meter Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Meter.html)
