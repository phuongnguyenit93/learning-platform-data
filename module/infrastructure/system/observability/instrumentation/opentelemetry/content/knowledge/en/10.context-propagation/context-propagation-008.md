# Distinguishing Baggage, ContextKey, and Span Attributes

OpenTelemetry Java offers multiple ways to carry contextual data, each serving a distinct scope. **Baggage** carries key-value pairs that can be propagated across service boundaries. **ContextKey** stores typed values within the current process's Context. **Span attributes** describe a specific span and are exported with that span's telemetry.

The three mechanisms can work together, but they are not interchangeable. Choosing the right one sends the right data to the right place, prevents leaking information via HTTP headers, and keeps traces easy to analyze.

## 1. Quick comparison

| Mechanism | Primary scope | Automatically propagated to other services? | Exported as telemetry? |
| --- | --- | --- | --- |
| Baggage | Context that needs to travel with a request across services | Yes, if the corresponding propagator is configured | Does not automatically become a span attribute |
| ContextKey | Internal data within the same process | No; follows Context only within the process | Not exported automatically |
| Span attributes | A single specific span | Not automatically propagated to other services | Yes, alongside the span |

For example, an incoming request to `order-service` might carry flow-classification info:

- `Baggage`: `request.class=priority` if downstream services also need to know this classification.
- `ContextKey`: an internal object like `RequestPolicy` or a control flag within the same JVM.
- `Span attribute`: `request.class=priority` on spans that need to be queried in the backend.

The same logical value may appear in multiple mechanisms when there is a clear purpose. Copying must be done explicitly; OpenTelemetry does not automatically turn every `ContextKey` or Baggage entry into span attributes.

## 2. Baggage: contextual data that can propagate across services

Baggage is a set of key-value pairs attached to Context. It is suited for small, controlled data that must be propagated across multiple components in an execution flow.

Examples:

- Request classification such as `request.class=priority`.
- Processing group or tenant tier if permitted by policy.
- A non-sensitive campaign code needed by downstream services.
- Metadata for routing or applying policies permitted for propagation.

Baggage is not a place to store an entire request, large business data, or secrets. Baggage values can be placed into HTTP headers or message metadata, so treat it as data that can leave the process and traverse multiple systems.

### 2.1 Creating Baggage and storing it in Context

Example creating baggage in Java:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Baggage baggage = Baggage.builder()
    .put("request.class", "priority")
    .put("tenant.tier", "gold")
    .build();

Context contextWithBaggage =
    baggage.storeInContext(Context.current());

try (Scope scope = contextWithBaggage.makeCurrent()) {
    processOrder();
}
```

Baggage is constructed independently and then stored into Context. When the Context is activated, code executing inside the Scope can access the current baggage. Closing the Scope restores the previous Context.

In a Spring Boot application, creating baggage should happen at an appropriate boundary, such as after authentication and input metadata validation. Do not directly trust client-supplied values if those values can influence authorization or routing.

### 2.2 Reading current Baggage

Values can be read using `Baggage.current()`:

```java
Baggage currentBaggage = Baggage.current();

String requestClass =
    currentBaggage.getEntryValue("request.class");

if (requestClass != null) {
    applyRequestPolicy(requestClass);
}
```

If the key is absent, the return value may be `null`; handle missing values cleanly. Baggage is request-carried metadata, not a source of identity verification. Never use an externally provided baggage value as proof that the caller is authorized.

### 2.3 How is Baggage propagated over HTTP?

For baggage to cross service boundaries, a baggage-capable propagator is required. With W3C Baggage, key-value pairs are encoded in the HTTP `baggage` header. Trace context is normally propagated separately in `traceparent`.

Illustrative header example:

```http
traceparent: 00-<trace-id>-<parent-span-id>-01
baggage: request.class=priority,tenant.tier=gold
```

When a service receives a request, instrumentation or the propagator extracts headers and loads baggage into the request Context. When the service calls another service, the propagator injects the current baggage into the outbound request if that format is enabled.

Overview flow:

```mermaid
sequenceDiagram
    participant Client
    participant Order as order-service
    participant Payment as payment-service
    Client->>Order: HTTP request
    Note over Order: Extract trace context and baggage
    Order->>Payment: HTTP request + traceparent + baggage
    Note over Payment: Extract into new Context
    Payment-->>Order: Response
    Order-->>Client: Response
```

Baggage is propagated only if the corresponding propagator is configured and instrumentation uses it. Simply constructing a `Baggage` object in Java is not enough to ensure headers are sent.

## 3. ContextKey: internal in-process data

`ContextKey` is a typed key used to store and retrieve values from OpenTelemetry Context. It is useful for data supporting internal execution, especially when passing information down the call stack or across asynchronous tasks that capture Context.

Examples that can be stored:

- A validated internal policy object.
- A classification label used only within a single process.
- An internal correlation object that does not need to go over the network.
- A value for helpers or libraries within the call chain.

`ContextKey` is not a cross-service transport protocol. When HTTP client instrumentation injects trace context, custom `ContextKey` entries do not automatically appear in headers.

### 3.1 Declaring a typed ContextKey

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;

private static final ContextKey<String> REQUEST_CLASS =
    ContextKey.named("request.class");

Context context = Context.current()
    .with(REQUEST_CLASS, "priority");

try (Scope scope = context.makeCurrent()) {
    String requestClass = Context.current().get(REQUEST_CLASS);
    processOrder(requestClass);
}
```

`ContextKey` preserves type safety when reading and writing. The key name helps identify the value inside Context, but does not turn it into a telemetry attribute or baggage.

Declare keys in a stable location and reuse the exact same key across components that share the data. Avoid creating multiple distinct `ContextKey` instances for the same purpose or with confusing names.

### 3.2 ContextKey across asynchronous tasks

`ContextKey` travels with a Context snapshot. When Context is captured and a Runnable is wrapped with `Context.wrap(...)`, the worker can read that value while the task executes.

```java
Context taskContext = Context.current()
    .with(REQUEST_CLASS, "priority");

executor.execute(taskContext.wrap(() -> {
    String requestClass = Context.current().get(REQUEST_CLASS);
    generateReport(requestClass);
}));
```

The Context wrapper activates the snapshot on the worker and restores the previous Context when the Runnable finishes. The Scope is managed by the wrapper. Never transfer an already open Scope from a request thread onto a worker thread.

### 3.3 ContextKey does not automatically cross HTTP

Suppose `REQUEST_CLASS` holds `priority`. When the application calls another service, this value is not automatically serialized into an HTTP header. If the destination service needs the data, choose an explicit transport mechanism:

- Place the data into Baggage if it is appropriate and permitted for cross-service propagation.
- Place it into a dedicated header or message metadata if it is part of the application contract.
- Do not propagate it if the data is only needed for internal processing.

Do not assume every value stored in Context is transmitted by propagators. Propagators handle only the data types and formats they are designed to support.

## 4. Span attributes: data describing a span

Span attributes are key-value pairs attached to a span. They help operators search and analyze specific operations in a trace backend.

Example:

```java
Span span = Span.current();

if (span.getSpanContext().isValid()) {
    span.setAttribute("request.class", "priority");
    span.setAttribute("order.channel", "mobile");
}
```

These attributes are stored with the span and exported through the trace pipeline if the span is recorded and exported. They are not automatically propagated to the next service like baggage.

Span attributes suit operation-descriptive information:

- HTTP method or route per semantic conventions.
- Outcome of a business step.
- Error category.
- Order processing channel.
- Retry count or an observable state.

Avoid placing large payloads, secrets, or unnecessary personal data into attributes. Attributes with continuously changing values must also be evaluated for cardinality and query cost.

### 4.1 Attributes do not automatically become Context

When calling:

```java
span.setAttribute("request.class", "priority");
```

the value is attached to that specific span. This call does not update Baggage, create a `ContextKey`, or modify the current Context.

If child spans need the same information, you can:

- Read the value from current Baggage or `ContextKey` and attach it explicitly to child spans.
- Design instrumentation to attach attributes on the exact spans where needed.
- Use Resource if the data truly describes the telemetry-emitting entity rather than an individual request.

Do not automatically copy every parent span attribute onto child spans. Each span should carry attributes meaningful to the operation it represents.

## 5. The same information may be needed in multiple scopes

Suppose `request.class=priority` is determined in `order-service`. The service needs this value for internal processing, wants to pass it to `payment-service`, and wants to search traces in the backend.

You can use all three mechanisms according to purpose:

| Purpose | Mechanism | Usage |
| --- | --- | --- |
| Propagate to payment-service | Baggage | Put key-value into Context and enable baggage propagator |
| Read in helpers within the same JVM | ContextKey | Store typed value in the current Context |
| Search requests in trace backend | Span attribute | Attach attribute onto the appropriate spans |

These are three deliberate representations of the same business concept. Ensure they originate from a trusted data source and follow clear synchronization rules. If the value changes mid-processing, decide whether downstream services and already-created spans should retain the original value or the updated one.

## 6. Baggage is neither span attributes nor Resource

Three data types are frequently confused:

| Concept | Description | Example |
| --- | --- | --- |
| Resource attributes | Entity emitting telemetry | `service.name=order-service` |
| Baggage | Metadata propagated with Context across services | `request.class=priority` |
| Span attributes | Details of a single operation | `order.result=accepted` |

Resource typically describes the service, instance, version, or environment. Baggage describes metadata that must accompany the execution flow. Span attributes describe a specific operation.

Do not put `request.id` or `request.class` into Resource merely because they apply to every span of a request. Resource does not represent a request; it represents the telemetry source.

## 7. Configuring propagators in OpenTelemetry Java

For trace context and baggage to travel over HTTP, the SDK or Java agent must configure appropriate propagators. W3C Trace Context handles trace identifiers and sampling flags; W3C Baggage handles baggage pairs.

In environments using the Java agent, the propagator list can be configured via environment variable:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

With a manually configured SDK, ensure the desired propagators are selected in the OpenTelemetry setup. Do not configure the Baggage API while omitting the propagator if you expect baggage to travel over the network.

When using HTTP client/server instrumentation, the agent or library performs inject/extract using the configured propagators. For custom transports or uninstrumented message brokers, the application must integrate `TextMapPropagator` with the corresponding carrier and getter/setter.

### 7.1 Testing propagation end-to-end

A useful verification flow:

1. Create baggage at the entry boundary of the first service.
2. Confirm `Baggage.current()` reads the key during request handling.
3. Call a downstream service via an instrumented HTTP client.
4. Inspect the request to verify the `baggage` header matches configuration.
5. Confirm the downstream service extracts the value.
6. Verify span attributes appear only on spans where the application explicitly attached them.
7. Confirm `ContextKey` does not appear in headers without an explicit propagation mechanism.

If traces link correctly but baggage fails to arrive downstream, inspect propagators and header configuration. Trace Context and Baggage are two separate data types; seeing `traceparent` transmitted does not prove baggage is also being transmitted.

## 8. Security and privacy of Baggage

Baggage can traverse multiple services and intermediaries. A value added early in the flow can appear in request headers across many hops. Thus, treat baggage as data observable by every component receiving the request.

Never put into baggage:

- Access tokens, refresh tokens, session cookies, or API keys.
- Passwords, secret keys, or authentication credentials.
- Emails, phone numbers, addresses, or personal data without proper justification and controls.
- Large payloads or unnecessary business data.
- Client-supplied values that could be abused to bypass policies.

Principles:

- Allowlist only keys that genuinely need to be propagated.
- Validate and normalize values at trust boundaries.
- Cap the number of keys and total size.
- Consider stripping baggage when crossing partner or external boundaries.
- Never use baggage to decide access permissions or authenticate users.
- Avoid logging all baggage into logs or spans by default.

Baggage affects header size and may be rejected by proxies or servers when limits are exceeded. Keep data small, stable, and well-defined in purpose.

## 9. Cardinality and cost

Baggage does not automatically generate metric series, but if an application copies baggage values into metric attributes, high-distinctness values can cause cardinality to explode. Span attributes can also increase storage and query costs, especially when holding unique IDs or large strings.

Examples:

- `request.class=priority|standard`: small value set, usually easy to control.
- `tenant.id` with millions of tenants: evaluate carefully before adding to metric dimensions.
- `request.id` unique per request: unsuitable as a metric attribute.
- `user.email`: potentially sensitive and should not be put into baggage or telemetry unnecessarily.

Choose Baggage when metadata needs propagation, not to turn every value into a backend dimension. Choose span attributes when investigating spans, not to replace a business data store.

## 10. Example combining all three mechanisms in Spring Boot

Suppose an incoming request has been authenticated at `order-service`. The application wants to:

- Propagate `request.class` to the payment service.
- Keep an internal policy object along the call chain.
- Search request-handling spans by `request.class`.

Illustrative example:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.ContextKey;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final ContextKey<RequestPolicy> REQUEST_POLICY =
        ContextKey.named("request.policy");

    private final PaymentClient paymentClient;

    public OrderService(PaymentClient paymentClient) {
        this.paymentClient = paymentClient;
    }

    public PaymentResult submit(
            Order order,
            RequestPolicy validatedPolicy) {

        Baggage baggage = Baggage.builder()
            .put("request.class", validatedPolicy.requestClass())
            .build();

        Context context = baggage.storeInContext(Context.current())
            .with(REQUEST_POLICY, validatedPolicy);

        try (Scope scope = context.makeCurrent()) {
            Span currentSpan = Span.current();

            if (currentSpan.getSpanContext().isValid()) {
                currentSpan.setAttribute(
                    "request.class",
                    validatedPolicy.requestClass()
                );
            }

            RequestPolicy policy =
                Context.current().get(REQUEST_POLICY);

            return paymentClient.authorize(order, policy);
        }
    }
}
```

In this example:

- Baggage holds the value to propagate across services if the baggage propagator is enabled.
- `ContextKey` holds the `RequestPolicy` object for internal in-process handling.
- The span attribute records the request classification on the current span for backend search.
- The Scope activates the Context only for the duration of the method execution.

This example assumes `validatedPolicy` has been validated and `PaymentClient` uses HTTP client instrumentation or a suitable propagation mechanism. Do not send the entire policy object over baggage; choose only the small value needed downstream.

## 11. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming ContextKey automatically crosses HTTP | Destination service never receives the value | Use Baggage or an explicit header/message contract |
| Assuming Span attributes automatically inject into requests | Downstream lacks expected metadata | Set Baggage and configure the propagator |
| Using Baggage API but forgetting the propagator | Baggage does not propagate across services | Configure `tracecontext,baggage` and inspect headers |
| Putting tokens into Baggage | Secrets leak across multiple hops | Never pass credentials in baggage |
| Copying all Baggage into span attributes | Telemetry bloats, leaks data, and raises cardinality | Allowlist only useful keys |
| Using Resource for request metadata | Telemetry source is misdescribed | Use Baggage or span attributes |
| Using Baggage as an authorization mechanism | Metadata can be spoofed or tampered with | Use verified identity and authorization |
| Using span attributes instead of ContextKey | Internal data pollutes telemetry unnecessarily | Use ContextKey for data needed only inside the JVM |

## 12. Selection checklist

- [ ] Does the data need to cross to another service? If so, consider Baggage or contract metadata.
- [ ] Is the data only needed within the same JVM? Use `ContextKey` or an appropriate internal context mechanism.
- [ ] Does the data need to be searched/analyzed on a span? Use span attributes.
- [ ] Is the baggage propagator configured and verified end-to-end?
- [ ] Are baggage values validated, allowlisted, and size-limited?
- [ ] Does `ContextKey` have a consistent name and data type?
- [ ] Do span attributes follow semantic conventions where applicable?
- [ ] Have sensitive or high-cardinality values been avoided?
- [ ] Does Resource contain only attributes describing the telemetry-emitting entity?
- [ ] Have you verified `ContextKey` does not leak into HTTP headers and span attributes are not automatically propagated?

Baggage, `ContextKey`, and span attributes solve three distinct needs: propagating metadata across services, sharing data within a process, and describing operations in telemetry. Choosing the right scope lets Java/Spring Boot applications maintain cross-service context while keeping internal data clean, traces easy to analyze, and security boundaries clear.
