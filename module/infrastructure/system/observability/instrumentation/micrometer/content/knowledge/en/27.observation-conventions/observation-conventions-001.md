# Technical Name, contextualName, and the Meaning of Each Name Type

Micrometer Observation can emit multiple types of telemetry from the same measurement: metrics, distributed traces, and other signals registered by handlers. Because of this, an Observation has multiple names or labels that serve different roles. If you use a dynamic name for every request, metrics will generate too many series. If you only use a rigid technical name for a span, traces become hard to read and it becomes difficult to identify the specific operation.

It is important to distinguish between an Observation's technical name, its contextual name, the meter name generated from the Observation, and the span name created by a tracing handler. The technical name identifies the operation type; the contextual name describes the operation in its actual context. Handlers decide how to translate these two values into metrics or tracing.

## Objectives

After this lesson, you will be able to:

- Explain the Observation name (technical name) and `contextualName`.
- Distinguish the Observation name from the meter name and span name.
- Choose stable, meaningful names that do not increase cardinality.
- Implement `ObservationConvention` to customize names and key-values.
- Understand the precedence order between custom conventions, global conventions, and default conventions.
- Know when the contextual name is derived from `Observation.Context`.
- Use consistent names and metadata across metrics, tracing, predicates, and dashboards.

## Four Types of Names to Distinguish

During an HTTP request observation, you may encounter the following values:

| Name Type | Example | Role |
|---|---|---|
| Observation name (technical name) | `http.server.requests` | Identifies the activity type; used as the base metric name and to identify the Observation |
| Contextual name | `GET /orders/{orderId}` | More descriptive name derived from context; tracing handlers typically use it as the span name |
| Meter name | `http.server.requests` or a name normalized by the registry | Actual Timer/Counter name registered in `MeterRegistry` |
| Span name | `GET /orders/{orderId}` | Name displayed on the trace; typically takes the contextual name when supported by the tracing handler |

These are distinct roles, even though some values may be identical. The Observation name is an input at the instrumentation layer. The meter name and span name are outputs produced by handlers; the registry or tracing implementation may apply its own conventions.

## Observation Name: A Stable Technical Name

The Observation name identifies the type of operation being measured. All Observations of the same type should share the same name. For example:

- `http.server.requests` for incoming HTTP server requests.
- `http.client.requests` for outgoing HTTP client requests.
- `business.payment.authorization` for payment authorization operations.
- `database.query` for a group of database query operations.

This name should not contain data specific to an individual invocation. Do not use names like `GET /orders/12345`, `payment.authorization.order-987`, or `request-7f3a`. Values such as method, route template, provider, or outcome should be placed into appropriate key-values.

The Observation name serves several purposes:

1. Identifies the Observation type in instrumentation and context.
2. Serves as the base name used by `DefaultMeterObservationHandler` to create a Timer when the Observation stops.
3. Passed to `ObservationPredicate`, allowing it to decide whether to create the Observation.
4. Acts as the default name for handlers to process when no contextual name is provided.

A good technical name is typically short, stable, follows a consistent convention, and does not depend on IDs or request payloads.

## Contextual Name: A Meaningful Name in Context

The contextual name describes the Observation more specifically based on the available context. For an HTTP server, this name may combine the method and route template:

- Technical name: `http.server.requests`
- Contextual name: `GET /orders/{orderId}`

For payment business logic:

- Technical name: `business.payment.authorization`
- Contextual name: `authorize payment`

The contextual name is especially useful for tracing because readers of a trace usually want to know what operation a span represents. Micrometer Tracing can use the contextual name as the span name; if unavailable, the tracing handler may fall back to the technical name.

The contextual name can depend on context, but it still needs to remain stable and have low cardinality. For HTTP, use a route template like `/orders/{orderId}` instead of an actual URL `/orders/981723`. For RPC or messaging, use a controlled operation name, method, or destination template.

Do not put the following values into the contextual name:

- Request ID, trace ID, or span ID.
- User ID, customer ID, order ID, or payment ID.
- Full URLs with query strings or paths containing specific IDs.
- User-supplied input.
- Exception messages or payload data.

Identifiers for a specific invocation, if genuinely needed for investigation, should be recorded as high-cardinality key-values in spans or logs according to your data policy. They should not become span names or metric dimensions.

## Meter Name: The Metric Name Derived from the Observation Name

When `DefaultMeterObservationHandler` is registered, the handler creates meters from the Observation:

| Meter | When Created | Default Name |
|---|---|---|
| Timer | When the Observation is stopped | `<observation-name>` |
| Counter for event | When `Observation.event(...)` is called | `<observation-name>.<event-name>` |
| LongTaskTimer | When the Observation starts, if enabled | `<observation-name>.active` |

The Timer records the duration between start and stop. This meter receives the Observation's low-cardinality key-values and the `error` tag based on the error status. The event counter is incremented when an event is emitted. The LongTaskTimer tracks active Observations and is not enabled by default.

For example, with the Observation name `http.server.requests`, the Timer has the canonical name `http.server.requests`. If a `retry` event is emitted, the event Counter may have the name `http.server.requests.retry`. Registries may convert canonical names into backend-specific formats—for example, Prometheus uses underscores and unit suffixes.

The contextual name does not rename the Timer. Even if the contextual name is `GET /orders/{orderId}`, the Timer still uses the Observation name as its base name; the route and method should be low-cardinality tags for querying metrics.

Only low-cardinality key-values are added as meter tags. High-cardinality key-values are excluded from metrics by `DefaultMeterObservationHandler` because they can cause a cardinality explosion in the backend.

## Span Name: The Name Displayed on a Distributed Trace

The span name describes a unit of work in a trace. When Micrometer Tracing is integrated via a tracing `ObservationHandler`, the contextual name is the right place to provide a human-readable span name.

Examples:

| Observation Name | Contextual Name | Desired Span Name |
|---|---|---|
| `http.server.requests` | `GET /orders/{orderId}` | `GET /orders/{orderId}` |
| `http.client.requests` | `POST inventory/items` | `POST inventory/items` |
| `business.payment.authorization` | `authorize payment` | `authorize payment` |

A span name should describe an operation, not a single unique request. Use route templates or operation names instead of URLs containing specific IDs. This makes traces easy to group and compare while avoiding nearly unique span names for every request.

Not every Observation creates a span. A span is only created when the registry has a corresponding tracing handler that supports the context. If only `DefaultMeterObservationHandler` is registered, the Observation still produces metrics without generating distributed traces.

## ObservationConvention Manages Names and Key-Values

`ObservationConvention<T>` separates metadata configuration from the instrumentation lifecycle. Instrumentation creates the context and starts/stops the Observation; the convention determines:

- `getName()`: the technical name of the Observation.
- `getContextualName(context)`: the contextual name.
- `getLowCardinalityKeyValues(context)`: key-values used for metrics and tracing.
- `getHighCardinalityKeyValues(context)`: key-values that can be used in spans, but are excluded from meter tags.
- `supportsContext(context)`: determines whether the convention applies to this context type.

With conventions, users can change naming or tagging behavior without modifying the timing logic in instrumentation. A convention does not replace the Observation lifecycle and does not create metrics or spans itself; handlers perform that work.

### Example Context for an HTTP Request

Create a context containing normalized data. The route must be a route template, not a raw URL:

~~~java
import io.micrometer.observation.Observation;

public final class HttpServerContext extends Observation.Context {

    private final String method;
    private final String routeTemplate;
    private final String requestId;

    public HttpServerContext(
        String method,
        String routeTemplate,
        String requestId
    ) {
        this.method = method;
        this.routeTemplate = routeTemplate;
        this.requestId = requestId;
    }

    public String getMethod() {
        return method;
    }

    public String getRouteTemplate() {
        return routeTemplate;
    }

    public String getRequestId() {
        return requestId;
    }
}
~~~

### Implementing the Convention

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public final class HttpServerObservationConvention
        implements ObservationConvention<HttpServerContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof HttpServerContext;
    }

    @Override
    public String getName() {
        return "http.server.requests";
    }

    @Override
    public String getContextualName(HttpServerContext context) {
        return context.getMethod() + " " + context.getRouteTemplate();
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(HttpServerContext context) {
        return KeyValues.of(
            KeyValue.of("method", context.getMethod()),
            KeyValue.of("route", context.getRouteTemplate())
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(HttpServerContext context) {
        return KeyValues.of(
            KeyValue.of("request.id", context.getRequestId())
        );
    }
}
~~~

In this example:

- `http.server.requests` is the shared technical name for all requests.
- `GET /orders/{orderId}` is the contextual name generated from the context.
- `method` and `route` are low-cardinality tags, usable in metrics.
- `request.id` is a high-cardinality value, intended only for supporting span/tracing handlers.

Do not place `request.id` into meter tags. If the request ID might contain sensitive data or is not permitted to be exported to the tracing backend, omit this key or use an identifier approved by security policy.

### Creating an Observation with an Explicit Context

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class HttpRequestInstrumentation {

    private final ObservationRegistry registry;
    private final HttpServerObservationConvention convention;

    public HttpRequestInstrumentation(ObservationRegistry registry) {
        this.registry = registry;
        this.convention = new HttpServerObservationConvention();
    }

    public void handle(
        String method,
        String routeTemplate,
        String requestId,
        Runnable handler
    ) {
        HttpServerContext context = new HttpServerContext(
            method,
            routeTemplate,
            requestId
        );

        Observation.createNotStarted(
            convention,
            () -> context,
            registry
        ).observe(handler);
    }
}
~~~

This overload accepts a convention along with a `Supplier<Context>`. Passing an explicit context is crucial when the convention needs to compute the contextual name from data inside the context. If an Observation is created using only a name and registry without a context, `getContextualName(context)` has no specific context to evaluate.

In a Spring Boot application, `ObservationRegistry` is typically preconfigured with handlers. The snippet above assumes the registry already has appropriate metrics and/or tracing handlers registered. If the registry has no handlers, the Observation still runs but does not emit meters or spans on its own.

## Precedence Order When Selecting a Convention

When using the overload that accepts both a custom convention and a default convention, Micrometer selects the convention in the following order:

1. Custom convention passed directly when creating the Observation, if non-`null`.
2. `GlobalObservationConvention` registered on `ObservationRegistry` that supports the current context.
3. Default convention provided by the instrumentation.

A directly passed custom convention has the highest precedence. Global conventions are suited for applying shared rules across a group of contexts. The default convention ensures instrumentation maintains sensible behavior when the user has not configured anything.

Example of registering a global convention:

~~~java
registry.observationConfig()
    .observationConvention(new GlobalHttpServerObservationConvention());
~~~

A global convention must implement `GlobalObservationConvention<T>`, and `supportsContext` must match only the target context type. Do not register a broad convention that supports every context if it alters names or tags of unrelated instrumentations.

If you need to add common key-values to every Observation—even when a custom convention is selected—use an `ObservationFilter`. A filter enriches or modifies the context after the convention has supplied metadata; it is not an alternative name-selection mechanism for conventions.

## Customizing contextualName Directly

If a separate convention is not required, you can set the contextual name directly on the Observation:

~~~java
Observation.createNotStarted("business.payment.authorization", registry)
    .contextualName("authorize payment")
    .lowCardinalityKeyValue("provider", "gateway-a")
    .observe(this::authorizePayment);
~~~

Here, the technical name remains `business.payment.authorization`. `contextualName("authorize payment")` adds a readable name for supporting handlers. The low-cardinality key-value `provider=gateway-a` is included in metrics and tracing.

This approach works well for a simple Observation or when the contextual name is already known at the creation site. If naming logic depends on context, is reused across multiple places, or needs to be customizable by users, encapsulate the logic in an `ObservationConvention`.

## Using @Observed with name and contextualName

With AOP configured, `@Observed` lets you declare both the technical name and the contextual name:

~~~java
import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    @Observed(
        name = "business.payment.authorization",
        contextualName = "authorize payment"
    )
    public PaymentResult authorize(PaymentCommand command) {
        return paymentGateway.authorize(command);
    }
}
~~~

`name` identifies the Observation type and serves as the base meter name. `contextualName` provides a friendlier name for handlers such as tracing. For the annotation to take effect, the application must enable AOP/`ObservedAspect` according to framework configuration and pass the proper `ObservationRegistry`.

Do not include command IDs inside `name` or `contextualName`. If you need parameter-based attributes, use `@ObservationKeyValue` or a convention/resolver with deliberately chosen cardinality.

## ObservationDocumentation Describes the Name and Key Contract

`ObservationDocumentation` centralizes documentation for each Observation type. A documentation entry can declare:

- `getName()`: the default technical name, typically the metric name.
- `getContextualName()`: a friendlier name in context, typically suited as the span name.
- `getDefaultConvention()`: the default convention providing names and key-values.
- `getLowCardinalityKeyNames()` and `getHighCardinalityKeyNames()`: allowed keys for each cardinality level.
- `getPrefix()`: the required prefix for tag keys in that documentation group.

Note that `getPrefix()` is a rule for tag keys, not a prefix automatically prepended to the Observation name. For example, documentation might use the prefix `payment.` so tag keys in that group look like `payment.provider` or `payment.channel`. The technical name and contextual name are still described separately via `getName()` and `getContextualName()`.

Organizing names and keys in documentation gives instrumentation a clear contract, supports documentation generation, and allows users to swap conventions while keeping metadata rules consistent.

## Low-Cardinality and High-Cardinality Are Not Two Types of Names

Technical name and contextual name are two types of names. Low-cardinality and high-cardinality are two types of key-values. Do not confuse these two concepts.

| Metadata | Where It Is Used | Example |
|---|---|---|
| Observation name | Identifies the operation type; base name for meters | `http.server.requests` |
| Contextual name | Describes the operation in context; can act as span name | `GET /orders/{orderId}` |
| Low-cardinality key-value | Meter tags and span attributes | `method=GET`, `route=/orders/{orderId}` |
| High-cardinality key-value | Span attributes if supported by the handler; not used as meter tags | `request.id=req-123` |

A route template has a bounded set of values and is therefore typically low-cardinality. A raw URL containing specific IDs has high cardinality. Putting a raw URL into the contextual name can cause span names to multiply per request; putting it into a low-cardinality tag can expose the metrics backend to cardinality explosion.

## Predicates, Filters, and Conventions Have Distinct Responsibilities

These three extension points are frequently confused:

| Component | Responsibility | Example |
|---|---|---|
| `ObservationConvention` | Selects names and key-values based on context | Sets `http.server.requests`, route, method |
| `ObservationPredicate` | Decides whether to create an Observation or return a no-op | Skips an operation type that does not need measurement |
| `ObservationFilter` | Modifies the context before the Observation stops | Adds `cloud.zone` to every Observation |

Predicates typically receive the Observation name and context, so stable technical names also make enable/disable rules clear to write. Filters can add shared low/high-cardinality key-values without modifying individual conventions. Do not use a filter to construct dynamic per-request names.

## Verifying Names and Metadata

You can verify the context after creating an Observation using `TestObservationRegistry` or inspect generated meters using `SimpleMeterRegistry`. Example with a metrics handler:

~~~java
import org.junit.jupiter.api.Test;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;

import static org.junit.jupiter.api.Assertions.assertEquals;

class HttpRequestInstrumentationTest {

    @Test
    void createsTimerWithTechnicalNameAndLowCardinalityTags() {
        SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
        ObservationRegistry observationRegistry = ObservationRegistry.create();

        observationRegistry.observationConfig().observationHandler(
            new DefaultMeterObservationHandler(meterRegistry)
        );

        HttpServerObservationConvention convention =
            new HttpServerObservationConvention();

        HttpServerContext context = new HttpServerContext(
            "GET",
            "/orders/{orderId}",
            "req-123"
        );

        Observation.createNotStarted(
            convention,
            () -> context,
            observationRegistry
        ).observe(() -> {
            // Simulate request handling.
        });

        Timer timer = meterRegistry.get("http.server.requests")
            .tag("method", "GET")
            .tag("route", "/orders/{orderId}")
            .timer();

        assertEquals(1.0, timer.count(), 0.0);
        meterRegistry.close();
    }
}
~~~

This example verifies the meter name and low-cardinality tags. `request.id` is not exported as a meter tag by `DefaultMeterObservationHandler`. To verify the contextual name, use `TestObservationRegistry` and assert on the recorded observation, or verify the span name in a tracing handler test.

Points to check:

- The Observation name does not change per request ID or raw URL.
- The contextual name uses a route template or an operation label with bounded cardinality.
- The meter name is derived from the technical name and is not unintentionally replaced by the contextual name.
- Low-cardinality tags have a bounded set of values.
- High-cardinality values do not appear in metrics.
- Custom conventions take expected precedence over global and default conventions.
- Context is passed explicitly if the convention needs it to compute the contextual name.
- A tracing handler is present if spans are expected to be created.

## Common Pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Using the full URL as the Observation name | Each request can create a different meter name | Use a stable technical name; put the route template in a low-cardinality tag |
| Using a request ID as the contextual name | Span names become nearly unique and hard to group | Use method + route template or an operation name |
| Assuming the contextual name renames the Timer | Metrics queries look up the wrong name | Timers use the Observation name by default; contextual name serves handlers such as tracing |
| Assuming the Observation name is always the span name | Spans are hard to read or lack specific context | Provide an appropriate contextual name |
| Convention lacks a context supplier | Cannot derive contextual name from context | Use the Observation creation overload accepting `Supplier<Context>` |
| Global convention matches every context | Alters names/tags of unrelated instrumentations | Check the context type in `supportsContext` |
| Using `ObservationFilter` to replace the entire naming convention | Naming logic becomes scattered and unpredictable | Keep naming logic inside `ObservationConvention` |
| Putting a high-cardinality value into a low-cardinality key | Metrics cardinality grows rapidly | Classify key-values properly according to their purpose |
| Not registering a tracing handler | No spans are emitted even though the Observation runs | Configure a Micrometer Tracing handler and exporter |
| Testing only meters without checking spans | Incorrect contextual names go unnoticed | Test both metrics and tracing when using both |

## Key Takeaways

- The Observation name is the stable technical name of the operation type; Observations of the same type share the same name.
- The contextual name describes the operation in context and is typically suited as the span name.
- `DefaultMeterObservationHandler` uses the Observation name as the Timer name; event counters and active LongTaskTimers are also derived from the technical name.
- The contextual name does not automatically change the meter name.
- `ObservationConvention` manages `getName`, `getContextualName`, and low/high-cardinality key-values.
- Custom conventions take precedence over global conventions; global conventions take precedence over default conventions.
- A convention needs an explicit context to compute a contextual name from context data.
- Low-cardinality key-values become meter tags; high-cardinality key-values are excluded from meter tags by default.
- Use route templates or operation names; do not include IDs, raw URLs, or dynamic messages in names.
- Verify meter names and span names separately when validating instrumentation.

When the technical name is kept stable and the contextual name accurately describes the operation, metrics can aggregate over a small set of series while traces remain easy to read. `ObservationConvention` is the right place to centralize those rules, keeping the measurement lifecycle intact in instrumentation while allowing each application to customize metadata by context.

## References

- [Micrometer: Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — the role of Observation, names, and low/high-cardinality key-values.
- [Micrometer: Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html) — `ObservationConvention`, contextual names, handlers, meter mapping, and custom convention examples.
- [Micrometer Tracing: Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html) — how contextual names and key-values are used when creating spans.
- [ObservationConvention API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationConvention.html) — `getName`, `getContextualName`, low/high-cardinality key-values, and `supportsContext`.
- [ObservationDocumentation API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/docs/ObservationDocumentation.html) — technical names, contextual names, default conventions, and prefix rules for tag keys.
- [Observation API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.html) — Observation creation overloads, `contextualName`, and lifecycle.
