# Scope of Labels Available at Start vs. at Stop

An Observation typically starts before the application knows the final outcome of the operation. Upon receiving a request, the application already knows the method, route template, business type, or chosen provider. However, the HTTP status, payment outcome, number of processed records, or error type may only be known after the work completes.

When a value becomes available affects how it is attached to the Observation and which handlers can use it. Values known before starting should be added to the context before `start()`. Values known only when processing finishes can be added during execution, before `stop()`; however, only handlers that read the context at that later point will see the new values. A handler that snapshots data right at `onStart` will not automatically update its earlier snapshot.

At the same time, distinguish **when data becomes available** from **data cardinality**. Low-cardinality key-values are suitable as metric dimensions; high-cardinality key-values are intended for tracing or signals that can handle per-execution data. A value known at the end of an operation does not automatically become high-cardinality, and a value available at start is not inherently safe as a metric tag.

## 1. An Operation Has Input Data and Output Results

Consider a payment authorization operation:

- Before starting, the application knows the operation is `authorize`, the provider is `pay-gateway-a`, and the channel is `web`.
- During processing, the application calls the provider and waits for a response.
- At completion, the application learns the outcome is `approved`, `declined`, `timeout`, or `error`.

Data can be grouped by availability timing:

| Timing | Commonly available information | Example |
|---|---|---|
| Before `start()` | Operation type, route template, method, selected provider, channel | `operation=authorize`, `provider=gateway-a` |
| During execution | Completed steps, current retry count, intermediate states | `retry.count=1` |
| At completion | Status, outcome, exception category, processed record count | `outcome=declined`, `status=502` |

Information available upfront can be used immediately when handlers receive the start callback. Information appearing only at completion must be added before the Observation stops and requires knowing when handlers read the context.

## 2. Observation Lifecycle and When Handlers Read Context

An Observation has the following primary callbacks:

- `onStart(context)`: called when the Observation starts.
- `onError(context)`: called when the application reports an error via `error(...)`.
- `onStop(context)`: called when the Observation stops.
- `onScopeOpened(context)` and `onScopeClosed(context)`: reflect opening and closing a scope.
- `onEvent(event, context)`: receives an event emitted during the Observation lifecycle.

A handler can read the context in one or multiple callbacks. Therefore, there is no single rule that all labels must be present before `start()` or that all labels can be added arbitrarily up until `stop()`.

```mermaid
sequenceDiagram
    participant App as Application
    participant Obs as Observation
    participant H as ObservationHandler

    App->>Obs: create Observation
    App->>Obs: add already-known data
    App->>Obs: start()
    Obs->>H: onStart(context)
    App->>Obs: openScope()
    App->>Obs: execute operation
    App->>Obs: add outcome known at completion
    App->>Obs: error(error) if failed
    Obs->>H: onError(context)
    App->>Obs: stop()
    Obs->>H: onStop(context)
```

A handler may snapshot low-cardinality key-values at `onStart` to create a span or initialize private state. A metrics handler may create or finalize a meter in `onStop`, once duration and outcome are available. Custom handlers may follow different strategies. Thus, know which callback uses which attribute and test against your application's actual handlers and version.

## 3. Putting Already-Known Data into Context Before start()

Stable input attributes should be added before calling `start()`. Any handler reading the context in `onStart` will then see them.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class PaymentService {

    private final ObservationRegistry registry;
    private final PaymentGateway gateway;

    public PaymentService(
            ObservationRegistry registry,
            PaymentGateway gateway
    ) {
        this.registry = registry;
        this.gateway = gateway;
    }

    public PaymentResult authorize(PaymentRequest request) {
        Observation observation = Observation.createNotStarted(
                "business.payment.authorize",
                registry
            )
            .contextualName("authorize-payment")
            .lowCardinalityKeyValue("operation", "authorize")
            .lowCardinalityKeyValue("provider", request.provider())
            .lowCardinalityKeyValue("channel", request.channel());

        observation.start();

        try (Observation.Scope scope = observation.openScope()) {
            return gateway.authorize(request);
        } catch (RuntimeException | Error error) {
            observation.error(error);
            throw error;
        } finally {
            observation.stop();
        }
    }
}
```

In the example, `operation`, `provider`, and `channel` are all available before calling the provider. Conventions or handlers can use them as soon as the Observation starts.

Values like `provider` and `channel` must be normalized to a bounded set. If `request.provider()` can accept arbitrary caller strings, map it to an enum or configured provider group before using it as a low-cardinality key.

## 4. Adding Outcomes Known Only When the Operation Ends

Status or outcome is usually known only after receiving a response. Low-cardinality key-values can be added after the operation runs, before the Observation stops:

```java
public PaymentResult authorize(PaymentRequest request) {
    Observation observation = Observation.createNotStarted(
            "business.payment.authorize",
            registry
        )
        .lowCardinalityKeyValue("provider", request.provider())
        .lowCardinalityKeyValue("channel", request.channel());

    observation.start();

    try (Observation.Scope scope = observation.openScope()) {
        PaymentResult result = gateway.authorize(request);

        observation.lowCardinalityKeyValue(
            "outcome",
            result.approved() ? "approved" : "declined"
        );

        observation.lowCardinalityKeyValue(
            "http.status",
            Integer.toString(result.httpStatus())
        );

        return result;
    } catch (PaymentTimeoutException error) {
        observation.lowCardinalityKeyValue("outcome", "timeout");
        observation.error(error);
        throw error;
    } catch (RuntimeException | Error error) {
        observation.lowCardinalityKeyValue("outcome", "error");
        observation.error(error);
        throw error;
    } finally {
        observation.stop();
    }
}
```

This illustrates the lifecycle pattern: `outcome` is added before `stop()`, while `error(...)` is called on exception. For metrics handlers reading key-values at completion, these tags can participate in meter creation. For handlers that snapshot attributes in `onStart`, those late tags cannot appear in the start-time snapshot; either a handler supporting span attribute updates or a post-result attribute mechanism is needed.

If an attribute must exist on the span right from start, use only data known before `start()`. If an attribute is known only at completion, verify whether your tracing handler updates attributes at the end of the lifecycle.

## 5. Do Not Equate Timing with Cardinality

Low-cardinality and high-cardinality describe how many distinct values can occur, not when a value becomes known.

| Attribute | When it can be known | Typically appropriate cardinality |
|---|---|---|
| `operation=authorize` | Before start | Low |
| `provider=gateway-a` | Before start | Low if provider list is bounded |
| `channel=web` | Before start | Low |
| `outcome=approved` | End of operation | Low if outcome belongs to a finite enum |
| `http.status=502` | End of operation | Usually low if using bounded status codes |
| `payment.reference=...` | End of operation | High; generally should not be exported if sensitive |
| `request.id=...` | Start or end | High |
| `exception.message=...` | On error | High and may contain sensitive data |

An outcome with only four possible values is still low-cardinality even though it is known only at the end. Conversely, a request ID known upfront is still high-cardinality.

Do not use high-cardinality key-values for metric tags. Those values can create a separate time series for every request or transaction. Include sensitive or high-cardinality data in tracing only when your backend, access controls, and data protection policies allow it.

## 6. Low-Cardinality Key-Values Can Be Added During the Lifecycle

Observation holds key-values in the context. The application can add low-cardinality key-values when results arrive, provided this happens before the handler needs to read them.

For example, with the standard Timer handler, the meter is finalized when the Observation stops, so low-cardinality values present in the context at that point can be used to define the Timer. However, a convention or custom handler might take an earlier snapshot. Do not rely on a universal assumption for every handler.

Practical guidelines:

- Attributes needed in `onStart`: add before `start()`.
- Attributes needed only for meters created/finalized in `onStop`: add before `stop()`.
- Attributes needed for both an early-started span and end-of-lifecycle metrics: add before `start()` if already known; if known only at the end, verify the tracing handler supports post-start updates.
- Attributes without bounded cardinality: do not add as low-cardinality key-values.

## 7. ObservationConvention Provides Default Data at Start Time

`ObservationConvention` standardizes names, contextual names, and key-values by context type. Conventions are usually queried when the Observation is initialized/started in the instrumentation flow. Therefore, attributes returned by a convention should rely on information already present in the context at that time.

Example of a custom context holding provider and channel already known from the request:

```java
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

class PaymentContext extends Observation.Context {

    private final String provider;
    private final String channel;

    PaymentContext(String provider, String channel) {
        this.provider = provider;
        this.channel = channel;
    }

    String provider() {
        return provider;
    }

    String channel() {
        return channel;
    }
}

class PaymentObservationConvention
        implements ObservationConvention<PaymentContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentContext;
    }

    @Override
    public String getName() {
        return "business.payment.authorize";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(PaymentContext context) {
        return KeyValues.of(
            "provider", context.provider(),
            "channel", context.channel()
        );
    }
}
```

The snippet illustrates a convention for input data. `outcome` is not yet in the context at creation time; it can be added after calling the provider. When using custom conventions in real applications, check the API of your Micrometer version and how instrumentation creates Observations from conventions.

Do not hardcode a default value such as `outcome=success` in the convention before the operation runs. That can cause a timed-out or failed request to be labeled successful if the outcome is not properly updated.

## 8. Using a Custom Context to Store Output Data

For complex operations, you can build a context containing both input data and final results. Conventions or handlers can read that data in the appropriate callback.

Example context storing `status` and `outcome`:

```java
class PaymentContext extends Observation.Context {

    private final String provider;
    private final String channel;

    private String outcome = "unknown";
    private Integer status;

    PaymentContext(String provider, String channel) {
        this.provider = provider;
        this.channel = channel;
    }

    String provider() {
        return provider;
    }

    String channel() {
        return channel;
    }

    void result(String outcome, Integer status) {
        this.outcome = outcome;
        this.status = status;
    }

    String outcome() {
        return outcome;
    }

    Integer status() {
        return status;
    }
}
```

The context is constructed with `provider` and `channel` before start. After the provider responds, the application calls `result(...)` to store `outcome` and `status`. A handler reading the context in `onStop` can use the final data.

If a handler needs `outcome` in `onStart`, that data does not exist yet and cannot be guessed. The handler can capture initial inputs on start, then attach `outcome` on stop if the target API supports it.

## 9. Handlers Reading Context in Different Callbacks

A custom handler may need data at multiple points. For example, an inspection handler can record a snapshot at start and a final snapshot at stop:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

class LifecycleAuditHandler
        implements ObservationHandler<Observation.Context> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }

    @Override
    public void onStart(Observation.Context context) {
        // Records only key-values already present at start time.
        System.out.println(
            "start keys=" + context.getLowCardinalityKeyValues()
        );
    }

    @Override
    public void onStop(Observation.Context context) {
        // Can see key-values added before stop.
        System.out.println(
            "stop keys=" + context.getLowCardinalityKeyValues()
        );
    }
}
```

This handler merely demonstrates reading context; do not print sensitive data in production. If a handler copies key-values into its own structure during `onStart`, later mutations to the context will not retroactively update the stored snapshot.

For tracing handlers, check how the handler creates spans and updates attributes. For metrics handlers, check when they create Timers, Counters, or other meters. Do not infer one handler's behavior from another handler's callbacks.

## 10. Error Handling: Outcome and Exception Have Distinct Timing

When an operation throws an exception, the application immediately knows the exception category and outcome. Attach a bounded-cardinality `outcome` before reporting the error and stopping the Observation:

```java
try (Observation.Scope scope = observation.openScope()) {
    return paymentGateway.authorize(request);
} catch (PaymentTimeoutException error) {
    observation.lowCardinalityKeyValue("outcome", "timeout");
    observation.error(error);
    throw error;
} catch (PaymentDeclinedException error) {
    observation.lowCardinalityKeyValue("outcome", "declined");
    observation.error(error);
    throw error;
} catch (RuntimeException | Error error) {
    observation.lowCardinalityKeyValue("outcome", "error");
    observation.error(error);
    throw error;
} finally {
    observation.stop();
}
```

Do not use exception messages as low-cardinality tags. Messages can include order IDs, URLs, SQL, user data, or dynamic text. To classify errors, map them to a finite enum such as `timeout`, `declined`, `provider_error`, `validation_error`.

Calling `error(...)` normally triggers `onError` at the exact time of the call. Thus, if an `onError` handler needs to read `outcome`, set `outcome` before calling `error(...)`. Afterwards, `stop()` is still required to end the Observation.

## 11. HTTP Status Is Available Only Once the Response Is Produced

In HTTP server instrumentation, method and route may be known when the request begins; status code is known only once the response is created or an exception is handled.

An HTTP Observation may need the following attributes:

| Attribute | When it can be known |
|---|---|
| Method | When the request arrives |
| Route template | After routing completes; may not yet be known at socket accept |
| URI template | When the framework resolves the handler |
| Status code | When the response completes |
| Outcome | Once status/exception is determined |
| Exception category | When an error occurs |

Do not put raw URLs containing IDs into tags. For status and outcome, use bounded value sets. If the framework already manages the HTTP Observation, use its built-in conventions and handlers rather than creating duplicate Observations around the same request.

## 12. Input Data May Not Be Ready Immediately When a Request Arrives

Not every "input" attribute is available before start. For example, a route template is known only after the routing step; tenant or business type may be known only after authentication or request parsing.

Define the Observation start boundary carefully:

- If the Observation starts at socket/server entry, the route may not be known yet.
- If the Observation starts around the controller handler, route and method may already be available.
- If the Observation starts at the application service, business type and channel may already be resolved.

If a low-cardinality attribute becomes available only after routing, it can be added after start and before stop for handlers reading at completion; if a handler needs it right at start, pick a better Observation boundary or use a convention/context updated before the span is created.

Do not delay `start()` solely to wait for a non-essential attribute if doing so distorts timing measurements. Observation boundaries should reflect the true duration of the operation the system wants to observe.

## 13. With Async, Final Data and Lifecycle Must End Together

In asynchronous operations, the response or result arrives only when the future completes. If the Observation stops as soon as the method returns the future, outcome values are missing and measured duration covers only initiation time.

Example where lifecycle must complete inside the callback:

```java
Observation observation = Observation.createNotStarted(
    "business.payment.authorize",
    registry
)
.lowCardinalityKeyValue("provider", request.provider());

observation.start();

CompletableFuture<PaymentResult> future;

try {
    future = gateway.authorizeAsync(request);
} catch (RuntimeException | Error error) {
    observation.lowCardinalityKeyValue("outcome", "error");
    observation.error(error);
    observation.stop();
    throw error;
}

return future.whenComplete((result, error) -> {
    if (error != null) {
        observation.lowCardinalityKeyValue("outcome", "error");
        observation.error(error);
    } else {
        observation.lowCardinalityKeyValue(
            "outcome",
            result.approved() ? "approved" : "declined"
        );
    }

    observation.stop();
});
```

This is a lifecycle outline. In real applications, also handle cancellation, ensuring callbacks run once, and context propagation across executors. Never open an `Observation.Scope` on the initiating thread and leave it open until a callback runs on a different thread.

## 14. Do Not Turn Every End-of-Operation Value into a Tag

Some data appears only at completion yet is unsuitable for metrics:

- Transaction ID.
- Payment reference.
- Customer ID.
- Exception message.
- Response body.
- SQL or statements with dynamic parameters.

These may be useful when investigating a single execution, but they typically have high cardinality or contain sensitive data. Add them to tracing/logging only when policy permits and the backend has proper access control and retention. Never put payment card details, tokens, passwords, or sensitive payloads into the Observation context.

For metrics, turn completion information into bounded groups, such as `outcome=approved|declined|timeout|error`, `status=2xx|4xx|5xx`, or `error.category=provider|validation|network`.

## 15. Testing Key-Value Availability Timing

A useful test verifies which values a handler sees in `onStart` and which in `onStop`. The example below uses a test handler to capture two snapshots:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;

import java.util.ArrayList;
import java.util.List;

public class ObservationTimingTestExample {

    static class SnapshotHandler
            implements ObservationHandler<Observation.Context> {

        final List<String> startValues = new ArrayList<>();
        final List<String> stopValues = new ArrayList<>();

        @Override
        public boolean supportsContext(Observation.Context context) {
            return true;
        }

        @Override
        public void onStart(Observation.Context context) {
            startValues.add(context.getLowCardinalityKeyValues().toString());
        }

        @Override
        public void onStop(Observation.Context context) {
            stopValues.add(context.getLowCardinalityKeyValues().toString());
        }
    }

    public static void main(String[] args) {
        ObservationRegistry registry = ObservationRegistry.create();
        SnapshotHandler handler = new SnapshotHandler();

        registry.observationConfig().observationHandler(handler);

        Observation observation = Observation.createNotStarted(
                "business.payment.authorize",
                registry
            )
            .lowCardinalityKeyValue("provider", "gateway-a");

        observation.start();

        try {
            observation.lowCardinalityKeyValue("outcome", "approved");
        } finally {
            observation.stop();
        }

        System.out.println("start=" + handler.startValues);
        System.out.println("stop=" + handler.stopValues);
    }
}
```

The start snapshot is captured before adding `outcome`; the stop snapshot reads the context after adding it. This test illustrates when a handler observes the context, without proving that all metrics/tracing handlers use the exact same timing.

In real tests, also check which tags are created on the Timer and whether tracing spans receive attributes added after start. Results depend on the specific handlers and Micrometer/tracing bridge versions in use.

## 16. Decision Matrix: Add Before Start or Before Stop?

| Case | When to add | Reason |
|---|---|---|
| Observation name, contextual name | Before start | Handlers need names during initialization |
| Operation, method, selected provider | Before start | Already available and useful for start-time handlers |
| Route template known only after routing | Once route is resolved, before the callback needing it | Cannot be attached accurately before the framework knows the route |
| Status code | When response completes, before stop | Available only at the end of the operation |
| Outcome success/declined/timeout | When result arrives, before stop | Needs to reflect the true result |
| Exception category | When error occurs, before onError/stop | `onError` handlers can read it immediately when called |
| Request ID or transaction reference | When available, tracing/logging only if allowed | High-cardinality; do not use as metric tag |
| Exception message/payload | Avoid in metrics; consider controlled tracing/logging | Can be dynamic and sensitive |

## 17. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Adding provider or operation after start despite knowing upfront | Handlers snapshotting context in `onStart` may miss them | Add input values before start |
| Adding outcome after stop | Handlers have already finished; value is omitted from signals | Attach outcome before stop |
| Calling `error()` before attaching outcome | `onError` handlers do not see outcome | Attach outcome before `error()` |
| Assuming all handlers read context at the same time | Tag appears in metrics but is missing on span or vice versa | Inspect callbacks and test each handler |
| Using exception message as a low-cardinality key | Cardinality grows and data may leak | Map to a finite error category |
| Assuming end-of-operation values must be high-cardinality | Loses useful metric dimensions like status/outcome | Choose cardinality by distinct value count, not timing |
| Using an upfront ID as low-cardinality | Creates per-request/entity time series | Put IDs in traces/logs if permitted |
| Stopping Observation right after creating a future | Missing duration and final outcome | Finish inside the completion callback |
| Using default convention `outcome=success` | Failed requests may be mislabeled | Attach outcome only after obtaining the result |
| Tests checking only that Observation was created | Misses handlers dropping key-values | Capture context at start/stop and inspect exporter |

## 18. Lifecycle-Aligned Label Design Checklist

- [ ] Define start and end boundaries for the Observation.
- [ ] List data already available before start.
- [ ] Add name, contextual name, and low-cardinality inputs before start.
- [ ] Identify data available only upon operation completion.
- [ ] Add outcome/status before stop and before `onError` if handlers read it in `onError`.
- [ ] Verify which handlers snapshot context in `onStart`, `onError`, or `onStop`.
- [ ] Do not assume every handler refreshes snapshots after context changes.
- [ ] Choose low/high cardinality by distinct value count, not by timing.
- [ ] Do not turn IDs, messages, payloads, or sensitive data into metric tags.
- [ ] For async, keep the Observation alive until work truly completes.
- [ ] Test metrics handlers and tracing handlers separately.
- [ ] Inspect final tags on the backend after export.

When an attribute becomes available determines which handlers can use it; cardinality determines whether an attribute fits as a metric dimension. Add input data before `start()`, add outcome and status before `stop()`, and set outcome before `error(...)` if error callbacks need to read it. Because handlers can snapshot the context at different points, verify behavior on the exact registry, tracing bridge, and version in production rather than assuming every handler processes labels identically.

## References

- [Micrometer Observation Concepts](https://docs.micrometer.io/micrometer/reference/observation.html) — lifecycle, context, and low/high-cardinality key-values.
- [Micrometer Observation Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html) — creating Observations, adding key-values, and managing start/stop.
- [Micrometer Observation API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.html) — lifecycle and key-value methods.
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — integrating Observations, metrics, and tracing.
