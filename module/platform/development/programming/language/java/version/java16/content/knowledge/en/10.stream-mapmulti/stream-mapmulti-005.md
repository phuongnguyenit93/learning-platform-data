# mapMulti When Emitted Elements Are Few and Generation Logic Is Imperative

`Stream.mapMulti` is well suited when each source element only needs to emit a small number of results—zero, one, or a few elements—and generating the results is naturally expressed with loops or conditional branches. Instead of creating a nested Stream for each element like `flatMap`, the mapper receives a Consumer and calls `accept` to send each value downstream.

This is the usage guidance described in the Stream API since Java 16 and still applies in modern Java. A "small number" is not a fixed threshold; what matters is that the number of results per element is reasonably bounded and does not grow into a very large or unbounded data stream.

## 1. Two Scenarios Where mapMulti Shines

The Javadoc for `mapMulti` highlights two suitable scenarios:

- Each source element is replaced with a small number of result elements, possibly zero. This avoids having to create a nested Stream object for each element as is typically done with `flatMap`.
- The result-generation logic is easier to express imperatively, such as with loops and multiple conditional branches, than by constructing a function that returns a Stream.

For example, a sensor record might produce at most two alerts: a high-temperature alert and a high-pressure alert. If both metrics are normal, the record produces no alerts. If one metric exceeds its threshold, it produces one alert; if both exceed their thresholds, it produces two alerts.

This pattern has both a small number of results and conditional emission logic. It is a natural fit for `mapMulti`.

## 2. Understanding "Small Number" in Business Terms

There is no universal number like two, five, or ten elements to decide whether to use `mapMulti`. Consider the bounds of the data and the business rules:

- Each element typically produces zero or a few results.
- The number of results has a clear bound based on the input structure or processing rules.
- The mapper can emit each value directly without building a complex nested pipeline.
- Readers can understand the emission count by looking at a short loop or a few conditional branches.

For example, a product having at most two alternative display names is a case with a clear bound. An element representing a data page that could contain hundreds of thousands of child records is no longer a "small number" case under this design intent.

What counts as small in practice also depends on the application. A few elements might be small for a metadata pipeline, yet already too large for an operation invoked millions of times. Consider both the number of results per element and the total data volume.

## 3. Example: Emitting Zero, One, or Two Alerts

Each measurement has a temperature and a pressure. We emit alerts corresponding to metrics that exceed their thresholds:

```java
import java.util.List;

record Measurement(
    String sensorId,
    double temperature,
    double pressure
) {}

List<Measurement> measurements = List.of(
    new Measurement("S-01", 24.5, 1.0),
    new Measurement("S-02", 82.0, 1.1),
    new Measurement("S-03", 35.0, 2.4),
    new Measurement("S-04", 95.0, 2.8)
);

List<String> alerts = measurements.stream()
    .<String>mapMulti((measurement, emit) -> {
        if (measurement.temperature() > 80.0) {
            emit.accept(
                measurement.sensorId() + ": high temperature"
            );
        }

        if (measurement.pressure() > 2.0) {
            emit.accept(
                measurement.sensorId() + ": high pressure"
            );
        }
    })
    .toList();
```

Result:

```text
[
  S-02: high temperature,
  S-03: high pressure,
  S-04: high temperature,
  S-04: high pressure
]
```

Each measurement emits at most two alerts. Both conditions are checked independently, so one measurement can emit two results. Normal measurements do not call `emit.accept` and contribute no output elements.

This is short imperative logic: read a record, check conditions, and emit values when needed. Creating a nested Stream for each measurement brings no clear benefit.

## 4. Example: Iterating Over a Small Set of Child Values

A configuration record may contain a small number of aliases to publish. We want to emit the valid aliases:

```java
import java.util.List;

record ServiceConfig(String serviceName, List<String> aliases) {}

List<ServiceConfig> configs = List.of(
    new ServiceConfig("billing", List.of("payment", "invoice")),
    new ServiceConfig("search", List.of("lookup")),
    new ServiceConfig("catalog", List.of())
);

List<String> publicNames = configs.stream()
    .<String>mapMulti((config, emit) -> {
        emit.accept(config.serviceName());

        for (String alias : config.aliases()) {
            if (alias != null && !alias.isBlank()) {
                emit.accept(alias.trim());
            }
        }
    })
    .toList();
```

Result:

```text
[billing, payment, invoice, search, lookup, catalog]
```

Each configuration emits the service name and a small number of aliases. The loop expresses the data emission rule directly; there is no need to turn the alias list into a Stream just to flatten it.

In this example, the number of aliases should be small and bounded by configuration rules. If the alias list could be very large or loaded from an unbounded data source, consider an approach better suited to that data volume.

## 5. Example: Multi-Branch Emission Logic

An element can produce different messages depending on its status. At most one or two messages may be emitted per job:

```java
import java.util.List;

record JobResult(
    String jobId,
    boolean succeeded,
    boolean retried
) {}

List<JobResult> jobResults = List.of(
    new JobResult("J-01", true, false),
    new JobResult("J-02", true, true),
    new JobResult("J-03", false, true),
    new JobResult("J-04", false, false)
);

List<String> summaries = jobResults.stream()
    .<String>mapMulti((job, emit) -> {
        if (job.succeeded()) {
            emit.accept(job.jobId() + ": completed");

            if (job.retried()) {
                emit.accept(job.jobId() + ": completed after retry");
            }

            return;
        }

        emit.accept(job.jobId() + ": failed");

        if (job.retried()) {
            emit.accept(job.jobId() + ": retry exhausted");
        }
    })
    .toList();
```

Each business branch emits a small number of messages. `return` ends the mapper invocation for the current job after emitting the necessary messages. It does not stop the entire Stream.

When logic involves multiple branches and each branch emits a few values, this style is usually clearer than creating multiple nested Streams and concatenating them.

## 6. Comparing with flatMap on the Same Data

Using the same service configuration example, we can write it with `flatMap`:

```java
import java.util.stream.Stream;

List<String> publicNames = configs.stream()
    .flatMap(config -> Stream.concat(
        Stream.of(config.serviceName()),
        config.aliases().stream()
            .filter(alias -> alias != null && !alias.isBlank())
            .map(String::trim)
    ))
    .toList();
```

Or using `mapMulti`:

```java
List<String> publicNames = configs.stream()
    .<String>mapMulti((config, emit) -> {
        emit.accept(config.serviceName());

        for (String alias : config.aliases()) {
            if (alias != null && !alias.isBlank()) {
                emit.accept(alias.trim());
            }
        }
    })
    .toList();
```

Both flatten the service name and aliases into a single Stream. For logic that iterates over a small list and emits values, `mapMulti` expresses it more directly: the mapper emits each result via the Consumer without needing to create an intermediate list and call `stream()` on it.

However, if the child data is already represented as a Stream and the transformation is naturally written using Stream operations, `flatMap` may be easier to read:

```java
List<String> publicNames = configs.stream()
    .flatMap(config ->
        config.aliases().stream()
            .filter(alias -> alias != null && !alias.isBlank())
            .map(String::trim)
    )
    .toList();
```

Choose the approach that expresses the processing intent most clearly. `mapMulti` is a complementary tool to `flatMap`, not a method meant to replace `flatMap` in every pipeline.

## 7. When the Output Count Is Large or Unbounded

The Javadoc notes that `mapMulti` may not be suitable if the mapper produces a large, or even unbounded, number of elements for each input.

An unsuitable example is when each source element represents a potentially very large integer range, and the mapper emits all numbers in the range:

The example below assumes `end` is not less than `start`:

```java
import java.util.List;
import java.util.stream.Stream;

record LongRange(long start, long end) {}

List<LongRange> ranges = List.of(
    new LongRange(0, 1_000_000_000L)
);

// Do not use mapMulti for a potentially very large range.
Stream<Long> expanded = ranges.stream()
    .<Long>mapMulti((range, emit) -> {
        for (long value = range.start(); ; value++) {
            emit.accept(value);
            if (value == range.end()) {
                break;
            }
        }
    });
```

The loop can run for a very long time and emit a huge amount of data within a single mapper invocation. The Consumer is not a demand/backpressure mechanism where downstream requests one element at a time and pauses the loop at will.

Therefore, do not expect adding `limit(10)` downstream to automatically break out of the loop inside the mapper after ten calls to `accept`. If one element can produce very many results and early termination matters, a nested Stream via `flatMap` is usually more suitable.

If each range can contain many values, consider `flatMap` with a nested Stream representing that range. This keeps the sequence-generation logic in its own Stream source and fits better when data needs to be modeled as a Stream.

```java
import java.util.List;
import java.util.stream.LongStream;

record LongRange(long start, long end) {}

List<LongRange> ranges = List.of(
    new LongRange(1, 1_000_000_000L)
);

LongStream values = ranges.stream()
    .flatMapToLong(range ->
        LongStream.rangeClosed(range.start(), range.end())
    );
```

The example above assumes `end` is not less than `start` and the value range falls within what the application can handle. For very large datasets, do not collect all results into a List; choose a terminal operation or chunked processing suited to your needs.

## 8. Do Not Choose mapMulti Just to Avoid a Nested Stream

A reasonable motivation to consider `mapMulti` is to avoid creating a nested Stream for each element in low fan-out cases. However, do not turn that into a rule that "mapMulti is always faster than flatMap".

Actual performance depends on:

- The number of source elements and the average number of results per element.
- The cost of the mapper logic.
- How child data is constructed.
- The JDK version and the Stream implementation.
- Subsequent operations and the terminal operation.

The API contract allows the Stream implementation to choose an appropriate execution strategy. Therefore, do not rely on assumptions that the Consumer always writes results straight to the terminal operation or that every implementation has no intermediate buffering.

First, choose the method that makes the code readable and matches the data model. When there is a specific performance requirement, measure with benchmarks representative of the real workload on the JDK that the application uses.

## 9. Keep the Mapper Short and Limit Side Effects

`mapMulti` works well with short imperative logic, but the mapper should still focus on deciding and emitting results. If a mapper has many business steps, deeply nested branches, or needs to call external services, extract the processing into a clearly named method.

Example extracting label-generation logic:

```java
import java.util.List;
import java.util.function.Consumer;

record Device(String id, boolean online, boolean maintenance) {}

class DeviceLabels {
    static void emitDeviceLabels(
        Device device,
        Consumer<String> emit
    ) {
        if (!device.online()) {
            emit.accept(device.id() + ": offline");
            return;
        }

        emit.accept(device.id() + ": online");

        if (device.maintenance()) {
            emit.accept(device.id() + ": maintenance");
        }
    }

    public static void main(String[] args) {
        List<Device> devices = List.of(
            new Device("D-01", true, false),
            new Device("D-02", true, true),
            new Device("D-03", false, false)
        );

        List<String> labels = devices.stream()
            .<String>mapMulti((device, emit) ->
                emitDeviceLabels(device, emit)
            )
            .toList();
    }
}
```

The `emitDeviceLabels` method clearly states the label-emitting rules. The lambda in the pipeline simply connects the source element to those rules.

Avoid updating shared mutable collections from the mapper, especially when the Stream runs in parallel. Use the Consumer to emit results and a terminal operation or collector to gather them. Do not store the Consumer to call after the mapper finishes or pass it to an asynchronous task.

## 10. Checklist Before Choosing mapMulti

Before using `mapMulti`, ask yourself:

1. Does each source element produce only zero or a small number of results?
2. Is the number of results reasonably bounded by the data or business rules?
3. Do loops or conditional branches express the logic more clearly than a function returning a Stream?
4. Can the mapper emit results directly without creating an intermediate collection?
5. Does the mapper avoid relying on side effects on shared state?
6. If the number of results could be large or unbounded, have you considered a nested Stream with `flatMap`?

If the answers fit the model of small, imperative result emission, `mapMulti` is worth considering.

## 11. Key Takeaways

- `mapMulti` is especially suitable when each source element emits a small number of results, possibly zero.
- Short loops and multiple conditional branches are imperative logic patterns that fit the mapper well.
- There is no fixed numeric threshold for "small"; consider business bounds and total data volume.
- For large or unbounded result counts, consider `flatMap` and a suitable nested Stream.
- Do not assume `mapMulti` is always faster than `flatMap` or always avoids all intermediate buffering.
- Keep the mapper focused, and do not use the Consumer as an asynchronous mechanism or a shared collection.

When the number of results per element is small and the emission logic is naturally imperative, `mapMulti` expresses one-to-many transformations directly and cleanly in a Stream pipeline.
