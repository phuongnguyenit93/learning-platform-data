# Tracking Initialization, State Transitions, Pausing, and Resuming

## 1. Why Observe a Flow's Lifecycle?

In **Spring Web Flow (SWF)**, a web journey can start at a form, move through multiple `state` nodes, react to `event` signals, execute `transition` rules, call a `subflow`, and finish across multiple HTTP requests. When a user says "I clicked Continue, yet I stayed on the same screen," reading Spring MVC access logs alone is rarely enough to know why.

To investigate, the application needs to answer questions such as:

- Which flow and which **flow session** was initialized?
- Was the `next` event actually signaled to the engine?
- Did the engine match a transition and **actually enter the new state**?
- Is the flow paused waiting for the user, or has it ended?
- Did the subsequent request successfully restore and **resume the execution**?
- When a subflow is involved, does a callback relate to the parent flow or the child flow?

Spring Web Flow provides **`FlowExecutionListener`** to observe these milestones. A listener can log events, emit metrics, create tracing spans, or support infrastructure integration. It can receive notifications when a session is created, an event is signaled, a transition is selected, a state changes, a view is rendered, or an execution pauses and resumes.

**Lesson goal:** read each callback accurately, build a useful observing listener, and explain event ordering in a multi-step journey without mixing in business logic or altering flows unpredictably.

## 2. Distinguishing Definition, Execution, Session, and Request

Before reading callback logs, distinguish the runtime objects:

| Concept | Meaning | Example Checkout Journey |
|---|---|---|
| `FlowDefinition` | Shared blueprint of states/events/transitions | Definition ID `checkout` |
| `FlowExecution` | A single run of the journey | Customer A checking out |
| `FlowSession` | One entry into the root flow or a subflow within an execution | `checkout` session, then `payment` session |
| `RequestContext` | Context of **one invocation** into the engine | Request handling the Next button |
| `FlowExecutionRepository` | Mechanism for saving/restoring executions by key | Restoring checkout currently at the review step |

One **definition** can spawn many **executions**. One execution can have multiple **flow sessions** when entering subflows. And one execution can span many **requests** because the user leaves the browser and submits a form in a later step.

This explains why:

- `sessionStarting` does not necessarily run only once across an entire execution: starting each **subflow session** triggers its corresponding milestones too.
- `paused` and `resuming` describe **execution states** between processing passes, not "the user got disconnected."
- `requestSubmitted`/`requestProcessed` describe one engine invocation pass, which is not strictly identical to every Servlet filter invocation.
- `stateEntered` indicates the state changed; an `eventSignaled` alone **does not prove** a transition occurred.

> By API contract, `RequestContext` is the context of a single invocation into Web Flow, not identical to `HttpServletRequest`. In common Spring MVC integrations, those invocations usually come from HTTP, yet listeners should prefer the Web Flow API rather than forcing every invocation source to be a Servlet request.

## 3. Callback Map to Know

Callbacks on `org.springframework.webflow.execution.FlowExecutionListener` can be grouped as follows.

| Group | Callback | Timing and Purpose |
|---|---|---|
| Request received | `requestSubmitted(context)` | Before the engine handles a request operating on an execution |
| Preparing session | `sessionCreating(context, definition)` | Before creating a session for a flow definition; can reject creation |
| Starting session | `sessionStarting(context, session, input)` | Session is created but not yet started; input map can still be supplemented |
| Session started | `sessionStarted(context, session)` | Startup and initial state entry of the session are complete |
| Event | `eventSignaled(context, event)` | Event has been signaled, prior to state transition |
| Selecting transition | `transitionExecuting(context, transition)` | Transition matched, but not yet finished executing |
| Entering state | `stateEntering(context, state)` | Before the new state is entered; can be vetoed |
| Entered state | `stateEntered(context, previousState, newState)` | After moving into the new state |
| Rendering view | `viewRendering(context, view, viewState)` | Before rendering and associated render actions |
| View rendered | `viewRendered(context, view, viewState)` | After view rendering finishes |
| Pausing | `paused(context)` | Execution stops current processing and awaits next input |
| Resuming | `resuming(context)` | Execution is reactivated successfully, before event processing |
| Ending session | `sessionEnding(...)`, `sessionEnded(...)` | Before and after a flow session ends |
| Request finished | `requestProcessed(context)` | After handling the request finishes |
| Exception | `exceptionThrown(context, exception)` | When an exception occurs, before registered exception handlers |

These are **observation points**, not a list of methods all invoked once per HTTP request. For instance: a flow without subflows has only the root session; an event matching no transition might not produce `stateEntered`; a flow terminating immediately in an action may not go through another pause.

In applications using the Web Flow 2.x branch, `FlowExecutionListenerAdapter` is a convenience class providing empty methods so you only override needed callbacks. In newer Web Flow versions with default methods on the interface, you can implement `FlowExecutionListener` directly. **Choose according to your project's actual version**, and do not mix APIs across versions.

## 4. Initialization: `sessionCreating`, `sessionStarting`, and `sessionStarted`

### 4.1. Before the Session Exists: `sessionCreating`

Signature:

```java
void sessionCreating(RequestContext context, FlowDefinition definition);
```

At this point the engine is about to create a `FlowSession` from a `FlowDefinition`. The listener knows **which definition is about to run**, such as `checkout` or `payment` when about to invoke a subflow.

Keep in mind:

- No session has been created yet from which to query the current state.
- This is a reasonable point to count requested session creations or check infrastructure preconditions as designed.
- The API allows throwing a runtime exception to **veto** startup; do not use this mechanism arbitrarily for everyday business rules.
- Avoid reading `context.getCurrentState().getId()` here: the start state may not be entered yet, and `getCurrentState()` can be `null`.

### 4.2. After Creation, Before Running: `sessionStarting`

Signature:

```java
void sessionStarting(
    RequestContext context,
    FlowSession session,
    MutableAttributeMap<?> input);
```

At this point the session exists but has **not yet started**. The `input` argument is a mutable input map; attributes added by the listener here can be inspected when the engine performs **input mapping** for the flow.

For example, an infrastructure listener might add a **non-secret** correlation token when the flow contract permits it. However, if you need `orderId`, `customerId`, or authorization-binding data, it is better to design explicit flow inputs and validate them in a service. Do not silently fabricate important business data in a listener merely because it runs before `on-start`.

Do not confuse the callback's `input` with HTTP request parameters; the input map can come from `FlowExecutor.launchExecution`, the Spring MVC adapter, or a parent flow invoking a subflow.

### 4.3. After the Flow Session Starts: `sessionStarted`

Signature:

```java
void sessionStarted(RequestContext context, FlowSession session);
```

Per the API contract, this callback occurs once startup completes: the start state has been entered and startup behaviors have run. This is the right observation point to confirm a flow session actually started successfully.

Example:

```text
sessionCreating(checkout)
sessionStarting(checkout, input)
  -> input mapping / on-start / enter start-state
sessionStarted(checkout)
```

This model shows only **the main milestones**. During entry into the start state, `stateEntering`/`stateEntered` or other action/render callbacks may appear in between. Never write a unit test that depends on a single rigid linear trace if your version/configuration has additional hooks.

### 4.4. With Subflows, Initialization Callbacks Can Repeat

If `checkout` calls `payment` via a `subflow-state`, the engine starts a **payment** flow session within the same flow execution. A listener attached to the execution can see initialization callbacks for the **child flow session**, not just the root `checkout`.

Therefore, when counting metrics:

- `session_started_total` is **the count of sessions** (potentially including subflows), not the count of new executions.
- `execution_started_total` should be tracked separately at the root-flow launch boundary, or count session starts filtered explicitly for root sessions when the contract allows.
- Never report "checkout was launched three times" simply because one checkout execution traversed three subflow sessions.

## 5. Events, Transitions, and State Changes

Three callbacks are commonly used to reconstruct the actual path taken:

```text
eventSignaled(event)
    └─ transitionExecuting(transition)   [if a transition matches]
           └─ stateEntering(next)        [when preparing to enter new state]
                  └─ stateEntered(prev, next)
```

Treat this as a **conceptual ordering relationship**, not a guarantee that every callback appears in all situations: internal transitions, guard conditions, exceptions, or nested actions can make the trace more complex.

### 5.1. `eventSignaled` — An Event Was Signaled

```java
void eventSignaled(RequestContext context, Event event);
```

Useful for recording the **ID** of an event (e.g., `next`, `back`, `cancel`) and safe metadata. The emitter may be an HTML form, a Java action, or a child flow's outcome.

**Do not infer that the state changed** from this callback alone. The event might match no transition, be rejected by a condition, or hit an exception during processing. Do not log all of `event.getAttributes()`: payloads can contain user data, documents, or tokens.

### 5.2. `transitionExecuting` — A Transition Was Selected

```java
void transitionExecuting(
    RequestContext context,
    TransitionDefinition transition);
```

This callback runs **when a transition has matched** but before the transition completes. It helps distinguish "the event was never signaled" from "the event was signaled but no transition was selected."

`transitionExecuting` itself **does not prove** the new state was entered: a transition action or a veto can stop the transition. To confirm the path, combine it with `stateEntered`.

### 5.3. `stateEntering` — About to Enter a State

```java
void stateEntering(
    RequestContext context,
    StateDefinition state);
```

`state.getId()` is the state about to be entered. This callback can occur when initializing the start state as well as when transitioning to another state. The API permits throwing `EnterStateVetoException` when entry must be blocked. However, vetoing can deeply alter flow behavior; routine business rules belong in actions, transition criteria, or services.

### 5.4. `stateEntered` — Entered the New State

```java
void stateEntered(
    RequestContext context,
    StateDefinition previousState,
    StateDefinition newState);
```

This is the right callback for recording **from-state → to-state** or incrementing `state_entered_total`. When the flow has just started, `previousState` may not exist; your code must accept `null`.

When measuring `stateEntered`, rely on `newState.getId()` when the argument is non-null; do not use `context.getCurrentState()` to guess the "old state," because the context may have already updated to the new state.

### 5.5. Failed Transition Scenario

A callback sequence might look like:

```text
eventSignaled(next)
transitionExecuting(next -> review)
stateEntering(review)
exceptionThrown(...)
# no successful stateEntered(review)
```

Do not record a "reached review" metric in `stateEntering`. Record metric definitions accurately: **attempted state entry** differs from **successful state entry**.

## 6. Pausing and Resuming: `paused`, `resuming`

### 6.1. `paused` Is Not a "Sleeping Thread"

```java
void paused(RequestContext context);
```

An execution is **paused** when the engine has processed up to a pause point, typically a `view-state` waiting for the user to submit a new event. It can be saved or snapshotted according to the `FlowExecutionRepository` configuration.

This **does not mean** Web Flow keeps a Java thread sleeping while waiting for the user. The HTTP response has already been sent or is completing, and the next interaction arrives on a separate request. The flow execution holds enough state to **resume** the journey properly without holding a thread for the several minutes a user spends reading a form.

Common situations:

- Just launched the flow and rendered `enterDetails` → execution pauses at the view.
- User submits invalid data and the view re-renders → execution stays paused waiting for the next event.
- User moves to `review` and its view renders → execution pauses again.
- Flow proceeds directly to an `end-state` of the **root flow** → execution ends and no longer waits to resume.

Do not assume there is always exactly one `paused` per `viewRendered`. Re-renders, refreshes, or exceptions make the callback count depend on the execution path.

### 6.2. `resuming` Signals Successful Restoration Before Event Processing

```java
void resuming(RequestContext context);
```

The contract states this callback occurs **after a paused execution is successfully reactivated and before event processing**. This helps diagnose resumption issues:

- `resuming` followed by `eventSignaled(next)`: the execution resumed and is processing the event.
- No `resuming` even though the browser sent a continuation key: the request may not have reached Web Flow, the key may be invalid, or the repository failed to restore it; inspect adapter/repository logs.
- `resuming` present without `stateEntered`: the event may not have matched, validation kept the current view, or an exception occurred.

**`resuming` does not appear on a fresh launch** just to announce the flow started. Launching initializes an execution; resuming continues an already paused execution.

### 6.3. User Think Time Differs from Server Processing Time

If a user leaves the `shipping` screen open for 5 minutes and then clicks `next`, the interval from `paused` to `resuming` is mostly **user wait/think time**, not server latency.

Therefore, distinguish clearly:

| Metric | Possible Milestones | Interpretation |
|---|---|---|
| Processing time of one flow invocation | `requestSubmitted` → `requestProcessed` | Engine execution time per invocation; may exclude outer HTTP components |
| Wait time between two interactions | `paused` → `resuming` | User "think time" plus network/session delay |
| Time to reach a state | From defined event/start to `stateEntered` | Depends on actions, validation, subflows |
| View render time | `viewRendering` → `viewRendered` | Only Web Flow's view rendering portion, not full browser page load |
| Journey completion time | Root start → root end | Includes multiple user wait intervals |

If you set server-latency alerts, do not simply alert on `paused → resuming`, because that value spikes whenever users leave a tab in the background while **the server is completely idle**.

## 7. Example Flow for Lifecycle Tracking

A minimal checkout flow with three view-states and two end-states:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <input name="orderId" type="long" required="true" />

    <view-state id="enterDetails">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

This is a skeleton for learning events and listeners. You must configure view resolvers/templates for `enterDetails`/`review`, and add validation and business actions before actually confirming an order. Do not use this flow as-is to process payments.

Diagram:

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next
    review --> enterDetails: back
    review --> completed: confirm
    enterDetails --> cancelled: cancel
    review --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

## 8. A Java Listener Observing Key Milestones

The example below uses the Web Flow 2.5.x-style API, extending `FlowExecutionListenerAdapter` to override only the needed callbacks. It focuses on **logging non-sensitive metadata**, never prints form contents, never calls services to mutate state, and never stores per-user info in singleton bean fields.

```java
package com.example.checkout.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.webflow.core.collection.AttributeMap;
import org.springframework.webflow.definition.FlowDefinition;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.definition.TransitionDefinition;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.FlowExecutionListenerAdapter;
import org.springframework.webflow.execution.FlowSession;
import org.springframework.webflow.execution.RequestContext;

public final class CheckoutLifecycleListener
        extends FlowExecutionListenerAdapter {

    private static final Logger log =
            LoggerFactory.getLogger(CheckoutLifecycleListener.class);

    private static final String START_NANOS = "listener.startNanos";

    @Override
    public void requestSubmitted(RequestContext context) {
        // requestScope is tied to the processing pass, not a singleton field.
        context.getRequestScope().put(START_NANOS, System.nanoTime());
        log.debug("flow request submitted");
    }

    @Override
    public void sessionCreating(
            RequestContext context, FlowDefinition definition) {
        log.info("flow session creating: flow={}", definition.getId());
    }

    @Override
    public void sessionStarted(
            RequestContext context, FlowSession session) {
        log.info("flow session started: flow={}",
                session.getDefinition().getId());
    }

    @Override
    public void eventSignaled(RequestContext context, Event event) {
        // Log only the ID, never event.getAttributes().
        log.debug("flow event signaled: event={}", event.getId());
    }

    @Override
    public void transitionExecuting(
            RequestContext context, TransitionDefinition transition) {
        log.debug("flow transition matched");
    }

    @Override
    public void stateEntered(
            RequestContext context,
            StateDefinition previousState,
            StateDefinition newState) {

        String from = previousState == null
                ? "<start>" : previousState.getId();

        log.info("flow state entered: from={}, to={}",
                from, newState.getId());
    }

    @Override
    public void paused(RequestContext context) {
        log.debug("flow execution paused");
    }

    @Override
    public void resuming(RequestContext context) {
        log.debug("flow execution resuming");
    }

    @Override
    public void sessionEnded(
            RequestContext context,
            FlowSession session,
            String outcome,
            AttributeMap<?> output) {

        log.info("flow session ended: flow={}, outcome={}",
                session.getDefinition().getId(), outcome);
    }

    @Override
    public void requestProcessed(RequestContext context) {
        Object value = context.getRequestScope().get(START_NANOS);
        if (value instanceof Long) {
            long elapsedNanos = System.nanoTime() - (Long) value;
            log.debug("flow request processed: elapsedMs={}",
                    elapsedNanos / 1_000_000.0);
        }
    }
}
```

### 8.1. Explaining Certain Decisions in the Code

- **No mutable instance fields per execution:** the listener can serve many users and executions. Request start time is stored in `requestScope` of the specific `RequestContext`.
- **Using `System.nanoTime()` to measure elapsed time:** this clock is suitable for elapsed intervals within a single processing pass, not as a wall-clock timestamp for auditing.
- **`stateEntered` uses the passed parameters:** the callback indicates the state has been entered; `previousState` can be null on the initial step.
- **Not logging `event.getAttributes()`:** an `Event` can hold private data or large object graphs.
- **`sessionEnded` does not always mean the root execution ended:** a child flow can also end and return a result to its parent; to know for sure it is the root session, you can check `session.isRoot()` per the API.
- **`requestProcessed` marks the end of normal flow request processing:** abrupt failures or exceptions in outer layers may require additional observation in MVC filters or metrics instrumentation.

In the code above, `transition` is received without dumping all of its metadata, since that could make logs overly noisy. If you need to know which transition was selected, add allow-listed details from the definition or the state/event being processed rather than serializing every transition expression.

### 8.2. Adding a Pre-State Milestone If Needed

You can override `stateEntering`:

```java
@Override
public void stateEntering(RequestContext context, StateDefinition state) {
    log.debug("flow state entering: state={}", state.getId());
}
```

This helps measure the ratio of **attempted entry** to **successful entry** (`stateEntered`). However, avoid mutating state or throwing a veto here if the goal is solely observation.

## 9. Registering the Listener with FlowExecutor

A Java listener is an ordinary bean; it only receives callbacks when attached to the `FlowExecutor`/`FlowExecutionListenerLoader` that the application actually uses.

Spring XML configuration example with the Web Flow namespace:

```xml
<bean id="checkoutLifecycleListener"
      class="com.example.checkout.observability.CheckoutLifecycleListener" />

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="checkoutLifecycleListener"
                          criteria="checkout" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

Here:

- `ref` points to the registered listener **Spring bean**.
- `criteria="checkout"` limits the listener to the desired flow ID. When multiple flows are needed, the list can be comma-separated, e.g., `criteria="checkout,registration"`.
- If `criteria` is omitted, the listener applies to all flows managed by the executor as configured.
- `flowRegistry` and the Spring config namespaces/schemas must be properly configured; the snippet assumes the rest is already in place.

With Java configuration in the style of SWF 2.x's `AbstractFlowConfiguration`:

```java
@Bean
public FlowExecutor flowExecutor() {
    return getFlowExecutorBuilder(flowRegistry())
            .addFlowExecutionListener(checkoutLifecycleListener(), "checkout")
            .build();
}

@Bean
public CheckoutLifecycleListener checkoutLifecycleListener() {
    return new CheckoutLifecycleListener();
}
```

This is an **excerpt** inside a configuration class where `flowRegistry()` and `@Bean` imports are already defined; add the appropriate imports in real usage. Newer configuration variants may have slightly different syntax, so check the documentation for your running version.

**Note on subflows:** criteria determine whether the listener applies to executions of the **selected flow**. Once a listener is attached to the `checkout` execution, session callbacks for the `payment` subflow can also be observed within that same execution. If metrics need to distinguish the root flow from the active subflow, rely on `session.getDefinition().getId()`/`session.isRoot()`, not just the criteria name.

## 10. Timeline of Launch → Pause → Resume → End

Suppose the user opens `checkout?orderId=42`, views `enterDetails`, clicks `next` to move to `review`, and then clicks `confirm`.

```mermaid
sequenceDiagram
    actor U as User
    participant W as Spring Web Flow
    participant L as FlowExecutionListener
    U->>W: Launch checkout(orderId=42)
    W->>L: requestSubmitted
    W->>L: sessionCreating(checkout)
    W->>L: sessionStarting(checkout,input)
    W->>L: stateEntering(enterDetails)
    W->>L: stateEntered(null,enterDetails)
    W->>L: sessionStarted(checkout)
    W->>L: viewRendering / viewRendered
    W->>L: paused
    W->>L: requestProcessed
    W-->>U: Render enterDetails
    Note over U: User enters data
    U->>W: Submit event next + execution key
    W->>L: requestSubmitted
    W->>L: resuming
    W->>L: eventSignaled(next)
    W->>L: transitionExecuting
    W->>L: stateEntering(review)
    W->>L: stateEntered(enterDetails,review)
    W->>L: viewRendering / viewRendered
    W->>L: paused
    W->>L: requestProcessed
    W-->>U: Render review
    U->>W: Submit event confirm + execution key
    W->>L: requestSubmitted / resuming
    W->>L: eventSignaled(confirm)
    W->>L: transitionExecuting
    W->>L: stateEntered(review,completed)
    W->>L: sessionEnding / sessionEnded
    W->>L: requestProcessed
    W-->>U: End checkout
```

**This diagram is a simplified observation path, not an absolute callback order for every flow engine/configuration.** `viewRendering`, `paused`, key creation, form re-rendering after validation, and exception handling can alter the detailed sequence. In particular, `sessionStarted` is guaranteed after startup completes, though action/state callbacks may interleave during that startup.

If the user clicks Back inside `review`, the execution resumes once more and can re-enter `enterDetails`. This **does not re-create the root flow session**: `sessionCreating(checkout)` is not emitted simply because of the `review → enterDetails` transition.

## 11. Distinguishing Pause, Refresh, Expired Execution, and Errors

### 11.1. Refresh Is Not Always a Resume with a New Event

Pressing F5 on the current screen may request a view re-render or go through restoration depending on MVC/repository configuration. Do not assume every refresh produces `eventSignaled`, `transitionExecuting`, or `stateEntered`. Inspect the actual path and use `viewRendering`/`viewRendered` if you need to observe rendering.

### 11.2. Old Execution Key or Expired Session

When a key is no longer recognized by the repository, the application may report an expired/stale execution error **before any execution object can be successfully resumed**. Consequently, the listener may **not see `resuming`** for this failed request.

To measure failed resume attempts caused by keys/snapshots/sessions, combine logs from `FlowHandlerAdapter`, `FlowExecutionRepository`, or MVC-layer error handlers. Do not rely on the listener alone to assume every request reached the flow engine.

### 11.3. Validation Failure and Returning to the Same View

A Submit blocked by Bean Validation can cause the view-state to re-render without transitioning to a new state. You may see `requestSubmitted`, `resuming`, and event-related callbacks depending on the processing path, yet **no `stateEntered` to the target state**. Observe `messageContext` at the proper layer or count validation errors safely without logging confidential fields.

### 11.4. Exceptions in States/Actions

The `exceptionThrown(context, exception)` callback notifies listeners of an exception in the execution before registered handlers process it. It **does not replace** exception handlers and must not swallow exceptions to show the user "completed."

Explanatory flow:

```text
eventSignaled(confirm)
  -> transitionExecuting
  -> action throws exception
  -> exceptionThrown
  -> exception handler / recovery (if configured)
  -> outcome may stay on view, enter error state,
     or propagate error to integration layer
```

When the listener emits metrics, count **exception occurrences** separately from **failed requests**; an exception successfully recovered by a handler does not necessarily fail the whole request.

## 12. Designing Metrics and Logs Without Burdening Execution

### 12.1. Metric Names Should Have Clear Meaning

You can use an illustrative set of names (these are not metrics emitted automatically by SWF):

| Suggested Metric | Source Callback | Meaning / Caveat |
|---|---|---|
| `flow_session_started_total` | `sessionStarted` | Counts both root and subflow sessions unless filtered |
| `flow_event_signaled_total` | `eventSignaled` | Event signaled; does not guarantee a transition occurred |
| `flow_transition_matched_total` | `transitionExecuting` | Transition selected; not necessarily completed |
| `flow_state_entered_total` | `stateEntered` | Actual count of state entries |
| `flow_pause_total` | `paused` | Number of times executions transitioned to paused |
| `flow_resume_total` | `resuming` | Number of successful resumes |
| `flow_session_ended_total` | `sessionEnded` | Can be counted separately for root/subflow |
| `flow_request_duration_seconds` | `requestSubmitted/requestProcessed` | Server-side flow operation latency |
| `flow_execution_exception_total` | `exceptionThrown` | Exceptions observed in the engine, including recovered ones |

If `flow_resume_total` is lower than the number of users clicking Submit, the system is not necessarily broken. Distinguish duplicate submits, already-ended flows, stale keys, HTTP-layer rejections, and requests that never reached Web Flow.

### 12.2. Cardinality, Sensitive Data, and Durability

Only put bounded, controlled values into metric labels, such as `flowId`, `stateId`, allow-listed `eventId`, `outcome`, and `success/failure`. Never put `orderId`, email, raw execution key, or form contents into labels.

Key principles:

1. Listeners run on the flow execution path, so callbacks should be **fast with minimal side effects**.
2. Do not make slow network API calls or synchronous database writes on every `stateEntered` for routine logging.
3. Do not store `RequestContext`, `FlowSession`, or user-containing object graphs in fields of a singleton listener.
4. If emitting telemetry asynchronously, copy **filtered metadata** into a separate structure; do not hand the raw `RequestContext` off to another thread.
5. When the repository stores snapshots, do not bloat `flowScope`/`conversationScope` just to hold counters; use a metrics backend for measurements that do not participate in business logic.
6. In Spring Security environments, enforce authorization in services/flow guards; an audit listener does not replace authorization.

### 12.3. Distinguishing Root Flow ID from Active Flow ID

`context.getFlowExecutionContext().getDefinition()` returns the **root definition**, even when the execution is currently running a subflow. Meanwhile, `context.getActiveFlow()` or `session.getDefinition()` identifies the **currently active flow** at that milestone.

When aggregating stats:

- `rootFlow=checkout, activeFlow=payment` means `checkout` is inside the `payment` subflow.
- Using only the root flow ID could misinterpret `sessionStarted(payment)` as `checkout` starting over.
- Using only the active flow ID loses the parent journey context.

At certain startup/teardown milestones, the execution does not yet have an active session or has already ended; `getActiveFlow()`/`getActiveSession()` can throw `IllegalStateException`. Prefer the `FlowDefinition`/`FlowSession` parameters passed to the callback, or check `isActive()` before reading the active flow.

## 13. Testing Listeners Across Realistic Journeys

Run the `enterDetails → review → completed` flow from section 7 with the registered listener and record the milestones.

| Scenario | Semantically Expected Callbacks | What to Verify |
|---|---|---|
| Launch checkout | Session create/start group; enter start state; pause at view | Only **one root session** created |
| Click valid Next | Resume, signal `next`, select transition, enter `review`, then pause | Target state entered; no new root session created |
| Click Back | Resume, signal `back`, enter `enterDetails` | Back is a transition within the current execution |
| Confirm | Resume, event/transition, root session end | Execution ends; no pause waiting for further input |
| Cancel from view | `cancel` event, session ends at `cancelled` | Correct outcome; not misrecorded as `completed` |
| Event with no transition | `eventSignaled` may fire, no transition to desired state | No false state-entered counts |
| Submit failing validation | View may re-render, no new state entered | Staying on the view is not treated as a failed resume |
| Invoke `payment` subflow | Additional session callback group for `payment` | Distinguish root session from child session |
| Subflow ends | `sessionEnded(payment,...)` | Root `checkout` can continue |
| Refresh view | Render/refresh per integration, not necessarily a new event | No phantom transitions added |
| Old/expired execution key | Request may never reach `resuming` | Also observe repository/MVC error handling |
| Exception in action | `exceptionThrown` before handler | Metrics distinguish exceptions from recovery |

You can use `spring-webflow-test` to fire events and assert states, or write integration tests with `FlowExecutor`. Do not test merely by grepping for `stateEntered` in source code: tests should run a real execution or invoke callbacks with valid `RequestContext`/`FlowSession` instances.

### 13.1. Edge Cases to Test Thoroughly

**Two tabs:** if two independent flow executions are open, the listener can serve both concurrently. Never use a field like `String currentState` in a singleton listener to hold the state of the "current user."

**Double submit:** the browser sends two requests close together; behavior may be governed by repository locking/versioning/continuation rules. Never rely on a listener as duplicate-submission protection; implement idempotency in services and test race conditions.

**Flows with consecutive action-states:** a single request can trigger multiple internal events and traverse multiple states before pausing. Never assume "one request = one event" or "one pause = one state entered."

**Rolling deploy:** when a flow definition and objects in `flowScope` change while an older execution is paused, resuming can fail in the repository or upon entering a state. Listeners only observe executions that restore successfully; infrastructure errors must still be monitored.

## 14. Common Implementation Mistakes

**Mistake 1 — No callbacks appear even though the bean exists.** The bean is not attached to the right `flow-executor`, has the wrong `ref`, or `criteria` does not match the flow ID. Inspect the actual `FlowExecutor` used by Spring MVC.

**Mistake 2 — Confusing `sessionStarted` with a new HTTP request.** A flow session persists across multiple requests, and subflows have their own sessions. Count requests using request callbacks, and count flow sessions using session callbacks.

**Mistake 3 — Counting successful state entries in `stateEntering`.** That is only an entry attempt before the transition completes. Use `stateEntered` to confirm state entry.

**Mistake 4 — Counting `eventSignaled` as a successful transition.** An event may fail to match or be blocked by a veto/exception. Combine `transitionExecuting`, `stateEntered`, and error handling data.

**Mistake 5 — Using `paused → resuming` duration as server latency.** That interval includes user reading/typing time. Measure server latency around request-processing milestones and the corresponding HTTP/DB layers.

**Mistake 6 — Trying to read current state before startup or after execution termination.** `getCurrentState()` can be null at startup; reading `getActiveFlow()` when inactive can fail. Use callback parameters or check status first.

**Mistake 7 — Logging entire Event attributes or `flowScope`.** This risks leaking personal info, passwords, or payment details, while inflating log volume and serialization cost.

**Mistake 8 — Blocking the flow just to "measure" in a listener.** Exceptions/vetoes from callbacks can break journeys. For observability, prefer non-intrusive listeners; enforce rules in actions/services.

**Mistake 9 — Thinking `paused` means the flow ended.** Paused means waiting to resume; root flow completion requires observing root session end/outcome.

**Mistake 10 — Assuming the listener always sees expired requests.** If a key is rejected before resuming succeeds, `resuming` may never run. Add logging/metrics at the MVC/repository boundary.

## 15. Exercise: Designing a Web Flow Monitoring Dashboard

You have three flow definitions:

- `registration`: `enterAccount → verifyEmail → completed`.
- `checkout`: `cart → shipping → review → completed`.
- `payment`: a subflow invoked by `checkout` at the confirmation step.

Design a dashboard using only listener data and complementary observability infrastructure.

### Requirements

1. Count started sessions, distinguishing `root` and `subflow`.
2. Chart `next`/`back`/`cancel` events by flow ID.
3. Count how many times `review` is actually entered.
4. Measure single-action processing duration and user wait time between steps as **two separate metric series**.
5. Aggregate `completed`/`cancelled`/`failed` using the root session's outcome, without counting `payment` outcomes as completed checkouts.
6. Record expired/stale key occurrences from MVC/repository because listeners will not necessarily see those errors.
7. Never store emails, order IDs, or raw execution keys in metric labels.

### Design Hint

```text
sessionStarted(root)        -> root_flow_session_started_total
sessionStarted(subflow)     -> subflow_session_started_total
eventSignaled               -> flow_event_signaled_total{flow,event}
stateEntered                -> flow_state_entered_total{flow,state}
paused                      -> flow_pause_total{rootFlow}
resuming                    -> flow_resume_total{rootFlow}
sessionEnded(root,outcome)  -> root_flow_completed_total{flow,outcome}
exceptionThrown             -> flow_exception_seen_total{flow,type}
MVC/repository error hook   -> flow_continuation_failure_total{reason}
```

Keep `type`/`reason` within a bounded set of values; never put raw exception messages into labels.

**Completion criteria:** the dashboard accurately reflects multi-request/single-execution behavior, does not count subflows as new root flows, does not confuse user wait time with server latency, and helps investigate which state a flow was in when users encountered errors.

## 16. Summary

To **track initialization, state transitions, pausing, and resuming** in Spring Web Flow, distinguish:

- **Session creation:** `sessionCreating`, `sessionStarting`, `sessionStarted`.
- **Event/transition/state:** `eventSignaled`, `transitionExecuting`, `stateEntering`, `stateEntered`.
- **Pausing and restoration:** `paused` and `resuming`.
- **Request boundaries:** `requestSubmitted` and `requestProcessed`.
- **Termination and exceptions:** `sessionEnding`/`sessionEnded`, `exceptionThrown`.

Listeners help observe journeys, but they do not replace transitions/actions, validation, transactions, or security. Design listeners **without storing user state in singletons**, avoid logging sensitive payloads, and record only what each callback actually guarantees. When explaining why an execution failed to resume, combine listener traces with data from the MVC adapter and repository.

### References

- [Spring Web Flow 2.5.x — FlowExecutionListener API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecutionListener.html) — callback list and semantic ordering.
- [Spring Web Flow 2.5.x — FlowExecutionListenerAdapter API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecutionListenerAdapter.html) — adapter with empty default callbacks.
- [Spring Web Flow 2.5.1 — System Setup: attaching flow execution listeners](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html) — configuring `flow-execution-listeners`, `criteria`, and Java builder.
- [Spring Web Flow 2.5.x — RequestContext API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/RequestContext.html) — flow/current state/event, request scope, and execution context.
- [Spring Web Flow 2.5.x — FlowExecution API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecution.html) — start, pause/resume, and end states.
- [Spring Web Flow 2.5.x — FlowExecutionContext API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecutionContext.html) — root definition, active session, and execution key.
