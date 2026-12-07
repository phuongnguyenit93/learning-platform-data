# Choosing Tags Known Upfront vs. Tags Only Known When an Operation Completes

When measuring an operation in an application, some information is already known at the start, while other information can only be determined after the operation finishes. For example, the application knows the operation is order creation and knows the intake channel as soon as the request arrives; whether the outcome is success, failure, or timeout can only be known after processing.

Micrometer uses tags to classify meters. A registered meter has an identity consisting of its name and tag set; those tags do not change per recording. Therefore, the moment you select a meter must align with the moment you have enough information to determine its tags. For a `Timer`, the `Timer.Sample` pattern lets you start measuring first, then choose a `Timer` with complete tags when the operation finishes.

## 1. Two groups of information by when they can be determined

### Tags known upfront

These are details already available before the work to be measured begins or right at the start boundary. Examples:

- operation: operation name such as `create`, `cancel`, or `refund`.
- channel: request intake channel such as `web`, `mobile`, or `partner`.
- method: HTTP method such as `GET` or `POST`.
- route: route template such as `/orders/{id}`.
- region or environment: pre-configured deployment context.

This information is typically used to select a meter right at the beginning. If all required tags are already available, you can obtain the `Timer` or `Counter` from the registry and record directly.

### Tags only known when the operation completes

These are details that depend on execution results. Examples:

- result: `success`, `failure`, `timeout`, or `conflict`.
- status: HTTP response status class such as `2xx`, `4xx`, or `5xx`.
- cache_result: `hit` or `miss`, when the cache lookup result is only determined after calling the cache.
- retry_outcome: succeeded after retry or exhausted retry attempts.
- error_category: normalized error category such as `validation`, `dependency`, or `unexpected`.

These tags can only be chosen once the application has the corresponding result. With a `Timer`, start with `Timer.Sample` and register/select the final `Timer` once the outcome is determined.

| Group | Examples | When value is available | How to select meter |
| --- | --- | --- | --- |
| Tags known upfront | operation, channel, method, route | Before or at start | Can obtain meter before running operation |
| Tags known at completion | result, status, error_category | After operation succeeds or fails | Select meter with final tags when recording outcome |

Note: having information available does not mean it should go into a tag. Request IDs, user IDs, order codes, and raw URLs may be known right from the start, yet usually have too high a cardinality to serve as metric tags.

## 2. Tags are part of meter identity

The meter name describes the quantity measured; tags define the grouping dimensions of that quantity. For example, `orders.create.duration` is the processing duration of creating an order. If the meter has tags `operation=create` and `channel=web`, it represents order-creation duration via the web channel.

When the same registry registers a meter with the same name and tags, Micrometer can reuse the existing meter. If tags differ, that is a different meter identity and typically produces a separate time series when exported.

Tags are not mutable properties that can be edited after a meter is registered. You cannot fetch a `Timer` registered with `channel=web` and later append `result=success` to that same `Timer` after the operation finishes. To group by outcome, you must select or register a meter with tags matching that outcome.

You can visualize the resulting time series:

~~~text
orders.create.duration{operation="create", channel="web", result="success"}
orders.create.duration{operation="create", channel="web", result="failure"}
orders.create.duration{operation="create", channel="mobile", result="success"}
~~~

They all measure order-creation duration, while distinguishing by channel and outcome. Tag sets must remain consistent across branches so the backend can query and compare them.

## 3. When all tags are known upfront: use Timer directly

If you only need to measure duration by `operation` and `channel`, both tags are already available before invoking business logic. You can register the `Timer` and record the entire operation:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.Timer;

public class OrderMetrics {

    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCreate(String channel, Runnable operation) {
        Tags tags = Tags.of(
            "operation", "create",
            "channel", normalizeChannel(channel)
        );

        Timer timer = registry.timer("orders.operation.duration", tags);
        timer.record(operation);
    }

    private String normalizeChannel(String channel) {
        if (channel == null) {
            return "unknown";
        }

        return switch (channel.trim().toLowerCase(java.util.Locale.ROOT)) {
            case "web" -> "web";
            case "mobile" -> "mobile";
            case "partner" -> "partner";
            default -> "other";
        };
    }
}
~~~

In the example, the `Timer` is selected before the `Runnable` runs because `operation` and `channel` are already known. The `Timer` automatically records elapsed duration and execution count. This is concise and appropriate when no result-dependent dimension is needed.

If you want to distinguish `success` and `failure`, do not attempt to modify the tags of a `Timer` obtained at the start of the operation. Use `Timer.Sample` to wait until the outcome is determined.

## 4. When a tag is only known later: use Timer.Sample

`Timer.Sample` decouples when measurement starts from when the `Timer` is selected to record the result. At the start, the sample captures a timestamp. At completion, call `sample.stop(timer)` with a `Timer` having the complete name and tags. Elapsed time is recorded into the `Timer` passed to `stop`.

Processing flow:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Sample as Timer.Sample
    participant Registry as MeterRegistry
    participant Timer as Final Timer

    App->>Registry: Determine tags known upfront
    App->>Sample: Timer.start(registry)
    Note over App,Sample: Execute business operation
    App->>App: Determine result
    App->>Registry: timer(name, tags + result)
    Registry-->>App: Timer with complete tags
    App->>Sample: stop(Timer)
    Sample->>Timer: Record elapsed time
~~~

For example, `operation` and `channel` are known beforehand, while `result` is determined after saving the order:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final MeterRegistry registry;
    private final OrderRepository orderRepository;

    public OrderService(
        MeterRegistry registry,
        OrderRepository orderRepository
    ) {
        this.registry = registry;
        this.orderRepository = orderRepository;
    }

    public Order create(CreateOrderCommand command) {
        Tags knownTags = Tags.of(
            "operation", "create",
            "channel", normalizeChannel(command.channel())
        );

        Timer.Sample sample = Timer.start(registry);

        try {
            Order order = orderRepository.save(Order.from(command));
            recordCompletion(sample, knownTags, "success");
            return order;
        } catch (DuplicateOrderException ex) {
            recordCompletion(sample, knownTags, "conflict");
            throw ex;
        } catch (RuntimeException ex) {
            recordCompletion(sample, knownTags, "failure");
            throw ex;
        }
    }

    private void recordCompletion(
        Timer.Sample sample,
        Tags knownTags,
        String result
    ) {
        Tags completedTags = knownTags.and("result", result);

        Timer timer = registry.timer(
            "orders.operation.duration",
            completedTags
        );
        sample.stop(timer);

        registry.counter(
            "orders.operation.total",
            completedTags
        ).increment();
    }

    private String normalizeChannel(String channel) {
        if (channel == null) {
            return "unknown";
        }

        return switch (channel.trim().toLowerCase(java.util.Locale.ROOT)) {
            case "web" -> "web";
            case "mobile" -> "mobile";
            case "partner" -> "partner";
            default -> "other";
        };
    }
}
~~~

In this example:

1. `knownTags` holds `operation` and `channel` because both values are available at the start.
2. `Timer.Sample` starts timing before calling the repository.
3. When the operation ends, the handling branch determines `result` as `success`, `conflict`, or `failure`.
4. `recordCompletion` combines initial tags with `result`, selects the matching `Timer`, and stops the sample.
5. The `Counter` is incremented with the same tag set to count completed operations by outcome.

Specific exceptions should be tailored to the application's business rules. Only classify error groups that are operationally meaningful and have finite value sets. The example catches expected `RuntimeException` types to record `failure` and then rethrows the exception into the active execution flow; never swallow errors just for metrics.

## 5. Why does Timer.Sample fit outcome tags?

`Timer.record(...)` works well when the meter can be selected before execution. It takes a `Runnable`, `Supplier`, or `Callable` depending on the overload and automatically records elapsed time into that `Timer`.

When the outcome is only known after execution, `Timer.Sample` preserves the start time without forcing the application to pick a specific meter yet. Once the result is known, the application creates or fetches the `Timer` with final tags and calls `stop`.

| Criterion | Timer.record(...) | Timer.Sample |
| --- | --- | --- |
| Timer selection | Before execution | Can be selected after execution |
| Result-dependent tags | Awkward when outcome is unknown | Well suited |
| Code style | Concise | Requires managing completion branches |
| Best use case | Timing with already-known tags | Timing and classifying by final outcome |

`Timer.Sample` does not infer `result` automatically, does not store tags for later appending, and does not record a metric if the sample is abandoned. The application must call `stop` exactly once with the desired `Timer`.

## 6. Counters and other meters when tags are only known at completion

`Counter` does not measure duration. If you need to count operations by outcome, simply wait until the outcome is determined and then select the `Counter` with matching tags:

~~~java
Tags completedTags = knownTags.and("result", result);

registry.counter(
    "orders.operation.total",
    completedTags
).increment();
~~~

There is no need to create a `Counter` at the start and try to alter its tags afterward. A `Counter` selected at completion time belongs to the exact right outcome group.

For `DistributionSummary`, if both the recorded value and the tags are only available after the operation finishes, select the `DistributionSummary` at that point and call `record(value)`. For `Gauge`, design around an observed state; a `Gauge` typically reflects a current value at scrape time, so it should not be used to represent a past outcome.

## 7. Choosing bounded outcome groups

`outcome` should be a short, meaningful, stable set of values. Examples:

| Scenario | Suggested value | Notes |
| --- | --- | --- |
| Normal completion | success | Business operation completed |
| Invalid data | validation | Classifiable input error |
| Business conflict | conflict | E.g., order already exists |
| Downstream system failure | dependency | Error from database or downstream service |
| Timed out | timeout | Operation exceeded allowed time |
| Unclassified error | unexpected | Controlled fallback group |

Do not use exception messages as tag values because messages may contain IDs, input data, or content changing per request. Exception class names also require care: if the application has many dynamic or plugin-provided exception classes, map them to a finite set of categories.

For HTTP, usually group status codes into `2xx`, `4xx`, and `5xx` when the goal is simply tracking trends. Use detailed status codes only when there is a clear operational question and value counts remain controlled.

## 8. Handling asynchronous operations

For asynchronous operations, the measured duration typically spans from work submission until receiving the result. You can start a `Timer.Sample` before starting and stop the sample inside the completion callback:

~~~java
Timer.Sample sample = Timer.start(registry);
Tags knownTags = Tags.of(
    "operation", "submit",
    "channel", "partner"
);

return partnerClient.submitAsync(command)
    .whenComplete((response, error) -> {
        String result = error == null ? "success" : "failure";
        Tags completedTags = knownTags.and("result", result);

        sample.stop(
            registry.timer("partner.submit.duration", completedTags)
        );
        registry.counter(
            "partner.submit.total", completedTags
        ).increment();
    });
~~~

This example illustrates measuring until the future completes. In real applications, clearly define how timeouts, cancellations, and exceptions wrapped in `CompletionException` are classified. Completion callbacks should record only once; do not stop the sample in both a timeout callback and a regular completion callback.

If you need to distinguish timeout from failure, normalize errors into outcomes such as `success`, `timeout`, and `failure` before constructing tags. Do not put exception content into metrics.

## 9. Avoiding common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking a `Timer` before knowing `result` and expecting to change tags later | Meter keeps its initial tag set | Use `Timer.Sample` and select the `Timer` at completion |
| Registering meters with request ID or order ID | Causes very high cardinality | Put IDs in traces/logs; use aggregated tags |
| Branches using different keys like `result`, `status`, `outcome` | Difficult to query and compare | Standardize on one key for the same concept |
| One branch forgets to call `sample.stop` | Missing duration observations for that branch | Centralize recording in a helper or common completion block |
| Calling `sample.stop` twice | Duplicate recording or skewed statistics | Ensure only a single completion path stops the sample |
| Recording `success` before the operation actually finishes | Metrics misreport outcome | Record outcome only after final state is determined |
| Swallowing exceptions to record metrics | Alters business behavior and hides errors | Record metrics then rethrow or let existing error handling proceed |

An important note: selecting tags at completion time should not cause the application to retain entire large requests or responses solely for recording metrics. Keep only the small, normalized values needed for classification.

## 10. Testing tag selection

You can use `SimpleMeterRegistry` to verify that samples are recorded under the meter with the expected outcome tag:

~~~java
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();
Tags knownTags = Tags.of(
    "operation", "create",
    "channel", "web"
);

Timer.Sample sample = Timer.start(registry);
Tags successTags = knownTags.and("result", "success");
sample.stop(
    registry.timer("orders.operation.duration", successTags)
);

Timer successTimer = registry.find("orders.operation.duration")
    .tags("operation", "create", "channel", "web", "result", "success")
    .timer();

assertThat(successTimer).isNotNull();
assertThat(successTimer.count()).isEqualTo(1L);
~~~

Tests should verify:

- Tags known upfront are preserved across every completion branch.
- Every valid outcome produces the exact expected tag set and meter.
- Success, conflict, timeout, and failure branches are classified consistently.
- `Timer.Sample` is stopped exactly once per execution.
- Counters increment only after the outcome is determined.
- All tag values belong to the designed finite list.
- No request IDs, order codes, or exception messages appear in tags.

Testing with `SimpleMeterRegistry` verifies instrumentation logic inside the application. To verify how names/tags are transformed and ingested by the backend, also inspect the export endpoint or an actual registry.

## 11. Workflow for deciding which tag is chosen when

When designing a meter for a business operation, follow this sequence:

1. Identify the quantity to measure: count, duration, current state, or value distribution.
2. List the classification dimensions needed for queries.
3. For each dimension, determine whether the value is available at start time or only after processing.
4. Check cardinality and normalize values before using them as tags.
5. If all tags are known upfront, select the meter directly and call the appropriate `record`/`increment`.
6. If a `Timer` requires an outcome tag only known later, start a `Timer.Sample` and select the final `Timer` in the completion branch.
7. If a `Counter` requires an outcome tag, select and increment the `Counter` only after the outcome is known.
8. Test all completion branches, including errors, timeouts, and cancellations if applicable.

Distinguishing tags known upfront from tags known only at completion ensures instrumentation accurately mirrors the operation lifecycle. Use meters directly for already-available dimensions; use `Timer.Sample` when measuring end-to-end while full tags can only be chosen at the end. In both cases, keep tag value sets finite and consistent so metrics remain queryable, comparable, and maintainable long-term.