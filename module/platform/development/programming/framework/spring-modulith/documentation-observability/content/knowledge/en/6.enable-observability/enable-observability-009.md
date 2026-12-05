# Avoiding Duplicate Instrumentation of the Same Entry Point

> **Chapter:** Enable Observability  
> **Learning Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`  
> **Focus:** Using Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application. Learn module graphs, Actuator, event metrics, tracing, and context propagation to validate modular architecture at runtime.

## 1. The Problem: One Execution Producing Duplicate Traces

A Spring Boot application using Spring Modulith can record interactions at **application module boundaries**. If a development team simultaneously adds `@Observed`, `@NewSpan`, manual `Observation`, or a custom aspect **on the exact same method already observed by Spring Modulith**, a single business call can appear multiple times in a trace or get measured twice.

For example, a user invokes an order-placement API once. Business logs confirm `CheckoutFacade.placeOrder()` ran only once, yet the trace shows two spans covering the exact same duration of that method:

~~~text
HTTP POST /orders
└── module checkout: CheckoutFacade.placeOrder(...)
    └── checkout.place-order: CheckoutFacade.placeOrder(...)
        └── ...
~~~

An HTTP span and a module span can be **two valid observation layers**, because one describes the HTTP request while the other describes entering the application module. However, a `checkout.place-order` span wrapping **the entire exact method** that already has a module span usually signals that the team is instrumenting the same responsibility twice.

This confusion causes several consequences:

- Traces become bloated and noisy, causing investigators to miscount invocations.
- Total duration appears across multiple nearly identical spans; summing their durations inflates perceived execution time.
- Metrics may be recorded in two places if both mechanisms create meters; however, **not every duplicate span increments the same counter twice**.
- Sampling volume, exporter bandwidth, and trace storage costs can rise.
- Readers can mistakenly infer retries or replayed events occurred even when business logic executed only once.

The goal is **one responsible mechanism observing each entry point's boundary**, while still keeping child spans that describe genuinely distinct sub-steps.

### After This Lesson, Learners Can

1. Define "entry point" and "duplicate instrumentation" based on real observation boundaries.
2. Distinguish valid nested spans from two observations measuring the same behavior.
3. Spot common overlaps among Spring Modulith, Spring Boot Actuator, Micrometer, tracing annotations, and custom AOP.
4. Design an instrumentation ownership map across HTTP, application module, event listener, and internal business steps.
5. Investigate a duplicated trace without accidentally hiding real retries or business errors.
6. Verify changes using logs, traces, metrics, and controlled scenario tests.

## 2. Core Concepts to Understand Clearly

### 2.1. What Is an "Entry Point" Here?

An **entry point** is a place where an execution flow crosses a boundary the team wants to observe. Depending on the layer, a single request can have multiple entry points:

| Layer | Example Entry Point | Typical Observation Mechanism |
|---|---|---|
| HTTP server | `POST /orders` handled by Spring MVC | Spring Boot/Spring Framework HTTP server observation |
| Application module | API component in `order` called from outside the module | Spring Modulith observability for qualifying module interactions |
| Event listener | `inventory` receiving `OrderCompleted` | Spring Modulith observability for listeners within instrumentation scope |
| Business sub-step | Separate price check, credit limit check, or fee calculation | Manual `Observation` or properly configured `@Observed` |
| HTTP client/DB call | Calling payment service, JDBC query | Client/driver/framework instrumentation |

A single flow can legitimately contain **multiple observations across different layers and steps**. There is no rule that "a request may only have one span."

### 2.2. Instrumentation, Observation, Span, Metric

- **Instrumentation:** code or framework hooks that start/stop measurement at an execution point.
- **Observation:** Micrometer's abstraction wrapping execution with a name, context, and key-values.
- **Span:** a record of an execution segment in distributed tracing, which can be created from an observation when a tracing handler is configured.
- **Meter/metric:** aggregated numerical measurements, which can also be generated from an observation via a metrics handler.
- **Exporter/backend:** receives and displays data; the exporter is not what creates the observation at the method.

Therefore, **two instrumentations on the same method** can spawn two observations. With tracing enabled, they can produce two spans; with matching metrics handlers, they can produce two metric recordings. Actual emitted artifacts depend on `ObservationRegistry`, handlers, and configuration.

### 2.3. Distinguishing Duplicates from Valid Nested Spans

~~~mermaid
flowchart TB
    subgraph Good["Valid: one responsibility per layer"]
      A["HTTP server span"] --> B["order module entry span"]
      B --> C["validate-credit business span"]
      B --> D["HTTP client span"]
    end
    subgraph Duplicate["Suspected duplicate: two sources measuring the same segment"]
      X["HTTP server span"] --> Y["order module entry span"]
      Y --> Z["@Observed: second order module entry span"]
    end
~~~

**Evaluate by semantics**, not just count:

- `HTTP POST /orders` and `order module entry` may have nearly identical durations yet represent **two distinct boundaries**.
- `order module entry` and `credit-check` nested together make sense because `credit-check` is a specific internal step.
- Two spans both measuring `OrderFacade.placeOrder()` from entry to exit, differing only in names assigned by two libraries, are **duplicate instrumentation candidates**.
- Two similar spans whose timestamps do not overlap may be two **real invocations** from retries, re-entry, or a second request. Investigate before removing anything.

## 3. Which Points Does Spring Modulith Observe?

Spring Modulith provides observability for interactions between application modules; depending on version, configuration, and module model, it can record invocations on Spring components belonging to a **module's exposed API** and qualifying **event listeners**.

Module-related observations/spans can carry attributes such as:

| Attribute | Question It Helps Answer |
|---|---|
| `module.identifier` | Which application module is this? |
| `module.name` | Under what display name is the module shown? |
| `module.invocation-type` | Was the recognized invocation a bean invocation or an event listener? |
| `module.method` | Which method is the instrumentation point? |

**Important limitation:** Not every internal method, every Java call, or every listener automatically receives a span. Module detection, Spring beans/proxies, observability enablement, `ObservationRegistry` setup, and the Spring Modulith version determine which points are actually instrumented.

Spring Boot Actuator and Micrometer provide the collection/observation infrastructure. With Spring Modulith's Insight starter, Modulith Actuator and observability components are pulled in via that version line's dependencies. Still, to see actual traces in Zipkin, Tempo, or another collector, the project must also configure a compatible tracer, exporter, and backend.

**Verification order:** confirm automatic module spans exist **before** deciding to add annotations or manual `Observation` calls on the same entry point.

## 4. Common Sources of Duplication

| First Source | Second Source | Risk / Diagnosis |
|---|---|---|
| Spring Modulith observing a module's public API | `@Observed` on that same API method, with `ObservedAspect` enabled | Two observations wrapping a single module entry |
| Spring Modulith observing a module's public API | `Observation.createNotStarted(...).observe(...)` wrapping the entire method body | Two measurements sharing the exact same execution scope |
| Spring Modulith observing an event listener | Active `@Observed` or `@NewSpan` on that same listener | Listener may get both a module span and an annotation span |
| Spring Modulith observability | Custom aspect matching all `@Service`/`@Component` beans and opening observations even for public module APIs | One API bean instrumented by two AOP layers |
| Spring Boot HTTP server instrumentation | Custom filter/interceptor opening an "HTTP server" observation for the whole request | Two HTTP server spans/metrics sharing the same responsibility |
| Micrometer client instrumentation | Custom wrapper opening an observation with the same HTTP client call semantics | Double counting/measuring network calls when scopes match |
| Automatic Java agent | Manual/framework instrumentation targeting the same point | Can emit two similar spans or trigger agent suppression depending on version |

`@Observed` **does not take effect simply by being present**: a matching annotation processor must exist, such as a configured `ObservedAspect`. Likewise, `@NewSpan` requires annotation/tracing support in the Spring Boot/Micrometer version in use. If annotation processing is inactive, it generates no spans and cannot cause duplication.

Each span source can also assign **different names**. Having identical names is not a prerequisite for duplication.

### Avoiding False Conclusions

Two spans for the same method are not necessarily caused by duplicate instrumentation if:

- The method genuinely ran twice within one request.
- Retries occurred at the client, framework listener, job, or application layer.
- A bean/proxy called back into another API sharing the same code.
- An event has multiple separate listeners.
- Traces were mis-correlated due to context propagation or backend rendering.
- The system received two requests with identical payloads.

Before deleting an annotation, verify **business execution count**, **span scope and timestamps**, **span ID/parent ID**, and **which mechanism created each observation**.

## 5. Example: Accidentally Observing a Module API Twice

Suppose the `checkout` application module exposes API component `CheckoutFacade` in the module's base package; an external HTTP handler calls into this facade.

### 5.1. Baseline: Using Module Observability

~~~java
package com.example.shop.checkout;

import org.springframework.stereotype.Service;

@Service
public class CheckoutFacade {

    private final CheckoutWorkflow workflow;

    public CheckoutFacade(CheckoutWorkflow workflow) {
        this.workflow = workflow;
    }

    public void placeOrder(String orderReference) {
        workflow.place(orderReference);
    }
}
~~~

In this example, `CheckoutWorkflow` is an existing application component; its implementation is omitted. Assume Spring Modulith instruments `CheckoutFacade.placeOrder()` at the module boundary and the environment has tracing configured.

Expected trace:

~~~text
POST /checkout                    [HTTP server]
└── checkout: placeOrder(...)     [Spring Modulith module invocation]
    └── ...
~~~

**There is no need to open another span wrapping all of `placeOrder`** merely to know this module entry occurred.

### 5.2. Adding an Annotation with the Same Scope

Another team member adds `@Observed` to "make sure the facade is traced":

~~~java
package com.example.shop.checkout;

import io.micrometer.observation.annotation.Observed;
import org.springframework.stereotype.Service;

@Service
public class CheckoutFacade {

    private final CheckoutWorkflow workflow;

    public CheckoutFacade(CheckoutWorkflow workflow) {
        this.workflow = workflow;
    }

    @Observed(name = "checkout.place-order")
    public void placeOrder(String orderReference) {
        workflow.place(orderReference);
    }
}
~~~

**When `@Observed` has an active aspect and Spring Modulith already instruments the same entry**, the trace can show:

~~~text
POST /checkout                    [HTTP server]
└── checkout: placeOrder(...)     [Modulith]
    └── checkout.place-order      [@Observed]
        └── ...
~~~

This illustrates **two nearly identical measurement scopes**. Do not rely solely on span names to attribute sources: inspect instrumentation scope, annotations, and aspect configuration.

### 5.3. Another Variant: Creating an Observation Directly Inside the Facade

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public void placeOrder(String orderReference) {
    Observation.createNotStarted("checkout.place-order", observationRegistry)
            .observe(() -> workflow.place(orderReference));
}
~~~

If this merely wraps **the exact same method body** already observed by Modulith, it creates a nearly equivalent second observation. Because it starts inside the method, the span may appear as a child of the module span; **a parent–child relationship does not prove it carries distinct meaning**.

### 5.4. Fix: Instrument Only an Internal Sub-Step Worth Measuring

Let Spring Modulith own the module boundary span and place a manual observation on **a specific business step**, such as checking credit limits:

~~~java
package com.example.shop.checkout;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class CheckoutFacade {

    private final CreditPolicy creditPolicy;
    private final CheckoutWorkflow workflow;
    private final ObservationRegistry observations;

    public CheckoutFacade(
            CreditPolicy creditPolicy,
            CheckoutWorkflow workflow,
            ObservationRegistry observations) {
        this.creditPolicy = creditPolicy;
        this.workflow = workflow;
        this.observations = observations;
    }

    public void placeOrder(String orderReference) {
        Observation.createNotStarted("checkout.credit-policy", observations)
                .observe(() -> creditPolicy.validate(orderReference));

        workflow.place(orderReference);
    }
}
~~~

`CreditPolicy` and `CheckoutWorkflow` in the example are application-defined business dependencies. The snippet illustrates where to place instrumentation; to run it, implement the corresponding types and dependencies.

Now:

~~~text
POST /checkout                         [HTTP]
└── checkout: placeOrder(...)          [Modulith boundary]
    └── checkout.credit-policy         [business sub-step]
~~~

The child span `checkout.credit-policy` has a **different meaning and narrower scope** than the module span. If another mechanism already auto-instruments `CreditPolicy.validate(...)`, check again to avoid introducing duplication at the new location.

## 6. Assigning Instrumentation Ownership by Layer

An easy operational rule is **one primary owner per boundary**:

| Boundary to Observe | Recommended Primary Owner | When to Add Manual Instrumentation? |
|---|---|---|
| HTTP request into Spring MVC/WebFlux | Framework/Boot HTTP server observation | Only for unmeasured business sub-steps, never re-wrapping the whole HTTP request |
| Call entering an application module's public API | Spring Modulith module observability, if active there | When measuring an internal step with distinct semantics |
| Spring Modulith event listener | Spring Modulith observability, if the listener is instrumented | When breaking down sub-steps inside the listener |
| HTTP client already instrumented by Micrometer | Corresponding client/library instrumentation | When separating payload prep/response handling, without re-measuring the request |
| Purely internal unmeasured business operation | Team-managed `Observation` or `@Observed` | When operation latency, errors, and context genuinely add value |
| Modulith-published domain events | Modulith event metrics | Only add extra business metrics for distinct meanings, e.g., valid order count |

This guideline is a **practical design decision**, not a claim that Spring Modulith always enables instrumentation at every entry point. Inspect actual traces and metrics for your deployed version before deciding where to add manual hooks.

Example of a system where an HTTP controller calls `OrderApplicationService.submit()`, which calls `CreditRules.check()` and sends a REST request to a payment gateway:

~~~mermaid
flowchart TD
    H["HTTP POST /orders\nBoot HTTP span"]
      --> M["order module entry\nSpring Modulith span"]
    M --> B["credit-rule validation\nManual business observation"]
    M --> C["payment HTTP call\nHTTP client instrumentation"]
    M --> E["publish OrderCompleted\nSpring Modulith event metric"]
~~~

Each node represents **a distinct semantic step**. Never emit `order.submit` spans from three different mechanisms just because three teams all want to see that call.

## 7. Event Listeners and Asynchronous Processing: An Easy Pitfall

Suppose the `inventory` module listens for `OrderCompleted` from the `order` module:

~~~java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    private final InventoryUpdater updater;

    OrderCompletedListener(InventoryUpdater updater) {
        this.updater = updater;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        updater.apply(event.orderId());
    }
}
~~~

`@ApplicationModuleListener` supports Spring Modulith's event-handling style, typically combining async execution with transactional event listener semantics per framework/version. If Modulith observability already records a listener span, adding `@Observed` on **the same `on(...)` method** (with an active aspect) risks creating a duplicate observation layer.

### Distinctions in Asynchronous Flows

1. **Listener ran once, two spans cover nearly the same scope:** suspect overlapping instrumentation.
2. **Listener ran twice:** could be retries, publication resubmission, duplicate events, or app logic; do not fix by deleting spans.
3. **Listener ran, yet spans are in different traces:** check context propagation, executor, sampling, and exporter; this is a trace-linking issue, distinct from duplicate instrumentation.
4. **Publish metric incremented once while listener was invoked multiple times:** event publication, multiple listeners, and retries have different semantics; inspect logs/publication evidence per listener.

**Overlapping example to inspect:**

~~~java
import io.micrometer.observation.annotation.Observed;
import org.springframework.modulith.events.ApplicationModuleListener;

@ApplicationModuleListener
@Observed(name = "inventory.order-completed")
void on(OrderCompleted event) {
    updater.apply(event.orderId());
}
~~~

If both mechanisms fire on the same listener, let Modulith keep the **listener entry span**, and only add internal business observations when genuinely needed, such as `inventory.stock-reconciliation`.

Note: event listener instrumentation, span names, and publication states depend on Spring Modulith version, observability settings, and listener registration. **Inspect traces from the running release to confirm**, rather than inferring solely from annotations.

## 8. How to Investigate Duplicate Spans or Metrics

Do not edit code the instant you see two similar spans. Follow the four layers of evidence below.

### Step 1 – Isolate a Single Execution

Create a deterministic test: use a low-traffic test environment, send one request with a clear correlation ID, and record start/end timestamps.

Record:

- Build/commit and versions of Spring Boot, Spring Modulith, and Micrometer.
- Entry point name, application/module, and request ID or event ID in business logs.
- How many times the handler/facade/listener actually executed.
- Count of observed traces/spans, span IDs, parent span IDs, names, and tags.

**Do not put high-cardinality IDs or sensitive data into metric tags**; IDs belong in controlled logs/traces for correlation.

### Step 2 – Compare Spans by Scope

| Symptom | Initial Interpretation | Next Check |
|---|---|---|
| HTTP server span contains Modulith module span | Usually valid: two boundaries | Names/tags and instrumentation locations |
| Module span contains a shorter business substep | Usually valid: two steps | Is the substep genuinely distinct? |
| Modulith span contains `@Observed` span on same method with matching times | Suspect two instrumentation sources on the same entry | Annotations, aspects, observability config |
| Two identically named spans with non-overlapping times | Possible two method calls | Call counts, retries, re-entry |
| Two spans with same root meaning but different trace IDs | Possible context propagation issue | Executor, context transfer, backend |
| Listener span repeats and listener logs repeat | Processing may genuinely be repeating | Registry, retries, event ID, idempotency |

Never sum parent and child span durations to calculate total request time; nested durations include overlapping time rather than disjoint intervals.

### Step 3 – Identify Who Creates Each Observation

Search **within the code you control**, right on the suspected method:

- `@Observed`, `@NewSpan`, or custom annotations on the class/method.
- `Observation.createNotStarted(...)`, `Observation.start(...)`, or similar wrapper helpers.
- Custom `@Aspect` or interceptors targeting controllers, services, or listeners.
- Spring Modulith automatic instrumentation on module APIs and listeners.
- Spring Boot, Micrometer, or Java agent instrumentation for HTTP server/client/DB.

If `@Observed` is present without a processing aspect, the annotation may **not be creating any observation at all**. If Spring Modulith does not instrument that entry point, the manual annotation might actually be the sole source. Base your diagnosis on trace data and the actual build's dependencies/configuration.

### Step 4 – Check Metrics Separately

In Spring Boot Actuator, if `metrics` is exposed and access is permitted:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith"
~~~

~~~bash
curl -i http://localhost:8080/actuator/metrics
~~~

Inspect meters emitted when running a scenario, such as `module.events.published` if supported and domain events are published. **An event-published counter cannot directly prove a method was instrumented twice**; it measures a different behavior. Check exact meter names, tags, increment counts, and which component registered each meter.

When diagnosing tracing, use an exporter/backend capable of showing full spans and tags. Calling `/actuator/modulith` alone is insufficient: it returns **module architecture metadata**, not a runtime span list.

## 9. Safe Fixes per Scenario

### 9.1. Case A: `@Observed` Overlaps Modulith Entry

**Symptom:** One request calls the facade once; the trace contains both a module span and an `@Observed` span wrapping the whole method.

**Approach:**

1. Confirm the Modulith module span already carries the module attributes needed for observability goals.
2. Remove `@Observed` from the auto-instrumented method itself if it adds no separate semantics.
3. Move manual observation to an internal sub-step that truly needs measurement, such as `order.risk-evaluation`.
4. Re-run the same scenario; compare span IDs, method execution counts, and metrics before/after.

**Do not** disable all module observability just to fix one duplicate annotation when the system still needs visibility on other entries.

### 9.2. Case B: Custom AOP Matches Too Broadly

**Symptom:** Every `@Service` method gets an internal span, including public APIs already observed by Spring Modulith; traces contain redundant layers with the same meaning.

**Approach:** Narrow the aspect's pointcut. Apply it only to a custom annotation marking **specific business sub-steps** or methods not already observed by the framework. Example project annotation:

~~~java
package com.example.shop.observability;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface BusinessStep {}
~~~

~~~java
@Service
class RiskAssessment {

    @BusinessStep
    public Decision evaluate(Order order) {
        // A distinct sub-step, not duplicating the module entry.
        return Decision.approved();
    }
}
~~~

`BusinessStep` is only a marker; instrumenting it requires a properly implemented aspect. The purpose of the example is **narrowing scope** rather than matching every service, not providing a complete setup. Check proxy/self-invocation rules and aspect ordering before assuming adding the marker produces a span.

### 9.3. Case C: Custom HTTP Filter Overlaps Boot

If Spring Boot/Spring Framework already provides HTTP server observations, a custom filter opening another observation named like `http.server.requests` for the same request is usually redundant. Consider **adding low-cardinality key-values or a suitable convention to the existing observation** if extra metadata is needed, rather than creating a second HTTP server observation. Choose the exact customization mechanism per your framework API/version.

### 9.4. Case D: Same Event Listener Receives the Event Again

If business logs show the listener genuinely ran twice, **that is a bug or business semantics requiring investigation**. Never fix it by suppressing spans, as that only masks the symptom. Check publication/resubmission, retry policy, listener registration, duplicate messages, and idempotency of data updates.

### 9.5. Case E: Spans Disappear After Removing the Annotation

If removing the annotation makes the span vanish completely, that point **was not instrumented by Modulith** in your current version/configuration. Restore an appropriate instrumentation source, or adjust API/module boundary placement and observability settings. Avoiding duplication does not mean eliminating all manual instrumentation.

## 10. Before-and-After Verification

The most useful test scenario verifies **both execution counts and telemetry quality**:

| Criterion | Before Fix | Desired After Fix |
|---|---|---|
| Business request | 1 request with correlation ID | Still exactly 1 request |
| Entry method executions | 1 run or count matching real logic | Unchanged unexpectedly |
| HTTP request span | 1 valid HTTP server observation | Preserved |
| Module boundary span | Present if Modulith instruments this point | Keeps 1 module entry scope |
| Duplicate whole-method `@Observed` span | Present if caused by annotation | Duplicate instrumentation layer gone |
| Business child span | Present when intentionally measuring a sub-step | Meaningful child spans preserved |
| Event publication and listener execution | Recorded per real behavior | Unchanged merely from instrumentation edits |
| Related metrics | Matches actual measurement counts | No duplicate semantically identical recordings |
| Trace context across async | Proper parent/link per design | Correlation preserved |

### Controlled Test Walkthrough

1. In dev/test, set up a tracing backend and suitable sampling to observe test runs. Use 100% sampling only in short, controlled windows to avoid overloading production systems.
2. Tag the request with a test ID; log one line at the start of **business execution** and one at the end to count real calls.
3. Send one request, export full spans, and record names/tags/parent IDs.
4. Confirm the duplicate instrumentation source on the method or aspect before editing.
5. Remove or narrow only the duplicate source, then re-run with the exact same input and conditions.
6. Compare business outcomes, execution counts, and traces. A trace with "fewer spans" is not enough if business behavior changed.
7. Also test error, retry, and async event branches if your application has them; ensure genuinely needed traces are not lost.

**Key evaluation point:** never use span count alone to declare success. Prove that every remaining span has a distinct measurement purpose and business behavior is unaffected.

## 11. Workarounds That Only Hide the Problem

| Tempting but Flawed Workaround | Why It Fails to Fix the Root Cause |
|---|---|
| Lowering sampling to see fewer duplicate spans | Instrumentation sources still overlap; data is merely sampled less often |
| Renaming the `@Observed` span to differ from the module span | Renaming does not change identical measurement scope |
| Using `MeterFilter` to drop metrics after creation | Can hide meters, but does not stop duplicate observations/spans |
| Turning off tracing across all modules | Risks losing visibility into cross-boundary interactions |
| Deleting spans in the tracing backend | Only alters display/storage; does not fix observation-producing code |
| Merging identically named spans in post-processing | Risks merging genuine repeated calls, retries, or distinct listeners |
| Counting spans as equal to event publish counts | Two metrics with different semantics; cannot directly validate each other |

Some libraries/agents offer automatic suppression or span merging, but do not assume such behavior works identically across versions or instrumentation layers.

## 12. Combining with Module Graph and Architectural Verification

This topic belongs to the **Spring Modulith Documentation & Observability** learning module: on one side we use `ApplicationModules` and `Documenter` to define valid boundaries, and on the other side we use Actuator, metrics, and tracing to inspect runtime interactions.

Example three-module graph:

~~~mermaid
flowchart LR
    API["web adapter"] --> Order["order"]
    Order --> Inventory["inventory"]
    Order --> Notification["notification"]
~~~

The diagram above is an **illustrative** interaction model, not fixed dependency directions that `Documenter` would infer from concrete code. If `order` publishes an event for `inventory` to consume, the static dependency may point from the consumer to the publisher's event API while runtime events flow in the opposite direction.

**Relation to duplicate instrumentation:**

- The graph shows **where boundaries sit** between modules; use it to prioritize module observability locations.
- Tracing shows **which points were actually measured** in a run and which spans nest together.
- Actuator `/actuator/modulith` returns metadata about the deployed instance's modules, **not** an entry-point invocation counter.
- Event metrics report instrumented publications, **without proving** a listener completed or that duplicate instrumentation exists.
- Context propagation links traces across async boundaries, **without removing** two instrumentation sources on the same entry point.

Structuring telemetry around module boundaries helps telemetry reflect architecture, provided every observation has **one clear measurement meaning and scope**.

## 13. Self-Practice Scenarios

### Scenario A: HTTP and Module Spans Appear Together

A `POST /orders` request produces an `http.server.requests` span and an `order.place` span. Both cover the same time window but carry different tags.

**Question:** Is this duplicate instrumentation?

**Hint:** Not enough evidence. The HTTP request and module API are two valid boundaries. Check whether two observations are measuring the exact same HTTP request or the exact same method entry.

### Scenario B: `@Observed` on a Module Facade

`OrderFacade.place()` is instrumented by Spring Modulith and also has an active `@Observed` on the same method. Traces show two nested spans of comparable duration, while business logs record only one entry.

**Question:** What should change?

**Hint:** Identify both sources and remove/narrow the manual observation with identical scope; optionally move the custom observation to a specific internal sub-step that needs measurement.

### Scenario C: Two Listener Spans, Two Inventory Updates

A listener handles one event ID twice, logs show two invocations, and stock quantity decreases twice.

**Question:** Should `@Observed` be removed to fix the business issue?

**Hint:** No. Data shows two real executions. Investigate retries/resubmission/duplicate events and idempotency. Duplicate instrumentation could coexist, yet that is a separate issue.

### Scenario D: No Listener Span

After removing `@Observed`, no spans for the listener appear in the tracing backend at all.

**Question:** Does this prove Spring Modulith is broken?

**Hint:** No. Check whether the listener falls within Modulith observability scope, whether tracing handlers/exporters work, and whether sampling/context propagation are configured. `@Observed` may have been the sole active instrumentation previously.

### Scenario E: Metric Increments Twice

A business operation runs once, yet two meters with matching names/semantics are recorded. Traces show overlapping spans. An operator suggests filtering out one meter via a metrics filter.

**Question:** Should that be accepted as the final fix?

**Hint:** Not if two instrumentation sources have been confirmed at the same point. Filtering meters only masks symptoms; fix the instrumentation source in code/configuration, then re-verify both spans and metrics.

## 14. Code Review Checklist

- [ ] Identified which entry points are already auto-instrumented by Spring Modulith or Spring Boot.
- [ ] Avoided adding `@Observed`/`@NewSpan` or manual `Observation` with the same scope just to "add a span" there.
- [ ] Ensured manual observations have clear names, scopes, and business purposes.
- [ ] Verified custom AOP pointcuts do not accidentally match all public module APIs.
- [ ] When seeing similar spans, distinguished duplicate instrumentation from genuinely repeated calls.
- [ ] Used trace/span IDs, module tags, log correlation, and business data to investigate.
- [ ] Avoided substituting event publish counters for listener execution counts or method instrumentation counts.
- [ ] Avoided using sampling, metric filters, or backend deduplication as the primary fix for overlapping instrumentation.
- [ ] Confirmed meaningful HTTP, module, event, and business-substep spans remain after changes.
- [ ] Verified async/retry flows and context propagation where applicable.
- [ ] Recorded Spring Boot, Spring Modulith, Micrometer versions and export configuration when comparing results.

## 15. Takeaways

**Avoiding duplicate instrumentation does not mean minimizing span count at any cost.** The goal is for every span/metric to have **one clear measurement meaning, one scope, and one source**.

In a Spring Modulith application:

1. Prefer framework infrastructure at boundaries it already observes well: HTTP requests, module boundaries, and qualifying listeners.
2. Use manual `@Observed`/`Observation` for additional sub-steps rather than re-wrapping an entire module entry.
3. When traces show two similar spans, verify **one versus two business executions** before concluding.
4. Combine the module graph, Actuator, metrics, tracing, event publications, and context propagation according to the specific question you need to answer.
5. After removing duplicates, verify both telemetry and **business outcomes** so real retry/event bugs are never masked.

## References

1. [Spring Modulith Reference – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Modulith Actuator, module observability, event metrics, and spans.
2. [Spring Modulith Reference – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html) — Application modules, APIs, and module boundaries.
3. [Spring Modulith Reference – Events](https://docs.spring.io/spring-modulith/reference/events.html) — Event listeners, publications, and event handling.
4. [Spring Boot Reference – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Micrometer Observation in Spring Boot.
5. [Spring Boot Reference – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — Tracers, spans, sampling, exporters, and propagation.
6. [Micrometer Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation.html) — `ObservationRegistry`, observation handlers, and instrumentation.
7. [Spring Framework Reference – Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html) — Framework-level built-in instrumentation and observation customization.
