# FlowExecutionListener and Lifecycle Observation Points

## 1. Why Does a Multi-Step Flow Need a Listener?

In **Spring Web Flow (SWF)**, a journey such as account registration, order placement, or filling out an application can span multiple HTTP requests. A `FlowExecution` holds the running state of the journey; inside it, there can be one or more `FlowSession` instances when a parent flow invokes a subflow. Events (`Event`) are processed via transitions to move between `view-state`, `action-state`, `decision-state`, `subflow-state`, and `end-state`.

When you need to know which steps a user has gone through, which outcome a flow ended with, which operation caused an error, or when you need to apply common behavior across multiple flows, you should not scatter log statements or auxiliary code across every controller and every state. **`FlowExecutionListener`** provides callbacks at specific points in the execution lifecycle. It is well suited for:

- **Audit:** recording when a flow is started, business events, transition steps, and end outcomes.
- **Observability:** counting started/succeeded/failed flows, measuring wait time between steps, and detecting error-prone steps.
- **Cross-cutting concerns:** checking permissions at the start of a flow or before entering a state, and initializing/releasing resources with an appropriate lifecycle.
- **Diagnostics:** tracking state transitions, subflows, pause/resume cycles, and exceptions.

A listener is an **execution hook**: callbacks run while the engine is processing the flow, so listener code can affect response times or disrupt the flow if it throws an exception. Design it with clear intent.

## 2. Distinguishing Lifecycles and Related Objects

| Concept | Scope | Common Misconception |
|---|---|---|
| `FlowDefinition` | The flow blueprint: states, transitions, input/output | It is configuration, not a single run |
| `FlowExecution` | A concrete execution run of the root flow | Can pause and resume across multiple requests |
| `FlowSession` | A single entry into a flow definition within an execution | The parent flow and each subflow invocation have their own session |
| `RequestContext` | The context of the current request-processing pass | Holds execution context and request data; should not be stored long-term in a singleton |
| `Event` | A signal such as `next`, `submit`, `success`, `error` | An event may be raised without a matching transition |
| `TransitionDefinition` | A rule for transitioning from one state to a target | Selected before the target state is actually entered |
| `FlowExecutionListener` | Observes/intervenes at engine-published milestones | Not a Servlet filter, Spring MVC interceptor, or HTTP session listener |

**One HTTP session can contain multiple flow executions; one flow execution can span multiple HTTP requests.** Browser Back, flow snapshots, and execution storage involve the repository, and do not mean every request creates a new execution. When a parent flow calls the `payment` subflow, a new `FlowSession` is created within the **same flow execution**; a subflow ending does not necessarily end the entire execution.

Conceptual diagram:

```text
HTTP request 1 (launch flow)
  FlowExecution: checkout#A
    FlowSession: checkout
      cart -> pause to wait for user

HTTP request 2 (resume execution#A)
  FlowExecution: checkout#A
    FlowSession: checkout
      cart --submit--> review -> pause

HTTP request 3 (resume execution#A)
  FlowExecution: checkout#A
    FlowSession: checkout
      review -> subflow-state(payment)
        FlowSession: payment
          authorize -> end-state(paid)
      checkout -> end-state(done)
```

In this example, the `sessionCreating`, `sessionStarting`, and `sessionStarted` callbacks can occur **multiple times** in a single execution (once per flow session, including subflows). In contrast, `requestSubmitted` and `requestProcessed` are tied to a request pass handled by the engine, not to starting a subflow.

## 3. All Notable Callback Groups

In SWF versions that support `default` methods (such as the 2.5.x branch), you can `implements FlowExecutionListener` and override only the callbacks you need. Older APIs also provide `FlowExecutionListenerAdapter`; the adapter has been marked deprecated in APIs with default methods.

### 3.1. Request and Pause/Resume Group

| Callback | Timing | Suggested Use |
|---|---|---|
| `requestSubmitted(RequestContext)` | The request is submitted to the engine, before request processing | Start measuring processing duration; debug-level logging |
| `requestProcessed(RequestContext)` | Request processing in the flow completes | Stop measuring duration; do not assume the flow is finished |
| `paused(RequestContext)` | Execution pauses, typically waiting for user input | Record the waiting state; distinguish user think time from CPU time |
| `resuming(RequestContext)` | Execution is reactivated after a pause, before event handling | Track resume attempts or signs of stale state |

A single request pass can run through multiple states and multiple transitions; do not assume there is only one pair of state callbacks per request. The `paused` callback also does **not** mean a Java thread blocks waiting for the browser: the request finishes and the execution state is persisted according to the configured storage mechanism.

### 3.2. Flow Session Creation and Termination Group

| Callback | Timing | Key Notes |
|---|---|---|
| `sessionCreating(RequestContext, FlowDefinition)` | Right before creating a new session | Can reject launch with a runtime exception if needed |
| `sessionStarting(RequestContext, FlowSession, MutableAttributeMap<?>)` | Session is created but not yet started | Can add data to the **input map** so the flow receives input mapping |
| `sessionStarted(RequestContext, FlowSession)` | Session has started and the initial state has been entered | Suitable for auditing session start |
| `sessionEnding(RequestContext, FlowSession, String, MutableAttributeMap<?>)` | Session is about to end | Can modify the **output map** before returning |
| `sessionEnded(RequestContext, FlowSession, String, AttributeMap<?>)` | Session has ended | The `outcome` is typically the ID of the `end-state` |

**Pay close attention to mutability:** `sessionStarting` receives `MutableAttributeMap<?> input` and `sessionEnding` receives `MutableAttributeMap<?> output`; `sessionEnded` receives a read-only `AttributeMap<?> output`. Only modify input/output when there is a defined business contract and the flow paths are tested, because changes here affect the data the flow receives or returns.

If the ended session is the root session, the entire execution ends. If it is a subflow, the parent flow can receive the output/outcome and continue. **Counting `sessionEnded` is not equivalent to counting completed user journeys.**

### 3.3. Event, Transition, and State Group

| Callback | Meaning | Example |
|---|---|---|
| `eventSignaled(RequestContext, Event)` | An event was signaled in the current state, before state transition | `submit`, `cancel`, `success` |
| `transitionExecuting(RequestContext, TransitionDefinition)` | A matching transition was selected, not yet transitioned | Auditing navigation decisions |
| `stateEntering(RequestContext, StateDefinition)` | Preparing to enter the target state | Per-state access control |
| `stateEntered(RequestContext, StateDefinition, StateDefinition)` | Entered the new state | Recording previous/new state |

The second and third parameters of `stateEntered` are **`previousState` and `newState`**, respectively. The `previousState` field can be `null` at initial startup, so handle it safely.

`eventSignaled` **does not guarantee** that a transition will occur: an event might not match any transition condition, or it might be handled along a different path. `transitionExecuting` represents the chosen transition, but entering the target state can still be prevented by a veto mechanism or an exception. Only record "reached step X" after `stateEntered`.

### 3.4. Render and Exception Group

| Callback | Timing | Inferences to Avoid |
|---|---|---|
| `viewRendering(RequestContext, View, StateDefinition)` | Before rendering a view in a `view-state`, before render actions | Does not mean the browser has received the HTML |
| `viewRendered(RequestContext, View, StateDefinition)` | After view rendering finishes on the engine side | Does not guarantee the client rendered successfully |
| `exceptionThrown(RequestContext, FlowExecutionException)` | When an exception is thrown during execution, **before** registered exception handlers | Do not assume it is an unhandled error or that the flow has died |

The two render callbacks apply only to view rendering within the flow system; they do not replace measuring total network or browser time. `exceptionThrown` is useful for measuring and logging errors, but **does not replace** `exception-handler` in the flow, application error handling, or transaction rollback requirements.

## 4. Event Flow Through an Order Placement Journey

Consider a `checkout` flow with `cart` (view cart), `review` (confirm), subflow `payment`, and `done` (finish). A typical trace might look like this:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as FlowExecutor
    participant L as Listener
    B->>E: Open checkout
    E->>L: requestSubmitted()
    E->>L: sessionCreating(checkout)
    E->>L: sessionStarting(checkout)
    E->>L: stateEntering(cart)
    E->>L: stateEntered(null, cart)
    E->>L: sessionStarted(checkout)
    E->>L: viewRendering(cart)
    E->>L: viewRendered(cart)
    E->>L: paused()
    E->>L: requestProcessed()
    B->>E: _eventId=submit
    E->>L: requestSubmitted()
    E->>L: resuming()
    E->>L: eventSignaled(submit)
    E->>L: transitionExecuting(...)
    E->>L: stateEntering(review)
    E->>L: stateEntered(cart, review)
    E->>L: viewRendering(review)
    E->>L: viewRendered(review)
    E->>L: paused()
    E->>L: requestProcessed()
```

This is an **illustrative trace**, not a guarantee that every callback always appears in one simple order: a single request can contain multiple events, auto-transitioning decision/action states, render errors, vetoes, or subflows. When the `payment` subflow is invoked, a new `sessionCreating → sessionStarting → sessionStarted` cycle appears for `payment`; after `sessionEnded(payment, "paid", ...)`, the root execution can return to `checkout`.

Choose the observation point based on what you want to measure:

- **"Has the user reached the review step?"** Use `stateEntered`.
- **"Did the user just click submit?"** Use `eventSignaled` and check `event.getId()`.
- **"Is payment complete?"** Use the appropriate subflow outcome and ensure business confirmation succeeded; do not conclude this merely from entering the `payment` state.
- **"Has the root flow ended?"** Verify that it is the root session when handling `sessionEnded` or combine with the appropriate execution context.
- **"Was the error handled?"** Follow the exception-handling path and final state; the `exceptionThrown` callback alone is not enough.

## 5. Writing a Flow-Observing Listener: Java Example

The following example collects purposeful logs for a journey. The class implements `FlowExecutionListener` directly, uses the interface's default callbacks, and holds no per-user state in a singleton bean.

```java
package com.example.checkout.flow;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.FlowExecutionException;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.binding.collection.AttributeMap;

public final class CheckoutFlowListener implements FlowExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(CheckoutFlowListener.class);

    @Override
    public void sessionStarted(RequestContext context, FlowSession session) {
        log.info("flow-session.started flow={}",
                session.getDefinition().getId());
    }

    @Override
    public void eventSignaled(RequestContext context, Event event) {
        log.debug("flow.event id={}", event.getId());
    }

    @Override
    public void stateEntered(
            RequestContext context,
            StateDefinition previousState,
            StateDefinition newState) {

        String from = previousState == null
                ? "<start>" : previousState.getId();
        log.info("flow.state {} -> {}", from, newState.getId());
    }

    @Override
    public void sessionEnded(
            RequestContext context,
            FlowSession session,
            String outcome,
            AttributeMap<?> output) {

        log.info("flow-session.ended flow={} outcome={}",
                session.getDefinition().getId(), outcome);
        // Do not log the entire output: it may contain personal/sensitive data.
    }

    @Override
    public void exceptionThrown(
            RequestContext context,
            FlowExecutionException exception) {

        log.warn("flow.execution.exception type={}",
                exception.getClass().getSimpleName());
        // Observation-only callback; error handling belongs in the flow/application.
    }
}
```

In this example, `CheckoutFlowListener` can be declared as a regular Spring bean. Logging event/state/session IDs helps trace the flow without exposing form data. If you need to attach a `traceId` or correlation ID, use the request infrastructure's tracing/logging context and mind the MDC lifecycle, rather than storing a `currentUserId` or `currentFlowId` in a mutable field on the listener.

**Why doesn't the code call `context.getCurrentState()` in every callback?** At points like `sessionCreating`, the current state may not be set yet. The objects passed directly into the callback (such as `newState`, `session`, `event`) are the clearer source for that milestone.

## 6. Registering the Listener with FlowExecutor

Simply having a Java class `implements FlowExecutionListener` **is not enough** for the engine to invoke it automatically. The listener must be wired into the `FlowExecutor` initialization mechanism. There are two common forms:

### 6.1. XML Configuration

In Spring configuration with the `webflow` namespace declared, you can add the listener to `flow-executor`:

```xml
<bean id="checkoutFlowListener"
      class="com.example.checkout.flow.CheckoutFlowListener"/>

<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="checkoutFlowListener"
                          criteria="checkout"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

`criteria="checkout"` applies the listener to the `checkout` flow definition; you can list multiple IDs separated by commas, such as `criteria="checkout,registration"`. Omit `criteria` when you want it to apply more broadly across flows managed by the executor. The `flowRegistry` must be declared separately and point to the properly named flow definitions.

### 6.2. Java Configuration

If you use `AbstractFlowConfiguration` and `FlowExecutorBuilder`, you can register it following this pattern:

```java
@Bean
public FlowExecutionListener checkoutFlowListener() {
    return new CheckoutFlowListener();
}

@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
            .addFlowExecutionListener(checkoutFlowListener(), "checkout")
            .build();
}
```

Place this inside a Web Flow configuration class that already defines `flowRegistry()` and the appropriate builder methods, such as a class extending `AbstractFlowConfiguration`. The `addFlowExecutionListener(listener)` overload without criteria applies the listener according to the builder's default scope. When deploying, ensure the web configuration (e.g., `FlowHandlerAdapter`, `FlowHandlerMapping`) actually uses the `FlowExecutor` you just configured; creating an unused second executor will make the listener appear "not to run."

**Note on subflows and criteria:** criteria filter by the flow definition to which the listener applies. When you need to monitor both `checkout` and the `payment` subflow, check the listener matching rules of your version and register the flows you want to observe accordingly. Do not assume that filtering for `checkout` will automatically capture every callback specific to `payment` in all configurations.

## 7. How Do Listeners Differ from Actions, Exception Handlers, and Interceptors?

| Need | Appropriate Mechanism | Reason |
|---|---|---|
| Save an order, call a payment gateway, calculate fees | `evaluate`, `Action`, services called from states | Specific business logic whose result the flow needs to decide transitions |
| Observe users moving through states, count events | `FlowExecutionListener` | Provides general callbacks across flow lifecycles |
| Transition to an error screen when an exception occurs | `exception-handler` / error transition | Flow recovery/navigation logic |
| Filter all HTTP requests, add headers, CORS | Servlet Filter / Spring MVC interceptor | Covers the request layer, including non-flow routes |
| Control access to flows/states | `SecurityFlowExecutionListener` and security configuration | Leverages Web Flow's security integration |
| Manage persistence context across the flow lifecycle | Built-in persistence listener (e.g., JPA/Hibernate depending on version) | Coordinates resources across multiple flow steps |

Do not use a listener to silently override flow transitions, execute payment business logic, or synchronously send critical data to external services inside `viewRendering`. Those operations require explicit idempotency, retry policies, and transactions.

## 8. Advanced Extension Points

Beyond writing a simple listener, Spring Web Flow also has classes for **selecting a set of listeners per flow definition**. The `FlowExecutionListenerLoader` API provides the method:

```java
FlowExecutionListener[] getListeners(FlowDefinition flowDefinition);
```

Implementations such as `StaticFlowExecutionListenerLoader` or `ConditionalFlowExecutionListenerLoader` allow choosing a fixed or conditional set of listeners. Most applications can use registration on `FlowExecutor` with `criteria`; you only need to work at the `Loader` or factory level when building more flexible configuration infrastructure.

There are two operational characteristics to keep in mind:

1. Listeners are typically attached to an execution when it is created or restored from `FlowExecutionRepository`. Changing the listener list while an execution is already active should not be treated as an automatic hot-reload for that execution.
2. A listener registered as a Spring singleton can serve many flow executions and requests across different threads. Keep the listener **stateless**, or use appropriate synchronization structures for shared counters; state belonging to a single execution run must be managed via the appropriate context/scope mechanism.

For access control, `sessionCreating` can throw a runtime exception to reject launch; `stateEntering` can block entering a state (the API defines `EnterStateVetoException`). These are deliberate decisions and should be distinguished from accidental bugs in audit code. You should not use exceptions for normal navigation when the flow already has clear transitions and business rules.

## 9. Proper Observability: What Data to Record and What to Avoid

An audit record can include `flowId`, `stateId`, `eventId`, `outcome`, `timestamp`, and a `traceId` provided by the tracing system. These are fields with relatively controlled cardinality. They can be used to aggregate:

```text
flow_started_total{flow="checkout"}
flow_session_ended_total{flow="checkout", outcome="done"}
flow_exception_total{flow="checkout", exception="FlowExecutionException"}
```

Metric names are illustrative only; choose names and labels according to the conventions of your observability stack. Do not put execution keys, session IDs, emails, or order IDs into **metric labels**, as that easily causes very high cardinality and risks leaking information. If you must correlate logs for a specific request, use trace IDs and log access controls.

Specifically avoid:

- Dumping all of `flowScope`, `viewScope`, `requestParameters`, `Event.attributes`, or `output`, as they may contain passwords, payment details, or personal data.
- Making synchronous network API calls in callbacks on every transition, as that can make a multi-step form slow or hard to recover.
- Counting `exceptionThrown` as the final system error count: the exception may have been handled by a handler and the user may have continued the flow.
- Using `requestProcessed` to infer a successful transaction: it only means a request was processed.
- Counting `stateEntered(review)` as a completed order: the user can still go back, cancel, or encounter an error afterward.
- Storing `RequestContext` in a static or singleton variable for access in a later request: the context is only valid during the current processing pass.

## 10. Hands-On Listener Verification

With a `checkout` flow having `cart → review → payment → done`, run the scenarios sequentially and verify the trace:

| Scenario | Expected Sign | What to Check |
|---|---|---|
| Open a new flow | Session create/start callbacks and initial state entry | The listener is attached to the executor used by the application |
| Submit from `cart` | `eventSignaled`, transition selected, `stateEntered(review)` | Does the event ID match `on="..."` |
| Submit invalid data | May stay in view-state and re-render | Do not assume target `stateEntered` always occurs |
| Enter `payment` subflow | Triggers session lifecycle for the subflow | Do not confuse child session callbacks with root execution termination |
| `payment` subflow ends | `sessionEnded(payment, outcome, ...)` | Is the outcome mapped and handled properly by the parent flow |
| Exception handled by handler | `exceptionThrown` may occur and flow continues | Listener does not replace the recovery policy |
| End at `done` | Root session ends | Do not mark success based solely on `requestProcessed` |
| Browser Back / reload / expired execution key | Outcome depends on repository, snapshots, and restoration | Do not expect every request to create a new session |

When debugging why a listener is not running, check in order: whether the bean is initialized; whether MVC uses the right executor; whether `criteria` matches the flow ID; whether the expected callback actually occurs on that path; and whether the request was intercepted before reaching the flow. For subflows, add `session.getDefinition().getId()` to logs to distinguish the callback source.

**Extension exercise:** create a listener that records only the `confirm` event and the `done` outcome; then create a `payment` subflow with two outcomes, `paid` and `declined`. Observe how many `sessionStarted`/`sessionEnded` calls occur, and explain why this number differs from the number of HTTP requests and the number of completed checkout journeys.

## 11. Things to Remember Before Production Deployment

`FlowExecutionListener` is a cross-cutting observation mechanism at the **Web Flow execution lifecycle level**. Choose callbacks based on **the event you need to prove**: an event was signaled, a transition was selected, a state was entered, a view was rendered, a session ended, or an exception was thrown. Always consider subflows, before/after callbacks, veto scenarios, and the difference between "execution paused" and "request finished." Listeners should be low-overhead, keep no user state in shared fields, never log sensitive data, and be explicitly attached to the right `FlowExecutor`.

### References

- [Spring Web Flow 2.5.1 – FlowExecutionListener API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecutionListener.html) – signatures and invocation timing of each callback.
- [Spring Web Flow 2.5.1 – System Setup, Flow Executor options](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html) – configuring `flow-execution-listeners`, `criteria`, and the Java builder.
- [Spring Web Flow – FlowExecutionListenerLoader API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/factory/FlowExecutionListenerLoader.html) – mechanism for selecting listeners per flow definition.
