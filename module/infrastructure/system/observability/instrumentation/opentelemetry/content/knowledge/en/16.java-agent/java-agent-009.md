# Annotations and Supported Method Instrumentation Options

OpenTelemetry Java Agent can create spans for a business method without requiring manual code for the entire span lifecycle. Two common approaches are attaching the `@WithSpan` annotation to a method and configuring the Java Agent's method instrumentation for selected classes/methods.

Annotations fit well when the development team can modify source code and wants to declare business boundaries explicitly at the method. Method instrumentation fits well when you need to observe existing methods without adding annotations to source code. Both rely on the agent's instrumentation capabilities; merely adding the annotation dependency to the application does not produce spans on its own.

## 1. Annotations Working Alongside the Java Agent

OpenTelemetry Java instrumentation annotations provide annotations to mark methods that need spans and parameters that should be recorded as span attributes. Commonly used annotations:

- `@WithSpan`: requests instrumentation to create a span around the method.
- `@SpanAttribute`: marks a method parameter to include in the span's attributes.

Common annotation dependency in Maven:

```xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-instrumentation-annotations</artifactId>
</dependency>
```

If the project manages versions via the OpenTelemetry Instrumentation BOM, the dependency can inherit its version from the BOM. Keep the annotation artifact version aligned with the instrumentation/agent line the project uses.

Annotations are simply metadata in bytecode. The OpenTelemetry Java Agent or a compatible instrumentation implementation must read the annotation and apply span-creation logic. If an application has only the OpenTelemetry API/SDK without annotation-handling instrumentation, methods will not be instrumented automatically by annotations alone.

## 2. Using @WithSpan to Create Spans Around Methods

Spring Boot service example:

```java
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.instrumentation.annotations.WithSpan;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    @WithSpan(value = "order.submit", kind = SpanKind.INTERNAL)
    public OrderResult submit(CreateOrderCommand command) {
        validate(command);
        reserveInventory(command);
        return saveOrder(command);
    }

    private void validate(CreateOrderCommand command) {
        // Business validation.
    }

    private void reserveInventory(CreateOrderCommand command) {
        // Call inventory service.
    }

    private OrderResult saveOrder(CreateOrderCommand command) {
        // Save order.
        return OrderResult.accepted();
    }
}
```

When the method is called and annotation instrumentation is active, the agent creates the `order.submit` span around the method execution. The span is ended under the lifecycle managed by the instrumentation, including when the method throws an exception as handled by the instrumentation.

Points to remember:

- `@WithSpan` is placed on the method you want to observe.
- `value` lets you declare a stable span name.
- `kind` describes the span's role, such as INTERNAL or CLIENT.
- If no name is specified, the default name depends on instrumentation/version rules; specify it explicitly when the name is part of an observability contract.
- Do not manually call `end()` on a span created and managed by annotation instrumentation.

Spans created by `@WithSpan` typically use the current Context as their parent. If the method is invoked within an agent-instrumented HTTP request, the business span becomes a child of the request span when Context propagates properly.

## 3. Choosing the Right SpanKind

SpanKind describes the role of an operation within a trace, not the importance of the method.

| SpanKind | When to Use | Example |
| --- | --- | --- |
| `INTERNAL` | Internal work within the process | `order.submit`, `inventory.reserve` |
| `CLIENT` | An operation calling an external system | A custom client operation without built-in instrumentation |
| `SERVER` | Receiving a request from another system | A custom server boundary not supported by the agent |
| `PRODUCER` | Emitting a message | Sending a message over a custom transport |
| `CONSUMER` | Receiving or processing a message | A custom consumer boundary |

For typical business methods, `INTERNAL` is usually appropriate. Do not set `CLIENT` just because a method calls an internal repository or helper. If HTTP clients, JDBC, or messaging libraries are already instrumented by the agent, let the corresponding instrumentation create the technical spans.

## 4. Recording Parameters with @SpanAttribute

`@SpanAttribute` marks a parameter to be recorded as a span attribute. Use stable, queryable attribute names.

```java
import io.opentelemetry.instrumentation.annotations.SpanAttribute;
import io.opentelemetry.instrumentation.annotations.WithSpan;

@WithSpan("order.submit")
public OrderResult submit(
        @SpanAttribute("order.channel") String channel,
        @SpanAttribute("order.priority") boolean priority) {

    return processOrder(channel, priority);
}
```

The span may contain attributes:

- `order.channel=mobile`
- `order.priority=true`

Only annotate parameters genuinely useful for diagnostics. Do not turn entire request objects, access tokens, passwords, cookies, payment data, or large payloads into span attributes. For high-cardinality IDs like order IDs, weigh investigative value, privacy, and backend cost before recording.

Do not assume every Java type converts identically into attributes. Use scalar types supported by the instrumentation and check documentation for your agent version when recording complex types. If representing an object, extract a few small, safe, explicitly typed values instead of serializing the entire object.

## 5. Combining Annotations with Context and the Current Span

A span created by `@WithSpan` is activated in Context as managed by the instrumentation. Calls inside the method can create child spans via the agent or the OpenTelemetry API.

Business code can add details to the current span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.instrumentation.annotations.WithSpan;

@WithSpan("payment.authorize")
public PaymentResult authorize(PaymentCommand command) {
    Span.current().setAttribute(
        "payment.provider",
        command.provider()
    );

    return paymentClient.authorize(command);
}
```

Here, `@WithSpan` manages the lifecycle of the `payment.authorize` span; the method body only adds an attribute. HTTP client instrumentation can create a child span for the `paymentClient` call if the client library is supported.

Do not store the current span in a Spring singleton field for reuse across requests. Do not end a span owned by annotation instrumentation. If a custom lifecycle is required, create the span manually with a Tracer and manage Scope/end in the span-creating code.

## 6. Instrumenting Methods Without Annotations via Java Agent

Some OpenTelemetry Java Agent versions support configuring method instrumentation to select classes and methods for span creation. A commonly used option is `otel.instrumentation.methods.include`.

Example configuration via system property:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  '-Dotel.instrumentation.methods.include=com.example.orders.OrderService[submit,validate];com.example.inventory.InventoryService[reserve]' \
  -jar application.jar
```

Or via environment variable:

```bash
# POSIX shell
export OTEL_INSTRUMENTATION_METHODS_INCLUDE='com.example.orders.OrderService[submit,validate];com.example.inventory.InventoryService[reserve]'
```

In PowerShell, set the same value with `$env:OTEL_INSTRUMENTATION_METHODS_INCLUDE = 'com.example.orders.OrderService[submit,validate];com.example.inventory.InventoryService[reserve]'`.

The illustrative syntax lists the fully qualified class name followed by methods in square brackets. Multiple class selectors can be separated by semicolons. Check exact syntax, matching limits, and support status in the documentation for the deployed agent version; this is a version-dependent capability and should not be assumed present in every Java Agent release.

Method instrumentation is suitable when:

- You cannot modify the source code of an internal library.
- You want to experiment with tracing for specific methods.
- You need to observe a business point before deciding to add annotations.
- You want to add spans to legacy code without changing binary/source.

Start with a narrow list of methods. Instrumenting too many small methods can produce excessive spans, increase overhead, and clutter traces.

## 7. Choosing Annotations or Method Include?

| Criterion | `@WithSpan` | Method include |
| --- | --- | --- |
| Source code changes | Yes | Not necessarily |
| Specify span name at method | Explicitly declarable via annotation | Follows agent/version rules |
| Attach parameters via annotation | Can use `@SpanAttribute` | Do not assume an equivalent parameter mechanism exists |
| Selection scope | Methods with supported annotations | Configured classes/methods |
| Visibility in code review | Clearly visible at the method | Resides in deployment configuration |
| Best suited for | Team-owned business code | Legacy code or instrumentation trials |

Neither option is universally better. Choose based on source control ownership, deployment requirements, and agent capabilities. If a method is critical and belongs to team-owned code, annotations keep tracing boundaries visible in the code. If temporary observation is needed or source cannot be modified, method include can be more convenient.

## 8. When Fine-Grained Control Is Needed, Use the OpenTelemetry API

Annotations fit simple spans wrapping a method. If you need to add events, conditional attributes, change status, or control asynchronous boundaries, using the Tracer API can be clearer.

```java
Span span = tracer.spanBuilder("order.submit")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.channel", channel);
    span.addEvent("order.validation.started");

    OrderResult result = processOrder();

    span.setAttribute("order.result", "accepted");
    return result;
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

With the manual approach, the application owns the spans it creates and must ensure Scopes close properly and spans end exactly once. Do not combine an annotation and a manual span around the same operation if both describe a single boundary; the trace will contain duplicate spans.

## 9. Exceptions and Method Outcomes

`@WithSpan` instrumentation can observe whether a method completes normally or throws an exception according to the active version's capabilities. With manual spans, the application is responsible for recording exceptions and status based on the operation outcome.

Do not mark a span successful before all work represented by the span has completed. If an exception is handled and the method returns a fallback result, decide the status based on the operation's semantics rather than solely on whether an exception occurred.

If the same exception was already recorded on a child technical span, avoid unnecessarily recording it on every parent span. The business span can record the final outcome or a summary event if helpful for investigation.

## 10. Asynchronous Methods and Span Lifecycle

For methods returning `CompletableFuture`, `CompletionStage`, Reactor `Mono`/`Flux`, or other async types, verify when the specific instrumentation ends the span.

A method can return a publisher/future before the underlying work actually completes. If the span ends immediately when the method returns, it measures only the time to create or return the async object, not the total execution time. Some instrumentations/versions support completion tracking for specific return types; do not assume all async types are supported equally.

For asynchronous tasks:

- Use framework integrations to propagate Context across schedulers/executors if available.
- Verify the span covers the execution duration your team wants to measure.
- If a custom lifecycle is needed, create spans manually and end them upon actual completion/cancellation.
- Do not leave a Scope open on the request thread while a task runs on a worker thread.
- Handle task rejection, exceptions, timeouts, and cancellation so spans are never leaked or ended twice.

## 11. Avoiding Duplicate Spans with Auto-Instrumentation

The Java Agent may already create spans for HTTP servers, HTTP clients, JDBC, messaging, or executors. When adding annotations or method includes, review current traces first to select new boundaries.

Examples:

| Existing Auto Span | New Method Span | Assessment |
| --- | --- | --- |
| HTTP server `POST /orders` | `order.submit` | Adds business context; usually useful |
| HTTP client `POST /payments` | Method wrapping only the HTTP call | Likely duplicate; review scope |
| JDBC query | `order.persist` wrapping multiple persistence steps | Can add value if semantically meaningful |
| Kafka producer | Method calling producer once | Likely duplicates the producer span |

Business spans should wrap a step with distinct meaning. Automatic technical spans describe library boundaries. Both layers can nest if each span answers a different question.

## 12. Span Names, Attributes, and Cardinality

Span names should be stable across invocations. Prefer:

- `order.submit`
- `inventory.reserve`
- `payment.authorize`

Avoid names with dynamic values:

- `order.submit.12345`
- `payment.authorize.user-987`
- `inventory.reserve.sku-ABC`

Dynamic IDs should be considered as attributes if genuinely needed for tracing and permitted for storage. Do not place secrets or personal data in names/attributes.

With `@SpanAttribute`, choose stable keys and consistent types. High-cardinality values can increase indexing and query costs. Do not use span attributes as a payload store.

## 13. Verifying Annotations and Method Instrumentation

After configuring, send a test request through the selected method and verify:

1. The agent starts with the correct JAR and version.
2. The annotation dependency is on the classpath if code uses `@WithSpan`.
3. Annotation-handling instrumentation is supported and not disabled.
4. Method include is configured with the exact syntax for the version.
5. Spans appear with expected names and SpanKinds.
6. Spans have the proper parent matching the current request.
7. Attributes from `@SpanAttribute` have the right names and types.
8. Exceptions are accurately reflected when the method fails.
9. Async spans have a lifecycle matching completion timing.
10. No duplicate spans appear alongside HTTP/JDBC/messaging auto-instrumentation.
11. The Collector receives traces and the backend displays the proper Resource.

If spans do not appear, check agent debug logs in a test environment, method/class names, classloader, module config, and sampler. Spans may have been created but dropped or failed to export; distinguish these cases.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Added `@WithSpan` but no span | Missing Java Agent or annotation instrumentation inactive | Check agent/version and annotation support |
| `@SpanAttribute` does not appear | Parameter not annotated or unsupported type | Check annotation, key, and data type |
| Hard-to-group span names | Dynamic names or unsuitable defaults | Set stable names via annotation or API |
| Method span has no parent | Context not propagated to the method | Check server/client and async propagation |
| Two spans for same HTTP call | Method instrumentation overlaps client instrumentation | Keep technical span; adjust business span boundary |
| Async span ends too early | Instrumentation does not track return type completion | Check version support or manage lifecycle manually |
| Method include has no effect | Syntax or option unsupported in current version | Check Java Agent version documentation |
| Trace has too many tiny spans | Overly broad instrumentation or helper methods | Narrow method list and evaluate diagnostic value |

## 15. Deployment Checklist

- [ ] Confirm Java Agent and instrumentation versions are compatible.
- [ ] Add compatible annotation artifact if using `@WithSpan`/`@SpanAttribute`.
- [ ] Place `@WithSpan` on methods with clear business boundaries.
- [ ] Choose stable span names and appropriate SpanKinds.
- [ ] Annotate only necessary parameters with `@SpanAttribute`.
- [ ] Do not record secrets, large payloads, or unnecessary personal data.
- [ ] Verify method include syntax/version support if used.
- [ ] Limit the number of instrumented methods.
- [ ] Verify parent context and span lifecycle.
- [ ] Test methods returning Futures/Publishers specifically.
- [ ] Avoid duplicate spans with auto-instrumentation.
- [ ] Confirm traces arrive at the Collector and backend.

Annotations and method instrumentation provide ways to declare span boundaries at the method level. `@WithSpan` and `@SpanAttribute` suit team-owned source code; method include is useful when selecting methods via agent config without editing source, if supported by your version. Choosing meaningful methods, setting stable names and attributes, checking async lifecycles, and avoiding overlap with technical instrumentation give Java/Spring Boot traces both business context and automatic detail.
