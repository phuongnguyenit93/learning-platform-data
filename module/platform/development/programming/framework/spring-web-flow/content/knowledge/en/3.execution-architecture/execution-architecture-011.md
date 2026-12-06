# Request Journey from DispatcherServlet to Flow and View

In the **Execution Architecture** chapter, this lesson traces an HTTP request when an application uses Spring Web Flow. In the **SPRING_WEB_FLOW** module, we model multi-step web journeys using states, events, transitions, and subflows; form binding, validation, and scopes preserve data across the proper lifecycle, while Spring MVC receives requests and connects flows to the UI.

The key point to grasp is that Spring Web Flow runs inside Spring MVC's dispatch mechanism. **DispatcherServlet** remains the entry point of the web application. Two components—**FlowHandlerMapping** and **FlowHandlerAdapter**—enable Spring MVC to route a URL to a flow and hand that request off to the flow executor.

## The Big Picture

~~~mermaid
flowchart TD
    A["Browser sends HTTP request"] --> B["Servlet container"]
    B --> C["DispatcherServlet"]
    C --> D{"HandlerMapping"}
    D -->|"URL belongs to flow"| E["FlowHandlerMapping"]
    D -->|"URL belongs to controller"| M["RequestMappingHandlerMapping"]
    E --> F["FlowHandler"]
    F --> G["FlowHandlerAdapter"]
    G --> H["FlowExecutor"]
    H --> I["FlowDefinitionRegistry"]
    H --> J["FlowExecutionRepository"]
    I --> K["FlowDefinition"]
    J --> L["FlowExecution"]
    K --> L
    L --> N["State / Event / Transition / Action"]
    N --> O{"Processing result"}
    O -->|"At view-state"| P["MVC ViewFactory / ViewResolver"]
    P --> Q["View renders response"]
    O -->|"Flow ended"| R["Flow outcome / redirect"]
    M --> S["Controller + HandlerAdapter"]
    S --> T["MVC View"]
    Q --> U["HTTP response"]
    R --> U
    T --> U
~~~

The diagram shows that a flow is a type of handler integrated into Spring MVC's pipeline. **DispatcherServlet** selects a handler based on **HandlerMapping**s; it does not parse states or transitions itself. When the handler is a flow, **FlowHandlerAdapter** calls **FlowExecutor** to run the appropriate execution session.

## Participating Components

| Component | Responsibility in the Request Path |
|---|---|
| Servlet container | Accepts HTTP connections and forwards requests to the mapped servlet, usually **DispatcherServlet**. |
| **DispatcherServlet** | Coordinates requests in Spring MVC: finds the handler, picks the adapter, and sends the response. |
| **FlowHandlerMapping** | Recognizes URLs belonging to a registered flow and supplies the corresponding **FlowHandler**. |
| **FlowHandler** | Web-level bridge for a flow; can customize how flow ID and inputs are determined and how end outcomes are handled. |
| **FlowHandlerAdapter** | Adapter allowing **DispatcherServlet** to invoke flow handlers; converts request/response into an execution context and calls **FlowExecutor**. |
| **FlowDefinitionRegistry** | Looks up flow definitions by flow ID, usually loaded from flow definition files. |
| **FlowExecutor** | Execution gateway used to launch a new flow or resume an existing flow. |
| **FlowExecutionRepository** | Saves and retrieves execution state across requests via the execution key. |
| **FlowExecution** | One specific run of a flow: current state, data in scopes, and needed transition history. |
| MVC view infrastructure | Creates and renders views when a flow pauses at a **view-state**, via the configured view factory and view resolution mechanism. |

Distinguish three concepts that are easily conflated:

- **Flow definition** is the blueprint: states, transitions, actions, and subflows.
- **Flow execution** is one user's concrete journey walking through that blueprint.
- **Flow ID** identifies the blueprint; **execution key** identifies the execution run to resume.

One flow can be launched by many users. Each launch creates its own flow execution, so journey data is never shared merely because runs share the same flow ID.

## Step-by-Step Request Journey

### 1. Servlet Container Forwards Request to DispatcherServlet

The browser sends a request to an application URL, such as **/checkout**. Based on servlet mappings, the servlet container forwards the request to **DispatcherServlet**. Whether the servlet is mapped to **/**, **\*.do**, or another pattern depends on application configuration; what matters is that the URL reaches the **DispatcherServlet** hosting the Spring MVC and Web Flow configuration.

At this point, the request is still an ordinary HTTP request. No flow state has run yet.

### 2. DispatcherServlet Finds the Appropriate Handler

**DispatcherServlet** queries **HandlerMapping**s in configured order. For a flow URL, **FlowHandlerMapping** matches the path against the flow registry and returns a **FlowHandler**. For a controller URL, a mapping such as **RequestMappingHandlerMapping** may return a controller method.

Therefore, handler mapping order and URL conventions must be clearly configured. If a controller URL and a flow URL overlap, the mapping evaluated first may claim the request and send it down the wrong branch.

### 3. FlowHandlerAdapter Accepts the Handler and Calls FlowExecutor

Once a handler is found, **DispatcherServlet** looks up a **HandlerAdapter** supporting that handler. **FlowHandlerAdapter** supports **FlowHandler**. The adapter constructs the external flow context from the request/response, extracts needed routing details, and calls **FlowExecutor**.

**FlowHandler** is the extension point at the HTTP boundary. In typical cases, the default handler can derive the flow ID from the URL. When custom rules are required, you can implement a handler to customize inputs on flow launch or handle outcomes when the flow ends.

### 4. FlowExecutor Launches or Resumes a Flow

This is the most critical branch in the request lifecycle:

| Request Type | Typical Condition | Action |
|---|---|---|
| Launch | URL identifies a flow ID with no execution key | **FlowExecutor** looks up the definition in the registry, creates a new **FlowExecution**, and puts the flow into its start state. |
| Resume | Request carries an execution key previously issued by the flow | **FlowExecutor** asks the repository to restore the matching execution and then processes the new event/input. |

The execution key is usually embedded in the flow continuation URL, for example via the URL supplied to the view by Web Flow. Never construct keys manually: use the execution URL provided by the framework to preserve accurate routing and lifecycle metadata.

**FlowExecutionRepository** lets Web Flow locate the journey across multiple requests. Depending on configuration, the repository can store snapshots in memory or use a storage mechanism tailored to the deployment environment. Thus, the execution key should not be treated as the entire flow data; it is the key used to look up the execution according to the repository mechanism.

### 5. FlowExecution Processes States, Events, and Transitions

Once the flow starts or resumes, the engine identifies the current state and handles the request within that context. An event matching a transition can cause the flow to:

- run an action or expression;
- transition to another **view-state**;
- enter a subflow and wait for its return result;
- move to an **end-state** to finish the journey.

For example, a user on an input state may send the **continue** event. The matching transition runs validation and moves to the review state only when the data is valid. If validation produces errors, the flow can keep the user on the current view to fix the data.

### 6. View-state Connects the Flow to the UI

When a flow enters a **view-state**, Web Flow prepares the model from data stored in the appropriate scopes and asks Spring MVC's view machinery to construct the UI. The view name in the flow is resolved via the configured view factory / **ViewResolver**; the view then renders HTML or the corresponding response content.

The view can be JSP, Thymeleaf, or another view technology if the application configures compatible adapters and resolvers. The view does not decide flow transitions. It displays data and sends events defined by the flow.

### 7. Response Returns to the Browser

If the flow is paused at a **view-state**, the response includes the UI and the execution URL so the next request can continue the right execution. When the user submits the form, the browser sends the data back along with the event. The cycle from step 2 to step 7 repeats until the flow ends.

If the flow reaches an **end-state**, **FlowHandler** can process the outcome and redirect to a target URL. Once the flow ends, that execution is no longer a journey waiting for the next event.

## Configuration Connecting Spring MVC and Spring Web Flow

In XML configuration, the registry registers flow definitions; the executor uses the registry; the mapping and adapter plug flows into **DispatcherServlet**'s pipeline. Skeleton configuration example:

~~~xml
<webflow:flow-registry id="flowRegistry" base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern value="/**/*-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="order" value="0" />
    <property name="flowRegistry" ref="flowRegistry" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
~~~

This is the core wiring; a real application also needs view factory, view resolver, message source, validator, and service configurations called by the flow. The **order** value must be chosen relative to other mappings in the application so flow URLs are matched properly. Namespace names and schemas must match the Spring Web Flow version used by the project.

An abbreviated flow definition illustrating how states and events are processed:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="checkout" class="com.example.CheckoutForm" />

    <view-state id="details"
                view="checkout/details"
                model="checkout">
        <transition on="continue" to="review">
            <evaluate expression="checkoutValidator.validate(checkout, messageContext)" />
        </transition>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="details" />
        <transition on="confirm" to="complete" />
    </view-state>

    <end-state id="complete" />
</flow>
~~~

In this example, **checkout** is the model for the details input view. When the user fires the **continue** event, the transition invokes the validator. When the data is valid, the flow goes to **review**; the **back** event returns to the input screen, while **confirm** ends the flow. Validator details and error display must be configured per the application.

A JSP form can submit an event to the current execution URL like this:

~~~jsp
<form:form modelAttribute="checkout"
           action="$FLOW_EXECUTION_URL"
           method="post">
    <form:label path="email">Email</form:label>
    <form:input path="email" />
    <button type="submit" name="_eventId_continue">Continue</button>
</form:form>
~~~

In the JSP example, replace **$FLOW_EXECUTION_URL** with your application's JSP/EL expression for the current execution URL, usually **\${flowExecutionUrl}**. This URL carries the information needed to resume the right flow execution. The button name **_eventId_continue** fires the **continue** event, matching **on="continue"** in the flow definition. Form binding maps submitted data onto the model; validation determines whether the flow can advance or must re-render the view with error messages.

## Where Does Data Live During the Journey?

Scope selection directly affects what data flows and views can read at each stage:

| Scope | High-Level Lifecycle | Usage Example |
|---|---|---|
| **requestScope** | Current single request | Temporary values needed only while processing the request. |
| **viewScope** | One stay inside a `view-state` | Auxiliary data specific to the current screen. |
| **flowScope** | From flow start until flow completion | Checkout form data needed across multiple states. |
| **conversationScope** | Conversation lifecycle of the root flow and subflows | Data shared between parent flow and subflows. |

Do not equate **conversationScope** with the entire HTTP session. Scopes describe data lifetimes in Web Flow's model; how executions are stored across requests depends on the repository and deployment configuration. Put only necessary data into longer-lived scopes, and especially avoid storing large objects or sensitive data that the flow no longer needs.

## Tracing Errors by Stage

When a journey does not behave as expected, identify which layer produced the error before editing the flow:

| Symptom | Stage to Check | Common Causes |
|---|---|---|
| URL returns 404 or hits the wrong controller | Servlet mapping and **HandlerMapping** | **DispatcherServlet** does not receive the URL, wrong mapping order, or flow pattern mismatch. |
| Flow not found | **FlowHandlerMapping** and **FlowDefinitionRegistry** | Flow ID does not match registry, flow file unregistered, or wrong base path. |
| Cannot resume execution | **FlowHandlerAdapter**, execution key, and repository | Execution URL lost/altered, expired key, or repository cannot find execution. |
| Event does not change state | Flow definition and request form | Event name mismatches transition, current state lacks transition, or form posts to wrong URL. |
| View does not render | View factory and **ViewResolver** | View name cannot be resolved, missing template/JSP, or misconfigured resolver. |
| Data lost between screens | Model binding and scopes | Object placed in too short a scope, mismatched field names, or data never saved to the needed scope. |

Validation errors are usually business outcomes handled right inside the flow: keep the user on the `view-state`, add messages to the message context, and re-render the screen. Mapping configuration errors, registry errors, or execution key errors must be fixed in the web integration or repository layer; adding transitions to the flow will not solve them.

## How to Verify the Path

You can verify a multi-step flow with a short scenario:

1. Send a request to the flow launch URL and confirm **FlowHandlerMapping** selects the right flow ID.
2. Confirm **FlowExecutor** creates an execution and the flow reaches the first `view-state`.
3. Verify the response contains the form, model data, and a valid execution URL.
4. Submit the form with a valid event; confirm the next request resumes the existing execution and moves to the expected state.
5. Submit invalid data; confirm validation keeps the flow on the right view and returns messages to the UI.
6. Complete the journey; confirm the `end-state` is processed and the outcome leads to the desired destination page.

In integration tests, test both branches: launching the flow and resuming the flow via the execution key. Testing only that the first page loads does not prove the repository, events, transitions, and end outcomes work properly.

## Key Takeaways

- **DispatcherServlet** coordinates requests; **FlowHandlerMapping** and **FlowHandlerAdapter** integrate flows into Spring MVC's handler mechanism.
- **FlowDefinitionRegistry** looks up the blueprint; **FlowExecutor** launches or resumes; **FlowExecutionRepository** retrieves executions across requests.
- Events from forms transition the flow according to declared transitions. **`view-state`** connects the flow's model to a view resolved and rendered by Spring MVC.
- The execution key must be preserved via the execution URL so the next request continues the right journey. Scopes must be chosen to match data lifecycles.
- When troubleshooting, trace in order from servlet mapping, handler mapping, adapter, executor, state/transition, down to the view resolver.
