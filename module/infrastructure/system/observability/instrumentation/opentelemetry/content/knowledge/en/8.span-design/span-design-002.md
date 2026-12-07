# Distinguishing Technical Spans and Business Spans

## Learning Objectives

After this lesson, learners can:

- Distinguish spans created by technical instrumentation from spans describing a business step.
- Choose meaningful span boundaries in Java/Spring Boot applications.
- Design parent-child relationships among HTTP, database, messaging spans, and business spans.
- Create business spans using the OpenTelemetry Java API with appropriate names, kinds, attributes, and lifecycles.
- Decide when to use a span, event, or link; handle errors and asynchronous tasks with proper context.
- Avoid duplicate spans, overly granular traces, high cardinality, and unnecessary telemetry costs.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. Spans are the units of work that make up a trace; how spans are designed determines whether operators can understand which components a request passed through and which business step caused slowness or failure.

The Java agent can automatically create spans for HTTP servers/clients, JDBC, and messaging frameworks. Those spans show how the application received a request, called a dependency, or accessed the database. However, they usually cannot infer business meaning such as "credit limit check", "stock reservation", or "payment authorization". Business spans add that context. When combined properly, a trace shows both the technical path and explains the work the system is performing.

## 1. Spans in a Trace

A span represents a unit of work with a start time and an end time. A span typically has:

- A name describing the operation.
- A span context consisting of a trace ID, span ID, and trace flags.
- A parent span or link relationships with other spans.
- A span kind describing the role of the operation.
- Start/end timestamps, attributes, events, and status.

A trace is a set of related spans, usually connected through parent-child relationships and context propagation. A trace helps answer where a request went; each span helps determine how long a specific step took, which dependency it called, or what outcome it finished with.

Not every method call needs a span. A span is useful when the work boundary is meaningful, has observable duration or outcome, and can help answer an operational question. If a span merely repeats a method name without adding information, it makes the trace longer without aiding investigation.

## 2. Technical Spans

Technical spans describe activity at framework, protocol, or dependency boundaries. They are typically created automatically by the OpenTelemetry Java agent or an instrumentation library.

Examples of technical spans:

| Activity | Common span | Typical span kind |
|---|---|---|
| Receiving an HTTP request | `POST /orders` | `SERVER` |
| Calling another HTTP service | `GET inventory-api/items/{sku}` | `CLIENT` |
| Making an RPC call | RPC service/method name | `CLIENT` or `SERVER` |
| Sending a message | Publish to topic/queue | `PRODUCER` |
| Receiving or processing a message | Consume/process message | `CONSUMER` |
| Accessing a database | JDBC/database operation | `CLIENT` |
| Internal work created by instrumentation | Internal framework operation | `INTERNAL` |

Technical spans generally follow semantic conventions for HTTP, RPC, database, or messaging. As a result, services using the same instrumentation can produce consistent data without each team inventing its own names and attributes.

### 2.1. How Does the Java Agent Create Technical Spans?

The Java agent is loaded with the JVM and instruments libraries within its supported scope. When a request arrives at Spring MVC or an instrumented HTTP client makes a call, the agent can create a span, extract information from the framework, and propagate trace context across communication boundaries.

For example, when `orders-api` receives `POST /orders` and calls `inventory-api`, the agent may create:

```text
SERVER  POST /orders
  CLIENT GET inventory-api/items/{sku}
```

The first span describes the incoming request; the second span describes the outgoing HTTP call. If the application accesses JDBC, the corresponding instrumentation can create an additional database client span. Exact coverage depends on the agent version, framework, and supported libraries.

### 2.2. Value and Limitations of Technical Spans

Technical spans help determine:

- Which service a request reached and what status it returned.
- Which HTTP/RPC or database call has high latency.
- Which dependency returned an error or timed out.
- Whether context was propagated across service boundaries.
- How long a framework operation took.

They do not necessarily reveal why a business action was performed or which step in a business workflow is waiting. For example, a trace might show three database calls and two HTTP calls, without explaining which call belongs to "price calculation", "stock reservation", or "payment authorization".

## 3. Business Spans

A business span describes a meaningful step in the application's workflow. It is typically created manually with the OpenTelemetry API or via an abstraction such as Spring Observation/Micrometer Tracing.

Examples:

- `order.validate`: validate order eligibility.
- `order.reserve`: reserve items in inventory.
- `payment.authorize`: request authorization from a bank or payment gateway.
- `invoice.issue`: issue an invoice.
- `shipment.plan`: plan shipment.

Business spans typically use the `INTERNAL` kind when describing internal work within a service. If a span represents a network or messaging communication operation, use instrumentation and span kinds matching that operation's semantics rather than forcing every span to `INTERNAL`.

### 3.1. When Is a Business Span Needed?

Create a business span when at least one of the following conditions is meaningful:

- The business step has duration that needs to be measured separately.
- It can fail due to a specific business reason or dependency.
- The step combines multiple technical calls and needs an aggregated boundary.
- Operators need to distinguish phases of a workflow.
- There are safe and useful business attributes for diagnosis.

Do not create business spans for every method, getter, mapper, or small helper. Operations that are too small usually lack independent investigative value. Choose steps that operators or product owners can name and understand.

### 3.2. Business Spans Complement Technical Spans

Business spans do not replace HTTP, JDBC, or messaging spans. They provide a higher semantic layer. For example:

```text
SERVER  POST /orders
  INTERNAL order.submit
    INTERNAL order.validate
    CLIENT   GET inventory-api/items/{sku}
    INTERNAL order.calculate_total
    CLIENT   POST payment-api/authorizations
    CLIENT   INSERT orders
```

The trace shows `order.submit` as the overall workflow; child business spans explain the phases; technical spans show the actual dependency calls inside each phase. Parent-child relationships must reflect execution context, not merely a desired workflow diagram.

## 4. Comparing Technical Spans and Business Spans

| Criterion | Technical Span | Business Span |
|---|---|---|
| Purpose | Describe communication, framework, or dependency | Describe a step in the application workflow |
| Creation source | Usually Java agent/instrumentation library | Usually application code or Observation |
| Boundary | HTTP request, RPC, database, message | Validate order, reserve stock, authorize payment |
| Name | Following operation semantic conventions | Following stable business vocabulary |
| Kind | Usually `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER` | Usually `INTERNAL` for internal work |
| Attributes | Method, route, status, database system, destination | Order type, channel, controlled business outcome |
| Data consumers | Platform/SRE/developer | Developer, SRE, and business owners |
| Verification | Against framework, dependencies, and conventions | Against business workflow and investigative questions |

Both span types can coexist in the same trace. A technical span can also carry business attributes when appropriate, but an HTTP or JDBC span should not be overloaded to carry the entire business workflow.

## 5. Designing Boundaries and Parent-Child Relationships

### 5.1. Start from the Questions to Answer

Before creating a span, define the investigative question. Examples:

- Why does order creation take more than two seconds?
- Is the stock reservation step or the payment step slowing down the workflow?
- Did a payment error come from a technical timeout or a business rule rejection?
- Did the request wait in a queue before a worker processed it?

Then identify a measurable boundary and place the span at the start and end of that boundary. Do not place a span merely because a class or method exists.

### 5.2. Use Parent-Child to Describe Nested Work

A child span is normally part of its parent span's work. For example, `order.submit` can be the parent of `order.validate`, `order.reserve`, and client calls. When a parent span is current, subsequent spans created automatically inherit the current context under OpenTelemetry Java's default mechanism.

An HTTP request can have an outermost server span. Business spans created during request handling become child spans. JDBC or HTTP client instrumentations running inside a business span can create further child spans under the current context.

Do not create a synthetic parent span just to force operations into the same tree. If two tasks only have a dependency relationship or jointly process a message batch without a natural parent-child relationship, consider span links.

### 5.3. Avoid Duplicating the Entire Request

The server span usually already covers the HTTP request processing time. Creating a business span `request.handle` with the same start/end times and no added semantics leaves the trace with two nearly identical spans. You can create `order.submit` inside the server span if it is a clear business step, but there is no need to create a second generic span just to re-measure the whole request.

### 5.4. Example Trace of an Order Placement Flow

```mermaid
flowchart TD
    HTTP[SERVER POST /orders]
    SUBMIT[INTERNAL order.submit]
    VALIDATE[INTERNAL order.validate]
    STOCK[CLIENT inventory lookup]
    PAYMENT[INTERNAL payment.authorize]
    PAYAPI[CLIENT payment gateway request]
    SAVE[CLIENT database insert]
    HTTP --> SUBMIT
    SUBMIT --> VALIDATE
    SUBMIT --> STOCK
    SUBMIT --> PAYMENT
    PAYMENT --> PAYAPI
    SUBMIT --> SAVE
```

The diagram illustrates one possible structure. Actual structure depends on the call order and context in the application. If operations run in parallel, do not draw sequential parent-child relationships just because they belong to the same use case.

## 6. Creating Business Spans with the OpenTelemetry Java API

The following example creates a span for the order submission step:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;

public OrderResult submit(OrderRequest request) {
    Span span = tracer.spanBuilder("order.submit")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("app.order.channel", request.channel());
        span.setAttribute("app.order.item_count", (long) request.items().size());

        OrderResult result = orderWorkflow.submit(request);
        span.setAttribute("app.order.outcome", result.outcome());
        return result;
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
```

The example assumes `tracer` is configured and injected from the OpenTelemetry API, and `request` and `result` are application types. `makeCurrent()` sets the span as current within the `Scope`; try-with-resources ensures the previous context is restored; `finally` ensures the span is ended.

By default, `spanBuilder` inherits the current context as its parent if one exists. Therefore, when the method runs inside an HTTP server span, `order.submit` becomes a child of the server span. If the method is called outside any context, the span may become a root span; consider whether that fits your trace model.

### 6.1. Business Span Attributes

Attributes should answer business-related questions, for example:

- `app.order.channel`: order creation channel with a finite set of values.
- `app.order.item_count`: number of items.
- `app.order.outcome`: outcome such as `accepted`, `rejected`, or `pending`.
- `app.payment.provider`: provider type if it does not expose sensitive information.

Do not put order IDs, emails, phone numbers, tokens, or full payloads onto spans by default. Individual IDs have high cardinality; personal data must be protected. If looking up a specific transaction is required, apply clear data policies and access controls, and consider whether structured logs are a better fit.

### 6.2. Business Span Names

Span names should be:

- Short and stable across deployments.
- Descriptive of a verb and object, such as `order.validate`, `payment.authorize`.
- Free of IDs, timestamps, dynamic URLs, or individual outcomes.
- Independent of class/method names if those names lack business meaning.
- Used consistently across services performing the same type of operation when appropriate.

The name `order.submit` can remain stable even if the code is refactored from `OrderService.submit()` to another workflow. Span names reflect observational meaning, not necessarily source code structure.

## 7. When to Use a Span, Event, or Attribute?

Not every milestone inside an operation needs a child span. Events or attributes can keep traces concise.

| Need to describe | Appropriate approach | Example |
|---|---|---|
| A unit of work with its own duration | Child span | `order.validate` |
| A milestone occurring inside a span | Span event | `inventory.reservation_confirmed` |
| A characteristic of the entire operation | Span attribute | `app.order.channel=web` |
| Relationship to another non-parent task | Span link | Batch consumer linking multiple message contexts |

Event example:

```java
span.addEvent("order.validation.completed",
    Attributes.of(
        AttributeKey.stringKey("app.order.validation_result"), "passed"));
```

If validation is just a quick milestone inside `order.submit`, an event may be enough. If validation involves multiple steps, noticeable latency, or needs independent investigation, creating an `order.validate` span is more helpful.

Do not create a span per loop iteration if the number of elements can be large. A summary event or attribute can describe the outcome better without creating thousands of spans.

## 8. Error Handling and Business Outcomes

Technical errors and business outcomes must be distinguished. A declined payment can be a valid outcome under business rules, not necessarily a system error. If every `rejected` outcome sets span status to `ERROR`, error dashboards can misrepresent service health.

Examples:

- Gateway timeout or failed database connection: the technical operation failed to complete; the associated span normally needs to record the error and appropriate status.
- Payment declined due to credit limit: you can record `app.payment.outcome=rejected` and an event explaining the outcome type; it is not necessarily marked as a span error if the request was processed properly according to business logic.
- Validation detecting invalid input: depending on the API contract and semantics, this may be a normal business outcome or an operation error; remain consistent with how the system defines errors.

When an exception causes the operation to fail, use `recordException(error)` and set status to `ERROR`. Do not record full exception messages if they may contain sensitive data. Do not mark a parent span as errored solely because a child span had an error that was handled and the workflow still completed as designed.

## 9. Spans in Asynchronous Tasks and Messaging

### 9.1. Preserving Context Across Thread Boundaries

When a business workflow submits a task to an executor, the current context needs to be captured and restored in the worker. Otherwise, child spans inside the worker can become root spans or attach to a different context.

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.recalculate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();
    try (Scope scope = span.makeCurrent()) {
        recalculationService.recalculate(orderId);
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
```

The example assumes `Context`, `tracer`, `Scope`, and `orderId` exist in the application. Import the corresponding OpenTelemetry types and verify the executor is not already automatically propagated by the agent/framework to avoid double-wrapping context.

Some executors and frameworks are already instrumented by the Java agent for automatic propagation. Before wrapping manually, verify existing instrumentation to avoid duplicate handling or unintended parents.

### 9.2. Producer and Consumer Spans

In messaging, a producer span describes sending a message; a consumer span describes receiving or processing a message. Trace context is injected into message headers and extracted at the consumer to connect both sides.

A business span can sit inside a consumer span, such as `order.fulfill` describing the business logic for processing an `orders.created` message. There is no need to manually create a consumer span if broker instrumentation already creates it; add a child business span if you need to observe the business step.

### 9.3. Span Links for Batches or Multiple Sources

A span has only one parent. If a worker processes a batch of multiple messages belonging to different traces, you should not arbitrarily pick one message as the parent of the whole batch. Span links can link the processing span to multiple source span contexts.

Links are also useful for scheduled or decoupled work where the relationship to the original request is associative rather than a direct parent-child relationship. Clearly document the link meaning with low-cardinality attributes.

## 10. Sampling and the Cost of Business Spans

Every span adds to trace size, exported data volume, and storage/query costs. Business spans are valuable when they clarify workflows; creating too many tiny spans increases costs and hurts trace readability.

Head sampling typically decides whether to keep a trace when the trace/span starts. Therefore, attributes attached after start time cannot alter the initial head sampling decision. Tail sampling can decide after observing the trace, but requires a Collector or processing component capable of grouping spans of the same trace and provisioned with sufficient resources.

If you need to prioritize traces with errors or high latency, design the sampling policy in the right component and determine which attributes are available when the decision is made. Do not create business spans solely to "force" a trace to be retained. Measure span rate, trace size, export rate, and backend cost after adding instrumentation.

## 11. Avoiding Duplicate Instrumentation

An operation can be instrumented by multiple layers:

- The Java agent creates an HTTP client span.
- Spring Observation or Micrometer Tracing also creates a span for the same HTTP client.
- Application code manually creates a custom span wrapping that exact call.

The result can be multiple spans with similar names or durations, leaving readers unsure which span represents the actual operation. Before adding manual spans, inspect current traces with the active agent and framework enabled.

A clear division of responsibility:

| Boundary | Preferred mechanism | Supplement |
|---|---|---|
| HTTP server/client | Chosen Java agent or Spring instrumentation | Business span at use case level, if valuable |
| JDBC/database | JDBC instrumentation | Business span for the workflow step using the data |
| Messaging producer/consumer | Broker instrumentation | Business span inside message processing |
| Business workflow | OpenTelemetry API or Spring Observation | Event for small milestones within the same step |

If using both the Java agent and Spring Observation, clearly designate the instrumentation owner for each boundary. Disable or adjust redundant instrumentation using supported configuration; do not delete necessary technical spans just to make traces look shorter.

## 12. Testing Span Design

Testing should verify trace structure and semantics, not just span count.

### 12.1. Unit Tests for Business Spans

Use SDK testing utilities or an in-memory exporter to verify:

- Spans have stable names and appropriate kinds.
- Spans are created under the right parent context.
- Attributes reflect business outcomes and contain no sensitive data.
- Events are used for small milestones; child spans are used for work with its own duration.
- Spans end on both success and exception paths.
- Status reflects actual errors, without confusing normal business outcomes with technical failures.

### 12.2. Integration Tests with the Java Agent

Run the application in a JVM with the agent attached and send requests through HTTP, database, or messaging. Verify technical spans are present, then verify business spans sit properly inside the trace tree. Compare before/after enabling manual instrumentation to detect duplicate spans.

### 12.3. Testing Asynchronous Paths

Send a request that spawns an executor task or message and confirm context is propagated properly. For multi-message batches, check links instead of an arbitrary single parent. Verify workers do not accidentally inherit another request's context due to thread reuse.

### 12.4. Operational Quality Checks

Observe span count, trace size, latency, export failures, and sampling rate. Verify dashboards can answer the defined business questions. If new spans do not help identify slow steps or error causes, revisit boundaries and attributes.

## 13. Process for Designing Spans for a Use Case

1. **Write investigative questions.** Identify what you need to know when a request is slow or fails.
2. **List existing technical spans.** Run the Java agent or current instrumentation and inspect sample traces.
3. **Break the use case into business steps.** Pick meaningful phases that can be measured independently.
4. **Assign names and kinds.** Use stable names; internal business work typically uses `INTERNAL`.
5. **Design the trace tree.** Let current context determine parent-child; use links for multi-source or decoupled relationships.
6. **Choose attributes/events.** Record helpful investigative data while controlling cardinality and sensitive data.
7. **Define errors and outcomes.** Distinguish technical errors from business outcomes like declined or rejected.
8. **Test with the agent and SDK.** Verify no duplicate spans, correct parents, and complete lifecycles.
9. **Evaluate cost.** Monitor trace size, span rate, sampling, and trace readability.

## 14. Common Misconceptions

- **Because the Java agent already creates HTTP spans, no business spans are needed.** The agent describes technical boundaries; business spans add use-case semantics.
- **Every method needs a span.** Only create spans for units of work with independent investigative value.
- **Business spans replace JDBC or HTTP spans.** Keep technical spans to see dependencies and actual operations.
- **Every business span must be a root span.** When handling a request or message, business spans are usually children of the current context.
- **Span events and child spans are interchangeable.** Events mark milestones; child spans describe a unit of work with its own lifecycle.
- **A rejected outcome is always an error.** Valid business outcomes must be distinguished from technical failures.
- **Async tasks automatically preserve context.** Verify instrumentation or explicitly capture/restore context.
- **More spans in a trace is always better.** Redundant spans increase cost and reduce readability.

## 15. Self-Assessment Checklist

- [ ] I can distinguish technical spans from business spans.
- [ ] I know which technical spans the current Java agent/instrumentation already creates.
- [ ] I only create business spans for business steps with observability value.
- [ ] Span names are stable and free of IDs or per-request dynamic data.
- [ ] Span kinds reflect the role of the operation.
- [ ] Parent-child relationships reflect execution context; links are used for multi-source or decoupled relationships.
- [ ] I choose spans, events, and attributes according to their intended purpose.
- [ ] I distinguish technical errors from valid business outcomes.
- [ ] Context is propagated properly across executors and messaging.
- [ ] I check for duplicate spans, trace size, sampling, and cost after instrumenting.

## Conclusion

Technical spans show how an application communicates with frameworks, databases, HTTP services, and brokers. Business spans explain key workflow steps such as order validation, stock reservation, or payment authorization. Combining both types in the same trace helps operators move from technical symptoms to root causes at the business level. To make traces useful, choose meaningful boundaries, use parent-child or links in the right context, keep names and attributes stable, separate errors from business outcomes, and test for duplicate instrumentation and data cost.
