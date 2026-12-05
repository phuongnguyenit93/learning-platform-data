# Relationship Between One Trace and Multiple Modules

In a Spring Boot application built with **Spring Modulith**, a single business request typically traverses multiple *application modules* before completing. For example, placing an order starts in the `order` module, calls `inventory` to reserve stock, calls `payment` to capture funds, and publishes an event for `notification`. The modules have distinct architectural boundaries yet can all run inside the **same application process**.

**One trace** describes the execution journey of a single operation through those steps; **one module** describes code-ownership boundaries and business responsibilities. Consequently, the relationship between the two concepts is that **one trace can contain multiple spans belonging to multiple modules**, rather than each module having an independent trace.

After this lesson, you will be able to:

- Distinguish `trace`, `span`, `traceId`, parent–child relationships between spans, and application module identity.
- Read a trace crossing multiple modules within the same Spring Boot application.
- Explain when synchronous calls stay in the same trace and why asynchronous work can break observability linkage.
- Combine the module graph, Actuator, Micrometer Tracing, logs, and event metrics to verify module boundaries at runtime.
- Recognize tracing limitations: a missing span does not mean no call occurred; sharing a trace does not by itself prove valid architecture.

## 1. Two Perspectives: Module Structure and Execution Journey

Spring Modulith organizes an application into application modules. Typically, business packages directly beneath the application root package are detected as modules, each with a public API and internal implementation. Spring Modulith can analyze dependencies to produce a **module graph** and verify declared boundaries.

The module graph answers: **"Which module is allowed to depend on which?"** Tracing answers a different question: **"Which work did this specific request execute, in what order, and how long did it take?"**

Example simple structure:

```text
com.example.shop
├── order          # Receives and orchestrates orders
├── inventory      # Checks and reserves stock
├── payment        # Processes payments
└── notification   # Sends notifications
```

A business flow can be illustrated as follows:

```mermaid
flowchart LR
    HTTP[POST /orders] --> O[order]
    O -->|calls public API| I[inventory]
    O -->|calls public API| P[payment]
    O -.->|publishes OrderPlaced| N[notification]
```

This diagram is an **illustrative business flow**, not proof that every execution invokes every module. Solid arrows represent synchronous calls; the dashed arrow represents event-driven processing, which may happen after the order transaction completes.

| Subject | What does it represent? | Which question does it answer? |
| --- | --- | --- |
| Application module | Code boundaries, exposed API, and business responsibility | Who owns the capability? Which dependencies are valid? |
| Trace | An execution journey that may span multiple components | Which steps did this request pass through? |
| Span | A measured operation within a trace, with start/end times and context | Which step was slow or failed? Who invoked it? |
| Module graph | Dependency relationship diagram at the architectural level | How are modules connected? |

A single trace can contain multiple spans within the same module, and a span can describe an infrastructure operation not tied to any specific business module. Therefore, there is no fixed one-to-one mapping between modules and spans.

## 2. Traces, Spans, and Module Footprints

In a distributed tracing model based on Micrometer Tracing and OpenTelemetry, common fields include:

- **`traceId`**: identifier grouping all spans belonging to the same trace.
- **`spanId`**: unique identifier of an individual span.
- **`parentSpanId`**: links a span to its parent operation when a parent–child relationship exists.
- **Span name and duration**: describes the measured work, such as `order.place` or an HTTP call.
- **Attributes/tags**: extra context such as operation name, outcome, span kind, application name, or module name if supplied by instrumentation.

Suppose a request creates trace `8f19...c42a`. The observability UI might display a span tree like this:

```text
Trace 8f19...c42a
└── HTTP POST /orders                  [service: shop-app]
    └── order.place                    [module: order]
        ├── inventory.reserve          [module: inventory]
        ├── payment.capture            [module: payment]
        └── event.publish OrderPlaced  [module: order]
```

In this example, the spans share the **same `traceId`** but have **different `spanId`s**. `inventory.reserve` and `payment.capture` are child spans of the orchestration step in `order`; returning to `order` after each call does not start a new trace.

This is an **illustrative trace**: actual span names, span counts, and `module` attributes depend on library versions, Spring Modulith observability setup, Micrometer/Tracing configuration, and custom application observations. Do not assume every Java method or every module boundary automatically emits a span.

### Same Process, Multiple Modules

Do not equate "distributed tracing" with requiring multiple microservices. A Modulith application may deploy under a **single `service.name`** while a trace still crosses multiple modules inside the same JVM. If a module calls an external service, the trace can also span **multiple `service.name`s**, provided trace context propagates and the downstream service participates in tracing.

During analysis, treat `service.name` as the deployment unit's identity, and the application module name (when attached to spans) as the business boundary inside that unit. They operate at two different levels.

### Span Relationships Reveal the Call Path

Seeing spans tagged `order`, `inventory`, and `payment` in the same trace tells you those operations relate to one journey. To determine **who called whom**, also inspect `parentSpanId`, timestamps, and operation types; filtering by module name alone cannot establish call direction.

For instance, `order` might call `inventory` twice in a single trace: first to check stock and later to confirm reservation. The same module then appears across multiple branches or positions in the span tree. If instrumentation only captures HTTP and not inter-bean calls, a trace might show only one HTTP span even though multiple modules executed inside.

## 3. Example: An Order Request Spanning Modules

Consider this synchronous flow:

1. `OrderController` receives `POST /orders`.
2. `order` calls `inventory`'s public API to reserve stock.
3. `order` calls `payment`'s public API to capture payment.
4. `order` saves state and publishes `OrderPlaced` for other modules to handle.

During the synchronous phase, the active observation/span typically lives in the executing thread's context. If calls to `inventory` or `payment` are instrumented, new spans can use the active span as parent and preserve the same `traceId`. Tracing records execution; **Spring Modulith does not need to turn each module into a microservice** to achieve this.

You can add a business observation using Micrometer so `order.place` stands out clearly in the trace:

```java
// Illustrative code: PlaceOrder, InventoryPort, PaymentPort,
// and OrderPlaced belong to the application's business API.
@Service
class OrderService {

    private final InventoryPort inventory;
    private final PaymentPort payment;
    private final ApplicationEventPublisher events;
    private final ObservationRegistry observations;

    OrderService(InventoryPort inventory, PaymentPort payment,
            ApplicationEventPublisher events, ObservationRegistry observations) {
        this.inventory = inventory;
        this.payment = payment;
        this.events = events;
        this.observations = observations;
    }

    void place(PlaceOrder command) {
        Observation.createNotStarted("order.place", observations)
                .lowCardinalityKeyValue("app.module", "order")
                .observe(() -> {
                    inventory.reserve(command.orderId());
                    payment.capture(command.orderId());
                    events.publishEvent(new OrderPlaced(command.orderId()));
                });
    }
}
```

`Observation` is an application-level observability API. When appropriate Micrometer handlers are configured, an observation can yield metrics and/or spans; **calling `Observation` does not by itself guarantee trace data is exported to a backend**. The `app.module` key here is a **custom attribute chosen for this example**, not a mandatory default tag name from Spring Modulith. For calls already auto-instrumented by Spring Modulith, inspect traces before adding manual spans to avoid duplicate instrumentation.

The `notification` module can react to the event with a listener:

```java
@Component
class OrderNotificationListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Send notification for the corresponding order.
    }
}
```

Spring Modulith's `@ApplicationModuleListener` supports module-boundary event handling and typically runs asynchronously in connection with a transaction. **Never infer that the listener is guaranteed to belong to the same trace as `POST /orders`**: inspect context propagation between event publication and consumption as well as actual timing and transactions.

## 4. When Do Multiple Modules Share the Same Trace?

The deciding factor is not the number of modules, but the **continuity of tracing context**.

| Scenario | Typical observation | What to check |
| --- | --- | --- |
| Synchronous calls between beans/modules on the same thread | Instrumented spans can form parent–child links with the same `traceId` | Are observations/spans present at the boundaries you care about? |
| HTTP call to another application | Client/server spans can sit in the same distributed trace | Header propagation, tracing config on both sides, and sampling |
| Offloading to `@Async` or an executor | Spans on the new thread may lose linkage to earlier spans | Is context capture/restore configured at the thread handoff? |
| Async event processing in Modulith | Listener may continue the old trace or start a new one | Is context propagated across event dispatch/handling? |
| Sending via message broker, delayed work, or retries | May start a new trace, sometimes with a span link to the prior trace | Message-header propagation, retention windows, and consumer semantics |
| Unsampled or uninstrumented paths | Some spans/traces never appear | Sampling, exporter, collector, and instrumentation coverage |

### Synchronous Calls: Preserving Active Context

Suppose `order.place` currently has active span `S1`. When `inventory.reserve` starts span `S2` in the same context, `S2` inherits the `traceId` and references `S1` as its parent span. After `S2` finishes, execution returns to `S1`. The same mechanism repeats for `payment`.

However, simply **calling a method across a module boundary** does not guarantee a new span. If the method is not instrumented, the operation executes normally without creating a separate entry in the tracing UI.

### Asynchronous Calls: Tracing Context Can Break

When switching from the HTTP worker thread to a background task thread, thread-local context does not automatically follow in every configuration. The outcome can diverge:

```mermaid
flowchart TB
    A[HTTP /orders - trace T1] --> B[order.publish OrderPlaced - T1]
    B --> C{Is tracing context propagated?}
    C -->|Yes| D[notification.handle - continues T1]
    C -->|No| E[notification.handle - trace T2 or no span]
```

To preserve linkage, use context propagation supported by your Spring/Micrometer stack, such as configuring an executor with `ContextPropagatingTaskDecorator` on supported Spring Framework versions, or capturing/restoring `ContextSnapshot` at the exact thread boundary. With queues/brokers, trace context typically must travel via standards like W3C Trace Context in message headers. These mechanisms depend on library versions, executor types, instrumentation, and execution lifecycle; **simply adding `@Async` does not guarantee trace propagation**.

For very long-running jobs, repeated retries, or cross-system work, starting a new trace and expressing causality with **span links** or business correlation is sometimes cleaner than forcing an overly long parent–child tree. Nor is a trace ID a durable business key.

### Trace IDs and Business Identifiers Serve Two Purposes

Suppose an order has `orderId = ORD-1042`. The initial request has trace `T1`; later the email listener fails and retries at another time under trace `T2`. Both traces relate to the **same order**.

- Use **`traceId`** to investigate an individual execution attempt and the relationships among observed spans.
- Use **`orderId`/event ID** to reconcile business activity across runs, retries, logs, and messages.

Place business keys in logs and appropriate business metadata. Avoid using order IDs, customer emails, or sensitive values as **high-cardinality metric tags**; weigh security policies, access controls, and storage costs before putting them into spans or logs.

## 5. Setting Up Application-Level Observability

A practical observability pipeline typically includes these layers:

```mermaid
flowchart LR
    APP[Spring Boot + Spring Modulith] --> OBS[Actuator / Micrometer Observation]
    OBS --> TR[Micrometer Tracing]
    TR --> EXP[Exporter / Collector]
    EXP --> UI[Trace backend: Tempo, Jaeger, Zipkin...]
    OBS --> MET[Metrics registry / monitoring]
    APP --> LOG[Application logs with traceId]
```

**Spring Modulith** supplies module-boundary awareness and optional observability at those boundaries. **Spring Boot Actuator** provides management and observability foundations, **Micrometer** provides the observation/metrics APIs and tracing bridges, and the **tracing backend** stores and visualizes traces. Actuator does not out of the box provide a screen or REST endpoint displaying full distributed trace trees.

When preparing a lab environment, verify these pieces:

1. The application has Actuator, the Spring Modulith observability artifact matching your version, and Micrometer Tracing with an appropriate bridge.
2. A reporter/exporter ships spans to a running collector/backend; endpoint URLs and OTLP/Zipkin protocols must match the backend.
3. Sampling is configured appropriately. In learning environments you can sample 100% for visibility; in production balance traffic volume and cost.
4. Logs include correlation fields (`traceId`, `spanId`) if you want to jump between logs and traces.
5. Module APIs are actually instrumented or have application-defined business observations.

**Reference** example for a Spring Boot 3.x configuration using Micrometer Tracing and an OTLP exporter, with a collector listening over HTTP on port `4318`:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0 # For lab / low-traffic testing only
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

This YAML snippet only configures sampling and the endpoint; it **does not install dependencies** or replace collector setup. Property names or starter coordinates can differ across Spring Boot / Spring Modulith lines; check your project version's official documentation before applying.

### Metrics, Logs, and Traces Complement Each Other

A trace accurately reveals the path of **one recorded execution**, yet struggles to answer total error counts or hourly trends. Use metrics to track volume, error rates, latency, and processed events; use logs for detailed context; use traces to pinpoint paths and slow steps. For events, metrics on publications, listener successes/failures, or retries (when instrumented) catch anomalies you cannot deduce from a single trace.

For example, a trace shows `order.place` taking 800 ms, with `payment.capture` accounting for 650 ms; time-series metrics reveal whether this happens chronically or only on the request under investigation. When an async listener creates a separate trace, `orderId`/event ID in logs links the two executions.

## 6. Reading Traces to Verify Module Boundaries

Start from a **known** request and follow execution evidence step by step:

1. **Locate the root trace.** Send a test `POST /orders` request, grab the trace ID from logs or the tracing UI, and open all spans in that trace.
2. **Find business operations.** Inspect spans for `order`, `inventory`, and `payment` if present. Compare span names and module attributes against actual APIs/modules; distinguish Spring Modulith–generated spans from manual observations.
3. **Check hierarchy and timing.** Inspect parent–child links, start/end timestamps, errors, statuses, and durations. Do not conclude "module A called module B" just because both module names appear.
4. **Inspect the event branch.** Check when `OrderPlaced` was published, which thread/transaction ran the listener, and whether trace context carried over. If it started a separate trace, match event IDs and business keys.
5. **Compare against the module graph.** Review public dependencies analyzed by Spring Modulith and run architecture tests; a trace reflects one execution path, whereas the module graph reflects all allowed/detected structural dependencies.
6. **Cross-check metrics and logs.** Review error rates, latencies, and event metrics across many requests before concluding there is a systemic problem.

To verify architecture at the source level, use Spring Modulith's module verification API in an appropriate test:

```java
@Test
void moduleBoundariesAreValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

This test verifies module rules understood by Spring Modulith. It **does not generate distributed traces** and does not prove all runtime paths have been observed. The two approaches complement each other: the module graph and verification test validate structure, while traces expose runtime behavior.

### Diagnostic Example

Suppose the backend shows:

| Span | Tagged module | Illustrative duration | Initial observation |
| --- | --- | ---: | --- |
| `HTTP POST /orders` | — | 920 ms | Overall request duration |
| `order.place` | `order` | 875 ms | Orchestrating span covering most work |
| `inventory.reserve` | `inventory` | 55 ms | Not the main bottleneck |
| `payment.capture` | `payment` | 690 ms | Primary candidate for latency investigation |

These durations are **illustrative only**; child spans can overlap, so **never mechanically sum** span durations to derive trace duration. Examine the timeline and synchronous/asynchronous execution to understand real time contribution.

If an error happens after `order.place` finishes, it may reside inside an asynchronously executing event listener recorded in another trace. Looking only at the initial HTTP trace would miss that part of the business flow.

## 7. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Each module must have its own trace." | One request can traverse multiple modules and share one trace when context is maintained. |
| "A trace crossing three modules means three microservices." | All three modules can run inside one Spring Boot application under one `service.name`. |
| "No `inventory` span means `inventory` wasn't called." | The call may be uninstrumented, unsampled, or the span not yet exported/collected. |
| "Sharing a `traceId` proves valid module dependencies." | Traces do not replace Spring Modulith boundary verification; check APIs and the module graph. |
| "`@ApplicationModuleListener` always preserves the request trace." | Check thread context propagation and the event-handling setup. |
| "A Trace ID can replace an order ID." | Trace IDs serve observability; business identifiers provide durable domain identity. |
| "Adding more spans always gives better insight." | Overly dense spans add overhead, noise, and can duplicate auto-instrumentation. |

## 8. Self-Check Practice Exercise

In a Spring Modulith application containing `order`, `inventory`, `payment`, and `notification` modules, execute one successful order flow and one failed payment flow. Open each request's trace and answer:

1. Do the `order`, `inventory`, and `payment` spans share the same `traceId`? How do `parentSpanId` links reflect the call sequence?
2. Which span takes the longest? Do the timings vary when repeating multiple requests?
3. Does the `notification` listener appear in the same trace? If not, does it have its own trace, only logs, or no instrumentation at all?
4. Looking at the module graph and `ApplicationModules.verify()` results, are inter-module dependencies valid? Which trace shows runtime behavior, and which evidence proves structural validity?
5. If you disable sampling or remove instrumentation from an operation, what disappears from the tracing UI, and what remains verifiable via logs, metrics, or tests?

**Expected outcome:** You can distinguish an execution journey from the module boundaries it crosses, read spans by parent–child relationships, know when trace context must be propagated, and combine runtime observability with static architecture verification to evaluate a running Spring Modulith system.
