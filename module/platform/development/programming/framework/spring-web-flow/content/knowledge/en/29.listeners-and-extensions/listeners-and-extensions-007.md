# Accessing `RequestContext` and `FlowExecutionContext` at the Right Time

## Lesson Objectives

In Spring Web Flow, a request can launch a flow, signal an event to resume a flow, or request a re-render of the current view. During each processing pass, the framework provides context so actions, listeners, and transition criteria know which flow is running, which state is active, which event just arrived, and what data can be read or updated.

The two central APIs are:

- **`RequestContext`**: the control context of a single invocation into a flow execution. It lets you read the event, state, request parameters, scopes, and client environment for the current processing pass.
- **`FlowExecutionContext`**: the context describing the overall state of a flow execution, including the root flow definition, active session, active/ended status, and outcome.

Accessing either at the wrong moment can cause an `IllegalStateException`, read the wrong subflow state, use the wrong scope, or retain an object past its lifetime. This lesson focuses on **when to read which API and what data remains valid in each callback**.

After this lesson, you will be able to:

1. Distinguish Web Flow's request context from a Servlet HTTP request.
2. Identify when `RequestContext` is created, used, and released.
3. Read `FlowExecutionContext` to inspect the root flow, active session, outcome, and execution status.
4. Distinguish the root flow from a child flow when an execution is running a subflow.
5. Use the two implicit EL variables `flowRequestContext` and `flowExecutionContext`.
6. Pass context explicitly to a POJO action or receive it in `FlowExecutionListener`.
7. Choose the right scope and check preconditions before calling accessors that can throw exceptions.
8. Avoid retaining context across requests, across threads, or after a callback ends.
9. Write tests for context lifecycles and cases where a flow has not started, has ended, or is running a subflow.

## 1. Why Are There Two Contexts?

Consider a booking flow:

```text
Open flow
  → Enter details
  → Review
  → Confirm
  → End with outcome
```

During that journey, the flow can receive multiple requests:

| Engine Invocation | What Happens | Information Needed |
| --- | --- | --- |
| Start | Launch a new flow | Which definition is invoked, what inputs were passed |
| Signal event | User sends `review`, `back`, or `confirm` | Current event, active state, chosen transition |
| Refresh | Re-render the current view | Current view-state, execution URL, view data |
| Subflow | Parent flow invokes verification flow | Which flow is active, which flow is root |
| End | Flow reaches an `end-state` | Has the execution ended, what is the outcome |

`RequestContext` answers questions tied to **the current invocation**. `FlowExecutionContext` describes **the execution continuing across multiple invocations**.

```mermaid
flowchart TD
    A["FlowExecution"] --> B["Request 1: start"]
    A --> C["Request 2: signalEvent"]
    A --> D["Request 3: refresh"]
    A --> E["Request 4: signalEvent"]
    B --> B1["RequestContext #1"]
    C --> C1["RequestContext #2"]
    D --> D1["RequestContext #3"]
    E --> E1["RequestContext #4"]
    B1 -. "accesses execution info" .-> F["FlowExecutionContext"]
    C1 -. "accesses execution info" .-> F
    D1 -. "accesses execution info" .-> F
    E1 -. "accesses execution info" .-> F
```

Each processing pass gets its own `RequestContext`. It is passed through internal components participating in flow execution and released when the invocation returns. `FlowExecutionContext` exposes information that spans multiple requests.

## 2. Distinguishing `RequestContext` and `FlowExecutionContext`

| Criterion | `RequestContext` | `FlowExecutionContext` |
| --- | --- | --- |
| Package | `org.springframework.webflow.execution` | `org.springframework.webflow.execution` |
| Role | Control context for one invocation into the flow | Context describing the running execution |
| Lifetime | One start, signalEvent, or refresh pass | Across multiple requests of the same execution |
| State | Holds request, event, transition, state, and view info | Holds active/ended status, outcome, root definition, and active session |
| Read current event | `getCurrentEvent()` | Not available |
| Read current transition | `getCurrentTransition()` | Not available |
| Read request parameters | `getRequestParameters()` | Not available |
| Read root flow definition | Via `getFlowExecutionContext().getDefinition()` | `getDefinition()` |
| Read active session | Via `getFlowExecutionContext().getActiveSession()` | `getActiveSession()` |
| Scopes | Request, flow, view, flash, conversation | Conversation and flash scopes |
| Suitable operations | Request handling, actions, listeners, validation, transitions | Observing execution status and session relationships |

### A Common Point of Confusion: "Request" Here Does Not Mean HTTP Request

`RequestContext` represents **one invocation into the flow system to operate on an execution**. That invocation can be:

- `start`: create and launch an execution.
- `signalEvent`: resume an execution with an event.
- `refresh`: restore the last view selection to render the response again.

It is not `HttpServletRequest`. The object representing the client environment is `ExternalContext`, which provides request parameters, request/session maps, the principal, and environment details. If you need Servlet-specific APIs, you can downcast `ExternalContext` in a Servlet application, though you should keep flow artifacts Servlet-independent whenever possible.

## 3. Lifecycle of `RequestContext`

A new `RequestContext` is typically created when one of the flow execution operations is invoked:

```text
FlowExecutor.start(...)
FlowExecutor.resume(...)/signalEvent(...)
FlowExecutor.refresh(...)
```

During processing, the context is passed through components such as:

- States and transitions.
- Application-implemented actions.
- Transition criteria.
- Flow execution listeners.
- Internal integration components needing access to flow request data.

When the operation returns, `RequestContext` goes out of scope and is automatically released.

### Timeline Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant E as FlowExecutor
    participant R as RequestContext
    participant A as Action / Listener
    participant X as FlowExecutionContext
    C->>E: Start or send event
    E->>R: Create context for invocation
    R->>X: getFlowExecutionContext()
    R->>A: Pass context to callback
    A->>R: Read event/state/scope/request
    A->>X: Read root flow/status/active session
    A-->>R: Finish callback
    R-->>E: Finish request processing
    Note over R: RequestContext lifetime ends
    E-->>C: Return view/redirect/result
```

### Things You Should Do Within This Lifetime

- Read `getCurrentEvent()` while handling an event.
- Read `getCurrentState()` while the execution is active.
- Write temporary data to `getRequestScope()`.
- Write a draft needed across multiple states to `getFlowScope()`.
- Record messages in `getMessageContext()`.
- Use `getExternalContext()` to read the client environment when needed.
- Use `getFlowExecutionContext()` to inspect execution status.

### Do Not Retain `RequestContext` for Later Use

Never store `RequestContext` in:

- A field of a Spring singleton bean.
- A static variable.
- A shared cache.
- A background job.
- A callback invoked after the flow request finishes.

The following example is wrong:

```java
@Component
public class BookingService {

    private RequestContext lastContext;

    public void remember(RequestContext context) {
        // Do not retain a request context inside a singleton.
        this.lastContext = context;
    }
}
```

A Spring singleton bean is shared across many requests, whereas `RequestContext` belongs to a single invocation. Storing it in a field can read another request's data or touch an object past its lifetime.

If background processing is needed, extract the independent values needed inside the callback—such as `bookingId`, actor ID, correlation ID, and event type. Pass those values to the job; never pass `RequestContext` or scope maps to another thread.

## 4. Important Accessors on `RequestContext`

The `RequestContext` API provides the following groups of information.

| Accessor | Returns | Timing Notes |
| --- | --- | --- |
| `getActiveFlow()` | Currently active flow definition | Throws `IllegalStateException` if execution is not active |
| `getCurrentState()` | Current state | Can be `null` before the start state is entered; throws if execution is not active |
| `getCurrentEvent()` | Event currently being processed | `null` if no event has been signaled |
| `getCurrentTransition()` | Transition currently executing | `null` if no transition is active |
| `getMatchingTransition(eventId)` | Transition that would match the event ID | Used to check which transition could be selected; requires active execution |
| `getCurrentView()` | View currently in use | `null` if flow is not in a view-state |
| `inViewState()` | `boolean` | Check before accessing view scope |
| `getRequestParameters()` | Immutable `ParameterMap` | Parameters of the current invocation |
| `getExternalContext()` | External client context | Used when client environment details are needed |
| `getMessageContext()` | Message context | Add or read messages during the flow request |
| `getFlowExecutionContext()` | Execution context | Bridge to cross-request execution info |
| `getFlowExecutionUrl()` | Execution URL | Can throw an exception if an execution key has not been assigned |

### 4.1. Reading State Safely

`getCurrentState()` can return `null` while the flow is starting, before the start state is entered. In addition, the accessor requires the execution to still be active.

```java
StateDefinition state = context.getCurrentState();

if (state != null) {
    String stateId = state.getId();
    // Use stateId within the current callback.
}
```

If code may run in a final callback or when the execution has already ended, check the execution's status before calling accessors that require an active execution.

### 4.2. Reading Events and Transitions

```java
Event event = context.getCurrentEvent();

if (event != null) {
    String eventId = event.getId();
    TransitionDefinition transition =
            context.getCurrentTransition();
}
```

Do not assume `getCurrentTransition()` is always non-null just because an event was sent. An event might not lead to a transition. If you want to know which transition would match before execution, use:

```java
TransitionDefinition candidate =
        context.getMatchingTransition(event.getId());
```

The result can be `null` if no transition matches.

### 4.3. Reading Views at the Right Time

`getCurrentView()` can return a view about to render, currently rendering, processing a user event, or having just finished handling an event before leaving the state. It is not an object guaranteed to exist in every callback.

```java
if (context.inViewState()) {
    MutableAttributeMap<Object> viewScope =
            context.getViewScope();
    // Manipulate only data belonging to the current view-state.
}
```

`getViewScope()` throws `IllegalStateException` if the flow is not active or not in a view-state. Use `inViewState()` to express the precondition before accessing it.

### 4.4. Reading Request Parameters and External Context

```java
ParameterMap parameters = context.getRequestParameters();
String keyword = parameters.get("keyword");

ExternalContext external = context.getExternalContext();
Principal principal = external.getCurrentUser();
```

`getRequestParameters()` returns an immutable input map for the flow request. If you need to retain values, copy the needed fields into the appropriate scope. `ExternalContext` provides an environment-neutral facade; avoid fetching `HttpServletRequest` directly unless you truly need Servlet-specific features.

## 5. What Does `FlowExecutionContext` Describe?

`FlowExecutionContext` is the interface providing information about a flow execution. It is a runtime view of the running conversation, including status and the active session.

This API provides information spanning multiple requests per the execution context's thread-safety contract. However, some accessors such as `getConversationScope()` and `getFlashScope()` still return mutable maps. Update those maps only during an appropriate flow processing pass; do not use them as a way to mutate an execution from an external thread.

Key accessors:

| Accessor | Meaning |
| --- | --- |
| `getDefinition()` | Root flow definition; always the root flow even when running a subflow |
| `getActiveSession()` | Currently executing session; may be the root flow or a subflow |
| `getKey()` | Execution identity key; can be `null` before a key is assigned |
| `isActive()` | Whether the execution is currently active |
| `hasStarted()` | Whether the execution has started |
| `hasEnded()` | Whether the execution has ended |
| `getOutcome()` | Outcome when the execution has ended; `null` if not yet ended |
| `getConversationScope()` | Scope shared across the entire execution |
| `getFlashScope()` | Flash scope of the execution |
| `getAttributes()` | Runtime execution attributes affecting flow artifacts |

### 5.1. Check Status Before Getting the Active Session

`getActiveSession()` requires an active execution and can throw `IllegalStateException` if the execution is not yet active or has already ended.

```java
FlowExecutionContext execution =
        context.getFlowExecutionContext();

if (execution.isActive()) {
    FlowSession activeSession = execution.getActiveSession();
    String activeFlowId =
            activeSession.getDefinition().getId();
}
```

If the execution has ended, you can read `hasEnded()` and `getOutcome()`:

```java
if (execution.hasEnded()) {
    FlowExecutionOutcome outcome = execution.getOutcome();
    String outcomeId = outcome == null ? null : outcome.getId();
}
```

Per the API contract, `getOutcome()` returns `null` if the execution has not yet ended. Do not interpret `null` as an error.

### 5.2. `getDefinition()` Is the Root Flow Definition

This point is critical when subflows are involved. `FlowExecutionContext.getDefinition()` always returns the root flow's definition, never changing with the currently active flow.

Example:

```text
Root flow: checkout
  └── Subflow: identityVerification
        └── Subflow: documentCapture
```

While `documentCapture` is running:

- `execution.getDefinition().getId()` returns `checkout`.
- `execution.getActiveSession().getDefinition().getId()` returns `documentCapture`.

If you want to know which flow is executing right now, read the active session's definition or `RequestContext.getActiveFlow()`.

## 6. Distinguishing Root Flow, Active Flow, and Flow Session

A `FlowExecution` can manage multiple `FlowSession` instances as a stack when flows invoke subflows. Each session is a local invocation of a flow definition within the overall execution.

| API | Answers the Question |
| --- | --- |
| `RequestContext.getActiveFlow()` | Which flow definition is active in the current request? |
| `FlowExecutionContext.getDefinition()` | Which root flow definition created this execution? |
| `FlowExecutionContext.getActiveSession()` | Which session is currently executing? |
| `FlowSession.getDefinition()` | Which flow definition is this session based on? |
| `FlowSession.getState()` | What is the current state of this session? |
| `FlowSession.getParent()` | What is this session's parent session? |
| `FlowSession.isRoot()` | Is this session the root session? |

### Example Checking Parent/Child Relationships

```java
FlowExecutionContext execution =
        context.getFlowExecutionContext();

if (execution.isActive()) {
    FlowSession session = execution.getActiveSession();

    boolean root = session.isRoot();
    FlowSession parent = session.getParent();
    String currentFlowId = session.getDefinition().getId();
    StateDefinition currentState = session.getState();
}
```

`FlowSession` is not `HttpSession`. It is a logical session inside a flow execution and maintains its own state and flow scope. When a session reaches an `end-state`, the session is destroyed and its flow scope is cleaned up.

### Root Flow Scope vs. Subflow Scope

Each flow session has its own local flow scope. Thus, `RequestContext.getFlowScope()` accesses the flow scope of the **active flow session**. When inside a subflow, that is the subflow's flow scope.

`conversationScope` lives for the entire top-level execution and is shared across the root flow and all subflows. Use it when data genuinely needs to be shared across sessions, rather than using it as a substitute for ordinary flow scope.

## 7. Choosing the Right Context in Each Callback

`RequestContext` can be used across many extension points. Callback timing determines which accessors are meaningful.

| Location | Appropriate Context | What to Read |
| --- | --- | --- |
| POJO action called from flow | Receives `RequestContext` as parameter | Event, state, scopes, request parameters, external context |
| Custom `Action` | `execute(RequestContext)` | Read/update data in the flow request and return an `Event` |
| `FlowExecutionListener.requestSubmitted` | `RequestContext` | Flow being invoked and request details |
| `eventSignaled` | `RequestContext` + `Event` callback | Event just signaled; do not assume a transition ran |
| `transitionExecuting` | `RequestContext` + `TransitionDefinition` | Transition selected for execution |
| `stateEntering` | `RequestContext` + target state | State about to be entered |
| `stateEntered` | `RequestContext` + entered state | New state after transitioning |
| `viewRendering` | `RequestContext` + view | View about/currently rendering; view scope usable while in view-state |
| `sessionEnding` | `RequestContext`, `FlowSession`, outcome | Session about to end and outcome |
| `sessionEnded` | `RequestContext`, `FlowSession`, outcome | Session has ended; be careful with accessors requiring active state |
| `exceptionThrown` | `RequestContext`, exception | Exception before exception handlers run |

### A Signaled Event Does Not Mean a Transition Occurred

`eventSignaled` runs when an event is emitted in the current state, before a state transition takes place. Therefore:

- `context.getCurrentEvent()` may already have a value.
- `context.getCurrentTransition()` may not yet have a value.
- The event may match no transition.
- The transition may be vetoed or fail before the new state is entered.

If you need to record the transition actually chosen, use `transitionExecuting`. If you need to know the new state was entered, use `stateEntered`.

### Session Termination and Active Session

In `sessionEnded`, the passed-in session has already ended. Do not assume `context.getFlowExecutionContext().getActiveSession()` still returns the session that just ended. Use the `session` parameter provided by the callback to read the definition, parent/root status, and outcome associated with that session.

## 8. Accessing Context via EL in Flow Definitions

Spring Web Flow provides two implicit EL variables:

- `flowRequestContext`: accesses the `RequestContext` API of the current invocation.
- `flowExecutionContext`: accesses the `FlowExecutionContext` API of the execution.

Example reading the active flow ID and root flow ID:

```xml
<action-state id="captureContext">
    <evaluate expression="contextProbe.inspect(flowRequestContext)"
              result="flowScope.contextSummary" />
    <transition on="success" to="showSummary" />
</action-state>
```

The `contextProbe` bean can accept `RequestContext`:

```java
public class ContextProbe {

    public ContextSummary inspect(RequestContext requestContext) {
        FlowExecutionContext execution =
                requestContext.getFlowExecutionContext();

        String rootFlowId =
                execution.getDefinition().getId();
        String activeFlowId =
                requestContext.getActiveFlow().getId();

        StateDefinition state =
                requestContext.getCurrentState();
        String stateId = state == null ? null : state.getId();

        return new ContextSummary(
                rootFlowId,
                activeFlowId,
                stateId,
                execution.isActive(),
                execution.hasEnded());
    }
}
```

`ContextSummary` is an application-defined DTO. Because it is stored in `flowScope`, it needs to be serializable when using the default repository. The example calls `getActiveFlow()` and `getCurrentState()` in an action while the flow is active. If an action could be called when the execution has already ended, adjust the logic and check `execution.isActive()` first.

### Reading Directly in Expressions

Inside an action while the execution is active, you can use:

```xml
<set name="requestScope.rootFlowId"
     value="flowExecutionContext.definition.id" />

<set name="requestScope.activeFlowId"
     value="flowExecutionContext.activeSession.definition.id" />

<set name="requestScope.activeStateId"
     value="flowRequestContext.currentState.id" />
```

These expressions demonstrate property access via JavaBean accessors. They must be evaluated while the execution is active and a state is defined. In particular, `activeSession` cannot be accessed after the execution ends; `currentState` may not yet exist during startup before the start state is entered.

### Choosing EL or a Java Action?

| Situation | Appropriate Approach |
| --- | --- |
| Reading a simple context property | EL |
| Calling a service and passing context to a method | POJO action receiving `RequestContext` |
| Logic requiring strong typing and multiple branches | Custom `Action` or `MultiAction` |
| Observing multiple lifecycle milestones | `FlowExecutionListener` |
| HTTP navigation after outcome | `FlowHandler`, not `RequestContext` |

Never cram complex logic into a long expression. When you need status checks, exception handling, or multiple APIs, move to a strongly typed Java action.

## 9. Using `RequestContext` in a POJO Action

Spring Web Flow allows passing `flowRequestContext` to a POJO action:

```xml
<action-state id="inspectBooking">
    <evaluate expression="bookingContextAction.inspect(booking, flowRequestContext)" />
    <transition on="success" to="reviewBooking" />
    <transition on="invalid" to="editBooking" />
</action-state>
```

Java:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.stereotype.Component;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.execution.RequestContext;

@Component("bookingContextAction")
public class BookingContextAction {

    public String inspect(BookingDraft booking,
                          RequestContext context) {
        if (!context.getFlowExecutionContext().isActive()) {
            return "invalid";
        }

        String activeFlowId = context.getActiveFlow().getId();
        StateDefinition state = context.getCurrentState();

        context.getRequestScope().put(
                "activeFlowId", activeFlowId);

        if (state != null) {
            context.getRequestScope().put(
                    "stateId", state.getId());
        }

        if (booking == null || booking.getHotelId() == null) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .defaultText("Booking details are incomplete")
                            .build());
            return "invalid";
        }

        return "success";
    }
}
```

This illustrates a strongly typed action. `BookingDraft` is an application model. `StateDefinition`, `MessageBuilder`, and message imports must be added when compiling the complete example. `requestScope` only holds temporary data for the current invocation; if needed in a later state, write explicitly to `flowScope`.

### Why Not Pass `FlowExecutionContext` Instead of `RequestContext`?

If an action needs to read `currentEvent`, `requestParameters`, `messageContext`, `externalContext`, or update request/flow/view scope, it needs `RequestContext`. `FlowExecutionContext` does not provide those request-specific APIs.

Conversely, if you only need to inspect the root definition, active/ended status, or outcome, `FlowExecutionContext` is sufficient and expresses intent clearly.

## 10. Using Context in `FlowExecutionListener`

Listeners receive `RequestContext` in every callback. This enables observing state without fetching the context from a static holder.

Example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.execution.FlowExecutionContext;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.RequestContext;

@Component
public class ContextLifecycleListener
        implements FlowExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(ContextLifecycleListener.class);

    @Override
    public void stateEntered(RequestContext context,
                             StateDefinition previousState,
                             StateDefinition state) {

        FlowExecutionContext execution =
                context.getFlowExecutionContext();

        String rootFlowId =
                execution.getDefinition().getId();
        String activeFlowId =
                context.getActiveFlow().getId();

        log.info(
                "flow_state_entered rootFlow={} activeFlow={} state={}",
                rootFlowId,
                activeFlowId,
                state.getId());
    }
}
```

In `stateEntered`, the new state is already passed directly via the `state` parameter; there is no need to call `getCurrentState()` again just to fetch the same ID. Use `execution.getDefinition()` to get the root flow and `context.getActiveFlow()` to get the active flow session.

### Recording Events and Transitions at the Right Milestone

```java
@Override
public void eventSignaled(RequestContext context, Event event) {
    String activeFlowId = context.getActiveFlow().getId();
    StateDefinition state = context.getCurrentState();

    log.debug("event_signaled flow={} state={} event={}",
            activeFlowId,
            state == null ? null : state.getId(),
            event.getId());
}

@Override
public void transitionExecuting(RequestContext context,
                                TransitionDefinition transition) {
    log.debug("transition_executing flow={} transition={}",
            context.getActiveFlow().getId(),
            transition.getId());
}
```

Additional imports:

```java
import org.springframework.webflow.definition.TransitionDefinition;
import org.springframework.webflow.execution.Event;
```

The example logs only navigation metadata. Never write raw request parameters, scopes, execution keys, or sensitive form data to logs.

## 11. Selecting Scopes via `RequestContext` and `FlowExecutionContext`

The context is the entry point to scopes, yet each scope has a distinct lifecycle.

| Scope | Accessed via `RequestContext` | Lifecycle |
| --- | --- | --- |
| Request | `getRequestScope()` | One invocation into the flow |
| Flash | `getFlashScope()` | Short-lived data cleared after the next view render |
| View | `getViewScope()` | The current view-state |
| Flow | `getFlowScope()` | Active flow session |
| Conversation | `getConversationScope()` | Entire root execution and all subflows |

`FlowExecutionContext` also provides:

- `getConversationScope()`: data shared across the root flow and subflows.
- `getFlashScope()`: the execution's flash data.

### Example Putting Data in the Right Scope

```java
// Data used only in the current request.
context.getRequestScope().put("startedAt", Instant.now());

// Draft kept across the active flow session.
context.getFlowScope().put("bookingDraft", bookingDraft);

// Data shared between root flow and subflows.
context.getConversationScope().put("correlationId", correlationId);
```

This snippet assumes the context is active. `getFlowScope()` requires an active execution; when in a subflow, it refers to the subflow's flow scope. `conversationScope` is what is shared across flow sessions in the same execution.

### Check View Scope Before Using It

```java
if (context.inViewState()) {
    context.getViewScope().put("highlightedTab", "details");
}
```

If a callback can run while the flow is in an `action-state` or `end-state`, never call `getViewScope()` unconditionally.

### Do Not Use Flow Scope as a General Cache

Flow scope outlives a single request and can be saved/restored. Store only data needed by states in the flow session. Avoid stuffing large collections, heavy entity graphs, open connections, or resources into flow scope. With the default repository, data in flow scope should be serializable.

## 12. `RequestContextHolder` and Thread-Bound Context

Spring Web Flow provides `RequestContextHolder`, a holder binding `RequestContext` to the current thread. It is useful for integration artifacts that cannot receive the context as a parameter.

However:

- Prefer passing `RequestContext` explicitly to actions/POJOs whenever possible.
- The holder binds the context only to the current thread.
- The context is not automatically inherited by child threads spawned by the application.
- Never call `RequestContextHolder` from a scheduled task or asynchronous callback expecting the context of a finished request.

Illustrative usage:

```java
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.execution.RequestContextHolder;

RequestContext context =
        RequestContextHolder.getRequestContext();
```

Use it only inside an integration point genuinely running within a flow request after Web Flow has bound the context. If no context is bound to the thread, the API can throw `IllegalStateException`. Do not turn the holder into a global service locator for business logic.

### Handling Asynchronous Work Properly

If an action needs to send a notification after a flow finishes:

1. Read `bookingId`, actor ID, and correlation ID inside the callback.
2. Build a message/command independent of Web Flow's context.
3. Push the message to a queue or configured executor.
4. Have the background worker load business data through its own services/repositories.

Never pass `RequestContext`, `FlowSession`, `ExternalContext`, or mutable scope maps to a worker thread.

## 13. Distinguishing `RequestContext`, `ExternalContext`, and Servlet Request

Their names look similar, yet the three APIs have distinct roles:

| API | Represents | Examples |
| --- | --- | --- |
| `RequestContext` | One invocation into the flow execution | Current event, state, transition, flow scopes |
| `ExternalContext` | Client environment calling into Web Flow | Principal, request parameter map, session map, context path |
| `HttpServletRequest` | HTTP request of the Servlet container | Headers, native request attributes, Servlet API |

`RequestContext.getExternalContext()` returns an environment-neutral facade. In a Servlet deployment, the object may be a `ServletExternalContext` exposing the native request. However, flows can be integrated in other environments, so downcast only when functionality truly depends on Servlet APIs.

### Web Flow's Request Scope Differs from External Context's Request Map

These two maps are not equivalent:

```java
context.getRequestScope();
context.getExternalContext().getRequestMap();
```

- `RequestContext.getRequestScope()` is the scope managed by Web Flow for the current flow invocation.
- `ExternalContext.getRequestMap()` is the client environment's request attribute map, which may be shared between Web Flow components and external components depending on integration.

When storing data for the next action within the same flow request, use Web Flow's request scope. Only consider the external request map when coordinating with an external component via request attributes.

## 14. Common Mistakes When Accessing Context

### 14.1. Calling `getActiveSession()` After the Flow Ends

**Symptom:** `IllegalStateException`.

**Cause:** the execution is no longer active, so there is no active session.

**Fix:** check `execution.isActive()` first. If it has ended, read `hasEnded()` and `getOutcome()` instead of the active session.

### 14.2. Calling `getViewScope()` in an `action-state`

**Symptom:** `IllegalStateException`.

**Cause:** the flow is not in a `view-state`.

**Fix:** check `context.inViewState()` or move the data to request/flow/conversation scope according to its actual lifecycle.

### 14.3. `getCurrentState()` Returns `null`

**Cause:** the callback runs during flow startup before the start state is entered.

**Fix:** handle `null` as "no current state yet"; never call `.getId()` directly without checking.

### 14.4. `getCurrentEvent()` Returns `null`

**Cause:** no event has been signaled yet, such as during startup.

**Fix:** only read the event in callbacks/operations where an event exists; check for null before accessing.

### 14.5. Confusing Root Flow ID with Active Flow ID

**Cause:** calling `FlowExecutionContext.getDefinition()` while running a subflow.

**Fix:** `getDefinition()` returns the root flow; use `getActiveSession().getDefinition()` or `RequestContext.getActiveFlow()` to get the active flow.

### 14.6. Confusing Root Flow Scope with Subflow Scope

**Cause:** calling `RequestContext.getFlowScope()` inside a subflow and assuming it is the root flow's scope.

**Fix:** each flow session has its own flow scope; use conversation scope if data needs to be shared across sessions.

### 14.7. Storing `RequestContext` in a Singleton

**Cause:** treating the context like a service or an object that lives for the whole conversation.

**Fix:** use the context inside the current callback; extract only independent data that needs to persist.

### 14.8. Accessing Context from a Background Thread

**Cause:** assuming the thread-local holder automatically propagates context to child threads.

**Fix:** pass independent commands/DTOs; never access context outside the flow-request thread.

### 14.9. Calling `getCurrentTransition()` Immediately in `eventSignaled`

**Cause:** confusing an event being signaled with a transition already being selected.

**Fix:** use `getMatchingTransition(eventId)` if you need to preview the transition; use `transitionExecuting` when observing the transition actually being executed.

### 14.10. Accessing the Native Request in Flow Domain Logic

**Cause:** downcasting `ExternalContext` to `ServletExternalContext` inside business services.

**Fix:** pass needed data via neutral APIs or action adapters; use native requests only in Servlet integration adapters.

## 15. Testing Context Access Timing

Tests should verify both values and the timing when accessors are called.

| Scenario | API to Check | Expected Result |
| --- | --- | --- |
| Start flow | `getFlowExecutionContext()` | Correct root definition |
| Before start state is entered | `getCurrentState()` | May be `null`; code handles safely |
| Event from view | `getCurrentEvent()` | Returns current event |
| Event matching no transition | `getMatchingTransition()` | May be `null` |
| Transition currently executing | `getCurrentTransition()` | Returns current transition |
| Entering view-state | `inViewState()` and `getViewScope()` | `true`, view scope accessible |
| In action-state | `getViewScope()` | Not called unconditionally |
| Root flow calls subflow | `getDefinition()` and `getActiveSession()` | Root ID and active flow ID differ |
| Subflow ends | `FlowSession.getParent()` | Parent session exists |
| Root session ends | `FlowExecutionContext.hasEnded()` | Execution ended and has outcome |
| Flow has no key yet | `getKey()`/`getFlowExecutionUrl()` | Do not assume key/URL exists yet |
| No thread-bound context | `RequestContextHolder` | Do not rely on holder outside a flow request |
| Async worker | No context passed | Receives only independent DTOs/IDs |

### 15.1. Testing Actions with `MockRequestContext`

Spring Web Flow provides `MockRequestContext` for unit-testing actions:

```java
import org.junit.jupiter.api.Test;
import org.springframework.webflow.test.MockRequestContext;

import static org.junit.jupiter.api.Assertions.*;

class BookingContextActionTest {

    @Test
    void storesActiveFlowInformationInRequestScope() {
        MockRequestContext context = new MockRequestContext();

        // Flow execution/state fixture configured via the test harness.
        // After attaching an active context, call the action and assert request scope.

        assertNotNull(context.getRequestScope());
    }
}
```

This is an illustrative skeleton. In real tests, use flow execution test support to attach a flow definition and active session; do not assume a freshly constructed `MockRequestContext` already has an active execution.

### 15.2. Testing Listeners

You can mock `RequestContext`, `FlowExecutionContext`, and `FlowSession` to test listeners:

```java
@Test
void recordsRootAndActiveFlowSeparately() {
    RequestContext context = mock(RequestContext.class);
    FlowExecutionContext execution =
            mock(FlowExecutionContext.class);
    FlowDefinition root = mock(FlowDefinition.class);
    FlowDefinition active = mock(FlowDefinition.class);

    when(context.getFlowExecutionContext()).thenReturn(execution);
    when(execution.getDefinition()).thenReturn(root);
    when(root.getId()).thenReturn("checkout");
    when(context.getActiveFlow()).thenReturn(active);
    when(active.getId()).thenReturn("identityVerification");

    // Invoke listener callback and assert logs/audit contain both flow IDs.
}
```

The example requires imports for Mockito, `FlowDefinition`, `RequestContext`, and `FlowExecutionContext`; in a complete test, use a log appender or collaborator to assert the recorded log/audit data.

### 15.3. Flow Integration Testing

With `AbstractXmlFlowExecutionTests` or an equivalent test harness:

1. Start the root flow and assert `getDefinition().getId()`.
2. Send an event to enter the subflow.
3. In the listener, confirm the root flow ID stays unchanged while the active session switches to the subflow.
4. End the subflow and confirm the parent session becomes active again.
5. End the root flow and assert `hasEnded()` and `getOutcome()`.
6. Confirm the action does not retain `RequestContext` after the request finishes.

Do not test only the happy path. Include tests when the flow is not active, has no state yet, an event matches no transition, and in session-ending callbacks.

## 16. Practice Exercise

You are building a booking flow with an identity verification subflow:

```text
booking (root)
  → enterDetails
  → identityVerification (subflow)
      → verifyDocument
      → verified
  → reviewBooking
  → bookingConfirmed
```

Requirements:

1. In an action before calling the subflow, record the root flow ID and current state.
2. In the `stateEntered` listener, record the active flow ID and state ID.
3. Inside the subflow, prove `FlowExecutionContext.getDefinition()` still returns root flow `booking`.
4. Use the active session to determine that the currently running flow is `identityVerification`.
5. Use `conversationScope` for a correlation ID shared between root and subflow.
6. Use local `flowScope` for the verification draft.
7. After the subflow ends, have the root flow continue on outcome `verified`.
8. When the root flow ends, read the outcome via `FlowExecutionContext`.
9. Never retain `RequestContext` in a singleton bean or background job.

**Tasks:**

- Write a POJO action receiving `RequestContext`.
- Write a `FlowExecutionListener` observing states.
- Write an expression using `flowRequestContext`.
- Write an expression using `flowExecutionContext`.
- Write a test distinguishing the root flow from the active subflow.
- Explain why `getViewScope()` must not be called in an `action-state`.

## 17. Takeaways

- `RequestContext` is the context of **one invocation into a flow execution**, not `HttpServletRequest`.
- `RequestContext` is created for start, signalEvent, or refresh; its lifetime ends when that flow invocation finishes.
- `FlowExecutionContext` describes an execution across multiple requests, including root definition, active session, status, and outcome.
- `RequestContext.getActiveFlow()` is the currently active flow; `FlowExecutionContext.getDefinition()` is always the root flow.
- `FlowExecutionContext.getActiveSession()` can be either the root session or a subflow session and should only be called while the execution is active.
- `RequestContext.getCurrentState()` can be `null` before the start state is entered; `getCurrentEvent()` and `getCurrentTransition()` can also be `null`.
- Check `inViewState()` before `getViewScope()`; check `isActive()` before `getActiveSession()` or any accessor requiring an active execution.
- `flowRequestContext` and `flowExecutionContext` are the two implicit EL variables for accessing the corresponding APIs.
- `FlowSession` is not an HTTP session; each session has its own flow scope, while conversation scope is shared across the root flow and subflows.
- Prefer passing context explicitly into actions/listeners. Never retain context after a callback or pass it to background threads.

### References

- [Spring Web Flow 3.0.1 API — `RequestContext`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/RequestContext.html): request context lifecycle, state/event/view/scope accessors, and flow execution context.
- [Spring Web Flow 3.0.1 API — `FlowExecutionContext`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionContext.html): root definition, active session, key, status, outcome, and conversation scope.
- [Spring Web Flow 3.0.1 API — `FlowSession`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowSession.html): per-flow session, parent, root, state, and flow scope.
- [Spring Web Flow 3.0.1 API — `FlowExecutionListener`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionListener.html): when lifecycle callbacks receive `RequestContext`.
- [Spring Web Flow 3.0.1 API — `AbstractAction`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/action/AbstractAction.html): implementing actions receiving `RequestContext`.
- [Spring Web Flow 3.0.2 Reference Guide — Special EL Variables](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#special-el-variables): `flowRequestContext` and `flowExecutionContext`.
- [Spring Web Flow 3.0.2 Reference Guide — Action Implementations](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#action-implementations): passing `RequestContext` to POJO actions or custom `Action` implementations.
