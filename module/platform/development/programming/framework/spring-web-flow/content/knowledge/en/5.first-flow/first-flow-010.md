# Launching, Resuming, and Observing the Execution Key

In the **First Flow** chapter, we follow a flow from the moment the browser first opens the URL until the user submits an event to advance to the next state. This is a foundational step when working with **SPRING_WEB_FLOW**: Spring Web Flow models multi-step web journeys using states, events, transitions, and subflows, keeping navigation state managed inside the flow rather than scattered across controllers.

This lesson explains how Spring MVC locates a flow, how a flow execution is created and restored across requests, what the execution key means, and how to observe these changes while running the application.

## 1. Distinguishing flow ID, flow execution, and execution key

These three concepts are related yet represent three distinct things:

| Concept | Meaning | Example |
|---|---|---|
| Flow ID | Identifier of a flow definition registered in the flow registry | `greeting` |
| Flow execution | One specific run of a flow for a user journey | A user moving from the welcome screen to the confirmation screen |
| Execution key | Key issued by Spring Web Flow to look up the flow execution when the next request arrives | `e1s1` |

The Flow ID answers **which kind of workflow is running?** The execution answers **which specific run is this?** The execution key lets the framework locate that run again on the next request.

A flow can be launched concurrently by many users. Each launch creates its own execution, even though all share the same Flow ID. Therefore, never substitute the Flow ID for an execution key, and never store a single execution key shared across all users.

The execution key is an identifier managed by the framework. Treat it as an opaque reference token: the application forwards the value produced by the framework and does not parse its internal structure. Examples like `e1s1` merely illustrate the shape of a key; actual tokens depend on the repository and snapshot policy. Nor does the execution key replace authentication, authorization, or data access checks.

## 2. How does Spring MVC find and launch a flow?

In a Spring MVC application integrated with Spring Web Flow, requests pass through these primary components:

- **Flow registry** stores flow definitions and maps them to Flow IDs.
- **Flow executor** coordinates launching or resuming a flow execution.
- **FlowHandlerMapping** identifies which flow a URL belongs to.
- **FlowHandlerAdapter** dispatches the mapped request to the flow executor.

A typical XML configuration can register the flow and executor as follows:

~~~xml
<webflow:flow-registry id="flowRegistry" base-path="/WEB-INF/flows">
    <webflow:flow-location
        path="/greeting/greeting-flow.xml"
        id="greeting" />
</webflow:flow-registry>

<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry" />
~~~

For requests to be handled by Spring Web Flow, the application must also register the MVC mapping and adapter beans:

~~~xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
~~~

These beans collaborate with `DispatcherServlet`. `FlowHandlerMapping` determines which flow handles the request; `FlowHandlerAdapter` receives the request and invokes the flow executor. Actual configuration must align with your Spring Web Flow version, Spring MVC version, view resolver, and application resource layout.

In the example, the registered Flow ID is `greeting`. The application can map a URL such as `/greeting` to this flow. When a user visits that URL for the first time without sending an execution key, the framework interprets it as a request to start a new execution.

## 3. Creating a first flow to observe the lifecycle

We use a short flow with two view-states and one end-state:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="welcome">

    <view-state id="welcome" view="welcome">
        <transition on="continue" to="details" />
    </view-state>

    <view-state id="details" view="details">
        <transition on="finish" to="completed" />
    </view-state>

    <end-state id="completed" view="completed" />
</flow>
~~~

Meaning of each state:

- `welcome` renders the first screen. When event `continue` is received, the flow moves to `details`.
- `details` renders the next screen. When event `finish` is received, the flow moves to `completed`.
- `completed` terminates the flow execution and displays the final outcome.

Values in the `view` attribute are logical view names resolved by Spring MVC according to the view resolver configuration. The corresponding view files must exist in the application.

In the `welcome` view, a button sending an event can be written as:

~~~html
<form method="post">
    <button type="submit" name="_eventId_continue">
        Continue
    </button>
</form>
~~~

The naming convention `_eventId_continue` emits an event with ID `continue`. Spring Web Flow uses this event to match a transition with `on="continue"` in the current state.

The form must submit to the current flow execution URL so the framework recognizes the right execution. When using views and URLs managed by Spring Web Flow, the framework can inject execution info into the URL or rendered form data. If constructing form actions or URLs manually, preserve the execution key according to the flow's URL mechanism.

## 4. Launching a new execution

Suppose the application runs under context path `/app` and the flow is mapped at `/greeting`. The user opens:

~~~http
GET /app/greeting HTTP/1.1
Host: localhost:8080
~~~

The request has no execution key yet. Processing proceeds as follows:

1. `DispatcherServlet` receives the request.
2. `FlowHandlerMapping` recognizes the URL and looks up Flow ID `greeting` in the flow registry.
3. `FlowHandlerAdapter` forwards the request to the flow executor.
4. The flow executor launches the flow definition and creates a new flow execution.
5. The flow starts at state `welcome`.
6. The flow execution repository manages storing and retrieving the execution.
7. The view for state `welcome` is rendered and returned to the browser.

After launching, Spring Web Flow issues an execution key and includes it in the flow continuation URL. An illustrative URL might look like:

~~~text
/app/greeting?execution=e1s1
~~~

The default parameter name typically used to pass the execution key is `execution`. The actual key is generated by the framework; never hardcode it to `e1s1`, increment numbers manually, or infer keys from the Flow ID.

Key takeaway: the initial request identifies which flow to launch, while the execution key is assigned to that newly created run so subsequent requests can resume the right journey.

## 5. Sending events to resume an execution

When the user clicks Continue on the `welcome` view, the browser sends the next request. That request must carry both the active run's execution key and the event to process.

Illustrative example:

~~~http
POST /app/greeting?execution=e1s1 HTTP/1.1
Host: localhost:8080
Content-Type: application/x-www-form-urlencoded

_eventId_continue=
~~~

This request carries two distinct pieces of information:

- `execution=e1s1` identifies which flow execution to resume.
- `_eventId_continue` indicates the user emitted the `continue` event.

The framework uses the execution key to locate the execution in the repository, restores its state, and handles the event in the current state. The transition with `on="continue"` is selected, moving the flow from `welcome` to `details`. The new state's view is rendered and returned to the browser.

When the user sends event `finish` from `details`, the flow transitions to end-state `completed`. The execution ends as defined by the flow. To start a new journey, the user visits the flow launch URL without carrying the finished execution's key.

### Request lifecycle diagram

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant M as Spring MVC
    participant A as FlowHandlerAdapter
    participant E as Flow Executor
    participant R as Flow Execution Repository

    B->>M: GET /greeting (no execution key)
    M->>A: Map request to greeting flow
    A->>E: Launch flow
    E->>R: Create and store execution
    R-->>E: Execution key
    E-->>A: Render welcome state
    A-->>B: Welcome view + continuation URL

    B->>M: POST execution key + continue event
    M->>A: Map request to greeting flow
    A->>E: Resume execution by key
    E->>R: Find and restore execution
    R-->>E: Execution state
    E->>E: Process event and transition
    E->>R: Store next state
    R-->>E: Continuation key
    E-->>A: Render details state
    A-->>B: Details view + continuation URL
~~~

The diagram focuses on each component's role. Snapshot storage details, state restoration, and key generation vary depending on repository configuration.

## 6. Where is the execution key managed?

The flow execution repository is the component responsible for storing and retrieving flow executions by execution key. When the next request arrives, the flow executor uses the key to ask the repository to restore the matching execution.

In typical configurations, execution state is managed server-side and the browser only sends the reference key. The repository may manage snapshots to support restoring state at different points in the flow. Exact organization depends on repository type and application configuration.

Several important points:

- Every flow launch creates an independent execution. Two tabs opening the same flow can represent two distinct executions.
- The execution key is managed by the framework. Never store it in a static field or singleton shared across all users.
- Never assume keys follow a fixed format or increment according to an application-defined rule.
- Never use the execution key to decide whether a user is authorized to view or modify business data. Authentication and authorization checks must still occur at the appropriate layer.
- When a session or execution expires, an old key may no longer restore the execution. The application needs a clear way to notify the user and guide them to restart the process.

The execution key links otherwise independent HTTP requests into a stateful journey. It does not turn HTTP into a persistent connection; each request is still sent individually and associated with its execution by the framework via the key.

## 7. Observing the execution key while running

You can observe the flow lifecycle using browser Network tools and application logs.

### Observing in the Network tab

Follow these steps:

1. Open browser DevTools and select the Network tab.
2. Clear old requests for easier tracking.
3. Visit the flow launch URL, such as `/app/greeting`.
4. Inspect the GET request and confirm the initial URL lacks an `execution` parameter.
5. Inspect the response and the form action URL in the rendered view. Locate the execution key issued by the framework.
6. Click Continue and inspect the corresponding POST request.
7. Confirm the request carries the active flow's execution key and `_eventId_continue`.
8. Inspect the next response to confirm the `details` view is rendered.

Request names, parameter placement, and form rendering vary by view technology and URL configuration. What to verify is that continuation requests carry the right execution key and an event matching a transition on the current state.

### Observing via logs

In development, enable DEBUG logging for Spring Web Flow packages:

~~~xml
<logger name="org.springframework.webflow" level="DEBUG" />
<logger name="org.springframework.webflow.mvc.servlet" level="DEBUG" />
~~~

Logger configuration syntax depends on your logging framework, such as Logback or Log4j. Logs trace incoming requests, selected flows, activated states, and executed transitions.

When deeper tracing is needed, attach a `FlowExecutionListener` to the flow executor to observe execution lifecycle milestones such as session start, event signaling, state entry, transitions, and session end. Listeners work well for recording selective operational telemetry such as Flow ID, state ID, event ID, and processing duration.

Never log sensitive form data or personal information solely to trace a flow. If request correlation is needed, use correlation IDs compliant with your application's logging policy and treat execution keys as framework-managed identifiers.

## 8. Handling common situations

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Visiting URL reports flow not found | Flow not registered or URL not mapped to Flow ID | Check flow registry, `FlowHandlerMapping`, and request path |
| First screen renders, but clicking Continue fails | Form lost the execution key or did not send an event | Check POST request in Network tab, form URL, and `_eventId_continue` field name |
| Request carries key, but execution not found | Invalid key, finished execution, or session/repository lost data | Check session, repository, and when the key was issued |
| Event sent, but state does not change | Event ID does not match transitions in the current state | Compare `_eventId_...` against `on` attributes in the flow definition |
| Two tabs corrupt each other's journey | Application stored an execution key in shared state | Let the framework manage keys per request and per execution |
| User returns to an expired flow | Execution or session timed out | Show an appropriate message and provide a link to launch a new flow |

When troubleshooting, inspect in order: URL and Flow ID, execution key, event ID, current state, and only then repository and session. This order pinpoints whether the failure is in routing, execution resumption, or transition handling.

## 9. Practice: tracing a flow across two requests

Using the `greeting` flow above, complete this exercise:

1. Launch the flow by opening the URL without an execution key.
2. Note the Flow ID, initial state, and execution key that appears after the flow starts.
3. Submit event `continue` from the `welcome` view.
4. In the Network tab, verify the continuation request carries the right execution key and event ID.
5. Verify the flow transitions to state `details`.
6. Submit event `finish` and confirm the flow terminates.
7. Reopen the flow launch URL to create a fresh execution.
8. Open the flow in two tabs and observe two independent runs.

After finishing, answer these questions for yourself:

- Does the Flow ID change when the same flow is launched in two tabs?
- What does the execution key let the framework identify on the next request?
- Why cannot an event ID and an execution key substitute for each other?
- When an execution expires, what must the user do to continue using the feature?

## 10. Takeaways

A request without an execution key typically marks the start of a new flow execution. Spring Web Flow uses the flow registry to find the flow definition, the flow executor to coordinate execution, and the execution repository to manage run state. After launching, the framework issues an execution key so the next request can restore the exact execution. The event sent with the request determines which transition runs in the current state.

Once you understand this lifecycle, you can extend flows with form binding, validation, scopes, subflows, and error handling while preserving a clear multi-step navigation model aligned with the goals of the `SPRING_WEB_FLOW` module.
