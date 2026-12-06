# Declaring Flows, State IDs, and Start State

## 1. From a web journey to a flow definition

**Spring Web Flow** models multi-step web processes such as account registration, order placement, or profile updates as a *flow definition*. That definition consists of **states**, **events** (emitted by the user or system), and **transitions** (rules for moving between states). When needed, a flow can also call a **subflow** to reuse a child journey. Organizing things this way centralizes navigation logic inside the flow definition rather than scattering `if/else` branches across Spring MVC controllers.

A service registration example has this journey:

1. The user starts on `enterDetails` to fill in information.
2. Click **Continue** to move to `review`, or **Cancel** to finish early.
3. On `review`, the user can go back to edit or click **Confirm** to complete.

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next
    enterDetails --> cancelled: cancel
    review --> enterDetails: back
    review --> completed: confirm
    completed --> [*]
    cancelled --> [*]
```

The diagram has four **states** (`enterDetails`, `review`, `completed`, `cancelled`); the `[*]` symbol marks start/end points on the diagram, not a state declared in XML. Four events on the arrows (`next`, `cancel`, `back`, `confirm`) define how the user moves. In later steps, the application can add form binding, validation, scopes, session persistence, conditional branching, and error handling while preserving the same state declaration principles.

## 2. Minimal XML file for a flow

In Spring Web Flow, a flow is typically declared in **one XML file** with root element `<flow>`. For example, placed at `/WEB-INF/flows/signup/signup-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <view-state id="enterDetails" view="signup/enter-details">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="review" view="signup/review">
        <transition on="back" to="enterDetails"/>
        <transition on="confirm" to="completed"/>
    </view-state>

    <end-state id="completed" view="signup/completed"/>
    <end-state id="cancelled"/>
</flow>
```

The example above describes a **complete minimal navigation flow**, with these parts:

| XML element / attribute | Role in example | Meaning |
| --- | --- | --- |
| `<flow>` | Root element | Holds the states, transitions, and other configuration for a flow definition |
| `<view-state id="enterDetails" ...>` | First screen | The flow pauses here to render a view and wait for an event |
| `view="signup/enter-details"` | Logical view name | Resolved by the application's view resolver into an actual page |
| `<transition on="next" to="review"/>` | Path on clicking Continue | When in `enterDetails` and receiving event `next`, transition to state `review` |
| `<end-state id="completed" .../>` | Successful end branch | Execution terminates and may render a completion view |
| `<end-state id="cancelled"/>` | Cancelled branch | Execution terminates without declaring a completion view |

With this simple setup, Web Flow does not require you to write a separate `@Controller` for each `view-state`. Spring MVC handles receiving HTTP requests, while Web Flow chooses states and transitions.

**Scope of the example:** XML describes the flow definition, but to open its URL in a browser, the application still must register the flow with `FlowDefinitionRegistry`, `FlowExecutor`, and the beans wiring into `DispatcherServlet`. Those pieces are covered in Section 6.

## 3. State IDs: naming, scope, and conventions

A state's `id` attribute is the **unique name of that state within the same flow definition**. Web Flow uses IDs to reference target states in `transition` and at runtime to identify the current state.

```xml
<view-state id="enterDetails" view="signup/enter-details">
    <transition on="next" to="review"/>
</view-state>

<view-state id="review" view="signup/review">
    <transition on="back" to="enterDetails"/>
</view-state>
```

In this snippet, `enterDetails` and `review` are **state IDs**; `next` and `back` are **event IDs**. You cannot infer the target state from the event name alone: the transition's `to` attribute specifies the target state.

### 3.1. Practical naming rules

- **Never duplicate IDs across states in the same flow**, even across different state types. You cannot have both a `view-state id="review"` and an `action-state id="review"` in the same flow.
- Choose names that express **status or role** (`enterDetails`, `review`, `completed`), avoiding generic names like `step1` when the workflow can evolve.
- Keep casing consistent, such as `camelCase`; meaningful names make reading transitions, writing tests, and debugging easier.
- When renaming an ID, update every `to="..."`, `start-state="..."`, and test assertion referencing the old ID.
- Two different flows may share the same state ID, because state IDs are scoped **per flow**. For instance, both `signup` and `checkout` can have a `review` state.

**Incorrect** example due to duplicate IDs:

```xml
<!-- Wrong: two states with id="review" in the same flow. -->
<view-state id="review" view="signup/review"/>
<end-state id="review"/>
```

**Incorrect** example due to a transition pointing to a non-existent ID:

```xml
<!-- Wrong if the flow does not define state id="confirmation". -->
<view-state id="enterDetails" view="signup/enter-details">
    <transition on="next" to="confirmation"/>
</view-state>
```

Errors such as duplicate IDs or invalid target references should be caught when building the flow definition or traversing the corresponding transition. Never treat JSP filenames, controller names, or event names as substitutes for target state IDs.

### 3.2. Distinguishing identifier types

| ID type | Example | What is it used for? |
| --- | --- | --- |
| **Flow ID** | `signup` | Identifies a flow definition in `FlowDefinitionRegistry`; often used to open the flow URL |
| **State ID** | `enterDetails` | Identifies a state inside a flow |
| **Event ID** | `next` | Identifies an event to match `transition on="next"` in the current state |
| **Flow execution key** | Runtime-generated value embedded in the execution URL | Identifies a specific run so the right journey can resume |
| **View name** | `signup/enter-details` | Logical name for rendering the UI, which may differ from the state ID |

For example, opening `GET /signup` **launches the flow with ID `signup`**; when the user clicks a button, the `next` event transitions the execution from state `enterDetails` to `review`. The URL to continue the flow contains execution information, so it cannot simply be replaced with `/signup/review` unless the application configures a separate HTTP route.

## 4. Start state: implicit and explicit

A flow execution needs to know **which state runs first** when the flow starts.

### 4.1. Defaulting to the first declared state

In Spring Web Flow, if `start-state` is not explicitly configured, **the first state defined in the flow** becomes the default start point. Because `enterDetails` appears before `review` and the end-states in the XML in Section 2, every new execution begins at `enterDetails`.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <!-- First state: default start state. -->
    <view-state id="enterDetails" view="signup/enter-details">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="signup/review"/>
    <end-state id="completed"/>
</flow>
```

Be careful when **reordering states**: in a flow without `start-state`, moving another state to the top silently changes the starting screen. For this reason, when a flow has many states or is frequently refactored, consider declaring the start state explicitly.

### 4.2. Specifying explicitly with start-state

Add the `start-state` attribute on the root `<flow>` element to pick the starting ID regardless of where that state sits in the file:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">

    <!-- The review state is declared first, yet is not the start state. -->
    <view-state id="review" view="signup/review">
        <transition on="back" to="enterDetails"/>
        <transition on="confirm" to="completed"/>
    </view-state>

    <view-state id="enterDetails" view="signup/enter-details">
        <transition on="next" to="review"/>
    </view-state>

    <end-state id="completed"/>
</flow>
```

When `GET /signup` starts a new execution, Web Flow starts at `enterDetails` even though `review` appears earlier in the document. The value of `start-state` must **match the exact** ID of a state defined in the flow; it is a **state ID**, not a JSP name or event.

### 4.3. Must the start state be a view-state?

No. The starting point is a **state in the flow**, which can be a `view-state`, `action-state`, or `decision-state` depending on the journey. For example, a flow can begin with an action that loads data before entering the first screen. In introductory flows, choosing a `view-state` as the start state makes observation and testing straightforward; when initialization logic is needed, you can use flow-level `<on-start>` or an appropriate startup state.

Distinguish between:

- **Flow start**: launching the entire flow execution and entering its initial state.
- **State entry**: every time the execution enters a state, including returning from another state.
- **Flow resume**: receiving a request to continue an active execution; normally **does not return to the start state** just because a new request arrived.

If initialization logic is placed inside the first state, pressing `back` to return to that state can re-trigger its `on-entry` processing. Logic meant to execute only once at launch should live in the proper place, such as flow `<on-start>` or an idempotent service.

## 5. View-state, end-state, and extended state types

A flow can start with two basic state types:

| State type | When to use | Example IDs |
| --- | --- | --- |
| `view-state` | Render a page or form and wait for user events | `enterDetails`, `review` |
| `end-state` | End the execution and produce an outcome | `completed`, `cancelled` |
| `action-state` | Run one or more actions, then choose a transition from the result | `loadProfile`, `saveDraft` |
| `decision-state` | Branch based on a condition | `checkEligibility` |
| `subflow-state` | Call a child flow and handle the outcome when it ends | `verifyIdentity` |

In a first flow, two `view-state`s and two `end-state`s are enough to model **enter → review → complete or cancel**. As the journey grows in complexity, you can add actions, decisions, and subflows without changing the concepts of state IDs and start state.

An **end-state** is a termination point, not a place waiting for another event. Once execution ends, the application cannot assume a form submitted from an old URL will advance another state; it must start a new flow or apply an appropriate recovery policy.

## 6. Registering the flow so Spring MVC can launch it

Flow XML is a blueprint; for HTTP requests to reach the flow, Web Flow components must be registered in the Spring application context visible to `DispatcherServlet`. Below is a minimal Java configuration example assuming MVC and a view resolver are appropriately configured.

```java
package com.example.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class SignupFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                        "/WEB-INF/flows/signup/signup-flow.xml",
                        "signup")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(
            FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
```

Here, `"signup"` in `addFlowLocation(...)` is the **flow ID**, while `"enterDetails"` in XML is the **start-state ID**. `FlowHandlerMapping` lets Spring MVC match a URL to a flow by ID; `FlowHandlerAdapter` uses `FlowExecutor` to launch or resume executions.

If using JSP with logical name `signup/enter-details`, you can configure a resolver:

```java
@Bean
public org.springframework.web.servlet.view.InternalResourceViewResolver
        jspViewResolver() {
    var resolver =
            new org.springframework.web.servlet.view.InternalResourceViewResolver();
    resolver.setPrefix("/WEB-INF/views/");
    resolver.setSuffix(".jsp");
    return resolver;
}
```

In applications combining Web Flow with Spring MVC JSPs, full configuration usually adds `MvcViewFactoryCreator` and `FlowBuilderServices` so Web Flow shares MVC's resolver. Detailed wiring belongs to the system configuration chapter; in this lesson, the goal is distinguishing **flow ID, state ID, and start point**.

Illustrative directory layout:

```text
src/main/webapp/WEB-INF/
├── flows/
│   └── signup/
│       └── signup-flow.xml
└── views/
    └── signup/
        ├── enter-details.jsp
        ├── review.jsp
        └── completed.jsp
```

If the application has context path `/app` and `DispatcherServlet` is mapped accordingly, `GET /app/signup` can start the `signup` flow at `enterDetails`. Simply placing an XML file under `/WEB-INF/flows` does not make MVC discover it automatically; the registry must declare the right ID and file location.

## 7. Forms emitting events to change state

Web Flow normally provides `flowExecutionUrl` when rendering a view-state. Forms POST to this URL to continue the **current execution**; submit button names formatted as `_eventId_<event>` tell Web Flow which event occurred.

**`/WEB-INF/views/signup/enter-details.jsp`**:

```jsp
<h1>Signup: Enter Details</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

**`/WEB-INF/views/signup/review.jsp`**:

```jsp
<h1>Review Registration</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_confirm">Confirm</button>
</form>
```

**`/WEB-INF/views/signup/completed.jsp`**:

```jsp
<h1>Registration Complete</h1>
```

In the example, `_eventId_next` matches `transition on="next"` in `enterDetails`. It **does not jump directly to `next.jsp`**: the flow resolves state ID `review` via `to="review"` and renders the logical view `signup/review`. When clicking **Back**, the `back` event is meaningful only in `review` because `on="back"` is declared in that state.

This introductory example does not yet bind real form data. When an input form is needed, you must declare the model, conversion, validation, and scope appropriately. With Spring Security, POST forms also require a CSRF token per application configuration. Flow execution URLs and events are not a substitute for authentication/authorization.

## 8. Verifying the start state and flow paths

To verify XML without starting a Servlet container, Spring Web Flow provides `AbstractXmlFlowExecutionTests`. The example below uses **JUnit 3** style because the base class extends `junit.framework.TestCase`. Place the test XML at `src/test/resources/com/example/signup/signup-flow.xml` and the test class in the same `com.example.signup` package.

```java
package com.example.signup;

import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class SignupFlowTests extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createClassPathResource(
                "signup-flow.xml", getClass());
    }

    public void testStartsAtEnterDetails() {
        startFlow(new MockExternalContext());
        assertFlowExecutionActive();
        assertCurrentStateEquals("enterDetails");
    }

    public void testNextGoesToReview() {
        startFlow(new MockExternalContext());
        MockExternalContext request = new MockExternalContext();
        request.setEventId("next");
        resumeFlow(request);
        assertCurrentStateEquals("review");
    }

    public void testCancelEndsFlow() {
        startFlow(new MockExternalContext());
        MockExternalContext request = new MockExternalContext();
        request.setEventId("cancel");
        resumeFlow(request);
        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
    }
}
```

These three tests directly verify the **start state**, forward transition, and termination branch. If you add `start-state="review"` to the flow, `testStartsAtEnterDetails` must fail because the initial state is no longer `enterDetails`. This is a reliable way to check how XML changes impact user behavior.

These engine tests **cannot verify** `DispatcherServlet`, URL mapping, servlet sessions, JSP rendering, CSRF, or real redirects. Add Spring MVC integration tests and browser tests if you want to verify the journey end-to-end from HTTP to UI.

## 9. Common pitfalls when writing a first flow

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Starts on an unexpected screen | State order changed when `start-state` is omitted | Check the first state or declare `start-state` explicitly |
| XML fails to load | Wrong schema/namespace, or file missing at registry path | Check `xmlns`, `xsi:schemaLocation`, and `addFlowLocation(...)` |
| Error declaring states | Duplicate `id` across states | Ensure every state in the same flow has a unique ID |
| Clicking button does not reach target state | `on` mismatches event name or `to` points to wrong state ID | Compare `_eventId_*` button name, `on`, and `to` |
| URL `/signup` returns 404 | Flow ID not registered or MVC mapping cannot see beans | Check `FlowDefinitionRegistry` and `FlowHandlerMapping` |
| MVC finds handler but does not execute | Missing `FlowHandlerAdapter` or `FlowExecutor` | Check beans and dependency references |
| Right state but JSP does not render | Wrong logical `view` or misconfigured `ViewResolver` | Check page location and resolver configuration |
| POST starts a new flow instead of resuming current state | Form is not using a valid `flowExecutionUrl` | Check form action, cookies/session, and execution key |
| Refresh/Back loses progress | Using stale execution URL or expired session | Check execution lifecycle and recovery handling |
| Flow ends without running business logic | `end-state` only terminates execution | Declare and test action/service on the right transition |

A systematic debugging path runs from **flow XML → state ID → start-state → transition event/to → registry → MVC mapping/adapter → view/session**. For instance, if the URL opens but renders the wrong page, start with the start state and view name before touching `FlowHandlerAdapter`.

## 10. Hands-on exercise

Create a `booking` flow with states `chooseDate`, `chooseRoom`, `reviewBooking`, `confirmed`, and `cancelled`:

1. Declare `booking-flow.xml`. Set `chooseDate` as the **explicit** start point, even while deliberately placing it after `chooseRoom` in the file.
2. Add `next` events for the two input steps, `back` from the review step, and `confirm` or `cancel` from the appropriate states.
3. Register the flow under ID `booking`; prepare logical views and forms emitting events to `flowExecutionUrl`.
4. Write tests verifying that launch begins at `chooseDate`, pressing `next` steps through the states, and `confirm` terminates with outcome `confirmed`.
5. Change `start-state` to an invalid ID to observe the error, then restore the configuration and rerun the tests.

**Success criteria:** explain why `booking` is the flow ID, `chooseDate` is a state ID, `next` is an event ID, and `confirmed` is an end-state outcome; navigation paths must be governed by `transition`, and the start state must point to a state that actually exists.

## 11. Takeaways

- A flow is declared under a `<flow>` root element containing states and transitions that direct the journey.
- **Every state must have a unique `id` within the same flow**; `transition on="..."` matches an event, and `to="..."` points to the target state ID.
- **Without `start-state`**: the first defined state is the starting point. **With `start-state="..."`**: Web Flow starts at the specified state ID.
- The start state does not have to be a screen; it can also be a state that runs logic before rendering a view.
- **Flow ID, state ID, event ID, view name, and execution key are distinct identifiers.** Keep them straight when declaring, testing, and debugging.
- For an XML flow to run via Spring MVC, it must be loaded into the registry and wired with the executor, handler mapping, and adapter.

### References

- [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) – sections on defining flows, flow states, transitions, and Spring MVC integration.
- [Spring Web Flow JavaDoc](https://docs.spring.io/spring-webflow/docs/current/api/) – types `FlowDefinition`, `State`, `FlowDefinitionRegistry`, and `FlowExecutor`.
- [Spring Web Flow – Testing flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#testing-flows) – launching flows and asserting states and events with test support.
