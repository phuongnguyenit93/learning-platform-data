# Registering Listeners for All Flows or a Flow Group

A Spring Web Flow application may run multiple web journeys: account registration, order checkout, updating payment information, or password recovery. Each journey consists of **states**, **events**, and **transitions**, and sometimes invokes **subflows**. When you need logging, timing, error tracking, or a consistent security policy, inserting the same operations into every `view-state` and `action-state` causes configuration duplication.

**Flow execution listeners** address this need by receiving callbacks at milestones of the flow execution lifecycle. Spring Web Flow lets you register a listener to observe **all flows** or only **a selected set of flows**. This lesson focuses on how to register and scope listeners, followed by hands-on practice with XML and Java configuration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how `FlowExecutionListener` is invoked during the lifecycle of a flow execution.
2. Register a shared listener using `<webflow:flow-execution-listeners>`.
3. Restrict a listener to a list of flow IDs using the `criteria` attribute.
4. Configure the equivalent in Java using `getFlowExecutorBuilder(...).addFlowExecutionListener(...)`.
5. Write a simple listener for logging/observability and choose the appropriate callbacks.
6. Distinguish flow listeners, flow actions, Spring MVC interceptors, and HTTP-level listeners.
7. Verify configuration with selected flows, non-selected flows, and subflows.

## 2. Where Do Listeners Sit in Spring Web Flow?

In a Spring MVC application using Web Flow, `FlowHandlerMapping` resolves flows by URL, and `FlowHandlerAdapter` dispatches requests to `FlowExecutor`. `FlowExecutor` manages starting or resuming a **flow execution**; each execution can span multiple HTTP requests, multiple states, and subflow sessions.

`FlowExecutionListener` is an interface in package:

```java
org.springframework.webflow.execution.FlowExecutionListener
```

The listener receives notifications at milestones such as starting a flow session, signaling an event, transitioning states, preparing to render a view, pausing to wait for the user, and throwing an exception.

```mermaid
flowchart TD
    R["HTTP request / Spring MVC"] --> H["FlowHandlerAdapter"]
    H --> X["FlowExecutor"]
    X --> E["Flow execution"]
    L["FlowExecutionListener"] -. "lifecycle callbacks" .-> E
    E --> S1["start / resume"]
    S1 --> S2["state, event, transition"]
    S2 --> S3["render / pause"]
    S3 --> S4["resume or end"]
```

**Where configuration lives:** Listeners are attached to the **flow executor**, rather than adding `<listener>` to each flow definition XML file. If you only want to apply a listener to a group of flows, you specify a condition when registering it on the executor.

### 2.1. When Should You Use a Listener?

| Requirement | Use a flow listener? | Explanation |
| --- | --- | --- |
| Log flow/state/event info for diagnostics | Yes | One place to observe multiple journeys |
| Measure total flow duration or error count | Yes, if designed properly | Start/pause/resume/end milestones provide measurement points |
| Enforce Web Flow security | Yes, via a dedicated listener | Requires `SecurityFlowExecutionListener` together with `<secured>` declarations |
| Manage persistence context across the flow lifecycle | Yes, via a dedicated listener | Used with flow-managed persistence |
| Validate whether a registration form is valid | Usually no | Use form binding, validation, and corresponding services/actions |
| Save an order after the user clicks "Place Order" | Not the primary goal | Use a service in an action-state with explicit transaction boundaries |
| Intercept HTTP requests before reaching MVC | No | Use a Servlet Filter / Spring Security filter chain |

A listener is a tool for logic **cutting across multiple flows**, not a replacement for core business decisions.

## 3. Choosing the Scope: All Flows or a Group of Flows?

Suppose the registry has three flow IDs:

- `checkout`: multi-step checkout.
- `registration`: account registration.
- `catalog-search`: product search.

You want:

- `auditListener` to observe **all three** flows to record navigation info.
- `sensitiveFlowListener` to observe only **checkout** and **registration**.

You can configure:

| Listener | Scope | Purpose |
| --- | --- | --- |
| `auditListener` | All flows | Track flow ID, state, event, and errors |
| `sensitiveFlowListener` | `checkout`, `registration` | Track journeys requiring deeper auditing |

In this setup, a listener is **registered once** on `FlowExecutor` but can participate in **many different flow executions**. Therefore, a shared listener instance must be thread-safe when multiple requests/sessions run concurrently.

## 4. Approach 1: Registering via XML for All Flows

If the project configures Spring Web Flow with Spring XML, the registration element goes inside `<webflow:flow-executor>`:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="auditListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

Explanation:

1. `flowExecutor` is the engine executing the flows, referencing `flowRegistry`.
2. `<webflow:flow-execution-listeners>` holds the list of listeners for that executor.
3. `<webflow:listener ref="auditListener"/>` references a Spring bean implementing `FlowExecutionListener`.
4. Omitting `criteria` means the listener is selected for **every flow definition** handled by the executor.

Note: this belongs in the **Spring application context configuration**, not inside `checkout-flow.xml`. A listener is not discovered automatically just by being on the classpath; you must define the bean and register it with the executor.

### 4.1. Complete XML Configuration with Three Illustrative Flows

The following example uses the `webflow` namespace in a Spring XML file. The flow definition XML files must exist at the referenced paths:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <bean id="auditListener"
          class="com.example.webflow.AuditFlowListener"/>

    <bean id="sensitiveFlowListener"
          class="com.example.webflow.SensitiveFlowListener"/>

    <webflow:flow-registry id="flowRegistry">
        <webflow:flow-location id="checkout"
                               path="/WEB-INF/flows/checkout/checkout-flow.xml"/>
        <webflow:flow-location id="registration"
                               path="/WEB-INF/flows/registration/registration-flow.xml"/>
        <webflow:flow-location id="catalog-search"
                               path="/WEB-INF/flows/catalog/catalog-flow.xml"/>
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry">
        <webflow:flow-execution-listeners>
            <!-- Observe all flows; no criteria. -->
            <webflow:listener ref="auditListener"/>

            <!-- Observe only the two listed flow IDs. -->
            <webflow:listener ref="sensitiveFlowListener"
                              criteria="checkout,registration"/>
        </webflow:flow-execution-listeners>
    </webflow:flow-executor>
</beans>
```

This is an illustrative configuration for the Spring Web Flow layer; Spring MVC beans such as `FlowHandlerMapping` and `FlowHandlerAdapter` are configured in the application's MVC integration layer.

**Important:** `criteria="checkout,registration"` references **flow definition IDs**, not file names, view-state names, arbitrary URLs, or the listener's Spring bean name. In the example above, IDs are explicitly declared on each `flow-location`, so they match accurately.

## 5. Approach 2: Restricting a Listener to a Flow Group

The `criteria` attribute is placed directly on `<webflow:listener>`:

```xml
<webflow:flow-execution-listeners>
    <webflow:listener ref="auditListener"/>

    <webflow:listener ref="sensitiveFlowListener"
                      criteria="checkout,registration"/>
</webflow:flow-execution-listeners>
```

With this configuration:

| Flow ID when starting execution | `auditListener` | `sensitiveFlowListener` |
| --- | :---: | :---: |
| `checkout` | Yes | Yes |
| `registration` | Yes | Yes |
| `catalog-search` | Yes | No |

The list of flow IDs is comma-separated. When adding a new `renew-subscription` flow to the monitored group, update `criteria` to `checkout,registration,renew-subscription` and ensure the registry contains that ID.

### 5.1. Multiple Executors Can Apply Listeners Independently

If an application defines multiple `FlowExecutor` instances, each executor has its own listener list. Configuring a listener on executor A does not automatically attach it to any other executor. "All" here always means **all flow executions created/managed by the executor being configured**.

### 5.2. Rely on the Actual ID in the Registry

If flows are declared via `<webflow:flow-location-pattern>`, the framework derives IDs from file paths according to its naming rules. Before writing `criteria`, check the flow definition IDs actually published by the registry. Do not assume a file named `order-flow.xml` always has the ID `order` under every configuration style.

For example:

```xml
<!-- If the registry exposes the ID "orders/checkout",
     use that exact ID in criteria. -->
<webflow:listener ref="sensitiveFlowListener"
                  criteria="orders/checkout,accounts/registration"/>
```

Changing directory names or flow IDs in the registry can cause the listener to stop matching even though the XML configuration remains valid.

## 6. Equivalent Registration Using Java Configuration

Spring Web Flow provides a builder for the flow executor. In Java configuration extending `AbstractFlowConfiguration`, you can add listeners with `addFlowExecutionListener`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class WebFlowExecutorConfig extends AbstractFlowConfiguration {

    // flowRegistry, auditListener, and sensitiveFlowListener are defined
    // as Spring beans in the application configuration.
    @Bean
    public FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry,
            AuditFlowListener auditListener,
            SensitiveFlowListener sensitiveFlowListener) {

        return getFlowExecutorBuilder(flowRegistry)
                // First listener applies to all flows handled by the executor.
                .addFlowExecutionListener(auditListener)
                // Second listener applies only to the two specified flow IDs.
                .addFlowExecutionListener(
                        sensitiveFlowListener,
                        "checkout,registration")
                .build();
    }
}
```

The snippet assumes `FlowDefinitionRegistry`, `AuditFlowListener`, and `SensitiveFlowListener` beans are already registered in the application. For a complete Java configuration, you also need to declare the registry and wire the executor to Spring MVC.

Configuration comparison:

| XML | Java builder |
| --- | --- |
| `<webflow:listener ref="auditListener"/>` | `addFlowExecutionListener(auditListener)` |
| `<webflow:listener ref="sensitiveFlowListener" criteria="checkout,registration"/>` | `addFlowExecutionListener(sensitiveFlowListener, "checkout,registration")` |
| `<webflow:flow-executor ...>` | `getFlowExecutorBuilder(flowRegistry).build()` |

These two configurations are **alternatives to each other**. In a single application, decide which executor is actually used by `FlowHandlerAdapter`; avoid creating two separate executors and assuming they share listeners.

## 7. Writing a Lifecycle-Observing Listener

Starting with Spring Web Flow 3.x, `FlowExecutionListener` provides default callback methods, so custom classes can implement it directly and override only the needed callbacks. In older codebases, `FlowExecutionListenerAdapter` was used to avoid implementing every method; check the Javadoc for your running version when choosing.

Example of logging navigation with SLF4J:

```java
package com.example.webflow;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.FlowExecutionException;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;

public final class AuditFlowListener implements FlowExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(AuditFlowListener.class);

    @Override
    public void sessionStarted(RequestContext context,
                               FlowSession session) {
        log.info("flow_session_started flow={}",
                session.getDefinition().getId());
    }

    @Override
    public void eventSignaled(RequestContext context, Event event) {
        log.debug("flow_event event={}", event.getId());
    }

    @Override
    public void stateEntered(RequestContext context,
                             StateDefinition previousState,
                             StateDefinition state) {
        log.debug("flow_state_entered state={}", state.getId());
    }

    @Override
    public void exceptionThrown(RequestContext context,
                                FlowExecutionException exception) {
        log.warn("flow_exception kind={}",
                exception.getClass().getSimpleName());
    }
}
```

Register the Java bean if not using XML `<bean>`:

```java
@Bean
public AuditFlowListener auditListener() {
    return new AuditFlowListener();
}
```

The example logs only **flow/state/event IDs** and the **exception type**. In production, restrict logging appropriately so you do not accidentally log passwords, OTPs, card details, entire form objects, or personal data from input/output maps.

### 7.1. Selected Callbacks and When They Fire

| Callback | When is it called? | Example Use |
| --- | --- | --- |
| `sessionCreating(context, definition)` | Before creating a new flow session | Check preconditions for starting a flow |
| `sessionStarting(context, session, input)` | Session created but not yet started | Set technical input attributes when clearly designed |
| `sessionStarted(context, session)` | Flow session has started | Record start of a journey |
| `eventSignaled(context, event)` | Event signaled, before choosing/running a transition | Count emitted events |
| `transitionExecuting(context, transition)` | Transition selected, about to run | Trace navigation branches |
| `stateEntering(context, state)` | Before entering a state | Access control at an appropriate point |
| `stateEntered(context, previous, state)` | After a new state is entered | Path logging |
| `viewRendering(context, view, state)` | Before rendering a view | Monitor rendering, without altering form logic |
| `paused(context)` | Execution paused, typically waiting for interaction | Record view/wait occurrences |
| `resuming(context)` | Execution resumed after pause | Record return visits |
| `exceptionThrown(context, exception)` | Exception occurred in flow execution, before handlers | Incident monitoring |
| `sessionEnded(context, session, outcome, output)` | Flow session ended | Aggregate journey outcomes |

Callbacks receive `RequestContext`, giving access to the **current** request/flow context. Store only the values needed for observation; do not keep `RequestContext` or `FlowSession` in a singleton bean field for use in a later request.

### 7.2. One Callback Invocation Does Not Equal One Business Operation

In a multi-request flow, a user may go back to a screen, resubmit a form, or resume an existing execution. Some events or states may occur multiple times. Therefore:

- Counting views via `viewRendered` differs from counting started flow sessions.
- `eventSignaled` can occur before a transition actually completes.
- An exception observed in `exceptionThrown` may subsequently be handled by the flow's error-handling mechanism.
- Do not create orders, charge cards, or send transaction emails simply because `stateEntered` fired; those operations belong in services with idempotency mechanisms.

## 8. When Is Filtering by Flow ID Evaluated?

In the Spring Web Flow API, matching listeners are typically **attached to a flow execution when the execution is created or restored from the repository**. `FlowExecutionListenerLoader` is the strategy for selecting the array of listeners applicable to a `FlowDefinition`. An implementation can check criteria against the definition's ID.

This has two important consequences:

1. Changing the bean/listener list while an execution is already running does not automatically attach new listeners to that existing execution.
2. `criteria` is evaluated at the boundary of **selecting listeners for a flow execution**, meaning it is not a per-callback event filter running independently on every callback.

Write tests that start **new executions** after changing configuration to confirm the scope. If the application uses flow execution snapshots/restoration in the session, test the resume path as well.

### 8.1. Be Careful with Subflows

Suppose `checkout` (parent flow) calls the `verify-payment` subflow. Both participate in a related execution:

```mermaid
flowchart LR
    R["Launch checkout"] --> E["Flow execution"]
    E --> P["Flow session checkout"]
    P --> S["Flow session verify-payment"]
    S --> P
```

If you want to log callbacks inside `verify-payment` when it is **only called from checkout**, do not hastily set `criteria="verify-payment"` and assume the listener will automatically be attached to `checkout` executions. Listener selection is based on the flow definition when the execution is created/restored; a subflow can run as a **flow session inside an already-existing execution**.

Safer designs:

- If the listener serves the **entire checkout journey**, choose `criteria="checkout"`.
- If you need to track **every invocation of verify-payment across multiple parent flows**, consider registering the listener more broadly and filtering inside callbacks for the relevant session.
- Test a case where the subflow is called from each parent flow to verify actual behavior in your Web Flow version and executor/repository configuration.

A listener can receive callbacks for a child flow's session and decide whether to act based on the session's definition info passed to the callback. For example:

```java
@Override
public void sessionStarted(RequestContext context, FlowSession session) {
    if ("verify-payment".equals(session.getDefinition().getId())) {
        log.info("payment_verification_session_started");
    }
}
```

Filtering **inside the callback** and filtering **at listener registration** are two separate layers. The first decides *whether to handle a specific occurrence*; the second decides *whether the listener is present on the execution*.

## 9. When Do You Need Criteria More Complex Than an ID List?

For most applications, `criteria="flowA,flowB"` is enough. In systems with many flows sharing a functional area, you sometimes want to filter by an ID convention or flow definition metadata.

The Web Flow API also provides:

```java
org.springframework.webflow.execution.factory.FlowExecutionListenerCriteria
org.springframework.webflow.execution.factory.FlowExecutionListenerLoader
org.springframework.webflow.execution.factory.ConditionalFlowExecutionListenerLoader
```

A custom criterion can be expressed as:

```java
import org.springframework.webflow.execution.factory.FlowExecutionListenerCriteria;

FlowExecutionListenerCriteria orderFlows =
        definition -> definition.getId().startsWith("orders/");
```

`ConditionalFlowExecutionListenerLoader` lets you add a listener along with a `FlowExecutionListenerCriteria`. However, using a loader directly is a **factory-level configuration extension**: you must wire the loader into the component that creates/restores flow executions, rather than just declaring a bean and expecting Web Flow to pick it up automatically.

If you do not yet need complex dynamic selection, keep configuration explicit with a list of flow IDs so it stays easy to review and test.

## 10. Built-In Listeners and How to Scope Them Appropriately

### 10.1. `SecurityFlowExecutionListener`

Spring Web Flow supports `<secured>` declarations on flows, states, or transitions. These constraints require the corresponding security listener to be attached to the flow execution to be enforced:

```xml
<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener"/>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

If you restrict the security listener with `criteria`, make sure **every flow execution that needs `<secured>` constraints enforced** is covered by this listener. Otherwise, a flow declaring `<secured>` that is not matched by the listener may not be protected as intended.

In addition, Web Flow security still requires Spring Security integration and authorization checks on sensitive services. A custom logging callback is no substitute for `SecurityFlowExecutionListener`.

### 10.2. `JpaFlowExecutionListener`

For **flow-managed persistence**, Web Flow provides `JpaFlowExecutionListener` to manage the persistence context across the flow lifecycle when the flow definition includes `<persistence-context/>`.

```xml
<bean id="jpaFlowExecutionListener"
      class="org.springframework.webflow.persistence.JpaFlowExecutionListener">
    <constructor-arg ref="entityManagerFactory"/>
    <constructor-arg ref="transactionManager"/>
</bean>

<!-- Inside flow-execution-listeners of flowExecutor: -->
<webflow:listener ref="jpaFlowExecutionListener"
                  criteria="checkout,registration"/>
```

Select only the flows that actually participate in this persistence model; there is no need to apply the JPA listener to static lookup flows. Declaring the listener alone is also not enough: the flow must configure the persistence context properly along with commit/rollback boundaries per your framework version's documentation. Do not assume the listener automatically turns every database operation in the flow into one long transaction.

## 11. Distinguishing Web Flow Listeners from Other Extension Points

| Tool | Scope | Best Used For |
| --- | --- | --- |
| `FlowExecutionListener` | Lifecycle of one or more flow executions | Auditing, metrics, Web Flow security/persistence hooks |
| `<on-start>`, `<on-entry>`, `<on-exit>` | Specific positions inside a flow/state | Business operations or preparing data at that step |
| `<transition>` | Event leading to another state | Navigation and handling business events |
| `FlowExecutionExceptionHandler` | Exceptions at flow/state level | Routing to an intentional recovery branch |
| Spring MVC `HandlerInterceptor` | MVC request processing lifecycle | Request metadata, common verification at the MVC layer |
| Servlet Filter / Spring Security filter chain | HTTP request/response | Authentication and request control before the MVC layer |

A single flow execution can span multiple requests, and each request can resume an existing flow execution. Therefore, data from `FlowExecutionListener` is well suited for analyzing multi-step navigation, whereas a Servlet Filter is suited for per-request HTTP details.

## 12. Designing Listeners Safely for Shared Use

Listeners managed by Spring are typically singletons. Multiple users can run `checkout` and `registration` concurrently, so listener classes must avoid unprotected shared mutable state.

**Do not write:**

```java
public final class UnsafeTimerListener implements FlowExecutionListener {
    private long startedAt; // Wrong: multiple executions overwrite each other.

    @Override
    public void sessionStarted(RequestContext context, FlowSession session) {
        startedAt = System.nanoTime();
    }
}
```

A better design is to push measurement metadata into a metrics system with an appropriate correlation key, or store state **per execution/session** when truly needed. Never store Web Flow request/session objects in singleton fields.

Operational principles:

1. **Keep callbacks short and stable:** Avoid synchronous HTTP calls or expensive database queries on every `stateEntered`.
2. **Do not break the flow because of logging:** If the observability tool fails, define an explicit error-handling policy so it does not accidentally interrupt the user journey.
3. **Respect private data:** Log state/event IDs and normalized correlation IDs; avoid logging raw form inputs/outputs.
4. **Avoid duplicate events:** Callbacks are neither transaction boundaries nor "exactly once" points. Implement side effects through services with retries/idempotency.
5. **Control log volume:** A global listener in a high-traffic application can generate massive log volume. Choose appropriate log levels.
6. **Do not mutate flow scope arbitrarily:** Observation is the common case; if you must intervene in logic from a listener, understand callback ordering and write clear tests.

## 13. Testing Scope of Application

A minimal test suite should verify both that the listener **is attached where expected** and that it **is not attached elsewhere**.

### 13.1. Test Matrix for Three Flows

Assume a global `auditListener` and a `sensitiveFlowListener` accepting only `checkout,registration`.

| Scenario | Expectation |
| --- | --- |
| Create a new execution for `checkout` | Both listeners are invoked on appropriate startup callbacks |
| Create a new execution for `registration` | Both listeners are invoked |
| Create a new execution for `catalog-search` | Only `auditListener` is invoked |
| Resume the `checkout` execution after a render | Listeners continue participating in the execution's lifecycle |
| Call the `verify-payment` subflow from `checkout` | Verify child session callbacks at runtime rather than assuming criteria on the subflow name |
| Rename flow ID from `checkout` to `orders/checkout` | Tests must detect that the criteria configuration no longer matches |

You can use integration tests with a real `FlowExecutor`, listener beans recording callback counts into a per-execution test recorder, and launching flows in a test registry. Tests should check **flow ID**, **callback type**, and **selection criteria**.

### 13.2. Testing Listener Selection at the API Level

If you configure `ConditionalFlowExecutionListenerLoader` manually, you can test the selector independently of web requests:

```java
// Illustrative code: checkoutDefinition and catalogDefinition are
// FlowDefinition instances created in the test.
ConditionalFlowExecutionListenerLoader loader =
        new ConditionalFlowExecutionListenerLoader();

FlowExecutionListenerCriteria onlyCheckout =
        definition -> "checkout".equals(definition.getId());

loader.addListener(auditListener, onlyCheckout);

assertEquals(1, loader.getListeners(checkoutDefinition).length);
assertEquals(0, loader.getListeners(catalogDefinition).length);
```

The relevant imports are in package `org.springframework.webflow.execution.factory`. This is a unit test for selection criteria; additional integration tests are needed to prove the executor actually uses the configured loader.

### 13.3. Troubleshooting Registration Issues

When a listener does not appear to run, check in order:

1. Was the listener's Spring bean created successfully?
2. Is `FlowHandlerAdapter` using the exact `flowExecutor` configured with the listener?
3. Does `flowRegistry` have the exact flow ID used in `criteria`?
4. Are you observing a **new execution** or an execution that already existed before the configuration change?
5. Does the chosen callback actually occur on the path being tested?
6. For subflows, is it running inside an execution started by a parent flow with a different ID?
7. Is the logging configuration hiding `DEBUG` entries?

Not seeing an `eventSignaled` log does not always mean the listener isn't attached: a newly started flow that only renders a view has not yet received any user event.

## 14. Practice Exercise

An e-commerce application uses four flow IDs: `catalog-search`, `checkout`, `returns`, and `register-customer`.

Requirements:

1. Create a `NavigationAuditListener` that logs only flow/state/event IDs and no form data.
2. Register `NavigationAuditListener` for **all flows**.
3. Create `SensitiveJourneyListener` to count starts, completions, and errors.
4. Register `SensitiveJourneyListener` only for `checkout` and `returns` using XML `criteria`.
5. Write the equivalent Java configuration using `addFlowExecutionListener`.
6. If `checkout` calls the `payment-confirmation` subflow, describe precisely how to verify whether the listener receives callbacks for the child session.
7. Write a test starting `catalog-search` to ensure it does **not** trigger `SensitiveJourneyListener`.

**Sample XML configuration hint:**

```xml
<webflow:flow-execution-listeners>
    <webflow:listener ref="navigationAuditListener"/>
    <webflow:listener ref="sensitiveJourneyListener"
                      criteria="checkout,returns"/>
</webflow:flow-execution-listeners>
```

**Self-check:** If a new `subscription-renewal` flow is added, which listener will apply automatically? If you want to measure `payment-confirmation` everywhere it is used, should you simply set `criteria="payment-confirmation"`? Why shouldn't a shared listener store `startedAt` in a regular instance field?

## 15. Summary

- `FlowExecutionListener` observes the execution lifecycle of Spring Web Flow journeys, which is especially useful for logging, metrics, and broadly scoped extensions.
- To apply to **all flows of an executor**, register `<webflow:listener ref="..."/>` **without `criteria`**.
- To apply to **a group of flows**, add `criteria="flowA,flowB"` using **the exact IDs in the registry**; in Java, use `addFlowExecutionListener(listener, "flowA,flowB")`.
- Listeners are selected/attached to a flow execution when it is created or restored; for subflows, consider the parent flow and when listener attachment happens.
- Singleton listeners must ensure thread safety, avoid per-user state in fields, limit side effects, and never log sensitive data.
- Test both matching and non-matching criteria cases; for events inside subflows, add integration tests instead of guessing based on the child flow name.

### References

- [Spring Web Flow Reference Guide 3.0 — Setting Flow Executor options / Attaching Flow Execution Listeners](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_attaching_flow_execution_listeners)
- [`FlowExecutionListener` Javadoc 3.0](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/FlowExecutionListener.html)
- [`FlowExecutionListenerCriteriaFactory` Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/factory/FlowExecutionListenerCriteriaFactory.html)
- [`ConditionalFlowExecutionListenerLoader` Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/factory/ConditionalFlowExecutionListenerLoader.html)
