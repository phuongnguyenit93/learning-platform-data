# Timing of Adding Labels and Its Impact on Data Created at Start vs. Stop

In Micrometer Observation, the timing of adding a key-value (label) determines which meters can see that label. A single observation can generate multiple kinds of metrics at different milestones: `LongTaskTimer` is created when the observation starts, event counters are updated when events occur, and the regular timer is recorded when the observation stops.

Therefore, two pieces of code that add the exact same tag at different moments can produce different series. A tag present before `start()` can appear on all metrics created afterward. A tag added after `start()` can still appear on the timer recorded at `stop()` and on counters for events emitted after the tag was added, but it cannot be retroactively added to a `LongTaskTimer` already registered at start.

In module `OBSERVABILITY_INSTRUMENTATION_MICROMETER`, understanding this rule is essential when designing `ObservationConvention`, `ObservationFilter`, low-cardinality key-values, and metrics handlers. It helps keep meter tag sets consistent while avoiding wrong expectations about data tracked while a task is still running.

## 1. Why Does Label Timing Matter?

Micrometer Observation stores metadata in `Observation.Context`. Handlers read the context at lifecycle milestones to create metrics or traces. The context can be enriched with key-values before and while an observation runs; however, not every handler reads the context at the same point.

With `DefaultMeterObservationHandler`, the key milestones are:

| Metric | When Created / Updated | Labels Read At |
| --- | --- | --- |
| `LongTaskTimer` (`<name>.active`) | At `start()`; enabled only if opt-in configured | When `onStart` runs |
| Event counter (`<name>.<event>`) | When `event(...)` is called | When the event is emitted |
| Regular timer (`<name>`) | At `stop()` | When `onStop` runs, after `ObservationFilter` has transformed the context |

Direct consequences:

- A label added before `start()` can be used by `LongTaskTimer`, subsequent event counters, and the final `Timer`.
- A label added after `start()` does not change the `Meter.Id` of an already-registered `LongTaskTimer`, but can be used by subsequent event counters and the `Timer` created at stop.
- A label added after an event does not alter the counter already updated by that event.
- A label added by `ObservationFilter` at stop can be used by the regular `Timer`, but arrives too late to appear on the `LongTaskTimer` created at start.

## 2. Timeline of an Observation

The diagram below illustrates the processing order and when the handler reads metadata:

```mermaid
sequenceDiagram
    participant App as Instrumentation
    participant Obs as Observation.Context
    participant Handler as DefaultMeterObservationHandler
    participant Registry as MeterRegistry
    App->>Obs: Create observation and add region
    App->>Handler: start()
    Handler->>Obs: Read existing low-cardinality keys
    Handler->>Registry: Create LongTaskTimer (if enabled)
    App->>Obs: Add outcome=success
    App->>Handler: event(validated)
    Handler->>Obs: Read keys at event time
    Handler->>Registry: Increment event Counter
    App->>Obs: stop()
    Note over Obs: ObservationFilter runs before onStop
    Handler->>Obs: Read final keys
    Handler->>Registry: Record Timer
```

An Observation has a single mutable context, whereas a meter registered in the registry has its own immutable `Meter.Id`. Once `LongTaskTimer` is created with a name and tags at `start()`, mutating the context later does not alter that meter's ID. Because the `Timer` is created at `stop()`, the handler reads the context at a later time and sees labels added during execution.

## 3. Preparing Labels Before Start

If a low-cardinality key-value must appear on every meter type of an observation, add it before calling `start()`. You can attach it directly via the `Observation` API:

```java
Observation observation = Observation.createNotStarted(
        "orders.process", observationRegistry)
        .lowCardinalityKeyValue("region", "ap-southeast")
        .lowCardinalityKeyValue("channel", "web")
        .highCardinalityKeyValue("order.id", orderId);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    validateOrder();
    reserveInventory();
    saveOrder();
} catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

In this example, `region` and `channel` are low-cardinality key-values and can become metric tags. `order.id` is a high-cardinality key-value, better suited for traces or other handlers; `DefaultMeterObservationHandler` does not include high-cardinality key-values in meter tags.

Because metadata is added before `start()`, `LongTaskTimer` (if enabled) can use `region` and `channel`. Event counters emitted during processing and the `Timer` created at `stop()` can also use both tags. `order.id` remains high-cardinality and does not appear in meter tags.

## 4. Labels Added After Start Affect Timer and LongTaskTimer Differently

Consider an observation started with only `region`:

```java
Observation observation = Observation.createNotStarted(
        "orders.process", observationRegistry)
        .lowCardinalityKeyValue("region", "ap-southeast");

observation.start();

// Business outcome is known only after processing begins.
observation.lowCardinalityKeyValue("outcome", "success");

observation.stop();
```

Result with the metrics handler:

| Meter | Tags Present | Reason |
| --- | --- | --- |
| `orders.process.active` | `region=ap-southeast` | `LongTaskTimer` was created in `onStart`, before `outcome` was added |
| `orders.process` | `region=ap-southeast`, `outcome=success`, `error=none` | `Timer` was recorded in `onStop`, after `outcome` was added |

This behavior is intentional. `LongTaskTimer` must be registered as soon as work begins so the system can query active task counts and current elapsed durations. It cannot wait until the work ends to learn outcome tags.

A regular `Timer` measures completed durations. The handler records the timer only when the observation stops, so it can include the final outcome—such as `success`, `rejected`, or `error`—as a tag on the `Timer`.

**Practical rule:** tags needed on active-task metrics must be known before `start()`. Tags needed only for the final outcome can be added during processing or by a filter running before `stop()`.

## 5. ObservationFilter as the Place to Add Labels at Stop Time

`ObservationFilter` is invoked when an observation stops, before handlers receive the `onStop` callback. This is an appropriate place to derive final metadata from the context, such as success/failure status or state determined at the end of a workflow.

```java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

public class OutcomeObservationFilter implements ObservationFilter {
    @Override
    public Observation.Context map(Observation.Context context) {
        String outcome = context.getError() == null ? "success" : "error";
        context.addLowCardinalityKeyValue(KeyValue.of("outcome", outcome));
        return context;
    }
}
```

Registering the filter on the registry:

```java
observationRegistry.observationConfig()
        .observationFilter(new OutcomeObservationFilter());
```

When `stop()` is called, the filter adds `outcome` before the metrics handler creates the `Timer`. The `Timer` can thus carry `outcome=success` or `outcome=error`. The `LongTaskTimer` created earlier retains its start-time tag set and does not receive the new `outcome`.

If the application already added `outcome` to the context, the filter should maintain consistent rules and avoid overwriting valid values. For example, add it only if the key does not already exist:

```java
if (context.getLowCardinalityKeyValue("outcome") == null) {
    String outcome = context.getError() == null ? "success" : "error";
    context.addLowCardinalityKeyValue(KeyValue.of("outcome", outcome));
}
```

Filters run against the observation's shared context. If multiple filters modify the same key, execution order and override rules must be clearly defined. Do not use filters to add dynamic high-cardinality values into metrics.

## 6. Event Counters Capture Labels at Event Time

Counters created by `Observation.event(...)` follow their own timing rule: the handler reads low-cardinality key-values present at the moment the event is emitted.

```java
Observation observation = Observation.createNotStarted(
        "orders.process", observationRegistry)
        .lowCardinalityKeyValue("region", "ap-southeast");

observation.start();

observation.event(Observation.Event.of("validated"));

observation.lowCardinalityKeyValue("outcome", "success");
observation.event(Observation.Event.of("completed"));

observation.stop();
```

With `DefaultMeterObservationHandler`, the two events can create counters:

| Counter | Tags Present at Event Time |
| --- | --- |
| `orders.process.validated` | `region=ap-southeast` |
| `orders.process.completed` | `region=ap-southeast`, `outcome=success` |

The first counter is not updated retroactively when `outcome` is added later. The second counter sees `outcome` because the event is emitted after the key-value was attached.

If events with the same name are emitted across multiple code branches, ensure they always share the same tag keys. For instance, if one branch emits `completed` before adding `outcome` and another emits it after adding `outcome`, the same counter name may be registered with inconsistent tag schemas. Standardize the ordering: set tags before emitting the event, or choose an event schema independent of branch-specific tags.

## 7. ObservationConvention Supplies Default Labels

`ObservationConvention` separates naming and key-value conventions from lifecycle control logic. A convention reads `Observation.Context` to produce low-cardinality and high-cardinality key-values. This is the right place to define stable, meaningful tags for an observation type.

Example context storing order processing information:

```java
import io.micrometer.observation.Observation;

public class OrderObservationContext extends Observation.Context {
    private final String channel;
    private final String region;

    public OrderObservationContext(String channel, String region) {
        this.channel = channel;
        this.region = region;
    }

    public String channel() {
        return channel;
    }

    public String region() {
        return region;
    }
}
```

Convention defining the name and labels:

```java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.ObservationConvention;

public class OrderObservationConvention
        implements ObservationConvention<OrderObservationContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof OrderObservationContext;
    }

    @Override
    public String getName() {
        return "orders.process";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(OrderObservationContext context) {
        return KeyValues.of(
                KeyValue.of("channel", context.channel()),
                KeyValue.of("region", context.region()));
    }
}
```

Instrumentation creates the observation with the context and convention:

```java
OrderObservationContext context = new OrderObservationContext("web", "ap-southeast");

Observation.createNotStarted(
        null,
        new OrderObservationConvention(),
        () -> context,
        observationRegistry)
    .observe(() -> processOrder(command));
```

In real applications, you can use the corresponding instrumentation overloads or `ObservationDocumentation` to pass default and custom conventions. The important point is that data required by the convention must exist in the context when handlers need to create meters at `onStart`. If the convention returns key-values from a context populated before start, both `LongTaskTimer` and the final `Timer` can share those core low-cardinality key-values; the regular `Timer` also includes the `error` tag added by the metrics handler.

Conventions fit metadata inherently known from the beginning, such as channel, region, operation, or client. Do not delay an already-known value until after start just to add it to the context later. If attaching a convention directly via `observation.observationConvention(...)`, do so before `start()`; Micrometer does not allow changing the convention after an observation has started.

## 8. Distinguishing Conventions and Filters

Both mechanisms can attach labels, yet they serve different purposes:

| Mechanism | Role | Appropriate Timing |
| --- | --- | --- |
| `ObservationConvention` | Defines default name and key-value set per context type | Metadata determinable at the start of the observation |
| `Observation.lowCardinalityKeyValue(...)` | Adds a specific value to the current observation | Before start or during execution, depending on which meters need it |
| `ObservationFilter` | Normalizes or enriches the context before the `onStop` callback | Metadata known only once work finishes |
| `ObservationPredicate` | Decides whether an observation is created or becomes a no-op | Before the observation runs; never used to add tags |

If a tag must appear on both `LongTaskTimer` and `Timer`, place it in the convention or add it directly before start. If a tag is meaningful only for the final outcome, add it in code before stop or via a filter. If a tag is needed only on an event counter, add it before emitting that event.

## 9. Low-Cardinality and High-Cardinality Do Not Have the Same Effect

Micrometer distinguishes two types of key-values:

- **Low-cardinality:** values from a bounded, limited set, such as `region`, `channel`, `outcome`, `operation`.
- **High-cardinality:** values that can grow without bound, such as `order.id`, `user.id`, full request URLs, or trace IDs.

`DefaultMeterObservationHandler` uses only low-cardinality key-values as meter tags. High-cardinality key-values are excluded from `Timer`, `Counter`, and `LongTaskTimer` by default; they are generally reserved for tracing and other handlers.

| Value | Typical Classification | Reason |
| --- | --- | --- |
| `region=ap-southeast` | Low | Bounded set of deployment regions |
| `outcome=success` | Low | Standardized set of results |
| `channel=web` | Low | Bounded number of intake channels |
| `order.id=ORD-...` | High | Every order can have a unique ID |
| `trace.id=...` | High | Virtually every trace has a unique value |
| URL with resource ID | High | Value changes with each request |

When a tag is added does not change its cardinality classification. A high-cardinality key-value added before start still does not become a meter tag; a low-cardinality key-value added after start can still appear on a `Timer` or event counter created afterward.

## 10. Keeping Tag Key Sets Consistent per Meter Name

When tags are added conditionally or at different times, verify the final key set for each meter name. For example, if the `orders.process` `Timer` has `region` and `outcome` on one call, but only `region` on another, registries or backends may receive series with differing schemas. This complicates queries and in some Prometheus registries/versions can trigger registration errors.

A safe approach is defining the schema upfront:

```java
Observation observation = Observation.createNotStarted(
        "orders.process", observationRegistry)
        .lowCardinalityKeyValue("region", region)
        .lowCardinalityKeyValue("outcome", "unknown");

observation.start();
try {
    processOrder(command);
    observation.lowCardinalityKeyValue("outcome", "success");
} catch (RuntimeException ex) {
    observation.lowCardinalityKeyValue("outcome", "error");
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

The `LongTaskTimer` created at start will have `outcome=unknown`; the `Timer` created at stop will have the final outcome value. These are two distinct meters (`orders.process.active` and `orders.process`), so their tag values can reflect two different stages. If dashboards need to group `LongTaskTimer` by final outcome, that cannot be achieved by adding `outcome` after start; you must either determine the dimension before starting or choose another dimension known upfront.

Do not attach a key only in certain branches if the same meter name requires a fixed schema. You can use a sentinel such as `unknown`, `none`, or `other`, as long as its meaning is documented and the value set remains bounded.

## 11. Testing the Difference Between Start and Stop

You can reproduce these rules using `SimpleMeterRegistry` with `LongTaskTimer` enabled for observations. The following test adds `outcome` after start, emits an event after adding the tag, and then stops the observation:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class ObservationTagTimingTest {
    @Test
    void lateTagAppearsOnTimerButNotOnActiveLongTaskTimer() {
        try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
            ObservationRegistry observations = ObservationRegistry.create();
            observations.observationConfig().observationHandler(
                    DefaultMeterObservationHandler.builder(meters)
                            .includeActiveObservationLongTaskTimer(true)
                            .build());

            Observation observation = Observation.createNotStarted(
                    "orders.process", observations)
                    .lowCardinalityKeyValue("region", "ap-southeast");

            observation.start();

            LongTaskTimer active = meters.get("orders.process.active")
                    .tag("region", "ap-southeast")
                    .longTaskTimer();
            assertThat(active.activeTasks()).isEqualTo(1);

            observation.lowCardinalityKeyValue("outcome", "success");
            observation.event(Observation.Event.of("completed"));
            observation.stop();

            Timer completed = meters.get("orders.process")
                    .tag("region", "ap-southeast")
                    .tag("outcome", "success")
                    .tag("error", "none")
                    .timer();
            assertThat(completed.count()).isEqualTo(1);

            assertThat(active.activeTasks()).isZero();
            assertThat(meters.find("orders.process.active")
                    .tag("outcome", "success")
                    .longTaskTimer()).isNull();

            assertThat(meters.get("orders.process.completed")
                    .tag("region", "ap-southeast")
                    .tag("outcome", "success")
                    .counter()
                    .count()).isEqualTo(1.0);
        }
    }
}
```

This test demonstrates three distinct points in time:

1. `LongTaskTimer` is created at `start()` and carries only the `region` tag.
2. The event counter is created when the event is emitted, after `outcome` is added, so it carries both tags.
3. The `Timer` is recorded at `stop()` and carries `region`, `outcome`, plus `error=none` added by the metrics handler.

Without `includeActiveObservationLongTaskTimer(true)`, no `.active` meter exists to inspect. `LongTaskTimer` is not created by default by `DefaultMeterObservationHandler`.

## 12. Testing Labels Added by ObservationFilter

You can verify that a filter executes before the `Timer` is recorded:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.common.KeyValue;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

@Test
void filterAddsOutcomeToTimerAtStop() {
    try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig()
                .observationHandler(DefaultMeterObservationHandler.builder(meters).build())
                .observationFilter(context -> {
                    context.addLowCardinalityKeyValue(
                            KeyValue.of("outcome", context.getError() == null
                                    ? "success" : "error"));
                    return context;
                });

        Observation.createNotStarted("orders.process", observations)
                .lowCardinalityKeyValue("region", "ap-southeast")
                .observe(() -> processOrder());

        assertThat(meters.get("orders.process")
                .tag("region", "ap-southeast")
                .tag("outcome", "success")
                .tag("error", "none")
                .timer()
                .count()).isEqualTo(1);
    }
}
```

This example assumes `processOrder()` completes normally. When an exception is thrown, `observe()` records the exception on the context before stopping; the filter can add `outcome=error`, while the handler adds the `error` tag according to its own convention. Do not confuse these two tags: `outcome` is an application-defined business classification, whereas `error` is exception metadata supplied by the metrics handler.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Adding a tag after `start()` while expecting `LongTaskTimer` to have it | The active meter was already created with the earlier ID | Add the tag before start, or accept that active meters lack outcome dimensions |
| Using a stop-time filter to attach tags to `LongTaskTimer` | Filters run after `onStart` | Use filters only for data created at stop or handled later |
| Emitting an event before adding a required tag | Event counter lacks that tag | Set the tag before calling `event(...)` |
| Assuming `Timer` is created at start | `Timer` is recorded only at stop | Use `LongTaskTimer` if you need to track in-flight work |
| Assuming `LongTaskTimer` is enabled by default | `.active` meter is not found | Enable `includeActiveObservationLongTaskTimer(true)` if needed |
| Putting IDs into low-cardinality tags so they appear on all meters | Cardinality explodes | Move IDs to high-cardinality key-values if suitable for tracing |
| Adding a tag only in some branches for the same event name | Counter tag key sets become inconsistent | Standardize the schema before events and use sentinels when needed |
| Overwriting the same key from multiple sources without rules | Final `Timer` values become unpredictable | Assign clear key ownership and define convention/filter order |
| Assuming late tags update already-registered meters | Registered `Meter.Id` instances are immutable | Understand when handlers register meters and verify directly against the registry |

## 14. Process for Designing Label Timing

When designing an observation with multiple meter types, follow this sequence:

1. List the meters created in `onStart`, at events, and in `onStop`.
2. Identify which labels must appear on active metrics and put them in the context before `start()`.
3. Use `ObservationConvention` for names and default metadata determinable from the initial context.
4. Add labels during execution only when the value is genuinely unknown until after start.
5. Use `ObservationFilter` to normalize or add final metadata before `Timer` recording at `stop()`.
6. Add tags before emitting an event if that event's counter requires them.
7. Keep low-cardinality vocabularies small and stable, and keep tag key sets consistent per meter name.
8. Test `LongTaskTimer`, event `Counter`, and `Timer` separately to verify tags at each milestone.
9. Inspect the export endpoint or target registry after changing conventions or filters.

Label timing is an integral part of instrumentation design. `LongTaskTimer` needs metadata as soon as the observation starts; event counters use metadata present at event time; regular `Timer`s use the filtered context right before the observation stops. Placing the right labels at the right milestones ensures metrics accurately reflect each stage of work while keeping schemas easy to query.

## References

- [Micrometer 1.18: Observation Components — DefaultMeterObservationHandler](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer 1.18: Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer Observation API source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-observation/src/main/java/io/micrometer/observation/Observation.java)
