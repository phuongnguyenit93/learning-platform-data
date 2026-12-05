# Identifying the Source of an Observation When Results Are Unexpected

## 1. Scenario and Goal

In a Spring Boot application structured into **application modules**, the development team enables Spring Modulith Observability to inspect interactions among `orders`, `inventory`, and `payments`. After deployment, confusing patterns show up on dashboards:

- A single transaction shows two nearly identically named spans, or a timer increments more times than the request count.
- `/actuator/metrics` contains a metric, yet the tracing system lacks the corresponding span.
- Traces show `inventory` executing while missing the `orders` span.
- An asynchronous event listener appears in a separate trace, disconnected from the initial request.
- The `module.events.published` metric increments, yet no listener execution is seen.
- The `module.identifier` tag unexpectedly carries another module's value.
- An invocation ends in failure, yet charts report mostly `error=none`.

When facing these signs, the first question should be: **At which point in the application was the signal we are viewing created, through which configuration was it processed, and at which stage was it modified?**

This lesson belongs to the **Enable Observability** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module uses Spring Modulith to generate application module boundary documentation, inspect the module graph via Actuator, and observe interactions via event metrics, tracing, and context propagation. The topic here is **identifying the source of an observation when results are unexpected**, so you can distinguish issues across business logic, instrumentation, Micrometer registries, handlers, exporters, and visualization tools.

After this lesson, you will be able to:

1. Trace a metric or span back to its **observation start site** or direct meter-recording call.
2. Distinguish Spring Boot automatic instrumentation, Spring Modulith module instrumentation, and developer-written observations.
3. Identify what modifies names, tags, errors, or parent–child relationships during an observation's lifecycle.
4. Isolate anomalies such as **missing, duplicate, wrong module, wrong duration, wrong error, and broken async linkage**.
5. Establish a repeatable, evidence-backed verification process in a test environment.

> **Principle:** A value displayed on a dashboard is **the output after multiple processing layers**. You cannot conclude "Spring Modulith created a wrong observation" simply by looking at a span's shape, metric name, or final counter.

## 2. Causal Diagram: Who Creates, Transforms, and Exports Data?

### 2.1. An Observation Is Not Synonymous with a Metric or Span

Micrometer uses an **Observation** to model an operation with a start/stop lifecycle, context, and metadata. As an observation passes through `ObservationRegistry`, registered `ObservationHandler` instances can process it to produce metrics or trace spans.

```mermaid
flowchart TD
    P["Instrumentation source: MVC / Modulith / Custom code"] --> O["Observation + Context"]
    O --> R["ObservationRegistry"]
    R --> D{"ObservationPredicate allows?"}
    D -->|"No"| N["No-op: no signals emitted through registry"]
    D -->|"Yes"| V["Convention: name and key-values"]
    V --> L["Lifecycle: start, scope, error, stop"]
    L --> F["ObservationFilter at stop stage"]
    F --> H["ObservationHandler matching context"]
    H --> M["Micrometer MeterRegistry"]
    H --> T["Micrometer Tracing bridge"]
    M --> AM["Actuator metrics / registry exporter"]
    T --> EX["Trace exporter + sampling"]
    AM --> B["Metrics backend / dashboard"]
    EX --> B
```

The diagram above is a **root-cause diagnostic model**. Callbacks run throughout the observation lifecycle; some handlers react immediately at `onStart`/`onError`, while `ObservationFilter` is normally invoked before `onStop`. Thus **do not assume every component runs sequentially once at the end of the observation**.

An observation can yield a metric, a span, both, or no external signal at all. That depends on configured handlers and monitoring infrastructure. Conversely, **not every metric originates from an Observation**: application code or libraries can record a `Counter`, `Timer`, or `Gauge` directly onto `MeterRegistry`.

### 2.2. Role of Each Stage

| Component | Responsibility | Diagnostic Question |
| --- | --- | --- |
| **Instrumentation / producer** | Decides when to record an operation and creates an Observation or meter | Who called `Observation.start()`, `observe()`, or `meterRegistry.counter()`? |
| `ObservationRegistry` | Holds handlers, predicates, filters, and conventions | Is it using Boot's shared registry or a separate registry instance? |
| `ObservationPredicate` | Permits or drops an observation upon creation | Did a filter turn the observation into a no-op? |
| `ObservationConvention` | Determines names and key-values from context | Where did `orders.submit` and the `module` tag come from? |
| `ObservationFilter` | Adds/adjusts context at completion | Why does the final value differ from the initial value? |
| `ObservationHandler` | Receives lifecycle callbacks and emits matching signals | Is a metrics/tracing handler present that supports this context type? |
| `MeterRegistry` / exporter | Stores/exports metrics | Was the metric name, tag, or registry filtered/transformed here? |
| Tracing bridge / exporter | Records spans, samples, and ships to backend | Was the span dropped by sampling, missing context, or exported elsewhere? |
| Dashboard / query | Queries, aggregates, renders | Were the right service, time window, tags, and aggregation selected? |

**Distinguish three concepts:** *Observation name* is the operation name in Micrometer; *meter name* is the metric name registered by the metrics handler or code; *span name* is the span name in tracing. They can match, yet are not required to be identical, especially with conventions or exporter mappings.

## 3. Map of Signal Sources in Spring Boot and Spring Modulith

### 3.1. Spring Boot and Spring Framework Automatic Instrumentation

Spring Boot Actuator works with Micrometer to record many built-in execution paths. With appropriate dependencies and config, for instance:

- HTTP server requests through Spring MVC/WebFlux can create server-request observations.
- Properly instrumented HTTP clients can create client-request observations.
- Other infrastructure components can emit their own observations or meters depending on starters, configuration, and versions.
- A tracing bridge can turn those observations into spans within a trace.

Therefore, seeing only an HTTP `POST /orders` span **does not prove** Spring Modulith instrumented a method in the `orders` module. The HTTP span may come from **Spring HTTP instrumentation**; a module-entry span must be verified via Spring Modulith's specific attributes.

### 3.2. How Does Spring Modulith Create Module-Entry Observations?

Spring Modulith observes interactions across **application modules** by attaching instrumentation to Spring components residing in a **module's exposed API**. Along supported paths, an interceptor creates an observation/span when that component is called.

According to Spring Modulith's supporting APIs, this mechanism involves internal components such as `ModuleObservabilityBeanPostProcessor` and `ModuleEntryInterceptor`. These are **useful clues when reading stack traces or inspecting library sources during debugging**, not classes to depend on directly in business code since they are internal implementation details.

Typical attributes on a module-entry span:

| Attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the application module, e.g., `inventory` |
| `module.name` | Display name of the module |
| `module.invocation-type` | Invocation type, e.g., `bean` or `event listener` |
| `module.method` | The instrumented method |

Not every internal Java call creates a module-entry observation. Common boundaries involve:

- Whether the component is Spring-managed or instantiated via `new`.
- Whether the method was called **through the proxy/interceptor**.
- Whether the component sits in an instrumented **module API** or is merely an internal bean.
- Whether self-invocation occurred (one method on a bean calling another method on the same bean).
- Whether application module detection settings differ from defaults.

When module spans are missing, checking the **exact instrumentation point** is far more valuable than immediately raising sampling.

### 3.3. Application-Created Observations

Teams can write manual observations inside a business use case:

```java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final ObservationRegistry registry;

    public CheckoutService(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void checkout() {
        Observation.createNotStarted("shop.checkout", registry)
                .lowCardinalityKeyValue("module", "orders")
                .lowCardinalityKeyValue("operation", "checkout")
                .observe(this::processCheckout);
    }

    private void processCheckout() {
        // Illustrative business logic.
    }
}
```

The **observation source** in this example is `Observation.createNotStarted("shop.checkout", registry)`; the name `shop.checkout` is application-defined, not a built-in Spring Modulith metric name.

If `CheckoutService` is simultaneously a module API entry point instrumented by Spring Modulith, you **may see two nested observations/spans**: the Modulith-generated module entry and the code-created `shop.checkout`. Seeing two spans is not automatically an error, yet you must decide whether both answer distinct operational questions or just add noise.

### 3.4. Annotations Are Also an Instrumentation Source

A method annotated with `@Observed` can generate an observation via Micrometer's AspectJ/AOP support if annotation support is enabled and the required dependencies are present. Merely placing the annotation **does not guarantee instrumentation activates in every version/configuration**.

A common source of duplicate spans/timers: a method already auto-instrumented (such as an HTTP controller or module entry point) is additionally annotated with `@Observed` without a clear separation of operations.

Source-tracing should inspect all three groups:

```text
1. Observation.createNotStarted(...), Observation.start(...), .observe(...)
2. @Observed, @Timed, @Counted, @NewSpan, and related AOP configuration
3. Spring Boot / Spring Modulith automatic instrumentation
```

`@Timed` or `@Counted` can register **meters** directly via their own mechanisms rather than always creating a similarly named Observation.

### 3.5. Event Publication Counters Differ from Module-Entry Observations

Spring Modulith provides the event publication metric group:

- `module.events.published`: aggregate counter of published domain events.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: dedicated counter for an event type within a module.

These are recorded by Spring Modulith's **event publication observation mechanism**. Supporting types such as `ModuleEventListener` and `ModuleEventCounterFactory` are helpful leads when investigating counter sources at the library level.

**Important:** Never infer "having one module-entry span implies `module.events.published` must increment once." A method can execute without publishing an event; one published event can trigger multiple listeners; and a counter incrementing on publish **does not confirm** listeners succeeded.

```mermaid
flowchart LR
    H["HTTP request"] --> O["orders.checkout()"]
    O --> I["inventory.reserve()"]
    O --> E["publish OrderPlaced"]
    E --> P["payments listener"]

    O -. "module entry observation may be instrumented" .-> S1["Module span"]
    I -. "module entry observation may be instrumented" .-> S2["Module span"]
    E -. "event publication instrumentation" .-> C["module.events.published counter"]
```

In the diagram, dashed arrows denote **measurement data sources**; they do not guarantee every business arrow always emits a span or counter in every configuration.

## 4. Observation Lifecycle and Where Anomalies Arise

### 4.1. Key Callbacks

Micrometer models an observation's lifecycle through these operations:

| Event | Common API | Effect |
| --- | --- | --- |
| Create | `Observation.createNotStarted(...)` | Builds observation and context, applies configuration |
| Start | `start()` | Notifies handlers that the operation started |
| Open scope | `openScope()` | Places current observation into active context, typically thread-local |
| Record error | `error(Throwable)` | Stores the error on context and invokes error callbacks |
| Emit internal event | `event(Observation.Event)` | Signals a milestone during observation |
| Close scope | `Observation.Scope.close()` | Restores/closes the current observation context |
| Stop | `stop()` | Handlers finish timers/spans and process context |

Convenience methods `observe(Runnable)` or `observe(Supplier)` manage most of the lifecycle around the supplied function, including recording any exception escaping it. When managing `start()` and `stop()` manually, the developer is responsible for ensuring clean termination.

### 4.2. Example of Incorrect Recording from Incomplete Observation Closing

Error-prone pattern:

```java
Observation observation =
        Observation.start("shop.payment", observationRegistry);

chargeCard(); // If an exception is thrown, stop() is skipped.

observation.stop();
```

If `chargeCard()` throws, the observation may never be stopped and handlers cannot complete normal measurement. Safer pattern:

```java
Observation observation =
        Observation.start("shop.payment", observationRegistry);

try (Observation.Scope scope = observation.openScope()) {
    chargeCard();
} catch (RuntimeException ex) {
    observation.error(ex);
    throw ex;
} finally {
    observation.stop();
}
```

The example assumes `chargeCard()` and `observationRegistry` are defined in the enclosing class. `try-with-resources` guarantees the scope closes; `finally` guarantees `stop()` runs. `error(ex)` marks the observed error when an exception is thrown.

**Do not mark an error merely because business logic returns `DECLINED`:** A method returning a business-rule rejection may not throw an exception. If dashboards must distinguish outcomes, use low-cardinality metadata or appropriate business metrics rather than forcing every rejection into a technical error.

### 4.3. How Do Conventions, Predicates, Filters, and Handlers Differ?

| Extension Point | Timing / Role | Symptom When Misbehaving |
| --- | --- | --- |
| `ObservationConvention` | Chooses name, contextual name, and key-values from context | Metric/span renamed; tags wrong or incomplete |
| `ObservationPredicate` | Decides whether an observation is recorded or dropped | Code runs yet no signals emit because observation becomes a no-op |
| `ObservationFilter` | Transforms context before observation stops | Final tags differ from initially assigned tags |
| `ObservationHandler` | Reacts to lifecycle events if it supports the context | Observation exists, yet expected metrics/spans are absent |
| `MeterFilter` | Filters or transforms meters when registering with `MeterRegistry` | Metric hidden, renamed, or tags dropped/added at the metrics layer |
| Sampling / exporter | Keeps, drops, or exports traces to backend | Activity/metrics exist, yet traces are missing or partially exported |

For example, `management.observations.enable.<prefix>=false` or an `ObservationPredicate` can disable observations matching a prefix. Conversely, if an observation runs yet no metric appears, check whether a metrics handler is registered and supports that context type.

**Ordering note:** `ObservationFilter` runs prior to `onStop`; do not assume adding a tag at stop time retroactively updates every piece of data already emitted at `onStart`. Runtime behavior should be verified against actual observed metrics/spans in your Micrometer version.

## 5. First Diagnostic Step: Identify What Is Actually Abnormal

### 5.1. Narrow Scope to One Repeatable Operation

Before turning on verbose logging or modifying instrumentation, define a fixed test case:

| Case Property | Example |
| --- | --- |
| Build | Commit or test application version |
| Entry point | `POST /orders` |
| Input data | One test order with an existing SKU |
| Expected outcome | One order saved, one `OrderPlaced` published |
| Execution mode | Synchronous or with `@Async`/transactional listener |
| Signals to inspect | Module spans, event counter, trace ID |
| Time window | A few minutes surrounding the test request |
| Environment | Local/staging with known sampling and exporter |

One request can traverse HTTP, module-entry instrumentation, custom `@Observed`, one or more domain events, and listeners. To pinpoint the exact source, **list the expected instrumentation points** before comparing signal counts.

### 5.2. Compare Data at Each Layer

Start with Actuator:

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/modulith
```

Endpoints are reachable only if dependencies, access/exposure, port, base path, and security align. `/actuator/modulith` provides the **module graph**, not a list of active observations.

If you have a custom `shop.checkout` observation and an active metrics handler, try:

```bash
curl -i http://localhost:8080/actuator/metrics/shop.checkout
```

If checking domain events:

```bash
curl -i http://localhost:8080/actuator/metrics/module.events.published
```

An observation can be created in code yet **lack a meter name** if no handler creates metrics, the observation was filtered out, no execution happened yet, or a registry filter renamed/dropped the meter. Do not treat an HTTP 404 from `/actuator/metrics/<name>` as conclusive proof that no observation was created.

### 5.3. Use a Branching Table to Locate the Faulty Layer

| Symptom | First Layer to Check | Next Action |
| --- | --- | --- |
| Neither metrics **nor** traces appear | Instrumentation / registry / predicate | Confirm code path, instrumented bean, handlers, and filtering |
| Metrics exist, traces are missing | Tracing bridge / sampling / exporter | Check bridge, sampler, collector, and tracing backend query |
| Traces exist, metrics are missing | Meter handler / registry / filter | Check meter registration, query name/tags, `MeterFilter` |
| Metric increments more than business expects | Event/observation creation sites, retries, listeners | Count method invocations, publish calls, auto + custom instrumentation |
| One trace has duplicate-named spans | Overlapping instrumentation sources | Separate server-request, module-entry, custom observation, annotations |
| Wrong module tag | Module metadata / convention / filter / context | Read `module.identifier` on the root span; check module discovery and propagation |
| Child span loses parent | Scope / context propagation | Check executor, reactive pipeline, async listener, detached span |
| Error is `none` despite business failure | Exception handling / metadata | Check whether exceptions escape the observation or `error()` is called |
| Duration is unexpectedly large | `start()/stop()` bounds and async operations | Determine precisely what work executes inside the observation |
| Duration is unexpectedly small | Misplaced measurement scope or early stop | Check which callback stops it and whether work runs outside scope |

This helps select the right test: **missing traces** do not always require editing instrumentation code; **duplicate spans** do not always mean two business executions.

## 6. Locating Observation Sources in Source Code

### 6.1. Identify by Name and Tags First

Suppose the trace backend displays a span named `shop.checkout` with attribute `module=orders`.

Search the codebase (in the learner's project):

```bash
rg -n 'shop[.]checkout|createNotStarted|Observation[.]start|@Observed' src
```

Finding `Observation.createNotStarted("shop.checkout", ...)` identifies a direct source. Otherwise, inspect `ObservationConvention` beans, annotations, custom handlers, and library instrumentation. Names like `http.server.requests` typically come from HTTP instrumentation; module-entry spans should be matched via `module.identifier`, `module.invocation-type`, and `module.method`.

Never rely on **span name alone** to determine the source. Conventions can rename spans, and exporters/backends may display normalized names.

### 6.2. Use Attributes to Infer the Source

| Observed Signal | Most Likely Source | How to Verify |
| --- | --- | --- |
| Span has `module.identifier` and `module.method` | Spring Modulith module-entry instrumentation | Check Spring component class, module API, and actual method |
| Observation has team-defined business name | Custom `Observation` or `@Observed` | Search the name in code, annotations, and conventions |
| Meter named `module.events.published` | Spring Modulith event publication metrics | Locate domain event publish sites, listeners, and publish counts |
| HTTP server request span | Spring Web/Boot HTTP instrumentation | Match request method/route and web observation config |
| Custom metric exists without matching observation | Direct `MeterRegistry` or meter-emitting library | Search `counter()`, `timer()`, `Gauge.builder()`, `MeterBinder` |

In Spring Modulith, module metadata is derived from the **application module model**. If package detection or `@ApplicationModule`/`@NamedInterface` changes, a method may fall under a different instrumentation scope than before.

### 6.3. When Duplicate Observations Appear

Example:

```java
@Observed(name = "shop.checkout")
public void checkout() {
    // ...
}
```

If `checkout()` itself is already wrapped by a Spring Modulith interceptor, **two measurement layers** may exist. If inside it you also call `Observation.createNotStarted("shop.checkout", ...)`, both the annotation and custom code can emit duplicate-named observations.

To pinpoint the cause, compare:

1. How many times the **method executed** using bounded business logs.
2. How many times observations passed through `onStart`/`onStop` callbacks.
3. Attributes such as `module.method` or operation name on each span.
4. **Parent–child** relationships between spans: two nested spans may be two instrumentation layers around **one** execution.
5. Whether retries, event redeliveries, or repeated client requests occurred.

When two measurement layers add no separate value, keep **one stable instrumentation point**, preserve needed names/tags, and remove the duplicate per project policy. If they measure distinct scopes, name them clearly to avoid confusion.

## 7. Attaching a Diagnostic `ObservationHandler` to Trace the Lifecycle

### 7.1. Handler Intended Only for Test Environments

When you cannot tell where an observation originates, register an extra `ObservationHandler` to log selective callbacks. Spring Boot auto-registers `ObservationHandler` beans into the auto-configured `ObservationRegistry`, depending on version and configuration.

Java example:

```java
package com.example.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("obs-debug")
public class ObservationLifecycleLogger
        implements ObservationHandler<Observation.Context> {

    private static final Logger log =
            LoggerFactory.getLogger(ObservationLifecycleLogger.class);

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context.getName() != null
                && (context.getName().startsWith("shop.")
                    || context.getName().startsWith("module."));
    }

    @Override
    public void onStart(Observation.Context context) {
        log.info("Observation START name={} tags={}",
                context.getName(), context.getLowCardinalityKeyValues());
    }

    @Override
    public void onError(Observation.Context context) {
        log.warn("Observation ERROR name={} type={}",
                context.getName(),
                context.getError() == null
                        ? "unknown"
                        : context.getError().getClass().getSimpleName());
    }

    @Override
    public void onStop(Observation.Context context) {
        log.info("Observation STOP name={}", context.getName());
    }
}
```

This is a **diagnostic instrumentation** example, not a production logging tool. Never print payloads, customer IDs, raw high-cardinality tags, or exception messages that might contain sensitive data. Enable the `obs-debug` profile only in test environments and limit its active duration to avoid log overhead.

**Scope of this handler:** It only sees observations passing through the same `ObservationRegistry`, clearing `ObservationPredicate`, and accepted by `supportsContext()`. It cannot see meters recorded **directly** onto `MeterRegistry`, nor observations dropped earlier by a predicate. Also, if module-entry observation names do not start with `module.` in your project's version, this sample predicate may not match; adjust based on actual names in your running release.

### 7.2. Reading Logs by Cause and Effect

Suppose simulated output shows:

```text
Observation START name=shop.checkout tags=[module=orders,operation=checkout]
Observation START name=module.orders tags=[module.identifier=orders]
Observation STOP name=module.orders
Observation STOP name=shop.checkout
```

These lines are a **hypothetical scenario**, not a promise of Spring Modulith's exact real log names/formats. Interpretation: custom observation `shop.checkout` wraps another module-entry observation. If dashboards count both as "checkout operations", numbers will be inflated due to **overlapping measurement scopes**, even though the business request may have executed only once.

Conversely, if the handler logs a START with no STOP, inspect the observation lifecycle and check whether code threw an exception before calling `stop()`.

### 7.3. When the Diagnostic Handler Logs Nothing

Seeing no logs does not prove code failed to run. Possibilities:

- The `obs-debug` profile is not active.
- `supportsContext()` did not match the actual observation name.
- An `ObservationPredicate` blocked it early.
- Code used a different `ObservationRegistry` from Boot's managed registry.
- Code recorded a meter directly without going through Observation.
- Module instrumentation does not apply to that method.

Therefore, before enabling deep tracing, verify **which registry** is injected and **which handlers** are registered. Avoid creating `ObservationRegistry.create()` inside individual services when the project already uses Boot's registry: doing so creates a separate registry lacking the expected metrics/tracing handlers.

## 8. Targeted Checks for Each Type of Anomaly

### 8.1. Metrics Exist, Yet Traces Are Missing

Suppose `/actuator/metrics/shop.checkout` shows a timer, yet Tempo or Zipkin has no matching span.

Check sequence:

1. The metric might come from `DefaultMeterObservationHandler` or direct `MeterRegistry` code. Verify the **metric origin**.
2. If from an Observation, check the **Micrometer Tracing bridge** configuration; working metrics do not imply a working tracing bridge.
3. Check the exporter, collector URL, service name, and backend network permissions.
4. Check **sampling**: traces may be dropped while metrics still count.
5. Check time range, service filters, collector health, and final span name in the backend.

Locally, when investigating a single request, you can temporarily set maximum sampling:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

This is a test setting to prevent sampling-related trace loss; never leave it on by default in high-traffic production systems due to load and cost.

### 8.2. Traces Exist, Yet Metrics Are Missing

Take a specific span and determine whether it originated from an Observation or directly from a tracing API. Then:

- Check the metrics handler and configured `MeterRegistry`.
- Query `/actuator/metrics` to see actual meter names; do not guess names solely from spans.
- Check whether any `MeterFilter` or `management.metrics.enable` suppresses the meter.
- Let the operation finish so the observation stops; many timers only update on `stop()`.
- Check whether key-values split data across multiple series.

If a span was created directly via a tracer API, a matching timer is **not required** to exist: metrics and traces are two mechanisms that can have separate origins.

### 8.3. Observation Has the Right Name, Yet the Wrong Module Tag

For example, an `inventory.reserve` span shows `module.identifier=orders` instead of `inventory`.

Ask in order:

1. Which application module does Spring Modulith associate with `InventoryOperations`? Check `/actuator/modulith` and packages/APIs.
2. Is this a module-entry span, or a custom child observation inheriting context from its parent?
3. Is a custom `ModulithObservationConvention` or `ObservationFilter` adding/overriding tags?
4. Was the observation created before or after a thread switch? Was stale context retained by an executor or unclosed scope?
5. In the backend, is the tag read from the **current span** or aggregated from the trace/parent?
6. Was a module display name used instead of the technical identifier in queries?

Spring Modulith supports propagating module metadata across observations within instrumented boundaries. Classes like `ModuleIdentifierPassingObservationFilter` are library details you can inspect when debugging; never assume every child span automatically carries the identifier of the module owning the **current method**. Check the exact **tag source** and that span's parent context.

### 8.4. Event Counter Increments Twice for One Request

A single request can trigger `publishEvent()` twice due to two code branches, retries, transaction logic, or redelivery. A domain event may also be published multiple times while producing only one final business outcome.

To locate the source:

- Check the exact call sites of `ApplicationEventPublisher.publishEvent(...)`.
- Distinguish **publish count** from **listener count** and **listener execution count**.
- Check retries, repeated calls, transaction boundaries, and business callbacks.
- If using custom event metrics, check whether `ModulithEventMetricsCustomizer` alters tags or measurement behavior.
- Compare metrics across controlled single runs rather than reading cumulative totals from prior runs.

**Never use the `module.events.published` counter to conclude a listener succeeded.** Confirming listeners requires business state, event publication status, and matching logs/traces.

### 8.5. Error Tag Fails to Reflect Business Failure

Suppose `checkout()` returns `PaymentDeclined` without throwing an exception. Timing handlers may record `error=none`; this is not necessarily an observability bug.

Separate two outcome types:

| Outcome Type | Representation to Consider |
| --- | --- |
| Exception actually escaping the observation | Record `error(exception)` or use `observe(...)` appropriately |
| Bounded business outcomes like `approved`/`declined` | Low-cardinality key `outcome=approved/declined` or business counter |
| Order details, user, tokens | Keep out of metric tags; restrict in logs/traces per security policy |

An exception caught inside an observation and handled cleanly may not automatically attach an error. When you need to record handled technical errors, decide explicitly which **technical failures** belong in the observation and invoke `error()` at the right point.

### 8.6. Span Duration Covers Unintended Work

An observation wrapping queries, lock waits, retries, and external calls will report a duration larger than any individual step. That does not mean the clock is broken.

To inspect measurement bounds:

- Locate the exact `start()` and `stop()`, or the lambda scope in `observe()`.
- Check whether the observation starts before or after acquiring locks/transactions.
- Check whether async calls are **awaited** or return immediately.
- Cross-check child trace spans against timestamped logs and execution times.
- For timers, inspect distribution, tags, and query math; mean and p95 have different meanings.

Calling `stop()` too early (before async work finishes) typically reports a duration shorter than end-to-end business time. Conversely, forgetting `stop()` prevents timers from recording cleanly.

## 9. Context Propagation: When an Observation Is Created Yet the Trace "Breaks"

### 9.1. What Limits Do Threads and Scopes Create?

The current observation is typically bound to a **scope in execution context**. When an `@Async` listener runs on an executor pool thread, the request thread's observation context does not automatically appear on the new thread without propagation.

Example:

```text
HTTP Thread:
  trace T1
  └── orders.place()
        └── publish OrderPlaced
              |
              v
Executor thread:
  payments.on(OrderPlaced)    <- may lose parent context T1
```

If the listener's observation is still created without receiving the parent context, the backend may show a new root span. **A detached span** is different from **the listener not running**.

### 9.2. How to Isolate the Cause

1. Check whether the listener uses `@EventListener`, `@Async`, `@ApplicationModuleListener`, or a custom executor.
2. Check trace ID/span ID in logs on **both sides** of the async boundary, if log correlation is configured.
3. Verify whether the executor is configured to propagate observation/tracing context.
4. Confirm scopes close cleanly after each task; context leaked on a pooled thread can corrupt parents or tags.
5. Check sampling and the exporter before concluding traces were actually lost.
6. Distinguish **parent context not propagated** from **tracing context propagated yet method span uninstrumented**.

With supporting Spring Boot/Framework versions, `ContextPropagatingTaskDecorator` can be used for configured executors:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class ObservationAsyncConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

This example works when the framework's auto-configuration detects and attaches the decorator to the relevant executor. **Never assume** a decorator bean affects every custom-created executor; inspect the actual executor used by the listener and wire the decorator in the right place.

Some Spring Boot releases provide `spring.task.execution.propagate-context=true` for auto-configured executors; Reactor offers `spring.reactor.context-propagation=auto`. Verify exact property names and behavior against documentation for **the exact Spring Boot/Framework version you run**.

## 10. Controlling Names, Tags, and Duplication

### 10.1. Low-Cardinality vs. High-Cardinality

Metrics typically use **low-cardinality tags**: small, stable value sets such as `module=orders`, `operation=checkout`, `outcome=success`. Tracing can add **high-cardinality attributes** per operation when aligned with security policy.

| Metadata | Example | Recommendation |
| --- | --- | --- |
| Low cardinality | `module.identifier=inventory` | Suitable for grouping metrics and traces |
| Low cardinality | `result=success/failure` | Suitable when value set is finite |
| High cardinality | `orderId=...` | Never use as metric tag; limit usage in traces |
| Sensitive data | Email, tokens, card numbers | Never record in diagnostic tags/spans/logs |

Metric series count grows with the product of tag combinations. For instance, a meter with 5 modules, 3 outcomes, and 4 operations can yield `5 × 3 × 4 = 60` combinations before counting other labels like instance/region. Attaching per-order unique IDs makes that count explode rapidly.

### 10.2. Naming Rules That Help Trace Sources

Name custom observations to reflect the **scope of the operation**:

| Name | Assessment |
| --- | --- |
| `shop.checkout` | Clear business operation |
| `shop.payment.authorize` | Clear sub-step measured independently |
| `orders` | Too broad; easily confused with module identifier |
| `request` | Ambiguous; may collide with HTTP server observation |
| `module.events.published` | Reserved semantic meaning in Spring Modulith; do not reuse for arbitrary custom timers |

Consistent naming helps cross-reference code and dashboards. On methods already instrumented by Spring Modulith, avoid adding `@Observed` merely for a prettier name; when multiple measurement layers are needed, document each layer's goal and scope clearly.

### 10.3. Changes via Conventions or Filters

Spring Modulith allows customizing `ModulithObservationConvention` in supported versions. This can alter module observation names/metadata. When unexpected changes appear after an upgrade:

- Check beans implementing `ModulithObservationConvention`.
- Check `GlobalObservationConvention`, `ObservationFilter`, and `ObservationPredicate` beans auto-registered by Boot.
- Check application-level common observation key-values configuration.
- Check `MeterFilter` if only metrics changed while traces stayed the same.
- Compare exporter naming conventions if Prometheus names differ from Actuator names.

A trace carrying tags absent from a metric is not necessarily a data bug: **high-cardinality keys are excluded from metrics**, whereas low-cardinality keys can appear in both metrics and tracing.

## 11. Practice Lab: Investigating an Anomalous Observation

### 11.1. Scenario

The application has these modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   └── CheckoutService.java
├── inventory
│   └── InventoryService.java
└── payments
    └── PaymentEventListener.java
```

Flow: an HTTP request calls `CheckoutService.checkout()`, which calls the `inventory` API and publishes `OrderPlaced`; `payments` has a listener handling the event.

Operations observes:

- The `shop.checkout` timer count is higher than expected.
- Traces contain both `shop.checkout` and a nearly identical module-entry span.
- The `payments` listener span occasionally lands in a different trace from the HTTP request.
- `module.events.published` increments while some payments remain incomplete.

### Step 1 — Narrow the Question

Pick **one request** at a specific timestamp on staging. Record its trace ID (if present), endpoint, build version, and expected event count. Never use a multi-hour aggregate dashboard screenshot to draw conclusions about a single request.

### Step 2 — List Expected Measurement Sources

| Processing Point | Possible Signal Sources |
| --- | --- |
| HTTP request `POST /orders` | Web server observation |
| `orders` API | Spring Modulith module-entry observation if instrumented |
| `CheckoutService.checkout()` | Custom `shop.checkout` or `@Observed` if configured |
| `inventory` API | Spring Modulith module-entry observation |
| `publishEvent(new OrderPlaced(...))` | Spring Modulith event publication counter |
| `PaymentEventListener` | Listener/module instrumentation if supported |
| Async executor | Context propagation determines parent/child linkage |

### Step 3 — Confirm Which Meters Exist

Call `/actuator/metrics` and inspect `shop.checkout` and `module.events.published`. Record **counts before and after** running the request in an isolated environment. Compare publish calls in code with expected events; never add differently named meters together as if they shared one unit.

### Step 4 — Find Why the Timer Increments Multiple Times

Search for `shop.checkout` in code. If the method has both `@Observed(name="shop.checkout")` and `Observation.createNotStarted("shop.checkout", ...)`, two measurement layers can record into the same meter multiple times. Inspect the lifecycle with the diagnostic handler, then remove the duplicate measurement or rename to distinguish scopes.

If no double instrumentation exists, check retries and genuine duplicate requests before renaming metrics.

### Step 5 — Distinguish Module-Entry Spans from Custom Spans

In the trace, use `module.identifier` and `module.method` to recognize Modulith spans. `shop.checkout` with `operation=checkout` signals custom instrumentation. Compare parent/child relationships and timestamps; do not count spans as order counts.

### Step 6 — Investigate Detached Listener Traces

Check whether the listener uses `@Async` or a dedicated executor. Compare request and listener trace IDs. If propagation is missing, configure the right executor and re-run the same case. Only declare the fix successful once you have evidence trace context links as expected.

### Step 7 — Verify Payment Outcomes Separately

The `module.events.published` counter only proves event publication was recorded. Inspect payment status, listener processing outcomes, logs, and event publication tracking/persistence if enabled. Distinguish unprocessed, in-flight, failed, retried, and succeeded events.

### Step 8 — Document Diagnostic Findings

| Observation | Verification Source | Valid Conclusion |
| --- | --- | --- |
| Two START observations with same name | Diagnostic handler + code search | At least two observation lifecycles passed through handlers |
| Method invoked only once | Business/test logs | Counting anomaly likely stems from instrumentation or aggregation |
| Timer increments twice | Actuator metrics or registry test | Two meter recordings occurred; locate exact sources |
| Listener in separate trace | Trace IDs + async executor | Missing propagation or intentional separate trace boundary |
| Event counter increments | Event publication instrumentation | Event was published; listener completion not yet proven |
| Wrong `module.identifier` | Module graph + convention + trace context | Must verify where tag is set or inherited |

The endpoint of the lab is **a hypothesis verified with evidence at the right layer**—for example, "custom observation and annotation both measure checkout", or "the listener's executor does not propagate the current observation"—rather than a vague claim that "Micrometer miscounts."

## 12. Common Diagnostic Pitfalls

1. **Inferring code paths straight from a dashboard.** A chart may already aggregate multiple meters, tags, instances, or requests. Always inspect the query.
2. **Assuming every metric comes from an Observation.** Event counters or custom metrics can be recorded directly onto `MeterRegistry`.
3. **Assuming one observation always emits one metric and one span.** Actual signals depend on handlers, lifecycle, events, sampling, exporters, and backends.
4. **Turning on 100% trace sampling in production as a permanent fix.** That is a short-term investigative tool in suitable environments, not a fix for code or propagation.
5. **Renaming a metric to hide duplicate instrumentation.** If two hooks measure the same operation, renaming only obscures the issue.
6. **Relying on trace ID to infer successful event delivery.** Correlation shows observational context, not that business state was committed.
7. **Putting `orderId` in metric tags to search for a single order.** This causes high cardinality; search logs/traces under appropriate security policies instead.
8. **Forgetting filters/predicates.** An observation can become a no-op before handlers receive events; missing START logs do not prove the producer didn't run.
9. **Forgetting to close scopes and stop observations.** This skews durations or context and causes unexpected parent spans.
10. **Misreading the module graph.** An edge `payments → orders` shows the listener's dependency on an event type from `orders`, not that every runtime call flows from `payments` to `orders`.
11. **Inferring errors from span counts.** A request having multiple spans is normal across HTTP, module-entry, and custom operations; evaluate each span's scope.
12. **Using docs from a different version to edit config.** Annotation support, tracing bridges, and propagation properties change across Spring Boot/Spring Modulith releases.

## 13. Self-Assessment Questions

1. Why might `shop.checkout` appear in `/actuator/metrics` while no corresponding span appears in Tempo?
2. What in Spring Modulith identifies a module-entry span, and why does not every Java call create a span?
3. How do `ObservationPredicate`, `ObservationFilter`, and `ObservationHandler` differ in timing and purpose?
4. How do you distinguish a metric created from an Observation from one recorded directly onto `MeterRegistry`?
5. Why can a method that is both Modulith-instrumented and annotated with `@Observed` produce multiple measurement layers?
6. In manual `start()/stop()` code, which two mistakes corrupt durations or errors?
7. An `@Async` listener has a new span yet is not in the same trace as the HTTP request: what should be checked?
8. Why does an incrementing `module.events.published` counter not prove listener success?
9. When `module.identifier` differs from the expected module, in what order should you inspect the module graph, conventions, and context?
10. Why should method calls, observations, and meter recordings be counted **separately** when diagnosing abnormal counts?

## 14. Official References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): application module instrumentation, module-entry span attributes, event publication metrics, `ModulithObservationConvention`.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module detection and public API boundaries.
- [Spring Modulith — API: Observability Support](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/support/package-summary.html): observability support components and instrumentation entry points.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry`, extension points, annotation support, context propagation.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, Actuator metrics endpoint, and filtering.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridges, exporters, sampling, and correlation.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): lifecycle, context, handlers, predicates, filters, and conventions.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): Observation model and core building blocks.

> **Remember:** To locate an observation's source when results are unexpected, follow the chain **code/instrumentation → ObservationRegistry → predicate/convention/filter → handler → MeterRegistry or tracing exporter → dashboard**. With Spring Modulith, distinguish **module-entry observations** from **event publication counters**; with Spring Boot, distinguish **automatic HTTP observations** from **custom instrumentation**. A conclusion is only reliable when cross-checked against source code, observation lifecycle, and operational signals from the same test run.
