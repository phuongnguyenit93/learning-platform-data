# Name, Description, Base Unit, and Meter Type

Micrometer provides a unified API for Java applications to record operational metrics, from processing counts and queue states to response times and data sizes. In the Meter Identification chapter, the focus is on describing each measurement with a clear identifier so operators understand what it measures, the monitoring system distinguishes it from other measurements, and the backend interprets values in the right unit.

A Meter in Micrometer has a Meter.Id. This identifier contains the name, tags, meter type, description, and base unit. The four pieces of information—name, description, base unit, and type—answer different questions: what the measurement is called, what it means, what unit the value is expressed in, and what measurement semantics it follows. Tags add classification dimensions to the measurement. Designing these fields consistently makes metrics easy to find, read, aggregate, and operate safely.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module teaches how to use Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrate Spring Boot, export metrics to monitoring systems, control cardinality, test instrumentation, and interpret operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of Meter.Id in identifying a meter.
- Name meters according to stable, easy-to-look-up conventions.
- Write descriptions that accurately describe the meaning of a measurement.
- Distinguish base unit from the unit used by the API when recording data.
- Recognize meter types and understand how type affects how measurements are interpreted.
- Use tags to categorize measurements without creating uncontrolled cardinality.
- Inspect a meter's metadata in the registry and understand the difference between the logical name and the name transformed by the exporter.

## 1. Meter and Meter.Id

Meter is the abstraction representing a measurement in Micrometer. A meter typically provides one or more measurements, such as a count value, total duration, current value, or observed distribution.

Every meter has a Meter.Id. You can think of Meter.Id as the metadata set describing a meter in the registry:

| Field | Question Answered | Meaning |
| --- | --- | --- |
| Name | What is the measurement called? | Stable logical name of the metric |
| Tags | Which classification dimensions does the measurement belong to? | Key-value pairs used to distinguish data groups |
| Type | What semantics does the measurement have? | Counter, Gauge, Timer, DistributionSummary, and other types |
| Description | What does the measurement mean? | Concise description of the measurement's purpose and content |
| Base unit | What base unit is the value expressed in? | Unit metadata, such as bytes or orders |

The name and tags form the identification part that the application must design stably. Description and base unit help humans and backends understand the data. Type indicates how the measurement should be interpreted. You should not use one field to replace the responsibility of another: putting the unit in the description does not replace base unit; putting the environment name in the name does not replace a tag; and putting the word `timer` in the name does not turn a Gauge into a Timer.

For example, the meter `checkout.completed` with tag `channel=web` represents the number of completed checkouts on the web channel. The same name with tag `channel=mobile` represents a different data series. The description might be "Number of completed checkouts", the base unit might be "orders", and the type is COUNTER.

## 2. Naming Meters

The meter name is the primary label for searching and querying metrics. A name should describe the object or activity being measured, follow a consistent structure across components, and remain stable across application versions.

A common Micrometer convention is to use lowercase names with segments separated by dots. For example:

- `checkout.completed`: number of completed checkouts.
- `checkout.payment`: payment processing time if the meter is created as a Timer.
- `http.server.requests`: server-side HTTP request activity.
- `queue.depth`: current depth of a queue.
- `http.request.payload`: size of the request payload.

The name should answer "what activity or quantity is being measured?". Dimensions such as HTTP method, status, route, channel, or region should generally be represented as tags when they have a finite value set and are useful for querying.

### Practical Naming Rules

**Use one convention throughout.** If one module uses `checkout.completed`, another module should not invent variants like `completed_checkout_count` for the same meaning without a clear compatibility reason.

**Use names that describe business concepts or resources.** A name like `queue.depth` clearly states the measured quantity. Names like `value1` or `metric.temp` do not provide sufficient context for operators.

**Keep names stable.** Do not include order IDs, user IDs, request IDs, timestamps, dynamic URLs, or input data in the name. Values that change per event create many different meters and make querying difficult.

**Do not encode classification dimensions into the name if they belong in tags.** For example, instead of creating `http.requests.get`, `http.requests.post`, and `http.requests.delete`, consider using a single meter `http.requests` with tag `method=GET|POST|DELETE`. This makes it easier to compare groups under the same metric.

**Choose an appropriate level of granularity.** A name that is too broad merges unrelated measurements under one concept; a name that is too specific is hard to reuse and fragments the metrics system.

For example, a consistently structured set of names:

| Quantity | Meter Name | Example Tag |
| --- | --- | --- |
| Completed checkouts | `checkout.completed` | `channel=web` |
| Payment processing time | `checkout.payment` | `provider=card` |
| Queue depth | `queue.depth` | `queue=invoice` |
| Payload size | `http.request.payload` | `route=/orders/{id}` |
| Failed requests | `http.server.errors` | `status=5xx` |

The name in Micrometer is a logical name. The registry or exporter can apply a NamingConvention to transform separators, characters, and suffixes according to the backend's requirements. For example, the backend may display names using underscores or append unit and statistic type suffixes. Therefore, when matching a dashboard against Java code, you need to understand both the logical name in the application and the conversion rules of the registry in use.

## 3. Description: Describing Measurement Meaning

The description is a short text explaining what the metric measures. It helps dashboard readers, alert authors, and code maintainers understand a meter's purpose without tracing through all the code.

A good description should:

- Describe the quantity being measured and its scope.
- Clarify whether it is a count, current value, duration, or size.
- Use terminology consistent with the business domain.
- Be concise and free of per-request varying data.
- Remain consistent across instances of the same service.

Examples:

| Good Description | Poor Description | Issue |
| --- | --- | --- |
| Number of completed checkouts | Checkout | Unclear whether it is a count, time, or state |
| Payment processing time | Time | Missing the object being measured |
| Current number of items in the invoice queue | Queue metric | Unclear quantity and scope |
| Request payload size in bytes | Payload | Missing meaning and unit |

Description is not a tag. Do not include `userId`, `orderId`, full paths, or request values in the description. A meter is normally registered once and its metadata is shared across subsequent measurements; the description must describe the metric, not a single event.

### Declaring Description with a Builder

Most meter builders support declaring a description:

```java
Counter completed = Counter.builder("checkout.completed")
        .description("Number of completed checkouts")
        .tag("channel", "web")
        .register(registry);
```

Declaring the description right where the meter is defined keeps metadata next to the name and tags, reducing the risk of different components describing the same metric inconsistently.

## 4. Base Unit: The Measurement's Base Unit

Base unit describes the unit that the measured value represents. A clear unit helps dashboards, queries, alerts, and backends understand what quantity the numbers refer to.

Some common units:

| Quantity | Common Base Unit | Example |
| --- | --- | --- |
| Data size or capacity | `bytes` | Payload size |
| Duration | `seconds` | Processing time |
| Business event count | `orders`, `requests`, or appropriate counting unit | Completed orders |
| Ratio | `ratio` or system ratio convention | Cache hit ratio |
| Item count | Appropriate counting unit such as `tasks` | Queue depth |

Base unit is metadata describing the value. It does not automatically fix incorrect data recorded by the application. If the application records bytes while declaring the unit as kilobytes, the measurement will be misinterpreted. The recorded value and unit metadata must agree.

### Declaring Base Unit

For builders that support base unit, declare the unit alongside the name and description:

```java
Counter completed = Counter.builder("checkout.completed")
        .description("Number of completed checkouts")
        .baseUnit("orders")
        .register(registry);

DistributionSummary payloadSize =
        DistributionSummary.builder("http.request.payload")
                .description("Request payload size")
                .baseUnit("bytes")
                .register(registry);
```

In this example, Counter counts completed orders and DistributionSummary records size values in bytes. When recording data, you must pass values in the agreed-upon unit:

```java
completed.increment();
payloadSize.record(payload.length);
```

Do not convert `payload.length` to kilobytes when recording while still declaring the base unit as bytes. If you need to represent another unit, convert the data explicitly and update the metadata accordingly.

### Time Units for Timer

Timer has its own semantics for duration. The application can record a Duration or a value paired with a TimeUnit; Micrometer converts the time to the unit appropriate for the registry when exporting metrics. For example:

```java
Timer paymentTimer = Timer.builder("checkout.payment")
        .description("Payment processing time")
        .register(registry);

paymentTimer.record(Duration.ofMillis(120));
```

When reading total time from a Timer, specify the desired TimeUnit explicitly:

```java
double totalSeconds = paymentTimer.totalTime(TimeUnit.SECONDS);
```

Do not add a manual tag `unit=ms` to a Timer just to express the unit. Timer already carries time semantics and unit-conversion APIs. The backend can normalize or append unit suffixes according to its naming convention.

## 5. Type: Meter Type and Measurement Semantics

Type specifies the semantics under which a meter operates. This is important because the same number can mean different things depending on how it is collected.

Common types in Micrometer:

| Type | Meaning | Typical Measurements | Example |
| --- | --- | --- | --- |
| COUNTER | Cumulative counter, monotonically increasing | Count value | Completed checkouts |
| GAUGE | Value at observation time, can go up or down | Current value | Pending tasks |
| TIMER | Measures duration of executions | Count, total time, and distribution statistics if configured | Payment processing latency |
| DISTRIBUTION_SUMMARY | Measures distribution of non-time numeric values | Count, total amount, and distribution statistics if configured | Payload size |
| LONG_TASK_TIMER | Tracks currently running tasks and their durations | Active task count and active running duration | Long import job |
| OTHER | Custom meter type or not in standard groups above | Implementation-dependent | Custom meter |

Type is determined by the kind of meter created. You cannot turn a Counter into a Gauge simply by changing its name or description. For example, `queue.depth` must be a Gauge if it represents the current number of items and can decrease when consumers remove items from the queue.

### Counter

Counter is used to count cumulative events. Its value increases when an event occurs:

```java
Counter.builder("checkout.completed")
        .description("Number of completed checkouts")
        .baseUnit("orders")
        .register(registry)
        .increment();
```

Counter is suitable for completion counts, retry counts, or error counts that have occurred. Do not use a Counter to represent open connections because connection counts can go both up and down.

### Gauge

Gauge observes a current value:

```java
Gauge.builder("queue.depth", queue, Queue::size)
        .description("Current number of items in the queue")
        .register(registry);
```

Gauge reads state at collection time. The observed object must have an appropriate lifecycle and remain referenced. If the object is reclaimed by the garbage collector, the Gauge may no longer yield a useful value. Do not use a Gauge to accumulate events that have occurred.

### Timer

Timer measures the duration and count of recorded operations. In addition to count and total time, Timer can provide max or distribution statistics depending on configuration and backend:

```java
Timer paymentTimer = Timer.builder("checkout.payment")
        .description("Payment processing time")
        .tag("provider", "card")
        .register(registry);

paymentTimer.record(() -> paymentGateway.charge(order));
```

Timer is suitable for request latency, database operations, external service calls, or business processing. You do not need to manually combine a Counter and a Gauge to simulate a standard duration measurement.

### DistributionSummary

DistributionSummary measures the distribution of non-time numeric values:

```java
DistributionSummary payloadSize =
        DistributionSummary.builder("http.request.payload")
                .description("Request payload size")
                .baseUnit("bytes")
                .register(registry);

payloadSize.record(payload.length);
```

It is suitable for payload size, number of records in a batch, or amount of data processed per invocation. If the value is time, use a Timer to preserve duration semantics.

### LongTaskTimer

LongTaskTimer tracks tasks that may run for a long time and are still active. It is useful when you need to observe the duration of unfinished tasks, such as data imports or report generation. Regular Timer focuses on recording a single execution after the operation finishes; LongTaskTimer also provides visibility into tasks currently in progress.

## 6. Tags Add Identifying Dimensions

A tag is a key-value pair attached to Meter.Id. A meter can have multiple tags to classify measurements along stable dimensions.

For example:

```java
Counter.builder("checkout.completed")
        .description("Number of completed checkouts")
        .tag("channel", "web")
        .tag("region", "north")
        .register(registry);
```

In this example, the name indicates that completed checkouts are being counted; the channel and region tags enable analysis by channel and region. If a tag value changes, the registry treats it as a different meter within the same metric family.

Tags should have a finite value set, be easy to understand, and be useful for queries. Values such as `method=GET`, `status=2xx`, and `channel=web` typically have manageable cardinality. Values such as emails, user IDs, order IDs, session IDs, request IDs, or URLs containing resource IDs are usually unsuitable because each new value can create an additional time series.

Do not put classification dimensions into the name when they can be represented by bounded tags. At the same time, do not create tags merely because data is available; each tag increases the number of meter combinations and the cost of storage and querying.

## 7. Complete Example and Inspecting Meter.Id

The following snippet registers a Counter with name, description, base unit, and tag, then reads metadata from Meter.Id:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {

    private final Counter completed;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .baseUnit("orders")
                .tag("channel", "web")
                .register(registry);
    }

    public void checkoutCompleted() {
        completed.increment();
    }

    public Meter.Id meterId() {
        return completed.getId();
    }
}
```

You can read individual fields of Meter.Id to log for diagnostics:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Tag;

Meter.Id id = completed.getId();

String name = id.getName();
String description = id.getDescription();
String baseUnit = id.getBaseUnit();
Meter.Type type = id.getType();
Iterable<Tag> tags = id.getTags();
```

These fields help confirm that the meter was created with the expected metadata. In a real application, there is no need to read Meter.Id on every request. Check metadata in tests, at startup, or in appropriate diagnostic tooling.

### Testing Metadata with SimpleMeterRegistry

SimpleMeterRegistry is suitable for testing meter identity and values without connecting to an external backend:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterIdentityTest {

    @Test
    void registersCounterWithExpectedIdentity() {
        var registry = new SimpleMeterRegistry();

        Counter completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .baseUnit("orders")
                .tag("channel", "web")
                .register(registry);

        Meter.Id id = completed.getId();

        assertThat(id.getName()).isEqualTo("checkout.completed");
        assertThat(id.getDescription())
                .isEqualTo("Number of completed checkouts");
        assertThat(id.getBaseUnit()).isEqualTo("orders");
        assertThat(id.getType()).isEqualTo(Meter.Type.COUNTER);
        assertThat(id.getTags())
                .contains(io.micrometer.core.instrument.Tag.of("channel", "web"));

        completed.increment();
        assertThat(completed.count()).isEqualTo(1.0);
    }
}
```

The test verifies the name, description, base unit, type, tag, and counting behavior. Similar tests can be written for Gauge, Timer, and DistributionSummary to ensure the meter type matches the quantity being observed.

## 8. Metadata and Metrics Export Backends

Meter.Id describes the meter at the Micrometer API layer. When metrics are exported, the registry or exporter can transform the name, unit, tags, and measurement representation to fit the backend.

For example, a Timer may be represented by the backend as count and sum fields, or histogram buckets if histograms are configured. The Timer's logical name in Java code may be converted to a name following Prometheus conventions. Some backends normalize dots, replace characters, or append unit suffixes.

Therefore:

- Keep names and metadata in Java code aligned with the application's shared convention.
- Use units that match the actual recorded data.
- Check the NamingConvention rules of the specific registry.
- Inspect the actual data at the endpoint or backend when verifying export behavior.
- Do not assume every Meter is always stored by the backend as a single data field; some types produce multiple measurements.

Testing with SimpleMeterRegistry verifies instrumentation and Meter.Id on the application side. It does not prove that the exporter sent data properly, that the endpoint is exposed, or that the backend received and stored the metrics. Those aspects require integration tests appropriate for the deployed registry and monitoring system.

## 9. Common Identification Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using generic names like `value` or `metric1` | Hard to find and understand metrics | Name according to the object or activity being measured |
| Putting dynamic IDs in name or tags | Cardinality grows rapidly | Use route templates and finite tag sets |
| Writing only a vague name in description | Operators do not know what quantity it represents | Clearly describe whether it is a count, state, duration, or size |
| Declaring base unit different from data unit | Dashboards and alerts misinterpret values | Align recorded unit with metadata |
| Using tag `unit=ms` on a Timer | Creates an unnecessary dimension and causes confusion | Use Timer's time APIs and appropriate export unit |
| Putting `timer` in the name and creating a Counter | Name implies wrong semantics | Choose the right meter type from the API |
| Using Counter for state that can decrease | Cannot represent current value | Use Gauge |
| Putting method or status in name despite finite values | Names become fragmented, queries hard to aggregate | Use tags |
| Checking only logical names in code | May not match displayed names in backend | Check NamingConvention and actual exported data |

## 10. Checklist for Designing a Meter

Before registering a meter, ask yourself the following questions:

1. Is the quantity to measure a cumulative event, current state, duration, or value distribution?
2. Does the chosen Type match the semantics of the quantity?
3. Is the Name stable, readable, and consistent with the module's convention?
4. Does the Description clearly state what the meter measures and its scope?
5. Are recorded values in the same unit as the base unit?
6. Do the tags have finite value sets and are they necessary for queries?
7. Could the name-and-tag combination conflict with another meter or be registered with an incompatible type?
8. Have metadata in the registry and actual backend names been verified?

## Conclusion

A well-identified Meter needs a stable name, an understandable description, a base unit matching the data, and a type reflecting the measurement semantics. Tags add analytical dimensions with controlled cardinality. Meter.Id brings this metadata together so the registry can manage the meter and the exporter can transform the data into the backend's format.

When Micrometer instrumentation is designed under a single convention, developers can read the code and understand the measurements, and operators can locate metrics, build dashboards, and set up alerts without guessing units or semantics.
