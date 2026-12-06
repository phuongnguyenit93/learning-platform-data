# RequestContext and the Scope of a Single Call into the Spring Web Flow Engine

## 1. Why Is It Important to Understand RequestContext Properly?

In Spring Web Flow (SWF), a flow can span many interactions: a user opens a wizard, submits a form, goes back to a previous step, refreshes a screen, or continues a subflow. Journey data needs to be preserved across interactions, whereas information serving only a single processing pass needs to be released once the engine finishes its work.

SWF provides the `org.springframework.webflow.execution.RequestContext` interface to represent **the context of a single call into the flow execution engine**. This is the object that states, actions, transition criteria, and internal components can use to know which flow, state, and event the current processing pass is in, what data is currently held in the scopes, and what information the calling environment provides.

The common point of confusion lies in the word *request*. In SWF's API, a request context **is not synonymous with an HTTP Servlet request object**. It represents a single call (one thread) into the flow engine to operate on exactly one flow execution. An HTTP request is usually what triggers such a call, yet the two concepts belong to different layers.

For example, suppose a user is in a hotel booking flow. When they click `next`, the servlet container receives an HTTP POST. The Spring MVC/Web Flow adapter receives the request, restores the flow execution, and invokes the engine to fire an event. During that processing pass, SWF creates a `RequestContext`. When the engine completes and returns a response, this context goes out of scope. The flow execution itself remains saved so the next request can resume it.

This lesson belongs to the **Execution Architecture** chapter and focuses on `RequestContext` and the scope of a single call into the engine. After this lesson, you will be able to:

1. Explain what `RequestContext` is and why it is not an HTTP request, HTTP session, or flow execution.
2. Describe the context lifecycle across launch, event signaling/resume, and view refresh operations.
3. Distinguish `RequestContext`, `FlowExecutionContext`, `ExternalContext`, `RequestControlContext`, and `RequestContextHolder`.
4. Choose the right scope for data that lives only for one call, one view-state, one flow, or one conversation.
5. Use accessors such as `getCurrentEvent()`, `getCurrentState()`, `getRequestParameters()`, `getFlowScope()`, and `getMessageContext()` at the right moments.
6. Avoid retaining the context across threads, storing it in singletons, or using request scope for multi-step data.
7. Test actions and flows to verify the lifecycle, data, and state of each call.

## 2. RequestContext Is the Context of a Single Call into the Flow Engine

### 2.1. Definition According to the API

The Javadoc describes `RequestContext` as the context for **a single request to manipulate a flow execution**. The word *request* here is defined as a single call (one thread) into the flow system from an external actor to drive precisely one flow execution.

A `RequestContext` is typically created when a flow execution performs one of the core operations:

- `start`: launch a flow execution.
- `signalEvent`: emit an event to continue/resume a flow execution.
- `refresh`: re-create the execution's latest view selection to send a response back to the client.

The context is passed through the processing steps of that call. States, application-written actions, transition conditions, and SWF components can access it. Once the call into the flow execution ends, the context goes out of scope and is automatically released.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Browser / external actor
    participant Adapter as MVC / Flow adapter
    participant Engine as FlowExecution
    participant RC as RequestContext
    participant State as State / Action / Transition
    Client->>Adapter: HTTP request or integration call
    Adapter->>Engine: start / signalEvent / refresh
    Engine->>RC: Create context for the call
    Engine->>State: Run actions, process state and transition
    State->>RC: Read event, scopes, external context
    State-->>Engine: Processing result
    Engine->>RC: Complete the call
    Note over RC: RequestContext goes out of scope
    Engine-->>Adapter: Flow execution result
    Adapter-->>Client: Response / redirect
```

The diagram illustrates conceptual boundaries. Specific adapters, repositories, and response strategies may differ across Servlet, JSF, test harness, or other environments; the core principle is that `RequestContext` belongs to **a single flow execution processing pass**.

### 2.2. Do Not Equate with an HTTP Request

A Spring MVC application typically has a relationship roughly like this:

```text
An HTTP request is dispatched to FlowHandlerAdapter
    -> adapter identifies the flow execution
    -> engine executes one operation on the execution
    -> RequestContext is created during that operation
    -> engine returns a result
    -> HTTP response is sent back
```

This relationship makes it easy to casually call both objects "request context." However:

| Object | Owning Layer | Purpose |
|---|---|---|
| `HttpServletRequest` | Servlet container | Represents the HTTP request: URL, headers, parameters, attributes, body, session. |
| `ExternalContext` | Spring Web Flow | Standardized facade over the external environment that invoked the flow; can provide request parameters, session map, native context. |
| `RequestContext` | Spring Web Flow execution | Represents a single call into the engine to process one flow execution. |
| `requestScope` | SWF flow context | Stores data for the lifetime of the current `RequestContext`. |
| `FlowExecutionContext` | SWF execution | Describes the state of the execution, meaningful across multiple calls. |

An HTTP request may not invoke the flow engine at all, such as a request loading CSS or handled independently by an MVC controller. In that case, there is no flow `RequestContext`. Conversely, the flow engine can be invoked from a test harness or a non-Servlet integration; there is still a `RequestContext` even without an `HttpServletRequest`.

**Rule:** if you need specific HTTP details, obtain them through `ExternalContext` or the native request when truly necessary. If you need the state of the current flow processing pass, use `RequestContext`. Do not use `RequestContext` as a replacement for the Servlet API.

### 2.3. One HTTP Request Does Not Make RequestContext Long-Lived Data

Once the engine returns, `RequestContext` is no longer a valid object for actions or services to keep using. Never hold references to it in:

- Fields of a Spring singleton service.
- Static fields or global variables.
- The HTTP session or `flowScope`.
- Callbacks running after the request finishes.
- Tasks submitted to an executor/background thread.

If a background task needs to continue processing, pass only the **required immutable data** such as booking ID, authenticated user ID, correlation ID, or a small command DTO. That task then invokes services under its own transaction and security context; never pass `RequestContext` across to another thread.

## 3. Three Operations That Create Context: start, signalEvent, and refresh

### 3.1. Launching a Flow Execution — start

When a top-level flow is launched, the engine must create an execution, map inputs, start the flow session, and enter the first state. During that process, a `RequestContext` for the start pass is created and used throughout processing.

Hotel booking flow example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">

    <input name="hotelId" type="long" required="true" />

    <var name="bookingForm"
         class="com.example.booking.BookingForm" />

    <on-start>
        <evaluate expression="bookingService.createDraft(hotelId)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="enterDetails" model="bookingForm">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review">
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

During the start pass:

1. Flow input `hotelId` is received and converted per configuration.
2. The flow execution starts; the call's context is created.
3. The `on-start` action can read inputs, call the service, and write the result to `flowScope`.
4. The flow enters the first state, `enterDetails`.
5. If the view-state needs rendering, the view is prepared and the response is produced.
6. When the engine returns the result, the `RequestContext` for the start pass goes out of scope.

`flowScope.booking` can persist into subsequent requests. `RequestContext` is used to create and manipulate that data during the initial call, yet the context itself is not stored alongside `booking`.

### 3.2. Resuming a Flow with an Event — signalEvent

When the user submits the form and fires the `next` event, the adapter restores the execution from the repository and asks the engine to handle the event. A new `RequestContext` is created for this call.

```text
HTTP POST with event next
    -> restore current flow execution
    -> create new RequestContext
    -> bind view-state data
    -> validate model
    -> find transition matching event
    -> execute transition actions and next state
    -> render/redirect
    -> RequestContext goes out of scope
```

`flowScope.booking` still belongs to the execution being resumed. The new context can access that flow scope, even though it is not the old context from the start call.

A flow can be resumed many times, and each time the engine processes an event it is a separate call. Therefore, never create a static Java variable to "remember the previous request." Use the right scope or persistence/service if data must live longer.

### 3.3. Refreshing a View — Rebuilding the Current Response

`refresh` is the operation that rebuilds the latest view selection to re-send a response, not necessarily a new business event. The `RequestContext` created for this operation also has its own lifecycle.

For example, the adapter or response mechanism may ask to re-render the current view-state. When that happens:

- The flow execution remains in its current state.
- A new context representing the refresh pass is used.
- `getCurrentView()` can return the view being rendered if the execution is in a view-state.
- `getCurrentEvent()` may be `null` if no event was fired in that call.
- `on-render` may execute according to the flow's rendering rules, so avoid placing non-idempotent side effects there.

Refresh is not a way to create a new flow execution, nor does a browser refresh always trigger the exact same operation across all adapters. Distinguish requests carrying an execution key for refresh/resume from requests launching a new flow.

### 3.4. Comparison Table

| Engine Operation | When Does It Occur? | New Context? | Current Event |
|---|---|---|---|
| `start` | Launching a new flow execution | Yes | Usually no user-fired event yet. |
| `signalEvent` | Resuming an execution with an event | Yes | The event being handled, if validly fired. |
| `refresh` | Rebuilding the current response/view | Yes | May have no new event. |

Each row represents a single engine call. A flow execution can live much longer and go through many such calls.

## 4. What Does RequestContext Contain?

`RequestContext` is an interface aggregating accessors related to the current flow processing pass. Key groups:

| Group | Representative API | Used To |
|---|---|---|
| Flow definition and state | `getActiveFlow()`, `getCurrentState()`, `getCurrentTransition()` | Know which flow/state/transition is being processed. |
| Event and view | `getCurrentEvent()`, `getCurrentView()`, `inViewState()` | Inspect the event, view, and whether the execution is in a view-state. |
| Scoped data | `getRequestScope()`, `getFlashScope()`, `getViewScope()`, `getFlowScope()`, `getConversationScope()` | Read/write data according to the appropriate lifecycle. |
| Request data | `getRequestParameters()` | Read parameters of the request that invoked the flow; the map is immutable. |
| External environment | `getExternalContext()` | Access the facade for the calling environment. |
| Execution | `getFlowExecutionContext()`, `getFlowExecutionUrl()` | Inspect execution details and the flow continuation URL. |
| Messages | `getMessageContext()` | Create/read success, warning, or error messages for the request. |
| Control attributes | `getAttributes()` | Access attributes attached to the state of the current call. |

Not every accessor has a value at all times. For instance, `getCurrentEvent()` may return `null` when no event is active; `getCurrentView()` returns `null` when the flow is not in a view-state; `getViewScope()` is only valid while the execution is in a view-state. Actions should check the appropriate state before accessing them.

`getAttributes()` is the attribute map of the **request context**, which flow components can use to pass control metadata during the current call. It differs from `getRequestScope()`: request scope stores application data for the context lifecycle; context attributes are metadata/attributes tied to processing. Do not use the two maps interchangeably without checking attribute contracts.

### 4.1. getCurrentEvent()

Returns the current event being processed by the flow. The event can come from a view, a subflow, or another source fired by the adapter.

Example:

```java
Event event = context.getCurrentEvent();

if (event != null && "confirm".equals(event.getId())) {
    // Handle specifically when the confirm event is being processed.
}
```

Never assume an event always exists. During start or refresh, there may not be an event. Also do not confuse an event ID with an HTTP method name, URL, or HTML button name; adapter/view mappings decide how events reach the flow.

### 4.2. getCurrentState() and getCurrentTransition()

- `getCurrentState()` returns the execution's current state; during launch before the start state is entered, there may not be a state yet.
- `getCurrentTransition()` returns the transition currently executing, or `null` if the call is not executing a transition.

Controlled tracing example:

```java
StateDefinition state = context.getCurrentState();
TransitionDefinition transition = context.getCurrentTransition();

String stateId = state == null ? "(starting)" : state.getId();
String transitionId =
        transition == null ? "(none)" : transition.getId();
```

This is an illustrative example; choose an appropriate logger and correlation information. Never log raw session IDs, flow execution keys, personal data, or entire models.

### 4.3. getCurrentView() and inViewState()

`getCurrentView()` returns the view currently in use if any; it may be preparing to render, rendering, handling a user event, or having just handled an event before leaving the view-state. If the flow is not in a view-state, the value may be `null`.

`inViewState()` indicates whether the flow is currently active and in a view-state. Before using `getViewScope()`, check this state if an action can be called from multiple state types.

### 4.4. getRequestParameters()

Returns input parameters associated with the request calling SWF. This map is **immutable**: readable, but cannot be used to add or modify parameters.

```java
ParameterMap parameters = context.getRequestParameters();
String sort = parameters.get("sort");
```

If you need to create new data, use `requestScope` or another appropriate scope; do not mutate `getRequestParameters()`. If you need to access request parameters directly from the external environment, `ExternalContext.getRequestParameterMap()` is the corresponding facade.

Client-supplied parameters are untrusted. `hotelId=42` may be syntactically valid yet does not prove the user is authorized to view that hotel. Authorization and ownership checks must be enforced in the service/security layer.

### 4.5. getExternalContext()

`ExternalContext` provides a unified facade over the environment calling the flow. In a Servlet application, it can expose the request, response, session, context, and parameter maps. These APIs allow flows to avoid depending directly on `HttpServletRequest` in most situations.

```java
ExternalContext external = context.getExternalContext();

ParameterMap parameters = external.getRequestParameterMap();
MutableAttributeMap<Object> session = external.getSessionMap();
```

Maps on `ExternalContext` are not synonymous with flow scopes. `sessionMap` holds HTTP session attributes; `flowScope` holds flow execution data; `requestMap` holds request environment attributes; `requestScope` holds data for the single engine call.

Prefer `ExternalContext`'s abstract APIs if flows need to run across multiple environments. Call `getNativeRequest()`/`getNativeResponse()` only when a Servlet-specific feature is required and coupling to that platform is acceptable.

### 4.6. getFlowExecutionContext()

This context describes the active flow execution. It provides information meaningful beyond a single call, such as flow sessions, active status, and current state.

Distinguish:

- `RequestContext`: "What is this engine call currently processing?"
- `FlowExecutionContext`: "What state is the execution in, and what info does it hold?"
- `ExternalContext`: "What does the external environment calling the flow provide?"

`FlowExecutionContext` does not replace the `FlowExecution` object or repository; it is an interface for inspecting execution information while `RequestContext` is being processed.

### 4.7. getFlowExecutionUrl()

Returns the URL used to continue the current flow execution. Views can use this URL to submit events in the next request. The URL/key is generated by the framework per the execution repository and handler mechanism; never fabricate an assumed execution key yourself.

### 4.8. getMessageContext()

`MessageContext` is used to add or retrieve messages tied to the flow processing pass, typically validation errors or business notices.

```java
MessageBuilder message = new MessageBuilder()
        .error()
        .defaultText("No rooms available for the selected dates");

context.getMessageContext().addMessage(message.build());
```

Messages are designed for views to display to users via Web Flow's messaging mechanism. Never use message context as a technical log or durable data store; diagnostic details belong in server-side logging/tracing.

## 5. Distinguishing RequestContext from Other Contexts and Holders

### 5.1. RequestContext vs. FlowExecutionContext

| Criterion | RequestContext | FlowExecutionContext |
|---|---|---|
| Scope | One call into the flow engine | Information about the running execution, spanning multiple calls |
| Created on | `start`, `signalEvent`, `refresh` | Accessed within the active execution |
| Holds current event? | Has `getCurrentEvent()` accessor | Not the primary place to read a call's event |
| Holds request parameters? | Has `getRequestParameters()` | Not the execution context's responsibility |
| Long-lived data | Can access longer scopes via accessors | Describes execution; not an arbitrary storage scope |
| Used in actions? | Usually the main parameter if an action needs context | When inspecting execution status |

### 5.2. RequestContext vs. ExternalContext

`ExternalContext` is one component exposed by `RequestContext`. It represents the client environment invoking the flow and standardizes related maps/objects. In a web application, it can hold request parameters, request attributes, session attributes, and response operations.

Do not use `ExternalContext` to store multi-step flow data. Use `flowScope` or `conversationScope` depending on lifecycle. Conversely, do not use `flowScope` instead of the native HTTP response when redirecting or streaming content.

### 5.3. RequestContext vs. RequestControlContext

`RequestControlContext` is a subinterface extending `RequestContext`, representing a context capable of controlling/mutating the execution within the scope of the current call. Engine components use it when they need flow-control operations. Most application actions only need the `RequestContext` interface to read context, add messages, or access scopes via the provided API.

When writing custom actions, do not cast to `RequestControlContext` just to call internal APIs if an accessor on `RequestContext` already suffices. That reduces coupling to implementation details and keeps actions easy to test.

### 5.4. RequestContextHolder and Thread-Local

`RequestContextHolder` is a static holder used to bind the current `RequestContext` to the **processing thread**. It is used by integration components that need the current context without receiving it directly as a parameter.

```java
RequestContext context =
        RequestContextHolder.getRequestContext();
```

If no `RequestContext` is bound to the thread, retrieving it can throw `IllegalStateException`. The Javadoc also notes that the context is not automatically inherited by child threads spawned from the current thread.

This has practical consequences:

- Do not call `RequestContextHolder.getRequestContext()` from a scheduler or thread pool expecting a previous web request's context.
- Do not store the context in a custom `ThreadLocal` and forget to clean it up.
- Do not keep the context in a singleton service.
- Do not pass the context into `CompletableFuture`, `@Async`, message listeners, or background jobs.
- If a background task is needed, pass only the required DTOs/IDs; reload data and re-verify permissions inside that task.

Thread-local is merely a convenient lookup mechanism while the engine is processing, not a cross-request context storage mechanism.

## 6. Scopes in Web Flow

`RequestContext` grants access to multiple scopes. They do not share the same lifecycle. Choosing the wrong scope is a common source of lost data or holding objects too long.

```mermaid
flowchart TB
    C["HTTP session / conversation manager"]
    C --> CV["conversationScope<br/>top-level flow + subflows"]
    CV --> F["flowScope<br/>single flow session"]
    F --> V["viewScope<br/>single view-state"]
    V --> RC["RequestContext<br/>single engine call"]
    RC --> R["requestScope<br/>data for the call"]
    F --> FL["flashScope<br/>short-lived data across render/events"]
```

The diagram shows conceptual lifecycle relationships; not every scope is literally a nested Java child object. `RequestContext` is created per call and provides an accessor to `requestScope`; longer-lived scopes are managed by the execution/conversation.

### 6.1. requestScope — One Engine Call

`requestScope` is created when the flow is called and destroyed when the flow call returns. In the API, request-scoped data lives strictly for the duration of the current `RequestContext`.

Example:

```xml
<evaluate expression="clockService.now()"
          result="requestScope.processedAt" />

<evaluate expression="auditService.describe(requestScope.processedAt)" />
```

If the current call proceeds to execute a second action, it can still read `requestScope.processedAt`. However, once the engine returns a response, request scope ends. When the user later clicks `next` and the engine handles that event, there is a new `RequestContext`; do not expect `requestScope.processedAt` to still exist.

Use request scope for:
- Timestamps/correlation data needed only within a single processing pass.
- Temporary values shared between multiple actions of the same call.
- Control flags or intermediate values not needed in the next request.

Do not use request scope for:
- Form data that must persist across multiple steps.
- A booking draft that must survive until user confirmation.
- Search results needed in the next view-state.
- Information that must live across multiple HTTP requests.

### 6.2. viewScope — One View-State

`viewScope` is allocated when the flow enters a `view-state` and destroyed upon leaving that state. It is useful for data tied to one screen, especially when that screen handles multiple requests such as Ajax paging, sorting, or fragment refreshes.

```xml
<view-state id="searchHotels" view="hotel/search">
    <on-render>
        <evaluate expression="hotelService.search(criteria)"
                  result="viewScope.results" />
    </on-render>

    <transition on="nextPage">
        <evaluate expression="criteria.nextPage()" />
        <render fragments="resultsPanel" />
    </transition>
</view-state>
```

Multiple engine calls can happen while the flow stays in the same `view-state`; `viewScope` persists across those calls. This differs from `requestScope`, which lives only for a single call.

Do not access `viewScope` when the flow is in an `action-state` or `end-state` with no active view. If data must remain usable after leaving the `view-state`, move the necessary data to `flowScope` or another lifecycle-appropriate location.

### 6.3. flowScope — One Flow Session

`flowScope` lives for the entire lifecycle of a flow session, from when the flow starts until it ends. This is typically where multi-step wizard models/DTOs are kept.

```xml
<on-start>
    <evaluate expression="bookingService.createDraft(hotelId)"
              result="flowScope.booking" />
</on-start>

<view-state id="enterDetails" model="booking">
    <transition on="next" to="review" />
</view-state>
```

Each time a new `RequestContext` is created when the user resumes the flow, actions can still read `flowScope.booking` of the current execution. `flowScope` is not an application-wide session; two independent executions have separate flow-scope data.

With the default repository, objects in flow scope generally need to be serializable to support execution/session storage and scenarios like session replication. Store compact DTOs, IDs, and required data; avoid holding connections, streams, or massive object graphs.

### 6.4. conversationScope — Top-Level Flow and Subflows

`conversationScope` is created when the top-level flow starts, shared by the top-level flow and its subflows, and destroyed when the top-level flow ends.

Use it when parent and subflows need to share data within the same conversation, such as a booking draft enriched with guests by a subflow. Never use it as a global cache across all flows or users.

With the default implementation, conversation-scoped objects are held in the HTTP session and should be serializable to support session replication. Data in conversation scope can outlive a child flow session, so avoid storing sensitive or unnecessary data here.

### 6.5. flashScope — Short-Lived Data

`flashScope` is meant for short-lived data intended for the next view, such as a "Changes saved" notice. The reference guide describes flash scope as created when the flow starts, cleared after the view renders, and destroyed with the flow; the API also ties its lifetime to the next event. Because exact behavior depends on the render/event lifecycle, use flash scope for brief messages and test on your actual version/adapter.

Never use flash scope to hold multi-step forms or critical business state. If users need to see data across multiple screens, use `flowScope` or persist it via a service/database.

### 6.6. requestParameters Is Not a Writable Scope

`RequestContext.getRequestParameters()` is an immutable map of the request's input parameters. It lets you read values sent by the client, but it is not a scope for adding values. To create a temporary variable, write to `requestScope`; to keep data across the flow, write to `flowScope`.

### 6.7. Scope Selection Table

| How Long Must Data Live? | Appropriate Place | Example |
|---|---|---|
| One engine call | `requestScope` | Correlation tag, temporary timestamp. |
| Multiple requests while staying on one view-state | `viewScope` | Current results page, pagination state. |
| Entire flow session | `flowScope` | Booking draft, wizard form. |
| Top-level flow and subflows | `conversationScope` | Data shared between guest entry step and payment step. |
| Until the next render/event | `flashScope` | Short-lived success message. |
| Client-sent data, read-only | `requestParameters` | `sort`, `page`, or validated input parameters. |
| Across sessions or after flow completion | Database/cache/service | Saved profile, long-lived draft, audit record. |

## 7. Writing Actions That Use RequestContext

### 7.1. When Should a POJO Receive RequestContext?

Normally, business services should not depend on SWF. If an action only needs a booking ID, pass the booking ID to the service. If an action genuinely needs to interact with flow scopes, events, or messages, you can:

- Write a POJO action accepting `RequestContext` as a parameter.
- Implement the `Action` interface with `execute(RequestContext)`.
- Use `MultiAction` if the application needs a group of action methods following SWF conventions.

Example of an action recording a processing timestamp into request scope:

```java
package com.example.booking.flow;

import java.time.Instant;

import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class MarkFlowRequestAction implements Action {

    @Override
    public Event execute(RequestContext context) {
        context.getRequestScope().put("processedAt", Instant.now());

        String eventId = context.getCurrentEvent() == null
                ? "start-or-refresh"
                : context.getCurrentEvent().getId();

        context.getRequestScope().put("processedEvent", eventId);
        return new Event(this, "success");
    }
}
```

This action illustrates how to use the context. `processedAt` and `processedEvent` exist only during the current engine call. If a view-state renders in a later call, do not expect these two variables to still be present.

If events must be stored in long-term audit logs, call an audit service and write the required fields such as flow ID, state ID, event ID, authenticated user ID, and correlation ID. Never persist `RequestContext` or the entire request object to the database.

### 7.2. Reading Flow Scope and Message Context

An action can retrieve a model held in flow scope:

```java
public Event validateBooking(RequestContext context) {
    BookingDraft booking =
            (BookingDraft) context.getFlowScope().get("booking");

    if (booking == null) {
        context.getMessageContext().addMessage(
                new MessageBuilder()
                        .error()
                        .defaultText("Booking draft not found")
                        .build());
        return new Event(this, "missing");
    }

    return new Event(this, "success");
}
```

This example focuses on accessing scope/messages; a complete class must import `BookingDraft`, `MessageBuilder`, `Event`, and be registered as a bean/action per application configuration.

### 7.3. Keeping Services Independent of Web Flow

Avoid writing services like this:

```java
@Service
public class BookingService {
    public Booking confirmCurrentFlow() {
        RequestContext context =
                RequestContextHolder.getRequestContext();
        // Reading flowScope directly...
    }
}
```

This design couples the business service to Web Flow's thread and lifecycle. When calling the service from a scheduler, REST endpoint, or unit test, no `RequestContext` exists; the method will fail.

A cleaner design:

```java
@Service
public class BookingService {
    public Booking confirm(BookingDraft draft, UserId userId) {
        // Check permissions, transaction, idempotency, and persist business data.
        return ...;
    }
}
```

The flow action reads data from `RequestContext`, then invokes the service with explicit parameters. The service does not need to know `RequestContext` exists.

## 8. RequestContextHolder: Thread-Bound Utility and Its Limits

`RequestContextHolder` provides a static method to obtain the `RequestContext` currently bound to the current thread. It is a utility for integration artifacts that need the context without receiving it as a direct parameter.

```java
RequestContext context =
        RequestContextHolder.getRequestContext();
```

If the current thread has no bound context, the API may throw `IllegalStateException`. The context is not automatically inherited by child threads spawned from the current thread.

### 8.1. Anti-Pattern: Keeping Context in a Background Task

```java
public void submitAuditAsync() {
    RequestContext context = RequestContextHolder.getRequestContext();

    executor.execute(() -> {
        // Wrong: callback runs after the engine call ends.
        Object booking = context.getFlowScope().get("booking");
        auditService.write(booking);
    });
}
```

After the engine returns a response, the context may already be disposed. The child thread also lacks the request thread's thread-bound context. Reading the context inside the callback uses an object outside its valid lifecycle.

### 8.2. Correct Pattern: Passing Required Data

```java
public void submitAuditAsync(RequestContext context) {
    BookingDraft booking =
            (BookingDraft) context.getFlowScope().get("booking");

    AuditCommand command = new AuditCommand(
            booking.getId(),
            context.getCurrentState() == null
                    ? null : context.getCurrentState().getId());

    executor.execute(() -> auditService.write(command));
}
```

The example extracts the needed values while the context is still valid, builds an independent command DTO, and passes that DTO to the background task. In a real system, the command should carry the authenticated user identifier/correlation ID if auditing requires it; avoid passing the whole model unnecessarily.

### 8.3. Do Not Use ThreadLocal to Propagate Context Across the System

Do not create your own `ThreadLocal<RequestContext>` or enable thread-local copying on executors to prolong the context's life. Doing so risks cross-request data leaks, memory leaks in thread pools, and race conditions once the execution changes. The context belongs to an engine call; data that must live longer belongs in an appropriate scope or in the persistence layer.

## 9. Implicit Variables Related to RequestContext

In flow expressions, SWF provides several implicit variables:

| EL Variable | Meaning | API Link |
|---|---|---|
| `flowRequestContext` | Current `RequestContext` | `RequestContext` |
| `flowExecutionContext` | Flow execution info | `FlowExecutionContext` |
| `externalContext` | External client environment | `ExternalContext` |
| `currentEvent` | Current event | `getCurrentEvent()` |
| `flowExecutionUrl` | Execution continuation URL | `getFlowExecutionUrl()` |
| `requestParameters` | Immutable input parameters | `getRequestParameters()` |
| `messageContext` | Messages for the flow processing pass | `getMessageContext()` |
| `flowScope`, `viewScope`, `requestScope`, `flashScope`, `conversationScope` | Lifecycle-scoped data maps | Corresponding accessors |

Example passing `RequestContext` into a POJO action:

```xml
<evaluate expression="bookingAction.audit(flowRequestContext)" />
```

Java method:

```java
public String audit(RequestContext context) {
    String state = context.getCurrentState() == null
            ? "starting"
            : context.getCurrentState().getId();

    return "state=" + state;
}
```

Use `flowRequestContext` when an action truly needs the context API. For expressions needing only a value such as `booking.id`, read the variable/model directly; do not pass the context throughout the service layer unnecessarily.

## 10. Timing of Context Within Lifecycle Actions

A single `RequestContext` is used throughout one call, yet data inside it changes across processing phases. Common action hooks:

| Hook | When Does It Run? | What Might Not Exist Yet |
|---|---|---|
| `on-start` | When the flow starts | View-state has not been entered; no current view yet. |
| `on-entry` | When entering a state | Certain view data exists only after the view is prepared. |
| `on-render` | Before view rendering, including refresh/partial render per view mechanism | Do not assume a new event exists on every render. |
| Transition action | While processing an event and transition | Event/transition depends on the request being dispatched. |
| `on-exit` | When a state is about to exit | View scope is about to end; do not treat it as long-lived data. |
| `on-end` | When the flow ends | Execution may no longer be active after ending. |

Example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="review">

    <on-start>
        <evaluate expression="bookingService.createDraft()"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="review" view="booking/review">
        <on-entry>
            <set name="viewScope.enteredAt" value="timeService.now()" />
        </on-entry>

        <on-render>
            <evaluate expression="bookingService.loadSummary(booking)"
                      result="viewScope.summary" />
        </on-render>

        <transition on="confirm" to="completed">
            <evaluate expression="bookingService.confirm(booking)" />
        </transition>

        <on-exit>
            <evaluate expression="auditService.recordLeavingReview(booking.id)" />
        </on-exit>
    </view-state>

    <end-state id="completed" />
</flow>
```

The example demonstrates:
- `flowScope.booking` is created when the flow starts and can be used across multiple states.
- `viewScope.enteredAt` belongs to the `review` view-state.
- `viewScope.summary` is computed before rendering the view; `on-render` may run again when the view refreshes.
- The `confirm` transition uses the context of the call that fired the event.
- `on-exit` runs when leaving the state; avoid placing non-idempotent side effects in hooks that could be re-invoked due to request/flow design.

These hooks do not create nested `RequestContext`s for each action. They share the context of the active engine call.

## 11. Testing RequestContext Lifecycles

### 11.1. Unit Testing Actions Independently

When unit testing an action, you can use `MockRequestContext` from Spring Web Flow's test support. Populate flow scope/request scope, invoke the action, and assert the results.

Pseudocode:

```java
@Test
void actionWritesOnlyToCurrentRequestScope() {
    MockRequestContext context = new MockRequestContext();

    Event result = new MarkFlowRequestAction().execute(context);

    assertEquals("success", result.getId());
    assertNotNull(context.getRequestScope().get("processedAt"));
    assertNotNull(context.getRequestScope().get("processedEvent"));
}
```

This illustrates the test support API; exact imports and constructors must match the SWF version your project uses. Testing an action in isolation only verifies context-handling logic, not that the production repository/adapter builds contexts properly.

### 11.2. Testing Flow Execution Across Multiple Calls

An integration test should verify:

1. Launch the flow; verify `on-start` writes data to `flowScope`.
2. Within the same start call, an action writes `requestScope.traceValue`; a subsequent action can read it.
3. Complete the start call and receive the response.
4. Send the `next` event to resume execution; verify `flowScope` retains the created data.
5. Verify `requestScope.traceValue` from the start call is not treated as guaranteed data on resume.
6. If the flow stays in the same `view-state`, verify `viewScope` persists across requests for that view.
7. Leave the `view-state`; verify view scope is no longer valid in the next state.
8. Trigger refresh; verify a new processing pass is created without assuming a new event exists.

Do not assert object identity between two `RequestContext` instances via a static variable. Instead, verify scope behavior and lifecycles through flow tests.

### 11.3. Test Matrix

| ID | Scenario | Expected Verification |
|---|---|---|
| RC01 | Launch flow | Context is used during start and not stored as execution data. |
| RC02 | Two actions in the same call | Same `requestScope` can be read/written within that call. |
| RC03 | Resume with new event | New context created; flow scope retains data. |
| RC04 | Resume after leaving view-state | Old view scope is no longer a valid storage location. |
| RC05 | Refresh view | New context for refresh; no default current event assumed. |
| RC06 | `getRequestParameters()` | Readable; map cannot be modified. |
| RC07 | Not in view-state | `inViewState()` is false; do not access view scope as if in a view. |
| RC08 | No event | `getCurrentEvent()` can be null and code handles it safely. |
| RC09 | Call `RequestContextHolder` outside flow | No context bound; exception handled properly. |
| RC10 | Call from child/background thread | Do not expect context to be inherited. |
| RC11 | Subflow within conversation | Conversation scope shared per config; request scope still belongs to current call. |
| RC12 | Session replication | Scope data must be serializable per repository/session strategy in use. |

### 11.4. Tests You Should Not Write

- Do not stash a fake `RequestContext` in a static field to reuse across tests.
- Do not test `requestScope` via the HTTP session because they have different lifecycles.
- Do not test only a controller and conclude `RequestContext` works; the controller might not even dispatch into the flow engine.
- Do not run async actions against a retained `RequestContext`.
- Do not rely on a fixed `currentEvent` value across start, resume, and refresh.

## 12. Common Errors and How to Diagnose Them

| Symptom | Common Cause | How to Check |
|---|---|---|
| `RequestContextHolder.getRequestContext()` throws `IllegalStateException` | Code runs outside a flow engine call or on another thread | Inspect call stack, thread, and adapter lifecycle. |
| `requestScope` vanishes after user clicks Next | Data lived only during the previous call | Move data that must persist to `flowScope` or an appropriate scope. |
| `viewScope` inaccessible in `action-state` | Execution is not in a `view-state` | Check current state and `inViewState()` before use. |
| `getCurrentEvent()` returns null | Start/refresh or no event fired yet | Handle null; never assume an event always exists. |
| `getCurrentView()` returns null | Flow is not in a `view-state` | Check current state and action type. |
| Modifying `getRequestParameters()` fails | Parameter map is immutable | Use request scope or another scope to write new variables. |
| Variable in `flowScope` missing on next request | Flow ended, different execution, or value not assigned to right scope | Check execution key, inputs, states, and result assignments. |
| Data leaks between users | Object stored in singleton/static/shared cache | Move data to per-execution/user scope or keyed service. |
| Background job fails reading context | Context expired or not bound on background thread | Pass only needed DTO/ID to the job. |
| `on-render` triggers duplicate transactions | Render hook can run multiple times | Move side effects to idempotent transitions/actions. |
| Session replication fails | Object in scope is non-serializable or graph is too large | Check classes in flow/view/conversation scope and session strategy. |
| Tests pass but production lacks context | Tests call actions directly, bypassing `FlowExecutor` | Add integration tests that launch/resume real flows. |

When troubleshooting, collect flow ID, state ID, event, operation type (`start`, `signalEvent`, `refresh`), thread name, and root cause. Avoid logging entire scopes, session cookies, execution keys, tokens, or user data.

## 13. Design Principles When Working with RequestContext

1. **Use only while the flow engine is processing.** After the method/action returns, never keep the context for callbacks or later requests.
2. **Accept context as a parameter when possible.** `Action.execute(RequestContext)` or a POJO action receiving context makes dependencies clearer than a service pulling from a static holder.
3. **Keep business services independent.** Services take DTOs, IDs, and authenticated user identities; do not depend on `RequestContextHolder`.
4. **Pick scopes by true lifecycle.** Single call uses `requestScope`; single view-state uses `viewScope`; single flow uses `flowScope`; top-level flow and subflows use `conversationScope`.
5. **Client data is untrusted.** `getRequestParameters()` is an input source, not proof of authorization.
6. **Keep scopes lightweight and serializable when needed.** Default repositories/sessions may store executions; never hold open resources or huge object graphs.
7. **Do not use `RequestContext` as an audit record.** Extract needed event/state/identity fields and write via a service.
8. **Check for null and active status.** Events, views, transitions, or states may not exist at certain stages.
9. **Avoid Servlet coupling when unnecessary.** Use `ExternalContext`; access native request/response only for platform-specific features.
10. **Test all three operations.** `start`, `signalEvent`, and `refresh` have distinct contexts and conditions.

## 14. Practice Exercise

### Scenario

A `checkout` flow has three steps: `enterAddress`, `chooseDelivery`, and `reviewOrder`. The flow creates an `OrderDraft` in `on-start`, displays a list of delivery methods in `viewScope`, saves the user's choice in `flowScope`, and then calls a `payment` subflow.

### Requirements

1. Write an action implementing `Action` that receives `RequestContext`.
2. On start, store `startedAt` in `requestScope` and `OrderDraft` in `flowScope`.
3. In `chooseDelivery`, load the list of delivery methods into `viewScope`.
4. Send the `next` event and verify the new call's context can read `flowScope.orderDraft`.
5. Leave `chooseDelivery` and verify `viewScope.deliveryOptions` is no longer valid data in `reviewOrder`.
6. Inside the `payment` subflow, read needed data via input mapping or intentional conversation scope; explain when to choose each approach.
7. Create an action using `getCurrentEvent()` and handle the null-event case.
8. Write a test calling `RequestContextHolder` outside a flow execution and verify the application does not depend on it inside services.
9. Run a background task; pass only the `OrderDraft` ID and correlation ID, not `RequestContext`.
10. Document the difference between an HTTP POST, a `signalEvent` call, and a `RequestContext`.

### Self-Assessment Questions

- Why is `RequestContext` not an `HttpServletRequest`?
- How many `RequestContext` instances can a flow execution have over its lifetime?
- How do `start`, `signalEvent`, and `refresh` differ?
- Why is `requestScope` unsuitable for holding a wizard's model?
- Under what conditions does `viewScope` survive across multiple engine calls?
- When should you use `flowScope` vs. `conversationScope`?
- Can `getRequestParameters()` be modified? If you need to store temporary data, where do you write it?
- Is `RequestContextHolder` inherited by child threads?
- Why should business services not fetch context themselves from a static holder?
- When can `getCurrentEvent()` and `getCurrentView()` be null?

An acceptable solution must demonstrate **a fresh context per engine call**, **scopes surviving for their exact lifecycles**, and **the flow execution preserving required data across resumes**.

## 15. Key Takeaways and References

`RequestContext` is the internal context of **a single call into the Spring Web Flow engine to manipulate one flow execution**. It is created for operations such as start, signal event, or refresh, passed through state/action/transition processing, and goes out of scope when the engine returns. Although its name includes "request," it is not synonymous with an HTTP request, a flow execution, or an HTTP session.

When data must span multiple calls, pick the scope matching its lifecycle: `requestScope` for the current call, `viewScope` for a view-state, `flowScope` for a flow session, `conversationScope` for a top-level flow and its subflows, and `flashScope` for short-lived notices. `ExternalContext` represents the external environment; `FlowExecutionContext` describes the execution; `RequestContextHolder` only provides the context bound to the currently processing thread. Never retain `RequestContext` across requests or threads. Pass only needed IDs/DTOs and keep business services independent of Web Flow.

### References

1. [Spring Web Flow 3.0.0 Reference Guide — Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html) — lifecycles of flow, view, request, flash, and conversation scopes.
2. [Spring Web Flow 3.0.0 Reference Guide — Special EL Variables](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html) — `flowRequestContext`, `flowExecutionContext`, `externalContext`, `currentEvent`, and `requestParameters`.
3. [Spring Web Flow 4.0.1 API — RequestContext](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/RequestContext.html) — single-call definition, accessors, and lifecycle of `RequestContext`.
4. [Spring Web Flow 3.0.1 API — RequestContextHolder](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/RequestContextHolder.html) — thread-bound context access.
5. [Spring Web Flow 3.0.1 API — FlowExecutionContext](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionContext.html) — flow execution details.
6. [Spring Web Flow 3.0.1 API — ExternalContext](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/context/ExternalContext.html) — facade for the external environment.
7. [Spring Web Flow 3.0.0 Reference Guide — Actions](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html) — action hooks, `RequestContext` in POJO actions, and custom `Action`s.
8. [Spring Web Flow 3.0.0 Reference Guide — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html) — testing flow launches and event signaling.
