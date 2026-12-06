# FlowHandlerAdapter and Controlling Executions

## 1. Role of FlowHandlerAdapter in Spring MVC

**Spring Web Flow** models multi-step web journeys using `state`, `event`, and `transition` constructs. A user might start registering an account, proceed to a confirmation step, go back to edit data, or finish. Such a journey is called a **flow**, and a user's specific run is a **flow execution**. When integrating with Spring MVC, every HTTP request belonging to a flow must be forwarded from `DispatcherServlet` to the Web Flow execution engine.

`org.springframework.webflow.mvc.servlet.FlowHandlerAdapter` is the bridge responsible for that handoff. It is a **Spring MVC HandlerAdapter** that knows how to process flow handlers, prepare the HTTP context for Web Flow, and work with `FlowExecutor` to **launch** or **resume** an execution.

Do not confuse it with its neighboring components:

| Component | Responsibility | Question it answers |
| --- | --- | --- |
| `FlowHandlerMapping` | Matches URLs against registered flows and supplies a handler to MVC | "Which flow does this URL belong to?" |
| **`FlowHandlerAdapter`** | Dispatches HTTP requests/responses to Web Flow through `FlowExecutor` | "How will MVC execute this flow handler?" |
| `FlowExecutor` | Launches, resumes, and terminates executions; processes states, events, and transitions | "Which state will this journey move to next?" |
| `FlowDefinitionRegistry` | Stores flow definitions by ID | "Where is the definition for flow `checkout`?" |

`FlowHandlerAdapter` **does not define states itself**, is not a business router, and does not replace `FlowExecutor`. Transitions still reside in the flow XML; the adapter simply forwards HTTP requests into the right engine to execute them.

## 2. Path of an HTTP Request

Suppose a storefront application has flow ID `checkout`. A user opens `/checkout`, moving from the cart screen to confirmation and then placing the order.

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant D as DispatcherServlet
    participant M as FlowHandlerMapping
    participant A as FlowHandlerAdapter
    participant E as FlowExecutor
    participant R as FlowDefinitionRegistry
    U->>D: GET /checkout
    D->>M: Find handler for URL
    M->>R: Look up flow ID checkout
    R-->>M: Flow definition exists
    M-->>D: FlowHandler
    D->>A: Handle FlowHandler
    A->>E: Launch flow checkout
    E->>R: Get flow definition
    R-->>E: cart, review, complete
    E-->>A: State cart / view
    A-->>U: HTTP response for cart
    U->>D: POST execution URL + event review
    D->>M: Find flow handler
    M-->>D: FlowHandler
    D->>A: Handle continuation request
    A->>E: Resume execution, event review
    E-->>A: State review / view
    A-->>U: HTTP response for review
```

There are two key scenarios:

1. **Starting a flow:** the request does not carry a valid execution key to resume. The adapter resolves the flow ID from the handler, invokes `FlowExecutor`'s launch mechanism, and returns the initial screen.
2. **Resuming a flow:** the request hits the **execution URL** carrying the identifier of an existing run. The adapter routes the request to the resume mechanism; Web Flow restores the saved state, receives the event, executes the transition, and returns the new state or completion outcome.

Different Web Flow versions can handle rendering and redirects differently depending on configuration. Therefore, do not assume every transition returns HTTP 200 with HTML or HTTP 302. Inspect the URLs, headers, and responses in the actual application.

### Flow ID vs. Execution Key

| Concept | Example | Meaning |
| --- | --- | --- |
| **Flow ID** | `checkout` | Name of the journey *type* registered in the registry. |
| **Flow execution key** | A runtime-issued key, typically appearing in the `execution` URL parameter | Identifies a *specific run* and the saved state of the journey. |
| **Event ID** | `review`, `back`, `confirm` | Event name used to select a transition from the current state. |
| **State ID** | `cart`, `review`, `complete` | A state inside the flow definition. |
| **Outcome** | `complete` | Result when an execution ends at an end-state. |

Multiple users can open the `checkout` flow concurrently, and each run is managed separately using its execution key and appropriate session/repository. When a browser sends a stale execution key, errors can arise because the session expired or the snapshot no longer exists; sending only the flow ID again does not guarantee restoring an in-progress shopping cart.

## 3. Declaring FlowHandlerAdapter Using Java Configuration

For Spring MVC to receive and handle Web Flow requests, you must register the **registry, executor, handler mapping, and handler adapter**. The example below uses Java configuration based on `AbstractFlowConfiguration`, integrating JSP views via `MvcViewFactoryCreator`.

> The example assumes compatible versions of Spring Framework, Spring Web Flow, and the Servlet API. When using Spring Web Flow 2.x / `javax.servlet` or 3.x / `jakarta.servlet`, select matching libraries; the core bean declarations look similar, but never mix incompatible dependencies.

**`WebFlowConfig.java`:**

```java
package com.example.config;

import java.util.Collections;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.ViewResolver;
import org.springframework.web.servlet.view.InternalResourceViewResolver;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public ViewResolver jspViewResolver() {
        InternalResourceViewResolver resolver =
                new InternalResourceViewResolver();
        resolver.setPrefix("/WEB-INF/views/");
        resolver.setSuffix(".jsp");
        return resolver;
    }

    @Bean
    public MvcViewFactoryCreator mvcViewFactoryCreator(
            @Qualifier("jspViewResolver") ViewResolver resolver) {
        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(Collections.singletonList(resolver));
        return creator;
    }

    @Bean
    public FlowBuilderServices flowBuilderServices(
            MvcViewFactoryCreator mvcViewFactoryCreator) {
        return getFlowBuilderServicesBuilder()
                .setViewFactoryCreator(mvcViewFactoryCreator)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry(
            FlowBuilderServices flowBuilderServices) {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices)
                .addFlowLocation(
                        "/WEB-INF/flows/checkout/checkout-flow.xml",
                        "checkout")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        mapping.setOrder(0);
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

**The decisive lines of this lesson** are:

```java
FlowHandlerAdapter adapter = new FlowHandlerAdapter();
adapter.setFlowExecutor(flowExecutor);
```

`FlowHandlerAdapter` needs a reference to a `FlowExecutor` built from a registry containing actual flows. If the mapping finds the flow but the adapter is not declared, `DispatcherServlet` lacks a matching `HandlerAdapter` to invoke the handler. If the adapter exists but the executor or registry is misconfigured, the request still cannot complete the journey.

In the example, `order=0` on `FlowHandlerMapping` merely illustrates one priority setting. In an application with multiple `HandlerMapping` beans, design URLs to avoid colliding with `@RequestMapping` and verify the effective order; do not treat `0` as a mandatory value for every system.

### Placing the Beans in the Right Spring MVC Context

If configuring `DispatcherServlet` in Java, you can load `WebFlowConfig` into the servlet application context:

```java
package com.example.config;

import org.springframework.web.servlet.support.AbstractAnnotationConfigDispatcherServletInitializer;

public class WebAppInitializer
        extends AbstractAnnotationConfigDispatcherServletInitializer {

    @Override
    protected Class<?>[] getRootConfigClasses() {
        return null;
    }

    @Override
    protected Class<?>[] getServletConfigClasses() {
        return new Class<?>[] { MvcConfig.class, WebFlowConfig.class };
    }

    @Override
    protected String[] getServletMappings() {
        return new String[] { "/" };
    }
}
```

```java
package com.example.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration
@EnableWebMvc
public class MvcConfig {
}
```

This configuration is for a traditional Servlet-based Spring MVC application. If your project uses Spring Boot or already has a `DispatcherServlet`, place the Web Flow beans in a context accessible to the active servlet; do not casually add another initializer or enable `@EnableWebMvc`, as doing so can interfere with Boot's MVC auto-configuration.

## 4. Flow XML and Forms for a Specific Execution

Suppose there are three screens: viewing the cart, reviewing, and completion. File structure:

```text
src/main/webapp/WEB-INF/
├── flows/
│   └── checkout/
│       └── checkout-flow.xml
└── views/
    └── checkout/
        ├── cart.jsp
        ├── review.jsp
        └── complete.jsp
```

**`checkout-flow.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <view-state id="cart" view="checkout/cart">
        <transition on="review" to="review"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="cart"/>
        <transition on="confirm" to="complete"/>
    </view-state>

    <end-state id="cancelled"/>
    <end-state id="complete" view="checkout/complete"/>
</flow>
```

**`cart.jsp`:**

```jsp
<h1>Shopping Cart</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_review">Review Order</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

**`review.jsp`:**

```jsp
<h1>Order Confirmation</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_confirm">Complete Order</button>
</form>
```

**`complete.jsp`:**

```jsp
<h1>Order Checkout Completed</h1>
```

Web Flow exposes `flowExecutionUrl` to the view. Forms must post requests to this URL so the adapter knows it is resuming the **current execution**. Naming a submit button `_eventId_review` fires the `review` event; the engine looks up the `on="review"` transition on state `cart`. Event names can be generated differently depending on Web Flow configuration, but they must match the flow's event contract.

This example does not integrate a payment gateway or persist a real order. In a production system, the `confirm` event should invoke a business service with transaction control, authorization, and duplicate-submission protection; reaching `end-state` alone does not prove data was saved.

### Tracing the Path from Start to Finish

```mermaid
stateDiagram-v2
    [*] --> cart
    cart --> review: event review
    cart --> cancelled: event cancel
    review --> cart: event back
    review --> complete: event confirm
    cancelled --> [*]
    complete --> [*]
```

| Request turn | URL / submitted data | Adapter's role | Expected result |
| --- | --- | --- | --- |
| 1 | `GET /checkout` | Launches the flow with flow ID `checkout` | Enters state `cart` |
| 2 | `POST flowExecutionUrl` with `_eventId_review` | Resumes the execution with event `review` | Moves to `review` |
| 3a | `POST flowExecutionUrl` with `_eventId_back` | Resumes with event `back` | Returns to `cart` |
| 3b | `POST flowExecutionUrl` with `_eventId_confirm` | Resumes and reaches end-state `complete` | Execution ends; completion view may be displayed |
| Other | `POST` with a non-existent execution key | Attempts to restore missing execution | Triggers error handling or relaunch path per application |

Turns 3a and 3b are **two alternative branches** from state `review`. Once an execution has ended, do not keep sending new events to the old key.

## 5. How Far Does FlowHandlerAdapter Control an Execution?

The adapter interacts with **requests/responses** and the engine; navigation rules remain governed by the flow definition. Distinguish three layers of responsibility:

### 5.1. Adapter: Connecting HTTP to the Engine

For every flow request, the adapter coordinates:

- Obtaining the flow ID corresponding to the handler selected by Spring MVC.
- Detecting whether the request is a fresh launch or resumes an existing execution.
- Passing HTTP details such as request parameters, events, session, and required request attributes into the Web Flow context.
- Calling `FlowExecutor` to launch or resume and coordinating the appropriate response or redirect.

Ajax detection can be customized via an `AjaxHandler` strategy on the adapter; choosing fragments or transitions still belongs to the flow/view layer.

### 5.2. Executor: Running the State Machine

`FlowExecutor` manages the execution lifecycle: creating new executions, restoring executions from the repository, resolving events, applying transitions, executing actions, placing variables in scope, and reaching end-states. This is the component responsible for **executing the flow definition**.

When a transition moves from `cart` to `review`, the adapter does not contain `if (event.equals("review"))`. It passes the event to the engine; the engine looks up the transition in `checkout-flow.xml`. This keeps multi-step navigation declarative in one place and independently testable with flow testing tools.

### 5.3. View: Presenting State and Messages

`MvcViewFactoryCreator` together with `ViewResolver` determines how Spring MVC resolves views. State `review` selects logical view name `checkout/review`; the resolver in the example maps it to `/WEB-INF/views/checkout/review.jsp`.

If a view is missing or a form omits the execution URL, the error occurs in the rendering/binding layer or client contract. Changing `FlowHandlerAdapter` will not fix a misspelled JSP name.

## 6. Execution Keys, Sessions, Scopes, and Request Lifecycle

Web Flow must persist progress across independent HTTP requests. Depending on configuration, a run is stored via a **flow execution repository** tied to the session or appropriate storage. When the user transitions between states, Web Flow can create a snapshot and issue a new execution key representing the current state.

### Why Not Store a Key Once and Reuse It Forever?

`flowExecutionUrl` is generated for the active execution and state at render time. If the frontend caches an earlier URL and reuses it across later transitions, you can encounter:

- The key's snapshot was evicted from the repository.
- The flow reached an `end-state` and is no longer active.
- The session expired or cookies were omitted from the request.
- Two tabs submit concurrently on the same execution, leading to conflicts or unpredictable behavior.

Therefore, always **use the action URL from the current view** and guard against double submits. When handling recovery failures, guide the user to an appropriate screen to restart or restore explicitly saved data; never fabricate an execution key.

### Which Scopes Do Data Pass Through?

| Scope | Used for | Notes |
| --- | --- | --- |
| `requestScope` | Data for the current request being processed | Does not persist into the next request by default |
| `viewScope` | Data tied to the current screen | May be replaced when changing view-states |
| `flowScope` | Models/variables used throughout an execution | Isolated from other executions of the same flow ID |
| `conversationScope` | Data tied to a conversation; useful with subflows | Consider lifetime, size, and consistency |
| `sessionScope` | Data in the HTTP session broader than a single flow | Can be accessed across multiple flows or tabs |

Never store mutable user form data in fields of singleton controllers, adapters, executors, or Spring services. Infrastructure beans are shared across requests; temporary journey values belong in the appropriate Web Flow scope.

## 7. Form Binding and Validation: How Is the Adapter Involved?

The adapter forwards the request to Web Flow. When a `view-state` declares a `model`, Web Flow's binding mechanism binds request parameters to that object. An appropriate validator can then block the transition if the model is invalid.

Example replacing the `cart` `view-state` in the flow with a screen backed by a model:

```xml
<!-- Excerpt inside <flow>. -->
<var name="checkoutForm" class="com.example.checkout.CheckoutForm"/>

<view-state id="cart" view="checkout/cart" model="checkoutForm">
    <transition on="review" to="review"/>
    <transition on="cancel" to="cancelled" bind="false"/>
</view-state>
```

On a `POST` request, the adapter still invokes the executor; the executor orchestrates state binding and validation. If the model has errors and Web Flow is configured with a suitable validator, the flow stays in `cart` and displays error messages. `FlowHandlerAdapter` is not where you write `@NotBlank`, `@Email`, or business rule checks.

**Key distinctions:**

| Situation | Where to inspect? |
| --- | --- |
| Form does not send the expected event name | `_eventId_*` button name, POST URL, transition `on` |
| Form submits data but model does not update | `view-state` `model`, field names, binding/converters |
| Model is invalid yet step still advances | Validation setup, validation hints, `validate`/`bind` on transition |
| Data is valid but service call fails | `action-state`/`evaluate` and business service |
| Lost session prevents finding execution | Execution URL, session/repository, and recovery mechanism |

This separates failures across the HTTP boundary, the state machine, and business logic instead of blaming the adapter for everything.

## 8. Ajax and Fragment Responses

A journey can handle both standard form submits and Ajax requests. `FlowHandlerAdapter` supports configuring an `AjaxHandler` to detect Ajax requests and coordinate the corresponding redirect behavior. The snippet below applies only to Web Flow versions that include `DefaultAjaxHandler` in the imported package:

```java
import org.springframework.webflow.context.servlet.DefaultAjaxHandler;

@Bean
public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
    FlowHandlerAdapter adapter = new FlowHandlerAdapter();
    adapter.setFlowExecutor(flowExecutor);
    adapter.setAjaxHandler(new DefaultAjaxHandler());
    return adapter;
}
```

JavaScript requests must send a signal recognized by the configured handler. Using `fetch()` or an `X-Requested-With` header does not guarantee every `AjaxHandler` version treats the request as Ajax.

**Detecting Ajax is not the same as rendering fragments:** a flow can declare `<render fragments="..."/>` on a transition within a `view-state`, but the view technology must support partial rendering. If the client writes custom `fetch` logic, it must also handle responses, DOM updates, and redirect signals returned by Web Flow.

## 9. Error Handling and Safe Execution Resumption

To ensure the application recovers smoothly from errors, classify failures by layer:

| Symptom | Suspected location | How to check |
| --- | --- | --- |
| `GET /checkout` returns 404 | Servlet mapping, `FlowHandlerMapping`, or flow ID | Check URL, context path, and whether registry contains `checkout` |
| MVC finds handler but cannot execute it | `FlowHandlerAdapter` missing or registered in wrong MVC context | Check bean, `setFlowExecutor`, and `DispatcherServlet` config |
| Adapter present but flow does not launch | Executor/registry or XML definition issue | Check `flowExecutor`, `flowRegistry`, and XML resources |
| Button clicked but state does not change | Event mismatches transition or blocked by validation | Check `_eventId_*`, `on`, `MessageContext`, and binding |
| Wrong view or 404 after transition | View name/resolver or JSP path mismatch | Check `MvcViewFactoryCreator`, `ViewResolver`, and JSP files |
| POST returns execution-not-found error | Stale key, session timeout, repository snapshot limit | Check cookies/session, URL, lifecycle, and storage policy |
| Ajax receives full HTML page | View lacks fragment support or client/adapter disagree on Ajax signal | Check `AjaxHandler`, fragments, and response |
| Clicking confirm twice triggers two actions | Double submit, lack of service idempotency | Disable button on submit, implement transaction/idempotency guards |
| Button invokes action without sufficient role | Permission checked only in UI | Enforce server-side authentication and authorization in flow/service |

**Security:** an execution key is a state identifier, not an authorization substitute. Requests resuming a flow still require authentication, authorization, CSRF protection, and business validation. Never treat client-supplied events or fields as proof that the user passed security checks.

For invalid-execution errors, return a clear message and a safe restart path. To recover earlier data, load it from an authorization-checked persistent store; never assume `flowScope` data survives after an execution expires.

## 10. Testing FlowHandlerAdapter at the Right Layer

Engine tests and MVC integration tests serve different purposes:

1. **Flow tests:** use `AbstractXmlFlowExecutionTests` or an equivalent test harness to verify states, events, transitions, inputs, validation, and end-states without HTTP.
2. **MVC integration tests:** bootstrap a real `WebApplicationContext` containing mapping/adapter/executor/registry and send requests through `MockMvc`; verify flow URLs route correctly, events resume executions, and responses match expectations.
3. **Browser/E2E tests:** verify form actions use the latest execution URL, cookies/CSRF, Back/Refresh buttons, session timeouts, multiple tabs, and Ajax rendering.

`MockMvc` configured via `standaloneSetup` with a regular MVC controller does not automatically include `FlowHandlerMapping` and `FlowHandlerAdapter`. To test the real wiring, use a configuration containing the full Web Flow beans or register them explicitly.

### Practice Scenario Matrix

| Scenario | Action | Outcome to verify |
| --- | --- | --- |
| Open flow | `GET /checkout` | Flow ID `checkout` is recognized; renders `cart` |
| Advance | Submit `_eventId_review` to action URL from `cart` | Execution resumes and enters `review` |
| Go back | Submit `_eventId_back` from `review` | Returns to `cart` within the same journey |
| Complete | Submit `_eventId_confirm` from `review` | Execution finishes with outcome `complete` |
| Cancel | Submit `_eventId_cancel` from `cart` | Execution ends via the `cancelled` branch |
| Missing event | POST to valid execution URL without a matching event | Responds per configuration without confirming the order |
| Stale key | Send an event after execution ended/expired | System reports error or routes to safe recovery flow |
| Two tabs | Two views share or use two separate executions | No unintended state overwrite |
| Invalid data | Model fails validation | Remains on state to fix, shows errors, does not save order |
| Ajax | Send Ajax event with configured marker and fragments | Adapter/client handles response type and navigation properly |

When running HTTP tests, always extract **the action URL from the current response** and preserve session cookies across turns. Never hardcode an execution key from an earlier run; it may change or become invalid.

## 11. Practice Exercise

Build a service subscription flow `subscription` consisting of `choosePlan → review → finished`, with a `back` event from `review` returning to `choosePlan`:

1. Create a `FlowDefinitionRegistry` registering `subscription-flow.xml` with ID `subscription`.
2. Create a `FlowExecutor` from the registry along with `FlowHandlerMapping` and `FlowHandlerAdapter` beans with clear dependency wiring.
3. Create JSP files for the two view-states where forms always POST to `flowExecutionUrl` using `_eventId_next`, `_eventId_back`, and `_eventId_confirm` buttons respectively.
4. Add a plan selection model in `flowScope` or declare a model on the view-states, validating data before confirmation.
5. Write flow tests for states/transitions and an integration test confirming HTTP requests launch and resume the flow through MVC.
6. Attempt to resume using an old URL after the flow finishes and design an appropriate recovery response.

**Success criteria:** `/subscription` is recognized properly by Spring MVC; the adapter hands requests to the executor; events advance states per XML; valid data persists across the execution; session errors do not trigger duplicate business operations.

## 12. Key Takeaways

- **`FlowHandlerMapping` selects the flow handler; `FlowHandlerAdapter` invokes the handler; `FlowExecutor` drives the execution.** These three responsibilities are connected but distinct.
- When launching a flow, the adapter coordinates starting the execution. Subsequent requests must supply a **valid execution URL/key** and matching event to resume the right journey.
- `view-state`, `transition`, `end-state`, scopes, binding, and validation are controlled by the **flow definition and engine**; the adapter merely connects them to HTTP.
- When integrating JSPs, configure the view factory and resolver properly. When using Ajax, add an appropriate detection strategy and partial rendering/client handling.
- For navigation bugs, inspect in order: **MVC mapping → adapter/executor → registry/flow definition → event/model → view → session/repository**.

### References

- [Spring Web Flow – Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/): sections on system setup, Spring MVC integration, flow execution, and navigation.
- [Spring Web Flow – FlowHandlerAdapter API](https://docs.spring.io/spring-webflow/docs/3.0.2/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): `HandlerAdapter` contract and `FlowExecutor`/`AjaxHandler` configuration.
- [Spring Web Flow – FlowHandlerMapping API](https://docs.spring.io/spring-webflow/docs/3.0.2/api/org/springframework/webflow/mvc/servlet/FlowHandlerMapping.html): mapping URLs to flow handlers.
- [Spring MVC – DispatcherServlet](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet.html): `HandlerMapping`/`HandlerAdapter` and request processing lifecycle.
