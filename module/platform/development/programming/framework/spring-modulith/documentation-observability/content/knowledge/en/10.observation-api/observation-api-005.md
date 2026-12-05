# ObservationPredicate for Filtering Observations

> **Chapter:** Observation API  
> **Learning Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`  
> **Direction:** Use Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application. Learn the module graph, Actuator, event metrics, tracing, and context propagation to verify modular architecture at runtime.  
> **Focus:** Use Micrometer's `ObservationPredicate` to filter out unnecessary observations, retain important signals about module interactions, and understand the consequences for metrics/tracing.

## 1. Why Filter Observations?

A Spring Boot application is divided into `order`, `inventory`, and `notification` application modules. When Spring Modulith observability is enabled, calls entering module APIs and certain event listeners can be recorded as Micrometer Observations. If the system also instruments HTTP requests, HTTP clients, and business operations, a single request may produce many spans.

For example:

~~~text
POST /orders                                HTTP server
└── order.complete(...)                     Order module
    ├── inventory.reserve(...)              Inventory module
    ├── notification.pollStatus(...)        Notification module
    ├── notification.pollStatus(...)        Notification module
    └── notification.sendReceipt(...)       Notification module
~~~

If `notification.pollStatus()` is called thousands of times while adding little diagnostic value, the operations team may want to drop **observations at that specific measurement point**. At the same time, they still need to see the `order` and `inventory` spans to confirm module boundaries.

**`ObservationPredicate` lets you decide whether to create a live observation or return a no-op observation, based on the observation's name and context.** This controls telemetry at the source rather than merely hiding it in a dashboard.

One limitation to remember right from the start: **filtering an observation does not cancel the Java call, HTTP request, listener, event, or transaction.** Business code executes as usual. The predicate only affects instrumentation going through the corresponding `ObservationRegistry`.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how `ObservationPredicate` participates in the Micrometer Observation lifecycle.
2. Distinguish predicates from `ObservationFilter`, `ObservationConvention`, `MeterFilter`, and tracing samplers.
3. Register a predicate via a Spring Boot bean or directly on `ObservationRegistry`.
4. Filter by name and filter narrowly by `ModulithContext`, module identifier, and invocation type.
5. Write a test proving the observation is a no-op while business logic still executes.
6. Correlate results with the module graph, Actuator, event metrics, tracing, and context propagation.

## 2. Where Does ObservationPredicate Sit in Micrometer?

Micrometer Observation includes the following components:

| Component | Responsibility |
|---|---|
| `ObservationRegistry` | Registry holding predicate, handler, convention, and filter configurations |
| `Observation.Context` | Data carried with an observation and used throughout its lifecycle |
| `ObservationPredicate` | Decides whether an observation is enabled **at creation time** or becomes a no-op |
| `ObservationHandler` | Reacts to events such as start, stop, error; can create timers or spans |
| `ObservationFilter` | Modifies context before handler stop callbacks |
| `ObservationConvention` | Defines name, contextual name, and key-values |
| `MeterRegistry` | Stores Micrometer meters, including meters not originating from Observations |

Conceptual diagram:

~~~mermaid
flowchart TD
    A["Framework or application wants to create an observation"] --> B["Name and Observation.Context"]
    B --> C{"Do all ObservationPredicates return true?"}
    C -- "false" --> D["No-op Observation"]
    C -- "true" --> E["Active Observation"]
    E --> F["ObservationHandlers on lifecycle"]
    F --> G["Metrics via matching handler"]
    F --> H["Span via tracing handler"]
    E --> I["ObservationFilter may adjust context"]
    D --> J["Business logic still executes"]
    E --> J
~~~

Predicates are evaluated during observation creation, **before lifecycle handlers process an active observation**. This has a major implication: tags added to the context *after* that moment cannot serve as reliable filter conditions.

### 2.1. Basic API

`io.micrometer.observation.ObservationPredicate` is a functional interface with the contract:

~~~java
boolean test(String name, Observation.Context context);
~~~

- Returning `true`: does not object to creating the observation. Other predicates may still reject it.
- Returning `false`: the corresponding observation becomes a no-op.
- Throwing an exception: can disrupt observation creation, so never put business logic or error-prone I/O inside a predicate.

A no-op `Observation` does not emit real lifecycle events to handlers like a normal observation. However, with:

~~~java
Observation.createNotStarted("demo.noisy.poll", registry)
        .observe(() -> performPolling());
~~~

`performPolling()` **is still called** even when the predicate rejects the observation. A predicate is not a mechanism for halting tasks.

### 2.2. Multiple Predicates Combine with AND

If there are multiple predicates, an observation is accepted only when **all** return `true`. For example:

| P1 | P2 | Result |
|---|---|---|
| `true` | `true` | Active observation |
| `true` | `false` | No-op |
| `false` | `true` | No-op |
| `false` | `false` | No-op |

Therefore, when you only want to block a small group, **allow all observation types outside the policy scope**. Returning `false` by default for unfamiliar contexts can accidentally disable HTTP spans, business observations, and other instrumentation.

## 3. Distinguishing Predicates from Similarly Named Mechanisms

| Mechanism | Timing / Scope | When to Use | What It Does Not Solve |
|---|---|---|---|
| `ObservationPredicate` | When creating a Micrometer Observation | Decide active vs. no-op observation by name/context | Does not stop business logic |
| `ObservationFilter` | Before handler stop step | Add, remove, or modify key-values/context | Does not skip creating the observation up front |
| `ObservationConvention` | Conventions for name, contextual name, tags | Standardize telemetry content | Does not block observations itself |
| `MeterFilter` | At the Micrometer `MeterRegistry` layer | Drop or transform meters/tags | Does not automatically drop tracing spans |
| Tracing sampler | Trace layer | Reduce collected trace volume while keeping metrics | Not equivalent to disabling the Observation |
| Collector/backend filter | After telemetry emission | Limit stored/exported/queried data | Does not remove instrumentation overhead inside the app |
| `management.observations.enable.*` | Spring Boot config by name prefix | Disable observation groups with stable names | Inconvenient for complex context-based conditions |
| Removing duplicate `@Observed` annotation | At the instrumentation source | Remove redundant measurement on the same method | Does not replace other meaningful observations |

**Choosing the right layer is critical.** If you only want fewer traces while keeping HTTP request timers, a tracing sampler is better suited than a predicate blocking the entire HTTP observation. If you want to add a tag, use a convention/filter. If you need to drop a meter directly, look at `MeterFilter`.

### 3.1. ObservationPredicate Does Not Filter Every Metric

Some metrics are created directly from `MeterRegistry`:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

void recordPayment(MeterRegistry meterRegistry) {
    Counter.builder("payment.accepted")
            .register(meterRegistry)
            .increment();
}
~~~

The counter above does not necessarily go through `ObservationRegistry`; a predicate may have **no effect** on it. Similarly, Spring Modulith domain event counters such as `module.events.published` have their own recording mechanism. Do not assume that blocking a module-entry span automatically removes event publication counters.

## 4. Starting with a Name-Based Filtering Policy

### 4.1. A Minimal Example

Suppose the application has a technical observation named exactly `diagnostics.noisy.poll`. We want to drop it while keeping all other observations:

~~~java
package com.acme.shop.observability;

import io.micrometer.observation.ObservationPredicate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ObservationPolicy {

    @Bean
    ObservationPredicate skipNoisyPolling() {
        return (name, context) ->
                !"diagnostics.noisy.poll".equals(name);
    }
}
~~~

Spring Boot registers `ObservationPredicate` beans onto the auto-configured `ObservationRegistry`. You can replace the lambda bean with a `@Component implements ObservationPredicate` class if the rules become more complex.

Exact `equals` matching is appropriate when you want to exclude a single technical observation name. Avoid `contains("poll")` because it could accidentally drop unrelated observations whose names happen to contain that substring.

**Technical name is not the span display name:** tracing UIs may show the contextual name or apply other conventions. Verify the observation name from the API and actual telemetry rather than guessing from a UI title.

### 4.2. Registering Directly in Micrometer

Without Spring Boot auto-configuration, you can configure a registry directly:

~~~java
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig()
        .observationPredicate((name, context) ->
                !"diagnostics.noisy.poll".equals(name));
~~~

This is a **standalone** registry. In a Spring Boot application that has already created a registry wired with metrics/tracing handlers, **do not create a second registry just to add a predicate**. A predicate bean or appropriate `ObservationRegistryCustomizer` avoids losing the existing registry's handler/exporter configuration.

### 4.3. When to Use Properties Instead of Java?

If you need to disable a group of names by prefix, Spring Boot supports configuration:

~~~yaml
management:
  observations:
    enable:
      diagnostics:
        noisy: false
~~~

With this setting, Spring Boot disables observations whose names start with the `diagnostics.noisy` prefix within the property's scope.

Key differences:

- Properties fit rules based on **name/prefix** and can be tuned per environment.
- Predicates fit rules based on **context** such as module identifier or invocation type.
- When combining multiple rules, verify whether they all target the intended observation; a single blocking rule is enough to suppress reporting.

## 5. Filtering by Spring Modulith Context

### 5.1. Why Matching Only by Name Is Not Enough

Spring Modulith records module-entry observations. In Spring Modulith **2.2.0** Javadoc, `ModulithContext.DEFAULT_CONVENTION_NAME` is `module.invocations`.

A policy like the following is overly broad if you only want to skip one method in the `notification` module:

~~~java
// Overly broad example:
return !"module.invocations".equals(name);
~~~

Multiple module entries can share the same technical observation name. This risks blocking **all** module invocations, destroying architectural visibility.

In versions supporting `ModulithContext`, the context contains:

- `getModule()`: `ObservedModule` information.
- `getInvocation()`: instrumented method invocation.
- `getModule().getIdentifier()`: application module identifier.
- `getModule().isEventListenerInvocation(getInvocation())`: distinguishes event-listener invocations from bean invocations.
- `getModule().getInvokedMethod(getInvocation())`: method name recognized by the tooling.

Thus, a predicate can rely on **typed structural data** instead of depending purely on span names.

### 5.2. Example: Filtering Bean Invocations of `notification`, Keeping Listeners

Suppose a team wants to drop module-entry observations when a public bean in `notification` is called, while **keeping** event-listener observations for that module and keeping all other modules:

~~~java
package com.acme.shop.observability;

import io.micrometer.observation.ObservationPredicate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithContext;

@Configuration(proxyBeanMethods = false)
class ModuleObservationPolicy {

    @Bean
    ObservationPredicate skipNotificationBeanEntries() {

        return (name, context) -> {

            if (!(context instanceof ModulithContext modulith)) {
                // Keep HTTP/client/business observations.
                return true;
            }

            String moduleIdentifier = modulith.getModule()
                    .getIdentifier().toString();

            boolean notification = "notification".equals(moduleIdentifier);

            boolean listener = modulith.getModule()
                    .isEventListenerInvocation(modulith.getInvocation());

            // Only block bean invocations belonging to notification.
            return !(notification && !listener);
        };
    }
}
~~~

Exact meaning:

1. If the context is not a Spring Modulith module observation, the predicate returns `true` so other layers are unaffected.
2. If the module identifier is not `notification`, keep the observation.
3. If the `notification` invocation is an event listener, keep it.
4. Only suppress observations of **ordinary bean invocations in `notification`**.

**This is an API usage example, not a recommendation to disable the `notification` module by default in production.** Keeping or dropping observations should come from monitoring requirements and the risk of losing visibility at an important entry point.

### 5.3. Filtering Only a Specific Method

Instead of blocking all bean invocations in `notification`, narrow it further by method:

~~~java
String invokedMethod = modulith.getModule()
        .getInvokedMethod(modulith.getInvocation());

boolean noisy = "pollStatus".equals(invokedMethod);

return !(notification && !listener && noisy);
~~~

This is an **additional condition snippet** for the lambda above, not a complete class. Verify the return value of `getInvokedMethod(...)` for your actual version; with overloaded methods or proxies, comparing only the name may not suffice. When exact disambiguation is needed, inspect `modulith.getInvocation().getMethod()` or the specific method contract.

### 5.4. Compile Classpath Requirement

If Java code imports `ModulithContext`, the API dependency must be on the **compile classpath**. Gradle example with a matching Spring Boot/Spring Modulith BOM:

~~~groovy
dependencies {
    implementation 'io.micrometer:micrometer-observation'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

The Insight Starter provides Actuator/observability support at runtime; declare `observability-api` with `implementation` so the compiler can resolve `ModulithContext`. Check artifact/package names for **your project's version**; API structure can vary across Spring Modulith releases.

## 6. Test Proving No-Op Does Not Cancel Business Logic

A pure Micrometer test without Spring Boot can clearly prove two things: the predicate filters the observation, yet the business lambda still runs.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;

class ObservationPredicateTests {

    @Test
    void filteredObservationIsNoopButWorkStillRuns() {

        AtomicInteger handlerStarts = new AtomicInteger();
        AtomicInteger businessCalls = new AtomicInteger();

        ObservationRegistry registry = ObservationRegistry.create();

        registry.observationConfig()
                .observationPredicate((name, context) ->
                        !"diagnostics.noisy.poll".equals(name))
                .observationHandler(
                        new ObservationHandler<Observation.Context>() {

                            @Override
                            public boolean supportsContext(
                                    Observation.Context context) {
                                return true;
                            }

                            @Override
                            public void onStart(
                                    Observation.Context context) {
                                handlerStarts.incrementAndGet();
                            }
                        });

        Observation blocked = Observation.createNotStarted(
                "diagnostics.noisy.poll", registry);

        assertTrue(blocked.isNoop());
        blocked.observe(businessCalls::incrementAndGet);

        Observation allowed = Observation.createNotStarted(
                "checkout.risk-check", registry);

        allowed.observe(businessCalls::incrementAndGet);

        assertEquals(2, businessCalls.get());
        assertEquals(1, handlerStarts.get());
    }
}
~~~

The test creates a handler that only counts `onStart` calls. The handler receives the kept observation; the observation rejected by the predicate is a no-op. Both `observe(...)` calls still execute their lambdas.

**This is a test example for learners to use**, not a claim that the test was compiled or executed in this lesson's repository. Actual behavior must be verified against your project's dependency versions.

## 7. Impact of Predicates on Traces and Metrics

Suppose `order` calls `inventory` and `notification` within one request. If a predicate blocks `notification` bean entry observations, the trace may change as follows:

~~~text
Before:
POST /orders
└── order.complete
    ├── inventory.reserve
    └── notification.pollStatus

After:
POST /orders
└── order.complete
    └── inventory.reserve

The notification.pollStatus logic still executes in both cases.
~~~

Key points to understand:

- A trace missing the `notification` span **does not mean** the method was not called.
- Spans for operations **inside** the filtered method can still be created if instrumented independently; their parent relationship may change.
- If a timer was created by a handler of the blocked observation itself, that timer will receive no new recordings.
- Counters created directly via `MeterRegistry` are not automatically blocked by predicates.
- If tracing sampling or the exporter also changed, you cannot attribute every discrepancy solely to the predicate.

### 7.1. Actuator Is Not a Trace Viewer

In dev/test environments, if Actuator and permissions allow:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith"
~~~

~~~bash
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/modulith
~~~

`/actuator/metrics` shows recorded Micrometer meters. `/actuator/modulith` exposes **module structure** metadata of the running build. To verify whether a specific span was filtered out, you need a tracing system with a configured exporter/backend, or an observation handler test as in Section 6.

### 7.2. Interaction with Spring Modulith Event Metrics

Spring Modulith registers domain event publication counters, such as:

- `module.events.published`
- `module.events.published.$moduleIdentifier.$simpleEventTypeName`

They track **event publishing**, not every call entering a module API. A predicate filtering `ModulithContext` typically targets module invocation observations; do not equate it with controlling publish counters. Nor should you treat the published counter as proof that listeners succeeded.

## 8. Filtering Observations and Context Propagation Are Two Different Issues

When Spring Modulith handles event listeners asynchronously, code may run on a different thread. Micrometer Context Propagation and executor configuration are crucial for preserving trace linkage.

| Symptom | Possible Explanation | Where to Check |
|---|---|---|
| Module entry observation is no-op | Predicate returned `false` | Predicate logic and actual received context |
| Listener has a span, but different trace ID | Context was not propagated completely | Executor, propagation, tracing configuration |
| No span in tracing backend, but metrics exist | Sampling or exporter | Sampling rate, backend, export pipeline |
| No metric, but span exists | Meter handler/filter or meter not registered | ObservationRegistry/MeterRegistry |
| Published event counter increases, but listener trace is missing | Publishing and consuming are two steps, or tracing was filtered | Publication Registry, logs, predicate, sampling |

**`ObservationPredicate` does not propagate context across threads on its own.** Conversely, blocking a parent observation can alter the child span hierarchy, but does not alter listener logic.

## 9. Common Mistakes When Using ObservationPredicate

### 9.1. Blocking All Module Observations

~~~java
// Wrong if the goal is only to drop notification polling:
return !(context instanceof ModulithContext);
~~~

Every observation with `ModulithContext` gets dropped; the module graph still shows dependencies, but traces lose evidence of those interactions.

### 9.2. Blocking All Other Observations

~~~java
// Wrong when you only want to filter module entries:
return context instanceof ModulithContext;
~~~

This code can accidentally drop HTTP, client, database, and custom business observations. Return `true` immediately for contexts outside your policy scope.

### 9.3. Relying on Tags Only Available After Stop

`ObservationFilter` can attach key-values at the stop phase. Predicates run at creation time, so **they cannot reliably see values added later**. Do not filter on a listener "succeeded" status if that status does not exist at publish or module-entry time.

### 9.4. Using Predicates as Business Measurements

Predicates are not callbacks reporting event processing success. To know whether `OrderCompleted` decremented inventory correctly, inspect final data state, trace/listener logs, and Event Publication Registry when configured. A no-op observation tells you nothing about business outcomes.

### 9.5. Filtering to Hide Duplicate Instrumentation

If both `@Observed` and Spring Modulith instrument the same method, two similar spans may appear. First inspect annotations, aspects, and scopes. Usually it is better to remove or narrow the duplicate instrumentation source directly in code. An overly broad predicate can hide legitimate module entries that actually need observation.

### 9.6. Performing I/O or Logging Identifying Data in a Predicate

Never query a database, make HTTP calls, publish events, or record business metrics inside a predicate. It should be fast and side-effect free. Avoid logging customer IDs, tokens, or sensitive payloads when recording filter decisions; many observations are created at very high frequency.

### 9.7. Misreading "Span Does Not Exist"

A missing span in a trace can be caused by:
- No actual call occurred.
- The call occurred, but instrumentation was not enabled.
- A predicate filtered out the observation.
- Sampling/exporter/backend dropped the trace.
- Context propagation was lost.
- Querying the wrong build, instance, or time window.

Therefore, **never infer a missing call solely from a missing span**.

## 10. Rollout Workflow in a Multi-Module System

A predicate change should be reviewed like an important observability policy change.

1. **Measure a baseline:** identify noisy spans/meters on the same build, scenario, and time window.
2. **Identify boundaries:** read the module graph and distinguish module entries from HTTP/client/business steps.
3. **Define a narrow condition:** match by technical name and context, preferring to keep all other observations.
4. **Verify data timing:** only use attributes available when the observation is created.
5. **Test no-op behavior:** use `Observation.isNoop()` or a handler test, counting business invocations.
6. **Verify traces:** confirm only the intended span is dropped while essential spans remain.
7. **Check metrics independently:** distinguish observation-based meters from direct `MeterRegistry` counters.
8. **Run error and async scenarios:** ensure you do not lose visibility into listener failures or retries.
9. **Document the change:** build ID, rule, goal, owner, and review criteria.

### Before/After Comparison Table

| Criterion | Before Filtering | Desired State After Filtering |
|---|---|---|
| Actual HTTP requests | 1 | 1 |
| Actual `order.complete` executions | 1 | 1 |
| Actual `notification.pollStatus` executions | e.g., 2 | Still 2 |
| HTTP observation | Present | Kept |
| Order module observation | Present | Kept |
| Notification polling observation | Present | Not created as active |
| Inventory module observation | Present | Kept |
| Event published counter | Matches publications | Unchanged by module-entry policy alone |
| DB and business result | Meets requirements | Unchanged |
| Trace volume | Includes polling spans | Fewer polling spans if tracing is active |

This table represents **experimental goals**, not pre-generated results guaranteed across every environment.

## 11. Case Study: Inventory "Disappeared" from Traces

After a deployment, dashboards still showed orders completing, and `module.events.published` kept increasing. Yet most traces no longer showed `inventory`, leading the team to think events were being lost.

Inspecting the code revealed:

~~~java
@Bean
ObservationPredicate suppressModulith() {
    return (name, context) ->
            !(context instanceof ModulithContext);
}
~~~

The original intent was to reduce spans from one unimportant module. However, the predicate blocked **every** `ModulithContext`, including `inventory`, `order`, and `notification` whenever instrumented with that context.

Resolution:

1. Narrow the condition to the exact noisy module and method, allowing all remaining contexts.
2. Verify actual execution counts via correlated logs and transaction outcomes.
3. Cross-check Event Publication Registry if enabled for transactional listeners, along with traces/spans and inventory state.
4. Annotate the time window when the overly broad filter rule was active so dashboard readers do not assume the system stopped calling the module.
5. Re-run the scenario, confirming both useful tracing and accurate business outcomes.

**Lesson learned:** filtering policies can reduce runtime architectural verification capability. A change in what appears in traces does not mean the module graph itself changed.

## 12. Practice Exercises

### Practice A: Filtering by Name

Create two observations `diagnostics.noisy.poll` and `checkout.risk-check` on the same `ObservationRegistry`. Register a predicate blocking the first observation.

**Task:** check `isNoop()`, count handler `onStart` calls, and confirm both business lambdas still execute. Predict the outcome before running.

### Practice B: Two Predicates Simultaneously

Register one predicate blocking `diagnostics.noisy.poll` and another blocking `checkout.risk-check`. Create both observations.

**Task:** explain why each observation becomes a no-op even though the other predicate might return `true`.

### Practice C: Filtering by Modulith Context

In an application with `order`, `inventory`, and `notification`, create the predicate bean from Section 5.2.

**Task:** for instrumented module entries, verify that `notification` bean invocations are blocked while `notification` event-listener invocations and `inventory` API invocations are kept.

### Practice D: Never Equate Telemetry with Business Processing

In one request, the `OrderCompleted` counter increments once, yet the trace has no listener span.

**Task:** write at least three testable hypotheses (predicate, sampling, context propagation, listener error, unconfigured registry, etc.) and choose the right evidence for each.

### Practice E: Choosing the Right Tool

A development team wants to: (a) reduce trace volume while keeping HTTP latency metrics; (b) fix a region label on observations; (c) completely drop a low-value observation; (d) restrict high-cardinality tags on a meter.

**Hints:** (a) tracing sampler, (b) convention/filter, (c) predicate or prefix config, (d) fix where the tag is created and/or `MeterFilter`.

## 13. Self-Check Questions

**Question 1.** If a predicate returns `false`, does the method inside `Observation.observe(...)` still run?

**Answer:** Yes. The observation becomes a no-op, but the business lambda still executes.

**Question 2.** Two predicates exist: P1 returns `true` and P2 returns `false`. Is an active observation created?

**Answer:** No. All predicates must allow it.

**Question 3.** Why can `return !"module.invocations".equals(name)` be dangerous?

**Answer:** That is the technical name shared by many module entries in the corresponding Spring Modulith line; the condition can block too broadly.

**Question 4.** To modify tags before handlers stop, should you choose a predicate or a filter?

**Answer:** `ObservationFilter`; predicates decide active creation vs. no-op.

**Question 5.** If an observation becomes a no-op, do all Spring Modulith domain-event counters disappear?

**Answer:** You cannot conclude that. Publish counters may be recorded directly via `MeterRegistry`; you must check the actual mechanism and meter names.

**Question 6.** In Spring Boot, do you always need to create a new `ObservationRegistry` to register a predicate?

**Answer:** No. Boot automatically registers `ObservationPredicate` beans onto the auto-configured registry.

**Question 7.** When an `inventory` span is missing, can you infer that `inventory` did not run?

**Answer:** No. You must consider predicates, instrumentation, sampling/exporters, context propagation, and business logs/data.

## 14. Review Checklist

- [ ] Identified the exact observation to drop and which operational question improves.
- [ ] Predicate filters only on information available at observation creation time.
- [ ] Contexts outside the filter scope are preserved with `return true`.
- [ ] Avoided blocking all module entries just to reduce one noisy method.
- [ ] Never used predicates to replace business rules, retry policies, or transaction handling.
- [ ] No DB/HTTP I/O or side effects inside `test(...)`.
- [ ] Distinguished predicates from filters, samplers, and `MeterFilter`.
- [ ] Confirmed business logic still executes in a no-op test.
- [ ] Compared tracing and metrics across matching build, instance, and sampling settings.
- [ ] Considered async listeners/context propagation before concluding a span disappeared.
- [ ] Documented the filtering policy and owner to avoid losing diagnostic data later.

## 15. Key Takeaways

- **`ObservationPredicate` decides at observation creation time:** `true` permits, `false` returns a no-op observation.
- It **filters telemetry**, not business logic; `observe(...)` callbacks still run normally.
- **Spring Boot auto-registers `ObservationPredicate` beans**, whereas `management.observations.enable.*` fits simple name-prefix filtering.
- With Spring Modulith, **`ModulithContext` enables filtering by module/invocation**, avoiding blanket exclusion via `module.invocations`.
- **`ObservationFilter`, `MeterFilter`, and tracing samplers** have different jobs; pick the right filtering layer.
- **A missing span does not prove a missing call.** Verify across multiple sources: module graph, Actuator, metrics, traces, publication state, and data outcomes.

## References

1. [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html) — Predicates, filters, handlers, and no-op observations.
2. [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — `ObservationRegistry` and lifecycle.
3. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — `ObservationPredicate` beans, prefix configuration, metrics/tracing.
4. [Spring Boot 3.5 — Observability](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html) — Reference for Spring Boot 3.5 applications.
5. [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Module observations and event metrics.
6. [Spring Modulith API — ModulithContext](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithContext.html) — Context, module, and default convention name.
7. [Spring Modulith API — ObservedModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ObservedModule.html) — Module identifier and method to detect event listeners.
8. [Spring Modulith API — ModulithObservations](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.html) — Observation documentation at module entry.
