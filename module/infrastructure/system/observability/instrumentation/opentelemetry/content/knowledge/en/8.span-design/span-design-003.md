# Using Stable Names Instead of Embedding Variable Values

A span name should describe the type of operation occurring, not a single individual execution. A name like `order.load` or `GET /orders/{orderId}` can represent thousands of requests; a name like `GET /orders/94821` changes with every request. Stable names help the backend group operations of the same type, compare processing times, and detect error trends.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, span design must help operators follow requests across Java/Spring Boot services. This lesson focuses on choosing meaningful and stable span names, using route templates and Semantic Conventions, moving variable context to attributes when needed, and checking span name quality in real systems.

## 1. Span Names Represent Operations

A span name is a short label describing the activity measured by the span. It helps readers recognize which step in the trace the span represents and helps backends group spans of the same type.

Good names typically have these characteristics:

- Describe the operation in short, understandable terms.
- Stay identical across requests performing the same type of operation.
- Contain no values specific to a single request or entity instance.
- Align with Semantic Conventions when the span represents a protocol or library with established conventions.
- Follow a consistent structure across services and releases.

Examples in an e-commerce system:

| Operation | Stable span name |
|---|---|
| Validate an order | `order.validate` |
| Load order details | `order.load` |
| Reserve inventory | `inventory.reserve` |
| Authorize payment | `payment.authorize` |
| Call profile API | `GET /customers/{customerId}` |

A span name is not the place to store full context. If operators need to know which order was processed, consider a separate attribute such as `order.id` according to the system's data and cardinality policies. Do not concatenate that ID into the span name.

## 2. Why Not Embed Variable Values in Names?

Suppose a service receives requests to load orders. If the span name includes the order ID, the backend sees many different names for the same operation:

```text
order.load.10001
order.load.10002
order.load.10003
order.load.10004
```

These names introduce no new operation types; they merely split the same operation into many tiny groups. That makes queries harder, reduces the ability to aggregate latency, and clutters the operations list in the observability UI.

```mermaid
flowchart TD
    A[Many requests] --> B{Dynamic value in span name?}
    B -->|Yes| C[Many distinct span names]
    C --> D[Fragmented grouping and queries]
    B -->|No| E[One stable operation name]
    E --> F[Group latency and errors]
    E --> G[Compare behavior over time]
```

Values that should generally be kept out of span names include:

- Order, user, customer, session, or tenant IDs.
- UUIDs, request IDs, trace IDs, or correlation IDs.
- Actual URLs containing path parameters, query strings, or search values.
- Emails, usernames, display names, or request input data.
- Timestamps, sequence numbers, random tokens, or per-call incrementing values.
- Exception messages, SQL statements with literals, or payloads.

Dynamic names can also inadvertently expose sensitive data in operation lists, dashboards, alerts, or query results. Because span names are widely displayed and used for grouping, treat them as metadata that must remain stable and safe.

## 3. Moving Variable Values to Attributes When Actually Needed

Attributes describe the context of a specific span. They are more appropriate than span names for representing values that vary across executions.

For example, instead of creating the name `order.load.10001`, use `order.load` and add an attribute:

```java
Span span = tracer.spanBuilder("order.load")
    .setAttribute("order.id", orderId)
    .setAttribute("order.source", "checkout")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    return orderRepository.load(orderId);
} finally {
    span.end();
}
```

The span name describes the operation; `order.id` describes the entity involved in that execution. However, attributes are not a place to dump arbitrary dynamic data without limits. High-cardinality attributes still increase telemetry size, storage cost, and query complexity. Only keep IDs when there is a concrete investigative need, with access controls and retention limits.

Prefer attributes with a bounded set of values such as `order.source`, `payment.method`, `outcome`, or `retry.reason` if they support operational questions. Avoid putting emails, tokens, card numbers, request bodies, or personal data into span attributes.

## 4. Using Route Templates for HTTP Spans

HTTP server spans should use a route template instead of the actual URL. A route template represents the endpoint structure and stays constant when path parameter values change.

| Actual URL | Route template | Usable span name |
|---|---|---|
| `/orders/10001` | `/orders/{orderId}` | `GET /orders/{orderId}` |
| `/orders/10002` | `/orders/{orderId}` | `GET /orders/{orderId}` |
| `/customers/42/profile` | `/customers/{customerId}/profile` | `GET /customers/{customerId}/profile` |
| `/search?q=keyboard` | `/search` | `GET /search` |

According to HTTP Semantic Conventions, the server span name typically combines the HTTP method with the normalized route when the route is available. The `http.route` attribute also uses the route template. If the framework cannot determine a route, use a stable fallback name and avoid substituting the raw path with IDs.

In Spring MVC, compatible instrumentation can usually extract the route template from the controller mapping. For example:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    @GetMapping("/{orderId}")
    OrderResponse getOrder(@PathVariable String orderId) {
        return orderService.get(orderId);
    }
}
```

Automatic HTTP instrumentation typically creates the server span and attaches standard HTTP attributes. You do not need to manually create another server span just to set a name. If you need a business span, create a child span with a stable name like `order.load`.

Do not use raw URLs or query strings as span names. Query strings can contain search keywords, tokens, or personal information. If a query value is genuinely needed for diagnosis, evaluate sensitivity and cardinality separately before adding it to an attribute.

## 5. Following Semantic Conventions

Semantic Conventions standardize span names and attributes for common technologies. When instrumentation already provides spans following a convention, keep that naming scheme so data across services can be compared.

Examples of stable operation names:

| Span type | Naming approach |
|---|---|
| HTTP server | HTTP method + route template, e.g. `GET /orders/{orderId}` |
| HTTP client | HTTP method + target/route according to convention and available info |
| Database | Operation name or stable query form according to database conventions |
| RPC | Stable service/method name, e.g. `inventory.v1.Inventory/Reserve` |
| Messaging | Send/receive operation name with stable destination according to convention |
| Internal business | Namespaced operation name, e.g. `payment.authorize` |

Do not invent a custom naming scheme for HTTP or databases if the active instrumentation already follows conventions. Before changing automatic span names, check the instrumentation version and corresponding conventions to avoid creating inconsistencies across services.

## 6. Naming Rules for Business Spans

For application-created spans, you can use a short structure based on business domain and operation verb:

```text
<domain>.<operation>
```

Examples:

```text
order.validate
order.calculate-total
inventory.reserve
inventory.release
payment.authorize
payment.refund
shipment.create-label
```

Adopt one convention across the codebase:

1. Use the business domain or component name as the prefix.
2. Use a verb expressing the operation.
3. Keep lowercase and separators consistent.
4. Do not include IDs, timestamps, usernames, or input data.
5. Do not embed success/failure outcomes in the name; use status or an attribute like `outcome` when needed.
6. Do not put retry counts in the name; record them via events or an attribute with an appropriate value set.

The name `payment.authorize` remains the same whether the call succeeds, is declined, or times out. The outcome of each execution is expressed through status, exception events, and appropriate attributes.

## 7. Java/Spring Boot Example: Stable Names and Separate Attributes

The example below creates a business span for the payment authorization step. The span name is always `payment.authorize`; payment method and outcome are recorded as attributes:

```java
@Service
class PaymentService {
    private final Tracer tracer;
    private final PaymentGateway gateway;

    PaymentService(OpenTelemetry openTelemetry, PaymentGateway gateway) {
        this.tracer = openTelemetry.getTracer("com.example.payment");
        this.gateway = gateway;
    }

    PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize")
            .setAttribute("payment.method", command.method())
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            PaymentResult result = gateway.authorize(command);
            span.setAttribute("payment.outcome", result.outcome());
            return result;
        } catch (PaymentGatewayException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Payment authorization failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

The constructor receives the shared `OpenTelemetry` instance provided by the Spring Boot starter or SDK configuration. Do not create a new provider inside the service. If `PaymentGateway` already has spans created by HTTP client instrumentation, the `payment.authorize` span serves as the higher-level business operation.

If you need to store a transaction reference code for investigation, add the attribute only after evaluating data policy and cardinality. Do not put card numbers, access tokens, or sensitive payment data into span names or attributes.

## 8. Naming Spans When Full Information Is Unknown at Start

Sometimes instrumentation only learns the specific operation after partial execution. You can start with a stable name and update the name later if needed to clarify the operation type, provided the final name remains a low-cardinality template.

For example, a worker processing several known task types from a message type:

```java
Span span = tracer.spanBuilder("job.process").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("job.type", job.type());
    process(job);
} finally {
    span.end();
}
```

Here `job.process` is a generic name; `job.type` is a classification attribute. If there are only a few stably defined job types, you can consider separate names like `job.reconcile` or `job.cleanup`. Do not derive names directly from message payloads or user-controlled data.

The `Span.updateName(...)` API exists in the OpenTelemetry Tracing API to update the name of an open span. However, this update must not be used to attach IDs or dynamic data to the name. If renaming is needed, the new value must still represent a stable, groupable operation.

## 9. Span Names, Attributes, and Metric Cardinality

Span names and metric attributes serve different roles. Span names identify operations; metric attributes partition measurements into time series. Tracing backends can index span names for grouping and querying, whereas metric backends are particularly sensitive to the number of attribute combinations.

| Signal element | Should contain | Avoid containing |
|---|---|---|
| Span name | Stable operation name/route template | IDs, actual URLs, queries, timestamps, input data |
| Span attributes | Controlled context needed for investigation | Secrets, PII, payloads; unnecessary IDs |
| Metric attributes | Dimensions with small value sets | User IDs, order IDs, request IDs, dynamic URLs |
| Log body | Clear events and necessary information | Tokens, passwords, sensitive payloads |

Moving an ID from a span name to an attribute keeps the name stable, but does not automatically make that attribute safe or free. Consider the number of distinct values, query frequency, access permissions, and retention period. For metrics, prefer dimensions with finite value sets; for traces, only retain IDs when there is a clear investigative rationale.

## 10. Checking Span Name Quality

You can review span names using a representative set of requests and the data received by the backend:

1. Send multiple requests to the same route with different IDs and query parameters.
2. Confirm requests for the same operation share the same span name.
3. Verify route templates do not contain actual path parameter values.
4. Search for span names containing UUIDs, long numbers, emails, timestamps, or query strings.
5. Compare span names across replicas and release versions.
6. Verify necessary attributes are attached at the right places and contain no secrets/PII.
7. Verify dashboards can group latency, error rate, and throughput by operation.

| Symptom | Possible cause | Remediation |
|---|---|---|
| Thousands of nearly identical span names | ID or path parameter concatenated into name | Replace with operation name or route template |
| Span name contains query string | Raw URL used as name | Use method + route template |
| Span name changes every release even when operation is unchanged | Build number or version embedded in name | Move version to Resource `service.version` |
| Cannot distinguish business steps | All spans share a generic name like `process` | Use stable namespaces and verbs |
| Dashboards struggle to group results | Inconsistent naming styles for the same operation | Standardize naming conventions and update instrumentation |
| Span name leaks data | Input or identifying info inserted into name | Remove sensitive data and check storage pipeline |

## 11. Workflow for Applying in the Module

When designing spans for a Java/Spring Boot application:

1. List meaningful operations in the request flow, such as `order.validate`, `inventory.reserve`, and `payment.authorize`.
2. For HTTP/RPC/database/messaging, check Semantic Conventions and the automatic instrumentation in use.
3. Choose stable names independent of per-request IDs or data.
4. Use route templates instead of raw URLs in HTTP server spans.
5. Move necessary variable context to controlled attributes.
6. Evaluate cardinality, access controls, and sensitive data before exporting.
7. Test multiple requests with different inputs to confirm span names remain stable.
8. Use the same conventions across services so traces and dashboards stay readable.

## 12. Key Takeaways

- A span name represents an operation type, not a specific execution instance.
- Do not embed IDs, UUIDs, raw URLs, query strings, timestamps, or user data in names.
- Use route templates and Semantic Conventions for HTTP, RPC, database, and messaging spans.
- Use attributes for variable context when genuinely needed, while controlling cardinality and sensitive data.
- Keep business names short, stable, and consistent across services.
- Put application versions in Resource `service.version`, not by appending build numbers to span names.
- Test with varying requests to confirm the same operation always produces the same span name.
