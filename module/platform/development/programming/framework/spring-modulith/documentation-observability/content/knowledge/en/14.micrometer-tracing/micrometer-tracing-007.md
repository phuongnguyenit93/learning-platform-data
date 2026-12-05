# Parent Span and Child Span

> **Chapter:** Micrometer tracing  
> **Context:** Spring Modulith documents application module boundaries and adds observability details for module interaction points in a Spring Boot application. This lesson explains how Micrometer Tracing creates **parent spans** and **child spans**, how spans nest under the active scope, and how module spans connect within a trace.

## Learning Objectives

After this lesson, you will be able to:

1. Explain `traceId`, `spanId`, `parentSpanId`, and how to determine direct parent–child relationships.
2. Use `Tracer.nextSpan()`, `Tracer.withSpan(...)`, and `Span.end()` with the proper lifecycle.
3. Create child spans from the current context or from an explicitly passed parent span.
4. Choose between the Micrometer Observation API and the lower-level Tracer API when adding instrumentation.
5. Read parent-child relationships when Spring Modulith creates module entry spans, when HTTP client spans exist, and when work moves to asynchronous threads.
6. Diagnose spans split into separate traces, missing parents, ended at the wrong time, or nested under the wrong scope.

## 1. Span, Trace, and Parent–Child Relationships

A **span** represents a named interval of work with start/end timestamps, status, and metadata. A **trace** connects related spans across a single execution. Parent–child relationships indicate which span was the context that created another span.

Three commonly used identifiers:

| Field | Meaning |
| --- | --- |
| `traceId` | Identifier for the entire trace; spans belonging to the same trace share this value. |
| `spanId` | Unique identifier of a span within the trace. |
| `parentSpanId` | ID of the direct parent span; the root span has no parent within that trace. |

Two spans are direct parent and child when:

1. They share the same `traceId`.
2. `child.parentSpanId` equals `parent.spanId`.

Sharing `traceId` alone is not enough to conclude parent–child. Two spans pointing to the same parent are **siblings**; a span whose parent is a child span can be a grandchild of an ancestor higher up.

Example:

```text
Trace T1
└── HTTP POST /orders              spanId=S1, parent=none
    └── orders.Checkout.place      spanId=S2, parent=S1
        ├── pricing.Quote.calculate spanId=S3, parent=S2
        └── payments.Authorize      spanId=S4, parent=S2
```

In this example, `S3` and `S4` are siblings; both are direct children of `S2`. `S1` is the grandparent of `S3` and `S4`, not their direct parent.

### 1.1. A Trace Tree Is Not a Module Dependency Graph

The module graph describes **architectural dependencies** discovered from source code. A trace tree describes the **instrumented execution path** of a single run.

```mermaid
flowchart LR
    O["orders"] -->|"USES_COMPONENT"| P["pricing"]
    O -->|"USES_COMPONENT"| A["payments"]
    I["inventory"] -->|"EVENT_LISTENER"| O
```

A request's trace might traverse only `orders` and `pricing`, never calling `payments`. The same module can appear as multiple spans in one trace if its API is invoked multiple times. Therefore:

- An edge in the module graph does not guarantee a corresponding parent-child edge in every trace.
- A parent-child span pair does not necessarily represent a direct dependency between two modules; intermediate spans could be HTTP, database, or manual observations.
- Missing spans can result from code paths not crossing instrumented points, sampling, or exporter errors.

## 2. How Micrometer Tracing Manages the Current Span

Micrometer Tracing provides a unified API over tracers such as OpenTelemetry or Brave. In application code, you typically inject `io.micrometer.tracing.Tracer`:

```java
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Component;

@Component
class CheckoutTracing {

    private final Tracer tracer;

    CheckoutTracing(Tracer tracer) {
        this.tracer = tracer;
    }
}
```

`Tracer` provides several important operations:

| API | Role |
| --- | --- |
| `tracer.currentSpan()` | Retrieves the currently active span in the active scope; returns `null` if none exists. |
| `tracer.nextSpan()` | Creates a new span; if a current span exists, the new span is a child, otherwise it starts a new trace. |
| `tracer.nextSpan(parent)` | Creates a child from an explicitly passed parent; that parent does not need to be the current span. |
| `tracer.withSpan(span)` | Places the span into scope so it becomes the current span; returns a `SpanInScope` that must be closed. |
| `tracer.startScopedSpan(name)` | Creates a span and puts it into scope immediately, convenient for simple single-threaded operations. |

**Key point:** creating a span, placing a span in scope, and ending a span are three related yet distinct actions.

## 3. Parent Span and Child Span with `Tracer`

### 3.1. Creating a Parent Span

When no span is current, `tracer.nextSpan()` creates a root span for a new trace. When an HTTP server span or module entry span is active, calling `nextSpan()` creates a child of the current span.

```java
Span parent = tracer.nextSpan()
        .name("orders.checkout")
        .start();
```

The snippet above creates and starts the span, but **does not make it the current span yet**. For subsequent calls to automatically inherit this span as parent, you must open a scope:

```java
try (Tracer.SpanInScope scope = tracer.withSpan(parent)) {
    // tracer.currentSpan() returns parent inside this scope.
}
```

When `scope.close()` runs, the previous current span is restored. Closing the scope **does not end the span**; you must still call `parent.end()` separately.

### 3.2. Creating a Child from the Current Span

Example of a checkout operation calling a pricing calculator:

```java
Span parent = tracer.nextSpan()
        .name("orders.checkout")
        .start();

try (Tracer.SpanInScope parentScope = tracer.withSpan(parent)) {
    Span child = tracer.nextSpan()
            .name("pricing.calculate")
            .start();

    try (Tracer.SpanInScope childScope = tracer.withSpan(child)) {
        priceCalculator.calculate();
    }
    catch (RuntimeException | Error ex) {
        child.error(ex);
        throw ex;
    }
    finally {
        child.end();
    }
}
catch (RuntimeException | Error ex) {
    parent.error(ex);
    throw ex;
}
finally {
    parent.end();
}
```

At the moment `tracer.nextSpan()` runs, `parent` is the current span. Hence `child` has `parentSpanId` pointing to `parent.spanId`. When `childScope` closes, the current span reverts to `parent`; subsequent calls in the parent block do not accidentally become children of `child`.

The example above intentionally writes out both lifecycles explicitly. In production code, wrap this in a helper or prefer the Observation API when creating an observation for a business operation.

### 3.3. Using an Explicit Parent

If you are on another thread and hold a reference to a captured parent span, Micrometer supports:

```java
Span child = tracer.nextSpan(parent)
        .name("pricing.calculate")
        .start();

try (Tracer.SpanInScope childScope = tracer.withSpan(child)) {
    priceCalculator.calculate();
}
finally {
    child.end();
}
```

`nextSpan(parent)` uses the context of the passed parent. This creates an explicit parent-child relationship, but **does not automatically propagate any other context** such as security context, transactions, or business data. Also ensure the parent reference remains valid for the tracing lifecycle and that tasks do not share unsafe mutable state.

### 3.4. Shorter Option: `startScopedSpan`

When you need a simple span in synchronous code:

```java
ScopedSpan span = tracer.startScopedSpan("inventory.reserve");
try {
    inventoryService.reserve();
}
catch (RuntimeException | Error ex) {
    span.error(ex);
    throw ex;
}
finally {
    span.end();
}
```

`startScopedSpan()` creates a child of the current span (or a root span if none is current) and places it in scope. When `end()` is called, the span ends and the scope closes per this API. Use this when you do not need separate manipulation of the `Span` object.

## 4. Scope and Lifecycle: Three Operations Not to Confuse

With the low-level API, the usual sequence is:

```mermaid
flowchart TD
    A["tracer.nextSpan()"] --> B["span.name(...).start()"]
    B --> C["tracer.withSpan(span)"]
    C --> D["Execute logic inside scope"]
    D --> E["Close SpanInScope"]
    E --> F["span.end()"]
```

| Operation | Effect | If Forgotten |
| --- | --- | --- |
| `start()` | Begins recording span timing | Span is not properly started. |
| `withSpan(...)` | Sets the span as current within a scope | Child spans may not get the right parent; logs may lack current trace context. |
| `SpanInScope.close()` | Restores the previous current context | Context may leak to unrelated code or reused threads. |
| `end()` | Finishes the span and lets the tracer report it | Span may not complete or export as expected. |

`SpanInScope` is independent of the span's lifecycle. Closing the scope does not call `end()`. Conversely, calling `end()` does not substitute for closing an open scope. Use try-with-resources so scopes always close when code throws an exception.

### 4.1. Do Not Keep a Scope Open Longer Than Needed

```java
try (Tracer.SpanInScope scope = tracer.withSpan(parent)) {
    // Keep current span set only during execution belonging to parent.
    doCheckout();
}
```

Do not hold a scope open across arbitrary callbacks or across another thread. A scope must be closed on the exact thread that opened it. For async work, capture/propagate context or use appropriate span continuation APIs; never pass an open `SpanInScope` object across threads.

## 5. When Should You Use the Observation API Instead of Tracer?

Spring Boot integrates Micrometer Observation with Micrometer Tracing. When a tracing observation handler is configured, an observation can create a span, while low-cardinality key values can also be used for metrics.

Spring Boot recommends the **Observation API** when measuring a business operation under the common model:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
class PriceObservation {

    private final ObservationRegistry registry;

    PriceObservation(ObservationRegistry registry) {
        this.registry = registry;
    }

    void calculate() {
        Observation.createNotStarted("pricing.calculate", registry)
                .lowCardinalityKeyValue("operation", "price-calculation")
                .observe(() -> {
                    // Business logic.
                });
    }
}
```

If the observation is wired to a tracing handler, when a parent span is active the span produced by the observation can become a child of the current span. An observation can serve both metrics and tracing depending on registered handlers.

### 5.1. Use `Tracer` When You Only Want a Span

If you need a span without producing a corresponding observation metric, use the lower-level API:

```java
Span span = tracer.nextSpan()
        .name("pricing.external-calculation")
        .start();

try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
    // Tracing/span operations only.
}
finally {
    span.end();
}
```

### 5.2. Comparing Choices

| Criterion | Observation API | Tracer API |
| --- | --- | --- |
| Purpose | Observe an operation via a common abstraction | Create/control spans directly |
| Metrics | Can generate metrics through matching handlers | Does not create meters automatically from creating spans |
| Tracing | Can produce spans when a tracing handler is active | Creates spans directly |
| Parent-child | Based on current observation/tracing scope | Based on current span or explicitly passed parent |
| Level of control | Conventions/handlers manage many details | Direct control over span name, scope, tags, events, and lifecycle |
| When to choose | Instrumenting business logic, methods, or typical components | Tracing-only spans, explicit parent needed, or low-level control |

Do not create both an Observation and a manual Span for the same block of logic without a clear reason; doing so can create two nested spans or double-counted data.

## 6. Parent–Child in a Spring Modulith Application

Spring Modulith can create module entry observations for supported module interaction points, such as Spring bean calls at a module API and event listeners. When tracing is integrated, these observations appear as **module entry spans**.

Example:

```text
com.example.shop
├── orders
│   └── CheckoutService
├── pricing
│   └── QuoteService
└── payments
    └── PaymentService
```

`CheckoutService` calls `QuoteService` and then `PaymentService` synchronously. If all three entry points are instrumented and the span scope is preserved:

```text
HTTP POST /orders
└── orders.CheckoutService.checkout
    ├── pricing.QuoteService.quote
    └── payments.PaymentService.authorize
```

The two spans `pricing` and `payments` are typically siblings because each call occurs while `orders`'s scope is active. If `pricing` further calls `tax.TaxService.calculate()`, the `tax` span can become a child of the `pricing` span.

### 6.1. Module Spans and Custom Spans

Suppose the `payments` module has an internal risk-evaluation step:

```java
@Service
class PaymentService {

    private final Tracer tracer;
    private final RiskEvaluator riskEvaluator;

    PaymentService(Tracer tracer, RiskEvaluator riskEvaluator) {
        this.tracer = tracer;
        this.riskEvaluator = riskEvaluator;
    }

    void authorize() {
        Span span = tracer.nextSpan()
                .name("payments.risk-check")
                .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            riskEvaluator.evaluate();
        }
        catch (RuntimeException | Error ex) {
            span.error(ex);
            throw ex;
        }
        finally {
            span.end();
        }
    }
}
```

If `PaymentService.authorize()` runs inside a module entry span, `payments.risk-check` is created while that module span is active and thus becomes a **child** of that module entry span.

The module entry span still describes entering the module; the custom span describes the internal risk-check step. There is no need to expose `RiskEvaluator` as a module API just to get a span for it.

### 6.2. A Span Tree Is Not a Full Call Stack

Spring Modulith focuses on supported module entry points. An internal helper, `this.method()`, an object instantiated with `new`, a method bypassing Spring proxies, or an uninstrumented library may not emit its own span.

Therefore:

- Having a module entry span does not mean every internal method gets a span.
- Lacking a child span does not mean the child code never executed.
- If you need to measure a meaningful internal step, add an Observation or Tracer span deliberately.

## 7. Parent–Child Across HTTP and Other Services

In multi-service systems, parent-child relationships can continue across the network by propagating trace context in HTTP headers. With W3C Trace Context, the standard header is `traceparent`:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The header carries the trace ID, the sender's span ID, and trace flags. The receiving service extracts the context and creates a server span whose parent comes from the propagated context.

In Spring Boot, use auto-configured HTTP client builders so propagation works automatically:

```java
RestClient client = restClientBuilder
        .baseUrl("https://pricing.example")
        .build();
```

Or:

```java
WebClient client = webClientBuilder
        .baseUrl("https://pricing.example")
        .build();
```

`RestClient.Builder`/`WebClient.Builder` here are builders provided by Spring Boot. Creating a client completely independently via constructors/factories without using auto-configured builders can prevent trace context from being injected.

If the two sides use different propagation formats, such as W3C and B3, configure compatible formats. Missing headers or proxies stripping headers can split traces.

### 7.1. Remote Parent and Local Child

Example:

```text
Service orders
Trace T1
└── HTTP POST /orders             span O1
    └── HTTP client -> pricing    span O2

Service pricing
Trace T1
└── HTTP server /quote            span P1, parent=O2
```

In a unified UI combining both services, `P1` is a child of client span `O2`. If you only view data on the `pricing` service side, `O2` may not be visible because it belongs to another service or pipeline; a parent not appearing in the UI does not necessarily mean context failed to propagate.

## 8. Parent–Child with Async and Executors

When code switches to another thread via `@Async`, an executor, or an asynchronous event listener, the current span is typically stored in scope/thread context. The new thread does not automatically inherit the publishing thread's `ThreadLocal`.

Without context propagation:

```text
Trace T1
└── HTTP POST /orders
    └── orders.CheckoutService.checkout

Trace T2
└── notifications.ReceiptWorker.send
```

When context is captured and restored properly:

```text
Trace T1
└── HTTP POST /orders
    └── orders.CheckoutService.checkout
        └── notifications.ReceiptWorker.send
```

This is illustrative. With async tasks, the parent span may have already finished before the child starts; captured tracing context can still create a valid parent-child relationship. If the system uses span links instead of parent-child for an asynchronous workflow, a link is a separate relationship, not `parentSpanId`.

### 8.1. Using Context Propagation

In Spring Boot 3.5, you can use `ContextPropagatingTaskDecorator` on executors:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class AsyncContextConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

If you construct `ThreadPoolTaskExecutor` manually, attach the decorator directly to the executor actually used:

```java
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
```

In newer Spring Boot versions that support it, `spring.task.execution.propagate-context=true` enables propagation for the auto-configured `AsyncTaskExecutor`. Custom executors still need explicit configuration.

Context propagation only restores contexts that have matching accessors. It does not transfer an active JDBC transaction to a new thread, nor does it replace dedicated `SecurityContext` configuration.

### 8.2. Spring Modulith Event Listeners

`@ApplicationModuleListener` runs listeners asynchronously relative to the transaction and in a new transaction under Spring Modulith semantics. If you want the listener span to link to the event publisher's trace, the executor/dispatcher must preserve the appropriate tracing context.

Do not assume:

- Because a listener runs after commit, it will definitely share the request's trace ID.
- Because a listener shares a trace ID, it shares the publisher's transaction.
- Because no listener span is visible, the event was definitely not received.

Inspect trace IDs, logs, the event publication registry (if enabled), transaction phases, and business state.

## 9. Catching Exceptions and Ending Spans Properly

Spans should be ended inside `finally` so they are never leaked when code throws an error:

```java
Span span = tracer.nextSpan()
        .name("payments.authorize")
        .start();

try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
    paymentGateway.authorize();
}
catch (RuntimeException | Error ex) {
    span.error(ex);
    throw ex;
}
finally {
    span.end();
}
```

Key reminders:

1. `span.error(ex)` records the exception on the span; the application still needs to handle or rethrow the exception per business policy.
2. `span.end()` must run exactly once after the span's work completes.
3. `SpanInScope` closes automatically via try-with-resources, even on exceptions.
4. Do not end a parent span before synchronous work belonging to the parent finishes.
5. Never hold a scope open across another thread.

When using the Observation API, `observe(...)` or `start()/openScope()/stop()` manage the observation lifecycle; you still must ensure scopes close in the proper order.

## 10. Sampling and Parent–Child Visibility

Spans may be created in the application but not sent to the backend due to sampling. Spring Boot defaults to sampling a portion of requests (commonly 10% in current standard configs); you can configure:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

`1.0` suits labs or short-term controlled investigations; it should not be applied blindly to high-traffic production. OpenTelemetry provides parent-based samplers; children generally follow the parent's sampling decision.

If a parent is sampled yet a child does not appear, check:

- Was the child span actually created and ended?
- Did the exporter report errors, or has the batch not flushed yet?
- Does the collector have filters or attribute/span limits?
- Is the backend filtering by service/time range?
- Are parent and child sent to the same backend and same tenant?

A missing span in the UI is not always proof that code did not run.

## 11. Reading the Span Tree in a Trace Backend

Investigation workflow:

1. Search traces by `traceId`, request path, or a governed correlation ID.
2. Identify the incoming HTTP span or remote parent.
3. Filter module entry spans by `module.identifier`, `module.method`, and `module.invocation-type`.
4. Compare `spanId` and `parentSpanId` to confirm direct parents.
5. Identify intermediate spans such as HTTP client, database, or custom observations.
6. Examine the waterfall and durations; a parent typically includes the duration of synchronous children, so do not add parent and child durations as two independent intervals.
7. If async is involved, inspect context propagation and the possibility that a child started after its parent finished.
8. Cross-check with `/actuator/modulith`, event metrics, and business outcomes.

### 11.1. Metadata Example

Illustrative child span:

```json
{
  "traceId": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "spanId": "2222222222222222",
  "parentSpanId": "1111111111111111",
  "name": "pricing.calculate",
  "attributes": {
    "module.identifier": "pricing",
    "module.invocation-type": "bean"
  }
}
```

This is a conceptual sample, not a mandatory JSON format across every backend. The parent span must have `spanId=1111111111111111` in the same trace. If the UI does not show the parent, the parent may live in an upstream service, have been dropped by sampling/retention, or fall outside the current query window.

### 11.2. Parent and Child Durations

Suppose:

| Span | Duration |
| --- | ---: |
| `orders.checkout` | 120 ms |
| `pricing.calculate` | 35 ms |
| `payments.authorize` | 50 ms |

If both children run sequentially inside the parent, the parent's 120 ms already encompasses most or all of both children's time. Do not add them up to 205 ms and conclude the request took 205 ms. When supported by the backend, inspect self time/exclusive time to see the parent's own time.

If children run asynchronously or in parallel, a child's execution can overlap or end after the parent. Parent-child is a tracing relationship, not a constraint that every child's time span must fit wholly inside its parent's.

## 12. Common Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `tracer.currentSpan()` returns `null` | No active span, or code runs outside a tracing scope | Check request instrumentation and call timing |
| Child becomes a root span | `nextSpan()` ran when no current span was set | Open parent scope before creating child, or pass parent explicitly |
| Span appears, but child is missing | Sub-step not instrumented or no observation/span created | Add suitable instrumentation; do not expect every method to auto-span |
| Child attaches to previous span | Previous scope left unclosed, or new span created in wrong scope | Inspect try-with-resources and scope closing order |
| Parent missing in UI | Remote parent, sampling, retention, exporter/filter, or query range | Search by trace ID across services and pipelines |
| Span never exported | Forgot `end()`, exporter failed, or span not sampled | Ensure `end()` in `finally`; check exporter logs and sampling |
| Trace splits on `@Async` call | Context not propagated across executor | Configure `ContextPropagatingTaskDecorator` or version-appropriate property |
| Listener lands in a different trace | Async event dispatcher loses trace context | Check executor, context propagation, and event lifecycle |
| Parent ended before async child started | Parent scope finished before task ran | Capture context at submit time, or use span links/parent context per design |
| Span shows error yet HTTP is 200 | Exception was handled or mapped to a business result | Check span status/error and response logic |
| Multiple spans share similar names | Auto-instrumentation and custom observations measure the same operation | Audit handlers, `@Observed`, Tracer API, and agents |
| Parent/child durations double-counted | Reading waterfall as independent intervals | Use exclusive/self time and account for nesting |

## 13. Hands-On Exercise: Creating Parent–Child Spans for Three Modules

### Step 1 — Module Structure

```text
com.example.shop
├── orders
│   └── CheckoutService
├── pricing
│   └── QuoteService
└── payments
    └── PaymentService
```

### Step 2 — Enable Tracing

With Spring Boot 4.x, you can use the OpenTelemetry starter:

```groovy
dependencies {
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
```

This example follows the Boot 4.x configuration style; Boot 3.5 uses a different bridge/exporter and OTLP properties. Always follow a compatible BOM and docs for your exact version. In production, sampling and Actuator/backend access must be configured per load and security policy.

### Step 3 — Create a Manual Span Inside a Module

Create an observation or span around a specific business step. If using `Tracer`, ensure:

- `nextSpan()` is called while the intended parent is active.
- `withSpan(...)` wraps the exact block that should produce children.
- `SpanInScope` closes before the parent scope closes.
- Every span calls `end()` exactly once.

### Step 4 — Call APIs Across Module Boundaries

Invoke `CheckoutService` so it calls `QuoteService` and `PaymentService` in sequence. In the trace UI, locate the module spans and custom span; inspect parent IDs rather than relying on display order.

### Step 5 — Test Async

Submit a receipt task to an executor. Enable context propagation on that exact executor, then verify the worker span carries the expected trace ID and parent context. If the listener/event runs transactionally, verify commit and business state separately.

### Step 6 — Record Results

Save the test trace ID and internal screenshots or trace links per organizational policy, noting which spans are parent/child/sibling and why. Never include tokens, emails, or personal data in lab notes.

## 14. Self-Check Exercises

**Question 1.** When `tracer.nextSpan()` is called inside the scope of the `orders.checkout` span, what relationship will the new span have to `orders.checkout`?

**Question 2.** Does `tracer.withSpan(span)` end the span? Which API must you call to end it?

**Question 3.** Two spans `pricing.quote` and `payments.authorize` have the same `traceId` and the same `parentSpanId=S2`. What is their relationship?

**Question 4.** A child span has a non-empty `parentSpanId`, yet the UI does not show the parent. State three possible causes.

**Question 5.** When should you choose the Observation API instead of the Tracer API?

**Question 6.** An async task gets a new trace ID even though it was triggered from an active request. State what you should inspect before concluding business logic did not execute.

**Question 7.** A parent span finished before an async child started. Is the parent-child relationship necessarily wrong?

### Suggested Answers

1. The new span is a child of `orders.checkout` because that span was active when `nextSpan()` was called.
2. No. `withSpan()` opens a scope whose `SpanInScope` must be closed; call `span.end()` separately to end the span.
3. The two spans are **siblings**, sharing the direct parent with `spanId=S2`.
4. The parent lives in a remote service, was dropped by sampling/retention, had an exporter/filter error, or is outside the UI's query window.
5. Use Observation when observing an operation via a common abstraction that can combine metrics and tracing; use Tracer when you need a tracing-only span or lower-level control.
6. Check the `@Async` proxy, actual executor, context propagation, tracing instrumentation, and worker logs.
7. Not necessarily. If the parent context was captured properly, a child can start after the parent finishes; verify semantics and the trace backend.

## 15. Key Takeaways

- `tracer.nextSpan()` creates a child from the current span; if no current span exists, it starts a new trace. `nextSpan(parent)` lets you specify a parent explicitly.
- `withSpan(...)` opens a scope to make the span current; `SpanInScope.close()` restores the previous context; `span.end()` ends the span. **These three operations do not substitute for one another.**
- Parent-child is determined by `traceId`, `spanId`, and `parentSpanId`, not solely by module names or chronological order.
- The Observation API suits business instrumentation through a common abstraction; the Tracer API suits tracing-only spans and lower-level control.
- Spring Modulith adds module entry spans, but does not auto-span every method. Custom spans can nest under a module span if created within the active scope.
- When async, HTTP, or event listeners are involved, inspect propagation and executors; trace context is not transaction context.

### References

- [Micrometer Tracing — Using Micrometer Tracing Directly](https://docs.micrometer.io/tracing/reference/api.html): `Tracer.nextSpan()`, `nextSpan(parent)`, `withSpan(...)`, `Span.end()`, and child spans.
- [Micrometer Tracing — Span and Baggage Scopes](https://docs.micrometer.io/tracing/reference/context-contracts.html): scopes, current span, and scope-closing rules.
- [Micrometer Tracing — Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html): mapping Observations to spans.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracer implementations, sampling, custom spans, and propagation.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans, tags, and event metrics.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners and the event publication registry.
