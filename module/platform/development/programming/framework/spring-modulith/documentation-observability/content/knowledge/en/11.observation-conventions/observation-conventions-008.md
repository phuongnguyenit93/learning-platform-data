# Keeping Observation Names Stable Across Upgrades

## 1. Why Is an Observation Name an Operational Contract?

In a Spring Boot application using **Spring Modulith**, the architecture is split into application modules such as **order**, **payment**, and **notification**. Module graph documentation and Actuator show how modules are identified; Micrometer Observations, metrics, and tracing show how they interacted at runtime. To compare data across releases, you must first know **whether you are measuring the same operation with the same name and the same set of labels**.

This lesson belongs to the **Observation convention** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The scope of the learning module is documenting application module boundaries and observing interactions across parts of Spring Boot, including the module graph, Actuator, event metrics, tracing, and context propagation. The specific focus here is **keeping observation names stable across framework upgrades, code refactors, and deployment changes**.

Suppose v1 emits the metric `shop.order.confirm`, and after an upgrade a library renames it to `shop.orders.confirmation`. Without preparation, dashboards may plot two disconnected time series; alerts querying the old name go silent; and trace queries by operation name may stop finding new data. **The business logic has not necessarily broken, yet the monitoring system can no longer see it.**

After finishing, you should be able to:

1. Distinguish **technical observation name**, **contextual name**, backend-exported meter names, and attributes/tags.
2. Use **ObservationConvention** to define stable names for application-owned instrumentation.
3. Know when to choose **ModulithObservationConvention** to preserve the naming contract of module observations.
4. Verify name/tag changes before and after upgrades using contract tests and smoke tests.
5. Plan migrations for dashboards, alerts, trace searches, service names, and labels when changing the telemetry contract is unavoidable.

## 2. What Does a Name Change Affect?

An Observation can feed into multiple systems:

~~~mermaid
flowchart LR
    Code["Business code / Spring Modulith instrumentation"] --> Obs["Micrometer Observation"]
    Convention["ObservationConvention"] --> Obs
    Obs --> Meter["Metrics ObservationHandler"]
    Obs --> Tracing["Tracing ObservationHandler"]
    Meter --> Registry["MeterRegistry"]
    Registry --> Metrics["Actuator / Prometheus / Metrics backend"]
    Tracing --> Export["Zipkin or OTLP exporter"]
    Export --> Trace["Trace backend"]
    Metrics --> Dashboard["Dashboard + alert"]
    Trace --> Query["Trace search + investigation"]
~~~

The convention defines **naming rules and KeyValues**, while ObservationHandler/MeterRegistry/exporters decide how data is recorded. A change can impact:

| Surface | Example before → after | Potential impact |
| --- | --- | --- |
| **Technical name** | `shop.order.confirm` → `shop.orders.confirmation` | New metric series; queries on the old name stop receiving new data points. |
| **Contextual name** | `confirm order` → `order confirmation` | Displayed span name and trace search conditions may differ; technical metric name may stay unchanged. |
| **Low-cardinality keys** | `module=order` → `module=orders` | Dashboard group-by views and tag-based alerts split into two groups. |
| **High-cardinality keys** | `order.ref` → `order.id` | Trace queries filtering by the old attribute stop returning matches. |
| **Service/resource name** | `shop-modulith` → `shop-core` | Trace/metric backends may treat it as a brand-new service. |
| **Export format** | Micrometer logical name → Prometheus series name | Characters may be normalized, unit suffixes appended, or mapping changed. |

**Keeping the technical name stable is not enough if dashboards also depend on key/tag names.** Treat every important observation as a **contract with a name, semantic meaning, tags, cardinality, and usage guide**.

## 3. Distinguishing Technical Name and Contextual Name

Micrometer's `ObservationConvention<T extends Observation.Context>` lets you customize two easily confused concepts:

- **getName()** provides the Observation's **technical name**. This usually forms the basis for naming meters created by metrics handlers and serves as the logical identifier for enabling/disabling observations by name.
- **getContextualName(context)** provides a human-readable name in the execution context, used by tracing to name spans in many instrumentations.
- **getLowCardinalityKeyValues(context)** provides bounded-value labels, used for metrics and traces by compatible handlers.
- **getHighCardinalityKeyValues(context)** provides higher-cardinality attributes, usually meant for tracing; avoid putting them into metric labels.
- **supportsContext(context)** determines which Observation.Context types the convention supports.

The **technical name** should be highly stable, e.g., `shop.order.confirm`, free of order IDs, timestamps, instance names, or build versions. The **contextual name** can be semantically richer, yet if systems query by span name, it also becomes part of the operational contract.

| Characteristic | Technical name | Contextual name |
| --- | --- | --- |
| Common consumer | Meter name, observation enable/predicate, metric tables. | Readable span name in trace viewers. |
| Variance | Should be very low and stable across releases. | Should also remain stable if used in searches/alerts. |
| Recommended example | `shop.order.confirm` | `confirm order` |
| Example to avoid | `shop.order.3f72...` | `confirm order 3f72...` |
| When changed | Requires updating metric queries/alerts and migration. | Requires checking trace queries/span filters and runbooks. |

**Note:** How names appear in a backend depends on instrumentation, handlers, and exporters. Prometheus may transform meter representations, such as creating unit-suffixed time series. Do not assume the string shown in PromQL always matches `getName()` verbatim.

## 4. Designing a Stable Naming Contract

A contract for confirming an order can be written as follows:

| Field | Expected value | Rule |
| --- | --- | --- |
| Technical name | `shop.order.confirm` | Keep unchanged when changing implementations/repositories or splitting internal methods. |
| Contextual name | `confirm order` | Do not include individual order IDs. |
| Low-cardinality key | `business.module=order` | Bounded module list defined by architecture. |
| Low-cardinality key | `operation=confirm` | Consistent vocabulary across releases. |
| High-cardinality key | `correlation.id` if needed | Do not use for metrics; do not store sensitive values. |
| Unit | Duration | Explicitly state units and backend normalization. |
| Completion semantics | Confirmation handler returns/throws | Distinguish from queue wait time or downstream email delivery. |
| Owner | Order module | Designated owner to review any rename. |

Name operations after the **business capability being measured** rather than class/method names that change during refactoring:

~~~text
Do:
  shop.order.confirm
  shop.payment.authorize
  shop.notification.request

Avoid:
  ShopOrderServiceV2.confirmInternal
  shop.order.2026-11-27.confirm
  shop.order.<orderId>.confirm
  shop.order.confirm.<deploymentId>
~~~

Define semantics clearly: `shop.notification.request` might measure only the time to **record a notification request**, not prove the email reached the recipient. If semantics shift substantially (from "enqueue task" to "send email and await delivery"), consider an **intentional** new name and migration rather than keeping the old name while breaking historical comparability.

## 5. How Does ObservationConvention Work?

Micrometer supports conventions attached directly at instrumentation, globally registered conventions, and default conventions supplied by instrumentation. For calls supporting **custom**, **global**, and **default** conventions, the documented precedence order is:

1. **Custom convention passed directly** to the instrumentation, if present.
2. **GlobalObservationConvention** registered on ObservationRegistry where **supportsContext** matches the context.
3. **Default convention** provided by the instrumentation as a fallback.

~~~mermaid
flowchart TD
    I["Instrumentation creates Observation"] --> C{"Has custom convention?"}
    C -->|Yes| SelectCustom["Use custom"]
    C -->|No| G{"Has global convention supporting Context?"}
    G -->|Yes| SelectGlobal["Use matching global"]
    G -->|No| SelectDefault["Use default convention"]
    SelectCustom --> Name["Name + KeyValues for Observation"]
    SelectGlobal --> Name
    SelectDefault --> Name
~~~

Practical consequences:

- A **global convention** will not override a custom convention passed directly at the Observation creation site.
- A convention supporting only **OrderObservationContext** will not rename HTTP observations or Spring Modulith module observations that use different Context types.
- When writing a custom convention for library-owned instrumentation, use the library's **official extension point** instead of hacking into the registry via fragile string-name checks.
- If multiple global conventions match the same Context, check registration order and Micrometer version selection rules; avoid competing conventions for the same Observation kind.

**ObservationFilter** is a tool for adding/adjusting Context data during the Observation lifecycle; it is not the preferred mechanism to "freeze" the name of instrumentation that has its own convention. **ObservationPredicate** can suppress recording; it is also not a renaming tool.

## 6. Java Example: Stable Convention for a Business Operation

We define a dedicated Context and a dedicated Convention for **order confirmation**. The snippet below uses Micrometer Observation APIs without coupling to internal method names that might change in the future.

### 6.1. Dedicated Context

~~~java
package com.example.shop.observability;

import io.micrometer.observation.Observation;

public final class OrderConfirmationContext extends Observation.Context {
    // Add safe business metadata if the convention needs grouping.
    // Do not store tokens or sensitive contents just for telemetry.
}
~~~

### 6.2. Convention Returning a Fixed Name

~~~java
package com.example.shop.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public class StableOrderConfirmationConvention
        implements ObservationConvention<OrderConfirmationContext> {

    public static final String OBSERVATION_NAME = "shop.order.confirm";

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof OrderConfirmationContext;
    }

    @Override
    public String getName() {
        return OBSERVATION_NAME;
    }

    @Override
    public String getContextualName(OrderConfirmationContext context) {
        return "confirm order";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            OrderConfirmationContext context) {
        return KeyValues.of(
                KeyValue.of("business.module", "order"),
                KeyValue.of("operation", "confirm"));
    }
}
~~~

**Why is this design stable?** When renaming the Java class `OrderConfirmationService` to `OrderWorkflow`, moving persistence to another repository, or upgrading Spring Boot, `getName()` still returns `shop.order.confirm`. KeyValues are declared by the business contract rather than derived from class or instance names.

### 6.3. Using the Convention in a Service

~~~java
package com.example.shop.order;

import com.example.shop.observability.OrderConfirmationContext;
import com.example.shop.observability.StableOrderConfirmationConvention;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class OrderConfirmationService {

    private final ObservationRegistry registry;

    OrderConfirmationService(ObservationRegistry registry) {
        this.registry = registry;
    }

    void confirmOrder() {
        var convention = new StableOrderConfirmationConvention();

        Observation.createNotStarted(
                convention,
                OrderConfirmationContext::new,
                registry
        ).observe(this::performConfirmation);
    }

    private void performConfirmation() {
        // Actual business logic goes here.
    }
}
~~~

Here `Observation.createNotStarted(convention, contextSupplier, registry)` uses the supplied convention to obtain names and KeyValues. `observe(...)` manages start/scope, records errors on matching exceptions, and stops when the block completes. Depending on handlers attached to the registry, an Observation can emit metrics, trace spans, or both.

**Prerequisite:** the application must use an `ObservationRegistry` with appropriate handlers. In Spring Boot, inject the registry managed by auto-configuration. Creating a separate standalone registry without handlers will still run the code, yet emit no telemetry.

### 6.4. When Should You Use GlobalObservationConvention?

If many places in the application share **OrderConfirmationContext** and you control them, you can register a `GlobalObservationConvention<OrderConfirmationContext>` on the registry so instrumentation does not have to pass the custom convention at every call site. However, if code always passes a custom convention directly, custom takes precedence over global.

~~~java
package com.example.shop.observability;

import io.micrometer.observation.GlobalObservationConvention;

public final class GlobalOrderConfirmationConvention
        extends StableOrderConfirmationConvention
        implements GlobalObservationConvention<OrderConfirmationContext> {
}
~~~

**Note on the example:** to illustrate inheritance, `StableOrderConfirmationConvention` is declared without `final`. With this approach, register `GlobalOrderConfirmationConvention` as a GlobalObservationConvention bean; or have the base class implement `GlobalObservationConvention<OrderConfirmationContext>` directly. Choose **one** clear registration strategy and know which convention instrumentation selects.

## 7. Spring Modulith Has Its Own Convention

For module spans, Spring Modulith provides the **ModulithObservationConvention** interface (in package `org.springframework.modulith.observability` in current lines), extending `ObservationConvention<ModulithContext>`. Spring Modulith documentation supports **providing a ModulithObservationConvention bean** to customize Modulith-created observations.

This is the right extension point if the goal is **stabilizing Observation names for module interactions**, rather than trying to rewrite names through a global filter:

~~~java
package com.example.shop.observability;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithObservationConvention;

@Configuration(proxyBeanMethods = false)
class StableModulithNamesConfiguration {

    @Bean
    ModulithObservationConvention stableModuleObservationName() {
        return new ModulithObservationConvention() {
            @Override
            public String getName() {
                return "module.invocations";
            }
        };
    }
}
~~~

According to the current Spring Modulith API, **ModulithContext.DEFAULT_CONVENTION_NAME** has the value **module.invocations**. In the example, the string is written explicitly per the contract you want to preserve. Do not use this snippet to claim all Spring Modulith versions always return the same name; verify your running version and ensure matching Observations are actually produced.

**Essential warning:** the convention above pins only the **technical name**. `getContextualName(ModulithContext)`, tags, and how instrumentation identifies modules may still change after an upgrade. If trace searches rely on span names, verify contextual names as well; if alerts rely on `module.identifier`, verify those attributes. Never erase default module metadata just to change a name.

### Module Entry Spans and Event Publication Metrics Are Two Separate Data Types

Spring Modulith documents these module span attributes:

| Attribute | Meaning |
| --- | --- |
| **module.identifier** | Application module identifier, such as `order`. |
| **module.name** | Module display name. |
| **module.method** | Method at the module entry point. |
| **module.invocation-type** | Invocation kind, such as **bean** or **event listener**. |

Besides module spans, Spring Modulith records event publication counters, such as **module.events.published** and per-module/event-type counters. Those counters may be registered directly via `MeterRegistry` and have their own extension point; they are not automatically affected when renaming module Observations.

**Do not confuse**:

- **module.invocations** — technical name of module entry observations per convention in the referenced version.
- **module.events.published** — metric counting domain event publications.
- **/actuator/modulith** — endpoint returning architectural metadata of application modules.

These three names serve three distinct purposes. Keeping one stable does not automatically keep the other two stable.

## 8. Convention, Filter, Registry Customizer, and Exporter: Use the Right Layer

| Need | Preferred extension point | Limitation |
| --- | --- | --- |
| Keep names of app-created Observations | **ObservationConvention** attached directly to instrumentation. | Must ensure instrumentation actually uses the convention. |
| Keep module entry observation names | Spring Modulith **ModulithObservationConvention** bean. | Requires dependency/version providing this extension point. |
| Standardize metadata for an instrumentation kind | Convention specialized for that Context type. | Does not apply if Context differs or another custom convention wins. |
| Add common labels to Context | **ObservationFilter** or Boot observation config. | Should not be relied on as the sole way to guarantee technical names. |
| Register multiple components on registry | Spring Boot **ObservationRegistryCustomizer**. | Does not create spans or meters on its own; import package differs across Boot 3.x/4.x. |
| Rename tags on directly created meters | **MeterRegistryCustomizer/MeterFilter** or metrics producer extension. | Does not update trace naming at the same time. |
| Rename metrics only at backend | Recording rule/alias depending on backend. | Query-compatibility layer only; does not stabilize upstream names. |
| Preserve trace continuity across async | Tracing/context propagation + correlation IDs. | Not directly related to naming conventions. |

A safe strategy is **setting names at the instrumentation source** if you own the Observation-creating code. For framework instrumentation, prefer documented extension points; if the framework provides none, use a backend compatibility layer like a temporary transition rule and plan query upgrades, rather than fragile reflection or internal hacks.

## 9. Risks When Upgrading Spring Boot, Micrometer, and Spring Modulith

Upgrades can alter observability behavior without changing business APIs:

1. **Default convention changes**: technical name, contextual name, KeyValues, or tag cardinality may differ.
2. **Context class changes**: an old global convention no longer matches via `supportsContext`.
3. **Instrumentation point changes**: a method previously observed no longer passes through a proxy/aspect after refactoring.
4. **Exporter or registry changes**: metric names normalize differently, or spans land in another backend.
5. **Service name/resource attribute changes**: trace backend splits data into a new service.
6. **Sampling changes**: new spans stop appearing, easily mistaken for renaming or broken instrumentation.
7. **Asynchronous execution changes**: trace context breaks at an executor even though the naming convention stayed stable.

For instance, when upgrading **Spring Boot 3.x → 4.x**, in addition to starter/exporter changes, the package of `ObservationRegistryCustomizer` also changed. Projects must audit APIs, versions, and runtime output together; **clean compilation does not prove dashboards are still accurate**.

### Compatibility Matrix to Prepare Before Upgrading

| Item | Old-version baseline | New-version expectation | Evidence |
| --- | --- | --- | --- |
| Order technical name | `shop.order.confirm` | Unchanged | Contract test + Actuator metrics. |
| Contextual span name | `confirm order` | Unchanged or planned change | Trace backend. |
| Module observation | `module.invocations` | Keep chosen convention name | Tracing/module span query. |
| Module tags | `module.identifier`, `module.invocation-type` | Retain meaningful values | Span attributes. |
| Event counter | `module.events.published` | Verified independently | Actuator metrics or registry output. |
| Service name | `shop-modulith` | Unchanged if same service | Trace resource/service filter. |
| Alert queries | Old version's names, labels, thresholds | Fires when new version emits data | Staging dashboard/alert test. |

In comparison reports, record **timestamp, framework version, app version, active profile, registry/exporter, and sampling**. If two environments differ in sampling or backend, comparing raw span counts is no longer equivalent.

## 10. Recording a Baseline Before Making Changes

Run against the current version in a test or staging environment:

1. Send a repeatable set of business requests: create order, confirm payment, publish event.
2. Record logical names at `/actuator/metrics` and metrics exported to registry/backend.
3. Open sample traces and record span names and stable attributes.
4. Identify dashboards, alerts, trace searches, and reports that depend on those names or labels.
5. Note components emitting metrics directly via MeterRegistry (such as event counters) so you do not lump them under Observation conventions.

Example verification commands **once the endpoint is exposed and authorized**:

~~~bash
# List logical names visible from Spring Boot Actuator.
curl -fsS http://localhost:8080/actuator/metrics

# Appears only after instrumentation has recorded data.
curl -fsS http://localhost:8080/actuator/metrics/shop.order.confirm

# Inspect Spring Modulith's event counter separately.
curl -fsS http://localhost:8080/actuator/metrics/module.events.published
~~~

Note that these commands illustrate local usage only. In real environments, use the proper management port/base path and authentication. `/actuator/metrics` is not where you query tracing spans; verifying span names requires a tracing backend such as Zipkin/Tempo/Jaeger or an equivalent pipeline.

## 11. Testing the Naming Contract with JUnit

For application-owned conventions, you can write a small unit test to guard the contract that dashboards and alerts rely on:

~~~java
package com.example.shop.observability;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderConfirmationConventionTest {

    private final StableOrderConfirmationConvention convention =
            new StableOrderConfirmationConvention();

    @Test
    void keepsTechnicalNameStable() {
        assertEquals("shop.order.confirm", convention.getName());
    }

    @Test
    void keepsContextualNameStable() {
        assertEquals(
                "confirm order",
                convention.getContextualName(new OrderConfirmationContext()));
    }

    @Test
    void onlySupportsItsOwnContext() {
        assertTrue(convention.supportsContext(
                new OrderConfirmationContext()));
        assertFalse(convention.supportsContext(
                new io.micrometer.observation.Observation.Context()));
    }
}
~~~

This test protects **naming rules and Context classification**, not an integration test proving metrics were exported. If an implementation change passes the test, the convention still preserves the naming contract. However, if instrumentation never invokes that convention, the unit test still passes even though the live system emits no metrics.

### What Integration Tests Should Be Added?

Spin up an appropriate Spring Boot application context with Boot's managed registry, trigger real instrumentation, and verify:

- `shop.order.confirm` appears after running the business operation, with expected low-cardinality keys.
- No unintended new name appears merely from renaming an internal class/method.
- Module spans carry `module.identifier` and required query attributes.
- An asynchronous listener still emits telemetry when configured with proper tracing handlers and sampling.
- Output from the exporter/backend matches the contract used by dashboards.

If using SimpleMeterRegistry or test handlers, attach appropriate handlers; plain `ObservationRegistry.create()` produces no metrics without handlers. In integration tests, use **the same convention/registry/executor** as production rather than a test model divergent from the live app.

## 12. Verifiable Upgrade Process

~~~mermaid
flowchart TD
    B["Baseline: names, tags, queries"] --> C["Lock contract with convention"]
    C --> T["Unit tests + integration tests"]
    T --> Stage["Run new version in staging"]
    Stage --> Compare{"Names and semantics compatible?"}
    Compare -->|Yes| Deploy["Roll out in waves"]
    Compare -->|No| Plan["Choose keeping old name or planned migration"]
    Plan --> Query["Dashboards/alerts query both old and new names"]
    Query --> Deploy
    Deploy --> Watch["Monitor coverage, errors, metric/trace pipeline"]
    Watch --> Cleanup["Remove old aliases after suitable retention period"]
~~~

### Phase 1 — Preparation

Record the baseline and identify owners of each critical Observation. If the current name is semantically accurate, **prefer keeping the name unchanged** via a dedicated convention. Verify that tags and service names retain the same semantics.

### Phase 2 — Implementation and Testing

Write or update custom conventions and add contract tests. Upgrade framework/dependencies in a reviewable branch. Test both synchronous flows and asynchronous listeners: **missing spans** may stem from sampling, context propagation, or exporters rather than the convention.

### Phase 3 — Coexistence Rollout

When a rename is unavoidable, update dashboards/alerts to read both series during rollout and across the historical comparison window. Depending on your backend, use **recording rules**, combined query expressions, or an observability compatibility layer. Do not assume every backend offers identical renaming features.

### Phase 4 — Verification and Cleanup

Monitor traffic, error rates, latency distributions, trace searches by service and module, and data completeness. Only after the new version stabilizes, the dual-query/retention window passes, and dashboard users have migrated should old aliases/queries be removed.

### Why Avoid Emitting Duplicate Metrics Long-Term?

Writing the same measurement under two names increases cardinality, storage, and ingestion cost, and causes double-counting if someone sums both series. **Dual-write** should only be a time-boxed, measured transition tactic when the backend lacks a suitable query-compatibility layer.

## 13. Distinguishing Naming Bugs from Telemetry Bugs

| Symptom | Hypothesis | How to check |
| --- | --- | --- |
| Old metric stops growing after upgrade | Technical name changed or instrumentation did not run. | Check `/actuator/metrics`, business logs, Context/convention types. |
| Traces not found by old span name | Contextual name changed or spans were not exported/sampled. | Search by service/time range; check tracer/exporter and other attributes. |
| Same metric name, but dashboard splits into two lines | Low-cardinality tag name/value changed. | Compare old and new label sets and dashboard templates. |
| Spans moved to another service | `spring.application.name` or resource/service.name changed. | Check resource and exporter config. |
| Global convention has no effect | Context mismatch or instrumentation passes a higher-priority custom convention. | Check `supportsContext`, convention precedence, and active registry. |
| Changed convention, yet event metric stayed unchanged | Event counter writes directly to MeterRegistry. | Check metric source and Spring Modulith's dedicated customizer. |
| Module spans do not appear | Module observability missing, proxy did not intercept, low sampling, or detached context. | Check starter, module API, trace backend, and logs. |
| Metrics present, but traces empty | Metrics handler active while tracing bridge/exporter or sampling has issues. | Check trace pipeline independently. |
| Renaming caused series count to spike | Technical label contains ID/version/timestamp. | Standardize bounded labels and remove personal data. |
| Alert stays silent when new version errors | Alert still filters old metric/tag. | Run query and test alerting in staging with live data. |

A sound diagnostic sequence: **did business code run → was an Observation created → which convention was selected → did handlers emit data → did exporter/backend ingest it → do dashboards/queries match the exact names and tags**. Isolate by layer to avoid editing business code when only a query name broke.

## 14. Important Boundaries with Module Events and Async

In a Spring Modulith application, the **module graph** describes dependencies; **/actuator/modulith** presents architectural metadata; **module entry spans** observe interactions at certain module API entry points; **event metrics** count event publications; and the **Event Publication Registry** tracks publications to transactional listeners when a suitable backend is configured. Each has its own purpose and naming policy.

If a listener uses **@ApplicationModuleListener** to run after commit and asynchronously, trace context may not cross threads or survive retries after a restart. **Keeping span names stable does not automatically reconnect parent/child traces.** You need context propagation on executors and an **eventId** in payloads/logs for business correlation.

In particular, a retried listener can produce multiple spans for the same **eventId**; that does not necessarily mean a new business event occurred. Metric labels should not include eventId because it causes high cardinality. Operation names should describe **listener execution**, while final outcomes must be verified from transactions, publication status, or downstream systems.

## 15. Practice: Catching Regressions During an Upgrade

**Scenario:** the app has `order`, `payment`, and `notification` modules. The current version uses `shop.order.confirm` and `module.invocations`; the team upgrades Spring Boot and Spring Modulith for security fixes and additional instrumentation.

Steps:

1. On the old version, trigger three sample transactions: successful order confirmation, failed confirmation, and publishing an event for `notification` to handle.
2. Save the list of metric names, labels, and trace attributes; record existing queries.
3. Add `StableOrderConfirmationConvention` and tests locking names/tags.
4. Start the new version in staging with identical test data, sampling, and exporter if possible.
5. Compare technical names, contextual names, service names, and module metadata—not merely total trace counts.
6. Intentionally change `getName()` to `shop.orders.confirmed` on a lab branch and confirm the contract test fails.
7. Revert the name and verify dashboards query the series as expected.
8. Inject a controlled failure in the `notification` listener; distinguish listener traces from event publication count metrics.

### Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Business technical name unchanged | Contract test + runtime logical meter name. |
| Intentional contextual span name | Trace search in backend. |
| Low-cardinality tags compatible | Compare bounded labels and values before/after. |
| Module spans identifiable | `module.identifier`, `module.invocation-type` attributes when instrumentation is active. |
| No series generated per orderId | Inspect labels in metrics backend. |
| Dashboards/alerts find new data | Staging queries after deployment. |
| Async failures investigable | eventId in logs, trace/exporter, and publication status when configured. |

## 16. Principles for Long-Term Maintenance

**Place contracts close to instrumentation ownership.** The `order` module should own tests for order observations. Framework instrumentation should use official convention extension points instead of patching names across scattered dashboards.

**Version semantics, not every name.** If an operation retains the same meaning, keep the name. If measurement scope or units change enough to invalidate historical comparisons, introduce a new name with review and a migration plan.

**Keep low-cardinality tag sets bounded.** Module, operation, outcome, and environment fit when their value sets are bounded; orderId, userId, email, random build IDs, and requestId do not belong in metric labels.

**Do not treat a naming contract as a complete trace guarantee.** Sampling, exporters, backends, context propagation, and telemetry security are separate layers. Verify each layer during upgrades.

**Update observability docs alongside code changes.** An operationally meaningful dashboard should link to its Observation name, labels, owner, span attributes, and duration semantics. When changing a convention, review the change like an API contract change.

## 17. References

Official sources for checking version-specific behavior and APIs:

- **Micrometer — Observation Components:** https://docs.micrometer.io/micrometer/reference/observation/components.html — custom/default/global conventions, handlers, filters, predicates, and lifecycle.
- **Micrometer — Observation Introduction:** https://docs.micrometer.io/micrometer/reference/observation/introduction.html — technical names, KeyValues, and ways to create Observations.
- **Micrometer — ObservationConvention API:** https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationConvention.html — `getName`, `getContextualName`, `supportsContext`.
- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — ModulithObservationConvention, Module Entry Spans, event publication metrics.
- **Spring Modulith — ModulithObservationConvention API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservationConvention.html — extension point for module observations.
- **Spring Boot — Observability:** https://docs.spring.io/spring-boot/reference/actuator/observability.html — ObservationRegistry, bean registration, common KeyValues, and context propagation.

## 18. Summary

**Keeping observation names stable across upgrades** means preserving a contract between instrumentation and the monitoring systems reading that data. **ObservationConvention** lets you control technical names, contextual names, and KeyValues; when tracking Spring Modulith module interactions, use **ModulithObservationConvention** to adjust the naming contract at the proper extension point.

To upgrade safely, **record a baseline**, **lock contracts with tests**, **verify at runtime**, **migrate dashboards/alerts deliberately**, and **distinguish renaming from telemetry failures**. Combining the module graph, Actuator, event metrics, tracing, logs, and context propagation keeps tracking data comparable across releases even as code and framework versions continue evolving.
