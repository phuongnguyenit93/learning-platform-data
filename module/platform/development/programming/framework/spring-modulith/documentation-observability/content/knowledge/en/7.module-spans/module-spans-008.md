# Parent-Child Relationships Between Module Spans

> **Chapter:** Module spans  
> **Scope:** Spring Modulith in a Spring Boot application, with Micrometer Observation/Tracing and a tracer such as OpenTelemetry or Brave. This lesson focuses on how to read and verify **parent–child relationships between spans observing application module entry points**, including synchronous calls, event listeners, and asynchronous thread switches.

## Learning Objectives

After this lesson, you will be able to:

1. Explain accurately what `traceId`, `spanId`, and `parentSpanId` mean; distinguish a **trace tree** from a **module dependency graph**.
2. Predict the typical span tree when a request flows from `orders` through API beans of `pricing` and `payments` via synchronous calls.
3. Recognize when a module span becomes a **direct child**, **indirect descendant**, or **sibling** of another span, and why chronological order alone does not determine parent–child relationships.
4. Explain how `@ApplicationModuleListener`, executors, context propagation, sampling, and exporters affect the trace tree shape.
5. Use the module graph, traces, and business data to accurately evaluate interaction paths between modules at runtime.

## 1. Where Do Module Spans Fit in an Observability System?

In Spring Modulith, an **application module** is a logical boundary inside a Spring Boot application, typically tied to a business package and the APIs exposed by that module. Modulith's observability layer helps observe supported **module entry points**, such as Spring bean invocations at a module API or event listener executions. When integrated with Micrometer Tracing, these observations can appear as **module entry spans** in traces.

An observability system has different layers of data:

| Level | Which question does it answer? | Example |
| --- | --- | --- |
| Application module | Which business unit owns the API or event? | `orders`, `pricing`, `payments` |
| Module graph | Which module depends on which module in code/architecture? | `orders → pricing` with `USES_COMPONENT` |
| Observation | Which operation was measured in a single run? | Calling `QuoteService.quote()` |
| Span | What ID, timing, and tracing relationship does that operation have? | `pricing` entry span |
| Trace | Which spans are linked by the same trace context? | HTTP → `orders` → `pricing` |
| Metric | Which aggregated value is measured over time? | Event publication count |

**Important warning:** the static dependency graph and the span tree describe two different things. The `orders → pricing` relationship in the module graph states that `orders` code depends on the `pricing` API. A parent–child relationship in a trace states that one span started while **the parent span's context was active**. There is no rule that "every dependency edge always corresponds to one exact parent–child edge."

## 2. Three Identifiers That Determine Parent–Child Relationships

A span in distributed tracing typically carries these fields:

| Field | Role | Reading rule |
| --- | --- | --- |
| `traceId` | Identifier of the entire trace | Spans belonging to one trace typically share the same `traceId`. |
| `spanId` | Identifier of the span within the trace | Distinguishes each operation interval; match exact `spanId` when building the tree. |
| `parentSpanId` | ID of the parent span | If `parentSpanId` equals another span's `spanId` in the same trace, you have a direct parent–child relationship. |

A **root** span has no recorded parent in the current trace. In distributed systems, a span may have a parent in another service, yet that parent may not appear in the data you are viewing due to sampling, retention, or exporter errors.

To confirm two spans are direct parent and child, verify both conditions:

1. They share the same `traceId`.
2. `child.parentSpanId == parent.spanId`.

Merely sharing the same `traceId` tells you two spans belong to the same trace; they could be siblings, grandparent–grandchild, or sit on different branches.

### 2.1. Example Using Illustrative IDs

The table below uses abbreviated IDs **for readability**, not real tracing ID formats:

| Span | `traceId` | `spanId` | `parentSpanId` |
| --- | --- | --- | --- |
| HTTP `POST /orders` | `T1` | `S1` | *(none)* |
| `orders.Checkout.place()` | `T1` | `S2` | `S1` |
| `pricing.QuoteService.quote()` | `T1` | `S3` | `S2` |
| `payments.PaymentService.authorize()` | `T1` | `S4` | `S2` |
| `payments.internal.FraudCheck.evaluate()` *(if instrumented separately)* | `T1` | `S5` | `S4` |

Corresponding tree:

```text
Trace T1
└── S1 HTTP POST /orders
    └── S2 orders.Checkout.place
        ├── S3 pricing.QuoteService.quote
        └── S4 payments.PaymentService.authorize
            └── S5 payments.internal.FraudCheck.evaluate [manual instrumentation]
```

Here:

- `S3` and `S4` are **siblings** because both share parent `S2`.
- `S1` is the **grandparent** of `S3`, not its direct parent.
- `S5` is a child of `S4` when a manual observation is created inside `S4`'s scope.
- `S4` may run **after** `S3` yet still be a sibling, not a child of `S3`.

In standard exporters, `traceId` is usually 128-bit (32 hex chars) and `spanId` is 64-bit (16 hex chars). Do not use the `T1`/`S1` example to check real ID lengths.

## 3. Who Determines the Parent Span?

In a standard tracing pipeline, when instrumentation starts a new span, the tracer checks the **current active span context**. The new span generally takes the active span as its parent and is placed in scope while executing the corresponding operation. When the scope closes, the previous context is restored.

```mermaid
flowchart TD
    A["Active HTTP server span"] --> B["Create orders module span"]
    B --> C["Place orders span in scope"]
    C --> D["Create pricing module span"]
    D --> E["Place pricing span in scope"]
    E --> F["Close pricing span / restore orders scope"]
    F --> G["Create payments module span"]
    G --> H["Close payments span / restore orders scope"]
    H --> I["Close orders span / restore HTTP scope"]
```

This is a **logical view of scoping**; internal details of Micrometer/Brave/OpenTelemetry implementations may vary. What decides parentage is the context active **when the span is created**, not merely the method name or the running class's package.

### 3.1. Important Implications

**Nesting:** When `orders` calls `pricing` synchronously and both entry points are instrumented, `pricing` normally becomes a child of `orders` because `orders`'s scope is still active.

**Sequential calls:** When `orders` finishes calling `pricing` and then calls `payments`, the two target spans are normally **siblings**. `payments` does not automatically become a child of `pricing` just because it started later.

**Multi-layer calls:** If `pricing` actually calls `tax` while `pricing`'s span is active, the `tax` span can be a direct child of `pricing` and a grandchild of `orders`.

**Intervening instrumentation:** An HTTP client span, database span, or manual observation can sit between two module spans. Thus, two modules with a caller–callee relationship in code do not necessarily have a **direct** parent–child relationship in traces; they may be grandparent–grandchild.

**Context not propagated:** An async task that fails to receive context starts a new root span or a separate trace, even though business-wise it originated from the old request.

**No span created:** A Java call may execute without its own span because that point is not instrumented. Therefore, a trace tree is **not** a complete call stack.

## 4. Business Example: Placing an Order Across Multiple Application Modules

Consider a `shop` application with these packages:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java
│   └── Checkout.java
├── pricing
│   └── QuoteService.java
├── payments
│   └── PaymentService.java
└── inventory
    └── internal
        └── OnOrderPlaced.java
```

In this simple example, `Checkout` calls two module APIs synchronously, then publishes an event. We place API beans in each module's root package to keep the path clear.

### 4.1. API Bean in `pricing`

```java
// com/example/shop/pricing/QuoteService.java
package com.example.shop.pricing;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class QuoteService {

    public BigDecimal quote(String sku, int quantity) {
        return new BigDecimal("125000").multiply(BigDecimal.valueOf(quantity));
    }
}
```

### 4.2. API Bean in `payments`

```java
// com/example/shop/payments/PaymentService.java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    public void authorize(UUID orderId, BigDecimal total) {
        // Illustrative example: perform payment check/authorization.
    }
}
```

### 4.3. Orchestrating `orders` Module

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

```java
// com/example/shop/orders/Checkout.java
package com.example.shop.orders;

import com.example.shop.payments.PaymentService;
import com.example.shop.pricing.QuoteService;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class Checkout {

    private final QuoteService pricing;
    private final PaymentService payments;
    private final ApplicationEventPublisher events;

    public Checkout(QuoteService pricing, PaymentService payments,
                    ApplicationEventPublisher events) {
        this.pricing = pricing;
        this.payments = payments;
        this.events = events;
    }

    @Transactional
    public UUID place(String sku, int quantity) {
        UUID orderId = UUID.randomUUID();
        BigDecimal total = pricing.quote(sku, quantity);
        payments.authorize(orderId, total);

        // In a real app: save the order via repository inside transaction.
        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

The example omits repositories, real payment connections, and failure handling to stay focused on the **span tree**. `place()` declares a transaction, though transactions only apply when called through a Spring proxy with transaction infrastructure configured. To verify after-commit listener behavior, add real persistence and a transaction manager in your demo application.

### 4.4. Expected Synchronous Trace Result

Assume the application's HTTP controller calls `Checkout.place()` via a Spring bean, tracing is enabled, and instrumentation detects the module entry points:

```text
HTTP POST /orders                            [root or child of upstream]
└── orders.Checkout.place                    [module.identifier=orders]
    ├── pricing.QuoteService.quote           [module.identifier=pricing]
    │   └── (other spans if extra instrumentation exists)
    └── payments.PaymentService.authorize    [module.identifier=payments]
```

This is an **illustrative tree**, not a guarantee that all three module spans will appear with identical names and hierarchy across all versions. Specifically, Spring Modulith instrumentation targets supported module entry points; calling `orders` from a controller only creates a module entry span if that entry point is instrumented in the running configuration.

Within the same application, the `pricing` and `payments` module spans usually share the request's `traceId` and take their parent from the active scope. If the tracing framework inserts an `@Observed` span or other span in between, the direct parent structure may differ.

## 5. Distinguishing the Module Graph and Span Tree with the Same Example

Architectural dependency graph:

```mermaid
flowchart LR
    O["orders"] -->|"USES_COMPONENT"| P["pricing"]
    O -->|"USES_COMPONENT"| A["payments"]
    I["inventory"] -->|"EVENT_LISTENER"| O
```

The trace tree of **one execution** may have these branches:

```mermaid
flowchart TD
    H["HTTP POST /orders"] --> O["orders.Checkout.place"]
    O --> P["pricing.QuoteService.quote"]
    O --> A["payments.PaymentService.authorize"]
```

Differences:

| Criterion | Module graph | Span tree |
| --- | --- | --- |
| Node unit | Application module | A span of a runtime operation |
| Edge unit | Code/architectural dependency | Trace parent–child relationship |
| Can one module repeat multiple times? | Each module is typically described once | Multiple spans of the same module can appear in one trace |
| Does it vary per request? | Mostly stable per binary/module model | Yes, depending on code branches, errors, sampling, and instrumentation |
| Shows latency? | No | Spans carry start/end timestamps |
| Shows whether an event listener ran? | Only reflects listener dependency | Can show handler activity if instrumented and exported |
| Must edges be identical? | No | No |

One module may call the same API of another module twice in the same request: the graph still shows a single `orders → pricing` dependency, while the trace can record two distinct `pricing` spans, each with its own `spanId`.

## 6. Parent–Child Relationships Across Deeply Nested Calls

Consider another execution path:

```text
orders.Checkout.place()
    -> pricing.QuoteService.quote()
        -> promotions.DiscountService.apply()
    -> payments.PaymentService.authorize()
```

If all three module API entry points are instrumented with no intervening spans, the corresponding tree may look like:

```text
orders.Checkout.place
├── pricing.QuoteService.quote
│   └── promotions.DiscountService.apply
└── payments.PaymentService.authorize
```

In this tree, `promotions` is a **direct child** of `pricing` and a **grandchild** of `orders`. From this you cannot conclude that `orders` depends directly on the `promotions` API: `orders` code may only know `pricing`, while `pricing` knows `promotions`.

### 6.1. Span Duration and Overlapping Intervals

Suppose:

| Span | Start relative to request | End | Duration |
| --- | --- | --- | --- |
| HTTP | 0 ms | 140 ms | 140 ms |
| `orders` | 10 ms | 125 ms | 115 ms |
| `pricing` | 20 ms | 60 ms | 40 ms |
| `promotions` | 28 ms | 52 ms | 24 ms |
| `payments` | 70 ms | 110 ms | 40 ms |

`orders`'s duration typically includes wait times for synchronous calls nested inside it. Therefore:

- `115 ms` for `orders` **is not** 115 ms spent exclusively inside `orders` logic.
- You cannot arbitrarily sum parent and child durations to compute request latency; intervals would be double-counted.
- When analyzing slowdowns, inspect the waterfall and **self time / exclusive time** if supported by your backend.
- If operations run in parallel or asynchronously, child durations can overlap and even finish after the parent span; **parent–child relationships do not require a child's interval to sit completely inside the parent's**.

Two spans whose timestamps overlap may still not have a parent–child relationship if `parentSpanId` does not point to the corresponding `spanId`.

## 7. Asynchronous Event Listeners: Parentage Is No Longer Obvious

Extend the example with a listener in `inventory`:

```java
// com/example/shop/inventory/internal/OnOrderPlaced.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Example: reserve stock for the order.
        // Real logic requires idempotency to handle retries.
    }
}
```

`@ApplicationModuleListener` in Spring Modulith is a shortcut for a transactional event listener running asynchronously in a new transaction. When an event is published inside a transaction, the listener typically triggers after commit per the annotation's default semantics.

### 7.1. Timeline Does Not Determine Parentage

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders.Checkout
    participant P as pricing
    participant A as payments
    participant D as Event dispatch
    participant I as inventory listener
    C->>O: place()
    O->>P: quote()
    P-->>O: total
    O->>A: authorize()
    A-->>O: result
    O->>D: publishEvent(OrderPlaced)
    Note over O,D: Transaction completes and commits
    O-->>C: orderId
    D-->>I: dispatch async after commit
    I->>I: on(OrderPlaced)
```

The diagram is a logical model and **does not define a strict ordering** between the client receiving a response and when the async listener starts. More importantly, the listener normally runs on a different thread/scope from the event publisher.

At least three tracing scenarios must be distinguished:

**Scenario A — context is propagated properly.** The executor/dispatcher carries the publisher's trace context to the receiving thread. When the listener creates a span, it can continue the same `traceId` and point to the captured parent context. The parent span may **already have ended** by the time the child starts. This can still be a valid tracing relationship.

**Scenario B — context is not propagated.** The listener still runs and may still be instrumented, yet the tracer starts a new trace, giving a different `traceId` from the HTTP trace. The request trace tree and listener trace tree split apart.

**Scenario C — the system uses a different async linking mechanism.** Some instrumentation or backends use **span links** to relate work back to the originating context. A link differs from `parentSpanId`; it describes a relationship without making two spans parent and child.

Spring Modulith does not automatically guarantee that every async event listener nests underneath the publishing module's span. To read it accurately, inspect tracing config, executors, dispatch mechanisms, and actual span data.

### 7.2. Illustrating Two Trace Trees

**Context preserved**, depending on where span context was captured:

```text
Trace T1
└── HTTP POST /orders
    └── orders.Checkout.place
        ├── pricing.QuoteService.quote
        ├── payments.PaymentService.authorize
        └── inventory.OnOrderPlaced.on  [async; parent from captured context]
```

This is a **possible rendering**, not a default shape guaranteed across all configurations. The listener span might also sit beneath another span in the trace or be connected via a span link.

**Context broken**:

```text
Trace T1
└── HTTP POST /orders
    └── orders.Checkout.place
        ├── pricing.QuoteService.quote
        └── payments.PaymentService.authorize

Trace T2
└── inventory.OnOrderPlaced.on
```

Seeing `T2` is insufficient to conclude "the event was not processed." Conversely, seeing the listener inside `T1` does not prove side effects committed successfully.

### 7.3. Trace Context Differs from Transaction Context

In the example:

1. `orders`'s transaction publishes the event.
2. That transaction commits successfully.
3. The `@ApplicationModuleListener` processes it inside a new transaction.

If tracing context is propagated, the listener span can appear in the same trace as the request. However, the two database transactions remain **two independent transactions**. An error in the post-commit listener does not automatically roll back the already-committed order transaction.

Therefore, span parent–child is an **observational relationship**, not transaction ownership or a guarantee of cascading rollback.

## 8. Propagating Context Across Threads and Services

### 8.1. Synchronous Calls on the Same Thread

Micrometer Tracing typically keeps the current span in scope during synchronous calls. When the caller invokes the next API bean, instrumentation can create a child span based on that context.

Practical conditions: Spring beans and module entry points must be properly instrumented; manually `new`-created objects, `this.method()` calls, and private/final methods under proxy mechanisms may not produce corresponding spans. **A missing child span does not mean the method never ran.**

### 8.2. Crossing an Asynchronous Executor

With `@Async`, async event listeners, or task schedulers, context may reside in a `ThreadLocal` on the publishing thread and fail to transfer automatically to the worker thread. Micrometer Context Propagation supports capturing/restoring context when configured.

Example for Spring Boot 3.x versions supporting `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class TracingAsyncConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

The decorator must be applied to **the executor actually running the listener**. If the application defines its own `ThreadPoolTaskExecutor` without configuring the decorator on it, simply having a decorator bean in the context does not guarantee trace context propagates. How it is applied and auto-configured must be verified against your running Spring Boot version.

When using Reactor or messaging infrastructure, check context propagation via that stack's mechanism; do not infer Reactor Context behavior from `ThreadLocal` semantics alone.

### 8.3. Over HTTP to Another Process

In distributed tracing, HTTP trace context propagation typically uses the W3C Trace Context `traceparent` header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

This header contains version, trace ID, span ID, and trace flags. If the client injects context and the server extracts it successfully, spans in the receiving service can share `traceId` and take the incoming context from the caller service as their parent.

Notes:

- Both OpenTelemetry and Brave support common propagation formats, yet both sides must be compatibly configured (W3C or B3 if used).
- Headers pass through API gateways, proxies, and HTTP libraries; stripped or modified headers break traces.
- Inside a single **modular monolith**, direct Java calls between modules do not traverse HTTP, so check scope/proxies first instead of hunting for HTTP headers.

## 9. Enabling Instrumentation to View the Module Span Tree

If your project manages Spring Modulith versions with a compatible BOM, you can use:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The Insight starter bundles integrations to expose the module model via Actuator and record module interactions. To make traces appear in a backend, you also need a Micrometer Tracing bridge and exporter/reporter.

Example **Spring Boot 3.5 + OpenTelemetry/OTLP HTTP**:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
```

This is a **learning-environment** configuration; `probability: 1.0` should only be used where traffic and cost permit. `localhost:4318` assumes an OTLP HTTP collector/backend runs on the same host or reachable network namespace. Inside containers, `localhost` refers to the container itself.

If using Brave, select the corresponding bridge and Zipkin reporter instead of declaring both Brave and OTel bridges. If using Spring Boot 4.x, tracing starters and several export property names have changed: consult docs for your exact Boot/Modulith version rather than copying Boot 3.x config verbatim.

### 9.1. Useful Tags on Module Entry Spans

Tags commonly used by Spring Modulith to describe module entry points include:

| Tag | Purpose | Illustrative example |
| --- | --- | --- |
| `module.identifier` | Identifier of the entered module | `pricing` |
| `module.name` | Display name of the module | `Pricing` |
| `module.method` | Observed method | `QuoteService.quote(..)` |
| `module.invocation-type` | Entry-point classification | `bean` or listener |

Exact tag names/values should be verified against your version and real trace data. These tags help filter **module spans**, while `traceId`, `spanId`, and `parentSpanId` build the **span tree**. Never use `module.identifier` as a substitute for `spanId`, since the same module can appear multiple times in one trace.

### 9.2. Module Actuator Does Not Return a Span Tree

```http
GET /actuator/modulith
```

This endpoint serves the module architectural model. It is not an API for querying span trees. To view span trees, use a tracing backend like Zipkin, Jaeger, Tempo, or a tool reading trace data via a compatible exporter. To inspect event publishing, use Micrometer metrics and appropriate business data.

## 10. Method for Reading a Span Tree in the Trace UI

A practical investigation workflow:

1. **Pick the right trace.** From a `traceId` in logs or a service/time-window query, open the trace for the request under investigation. Keep in mind sampling can cause missing traces.
2. **Find the entry span.** Locate the HTTP/server span or upstream root span where the request entered the application.
3. **Filter module spans.** Look for spans carrying tags such as `module.identifier`, noting `spanId`, `parentSpanId`, and `module.method`.
4. **Reconstruct parent–child by ID.** Each child span points to a parent ID; the parent may be an HTTP span, a module span, or a span from other instrumentation.
5. **Read along the waterfall.** Inspect duration, overlapping spans, and sequential vs. parallel branches; avoid double-counting parent–child durations.
6. **Check events/async.** If a listener is not in the trace, search by business correlation ID and tracing backend, checking executors/propagation.
7. **Cross-check the static graph.** Query `/actuator/modulith` to see expected dependencies, then check whether this request traversed those modules.
8. **Cross-check business outcomes.** Collected traces do not by themselves confirm an order saved, payment completed, or inventory updated.

### 10.1. Read by Metadata Rather Than UI Layout

Some trace backends place parent spans near children in the waterfall; others group spans by service or timestamp. Whenever visual layout tempts you to assume two adjacent spans are parent and child, check metadata:

```json
{
  "traceId": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "spanId": "2222222222222222",
  "parentSpanId": "1111111111111111",
  "name": "pricing.QuoteService.quote",
  "attributes": {
    "module.identifier": "pricing",
    "module.invocation-type": "bean"
  }
}
```

This is a **conceptual sample**, not the verbatim JSON schema of a specific exporter. The parent span must have `spanId=1111111111111111` with the same `traceId`, assuming parent data was exported and visible. If the parent is missing, there may be a **remote parent**, sampling, incomplete storage, or data transport/export errors.

### 10.2. Unrendered Parent Differs from Nonexistent Parent

If a module span has a `parentSpanId` yet the backend returns no parent span, distinguish:

- The parent resides in an **upstream service** not yet exported or queried in the backend.
- The parent was dropped due to **sampling**, filtering, or retention.
- Traces were shipped across multiple pipelines/backends.
- The parent is in **another service** excluded from the UI's current search scope.
- Data was lost due to exporter/network failures.

Never overwrite `parentSpanId` manually or conclude a span is a root span merely because the UI displays it on the first row.

## 11. Frequently Misread Signals

| Symptom | Proper interpretation | What to check |
| --- | --- | --- |
| `pricing` and `payments` share `orders` as parent | Sibling branches, possibly called sequentially | `parentSpanId` and start/end timestamps |
| `payments` starts after `pricing` | Only chronological ordering; does not mean `payments` is a child of `pricing` | Parent ID and active scope when span was created |
| Graph has `orders → pricing` but trace lacks `pricing` | Request skipped that path or instrumentation/sampling/exporter missed it | Code branches, dependencies, sampling, proxies |
| One module appears as 3 spans in the same trace | Same API called 3 times or multiple instrumented entry points | `spanId`, method, timestamps, caller |
| Child span ends after parent | Can happen in async tasks when parent context was captured | Async dispatch, context capture, executor config |
| Listener sits in a different trace | Context was not propagated or propagation changed | Executor, task decorator, logs, registry |
| Listener has no span while event counter increments | Event published; listener may not have run/been instrumented/exported | Transaction phase, registry, logs, sampling |
| Module span appears amid HTTP/SQL spans | Tracing captures multiple activity layers in one trace | Span tags, kind, instrumentation source |
| Duplicate spans appear for one method | Instrumenting via both Modulith and `@Observed`/agent | Instrumentation config and manual observations |
| Same `traceId` yet missing parent of a span | Incomplete trace data or remote parent | Query all services, retention, exporter, sampling |

## 12. Avoiding Incorrect Manual Parent–Child Relationships

### 12.1. Do Not Manually Wrap Every Method

Spring Modulith focuses on observing **application module entry points**. Adding `@Observed` or `Observation.createNotStarted(...)` to every helper method causes problems:

- Trace trees grow overly deep and hard to read.
- Duplicate spans easily appear for operations already instrumented.
- Span counts and storage costs escalate quickly.
- Granularity exceeds what is needed to verify module boundaries.

Add manual spans only for work with dedicated analytical value, such as risk checks, external system calls, or long-running tasks. Span names and tags must maintain reasonable cardinality.

### 12.2. Do Not Build Trees by Module Name

If two spans share `module.identifier=payments`, you cannot infer that one is the parent of the other. Rely on trace/span IDs. Likewise, seeing a `payments` span as a child of `orders` does not prove every code dependency between the two modules is a bean call.

### 12.3. Do Not Confuse Trace Context with Business Correlation

`traceId` connects spans of one observed execution. `orderId` connects multiple operations for the **same order**, including retries, scheduled jobs, delayed listeners, and flows at different times. One order can span **multiple traces**.

To support async troubleshooting:

- Pass necessary business IDs in events and business logs.
- Preserve trace context through supported mechanisms if parent–child/correlation tracing is desired.
- Never attach `orderId`, `customerId`, or high-variance IDs as **low-cardinality metric tags**.
- Avoid writing tokens, personal data, or payment details into span attributes/logs.

### 12.4. Do Not Treat Parent–Child as a Rollback Relationship

Having an active parent trace when a child span is created does not mean the parent transaction is responsible for rolling back the child's side effects. This is especially true when tasks run after commit, in a new transaction, or in an external service.

## 13. Lab: Verifying Two Scenarios

### Scenario A — Span Tree for Synchronous Calls

**Setup:** Spring Boot application with `orders`, `pricing`, and `payments`, Insight starter, tracing bridge, and a working exporter; use 100% sampling in the lab for visibility.

**Execution:** call the HTTP endpoint triggering `Checkout.place()`. Identify spans carrying module identifiers and read `traceId/spanId/parentSpanId`.

**Expectation:** `pricing` and `payments` spans typically take the active `orders` scope or an appropriate intermediate span as their parent. If they share the same parent, they are siblings; `orders`'s duration wraps the synchronous work of both calls.

**Note:** if no module spans appear at all, check instrumentation and Spring proxy routing before inferring runtime structure. Do not try to "force" the example to produce strictly three spans, as tracing stacks may add HTTP/observation spans.

### Scenario B — Async After-Commit Listener

**Setup:** `inventory` module has an `@ApplicationModuleListener` for `OrderPlaced`, transactions are genuinely active, and logs record `orderId` on publish and handling.

**Execution:** let the order commit and verify the listener ran. Look up the `traceId` of both the request and listener. Test once with an executor configured for context propagation and once without propagation.

**Expectation:** with proper propagation, the listener can share the publisher's trace and carry a meaningful parent context; without propagation, the listener can start its own trace. In both cases, evaluate event processing via logs, the publication registry, and stock records.

**Variation:** intentionally roll back the order transaction. For an after-commit listener, having no listener span in that run may be the right behavior; distinguish it from a tracing bug.

## 14. Self-Check Questions

**Question 1.** Two spans `pricing` and `payments` share the same `traceId`, and both have `parentSpanId` equal to `orders`'s `spanId`. Are they parent–child or siblings?

**Question 2.** The `payments` span starts 5 ms after the `pricing` span ends. Is that enough evidence to conclude `payments` is a child of `pricing`?

**Question 3.** The trace UI shows `inventory.OnOrderPlaced.on` in a different `traceId` from the HTTP request, while logs show the listener succeeded. Is this proof that Spring Modulith cannot observe listeners?

**Question 4.** A module span has a non-empty `parentSpanId`, yet the trace UI does not display the parent span. Give three possible causes.

**Question 5.** The module graph has `orders → pricing`. Can we conclude that in every request `pricing` is a direct child of `orders`? Why or why not?

**Question 6.** An `@ApplicationModuleListener` handles an event after commit in a new transaction and its span shares the request's trace. Does a failure in the listener automatically roll back the order transaction?

### Answer Hints

1. **Siblings**, because both spans share the same direct parent (`orders`).
2. **No.** Start/end timestamps do not establish parentage. Compare `payments.parentSpanId` against `pricing.spanId`.
3. **No.** The listener ran; tracing context may simply not have propagated across the executor. Check listener span tags, task decorator, and propagation.
4. Parent in an upstream service/remote context, sampling/filtering, retention, or exporter failure; also UI filtering by service/time window.
5. **No.** The graph is a static dependency; a request may not invoke that API, instrumentation may insert intermediate spans, or sampling may intervene.
6. **No.** Tracing relationships do not merge transactions. A committed order transaction does not automatically roll back when a listener in its own transaction fails.

## 15. Troubleshooting Checklist for Module Spans

- [ ] Identified the exact request, service, timestamp, and `traceId`.
- [ ] Verified compatible tracer bridge, exporter/backend, and sampling.
- [ ] Filtered module entry spans by tags rather than display names alone.
- [ ] Inspected `spanId` and `parentSpanId` to confirm parent–child links.
- [ ] Checked for intervening spans before concluding two modules are direct parent and child.
- [ ] Read latency along the waterfall, avoiding double-counting parent and child durations.
- [ ] If async is present, checked context propagation, executor, and listener trace/links.
- [ ] Cross-checked the module graph against runtime without reversing event-listener dependency direction.
- [ ] Checked transactions, event registry, logs, and business outcomes before concluding success/failure.
- [ ] Distinguished missing spans due to sampling/exporter from methods that genuinely did not execute.

## 16. Conclusion

**Parent–child** relationships among module spans are determined by **the active trace context when a span is created**, verified using the triad `traceId`, `spanId`, and `parentSpanId`. Sharing a `traceId` is not enough for two spans to be parent and child; sharing the same parent makes them siblings.

Spring Modulith enriches observed execution points with application module semantics. In synchronous bean calls, module spans typically form nested trees following scopes; in asynchronous listeners, the relationship between publisher and receiver spans depends on context propagation and the active tracing mechanism.

Use the **module graph** to read architectural dependencies, **trace trees** to read instrumented execution paths, and **logs/metrics/business data** to confirm final outcomes. Combining these lets you verify modular boundaries accurately while your Spring Boot application is running.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, module entry spans, Actuator, and event metrics.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module boundaries and APIs.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, event communication, transactions, and publication registry.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and context propagation.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing, tracer bridges, exporters, and sampling.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): traces, spans, parents, span links, and context.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): HTTP propagation format such as `traceparent`.
