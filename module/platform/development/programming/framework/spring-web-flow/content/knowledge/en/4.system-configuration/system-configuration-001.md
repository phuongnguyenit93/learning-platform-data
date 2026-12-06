# Minimal Beans Required for an Application to Handle a Flow

In a Spring MVC application, a multi-step journey such as account registration, checkout, or application review typically involves multiple screens, events, and navigation branches. **Spring Web Flow** manages this journey using *flow definitions*, *states*, *events*, *transitions*, and, when needed, *subflows*. For an HTTP request to travel from `DispatcherServlet` to a flow, the application must register the components that connect Web Flow with Spring MVC.

This lesson focuses on **the minimal beans required for a flow to be discovered and executed**; it then adds JSP view configuration so you can observe a two-step journey running from start to finish. The examples use the XML configuration style of **Spring Web Flow 2.x and Spring MVC**. When integrating into a project, choose compatible versions of Spring Framework, Spring Web Flow, and the Servlet API; do not assume a `javax.servlet`-era configuration can be copied as-is into a project using `jakarta.servlet`.

## 1. The Four Core Components

| Bean or Type | Responsibility | Relationship |
| --- | --- | --- |
| `FlowDefinitionRegistry` (`flowRegistry`) | Finds, loads, and registers flow definitions by ID; for example, `checkout`. | Used by `FlowExecutor` and `FlowHandlerMapping`. |
| `FlowExecutor` (`flowExecutor`) | Launches, resumes, and ends a flow execution; receives events, applies transitions, and manages the execution lifecycle. | Retrieves definitions from `flowRegistry`. |
| `FlowHandlerMapping` | Enables `DispatcherServlet` to recognize URLs corresponding to registered flows. | Points to `flowRegistry`. |
| `FlowHandlerAdapter` | Translates an MVC request into Web Flow operations, then returns the presentation result back to MVC. | Points to `flowExecutor`. |

The first two components form the **flow execution core**; the latter two form the **HTTP/MVC bridge**. Having a flow XML file on disk is not enough: without the mapping, MVC cannot locate the flow by URL; without the adapter, MVC does not know how to run that handler.

You can visualize the bean relationships as follows:

```mermaid
flowchart LR
    Browser["Browser"] --> MVC["DispatcherServlet"]
    MVC --> Mapping["FlowHandlerMapping"]
    Mapping --> Registry["FlowDefinitionRegistry"]
    MVC --> Adapter["FlowHandlerAdapter"]
    Adapter --> Executor["FlowExecutor"]
    Executor --> Registry
    Registry --> Definition["checkout-flow.xml"]
    Executor --> Views["View / next state"]
```

`FlowDefinitionRegistry` stores the **definitions** of flows, whereas `FlowExecutor` handles each individual **run** of a flow. Multiple users can execute the same `checkout` definition simultaneously, each with its own state and execution key.

## 2. Complete Bean Configuration for a JSP-Based Flow

Assume the application has registered `DispatcherServlet` with an appropriate servlet mapping (such as `/`), and the following file is loaded into the **DispatcherServlet WebApplicationContext**. This is required so that MVC can see `FlowHandlerMapping` and `FlowHandlerAdapter`.

**`/WEB-INF/spring/flow-servlet.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         http://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         http://www.springframework.org/schema/webflow-config/spring-webflow-config-2.0.xsd">

    <!-- Spring MVC JSP view rendering infrastructure. -->
    <bean id="jspViewResolver"
          class="org.springframework.web.servlet.view.InternalResourceViewResolver">
        <property name="prefix" value="/WEB-INF/views/"/>
        <property name="suffix" value=".jsp"/>
    </bean>

    <!-- Connects Web Flow view creation to the MVC ViewResolver. -->
    <bean id="mvcViewFactoryCreator"
          class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
        <property name="viewResolvers">
            <list>
                <ref bean="jspViewResolver"/>
            </list>
        </property>
    </bean>

    <webflow:flow-builder-services
            id="flowBuilderServices"
            view-factory-creator="mvcViewFactoryCreator"/>

    <!-- 1. Register flow ID = checkout from an XML file. -->
    <webflow:flow-registry id="flowRegistry"
                           base-path="/WEB-INF/flows"
                           flow-builder-services="flowBuilderServices">
        <webflow:flow-location
                id="checkout"
                path="checkout/checkout-flow.xml"/>
    </webflow:flow-registry>

    <!-- 2. Flow execution engine using the registry above. -->
    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry"/>

    <!-- 3. Allow DispatcherServlet to map the /checkout URL to the flow. -->
    <bean id="flowHandlerMapping"
          class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
        <property name="flowRegistry" ref="flowRegistry"/>
        <property name="order" value="0"/>
    </bean>

    <!-- 4. Allow DispatcherServlet to execute the FlowHandler. -->
    <bean id="flowHandlerAdapter"
          class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor"/>
    </bean>
</beans>
```

This example includes the **four core Web Flow components** and **three view-support beans**: `jspViewResolver`, `mvcViewFactoryCreator`, and `flowBuilderServices`. These three supporting beans allow logical view names such as `checkout/start` to use Spring MVC's JSP rendering configuration. If the project already has a `ViewResolver`, reuse the existing bean rather than registering a duplicate resolver. `FlowBuilderServices` is also where you plug in view creation, conversion/binding, and other builder-level settings as the application grows.

The `order` property controls priority when multiple `HandlerMapping` beans exist. If the same path is both mapped by `@RequestMapping` and used as a flow ID, you must resolve URL conflicts and mapping order explicitly.

### Corresponding Directory Structure

```text
WEB-INF/
├── spring/
│   └── flow-servlet.xml
├── flows/
│   └── checkout/
│       └── checkout-flow.xml
└── views/
    └── checkout/
        ├── start.jsp
        ├── review.jsp
        └── complete.jsp
```

`/WEB-INF/flows` is the registry's `base-path`, and `checkout/checkout-flow.xml` is the flow definition path relative to that directory. The ID `checkout` is the name used to launch the flow via URL, independent of the filename.

## 3. Smallest Meaningful Flow Definition

**`/WEB-INF/flows/checkout/checkout-flow.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- The flow starts at the first state. -->
    <view-state id="start" view="checkout/start">
        <transition on="continue" to="review"/>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="start"/>
        <transition on="confirm" to="complete"/>
    </view-state>

    <end-state id="complete" view="checkout/complete"/>
</flow>
```

- `start` and `review` are *view-states*: the engine pauses and waits for the user to trigger an event from the HTML page.
- `continue`, `back`, and `confirm` are **event names**, not controller endpoint names.
- Each `transition` specifies a target state; `complete` is an *end-state* that terminates the running execution.

If the journey grows into multiple branches, you can add action states, decision states, or subflow states; the HTTP/MVC components in Section 1 remain unchanged.

### JSPs Firing Events to the Current Execution

**`/WEB-INF/views/checkout/start.jsp`:**

```jsp
<h1>Step 1: Start</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_continue">Continue</button>
</form>
```

**`/WEB-INF/views/checkout/review.jsp`:**

```jsp
<h1>Step 2: Review</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_confirm">Confirm</button>
</form>
```

**`/WEB-INF/views/checkout/complete.jsp`:**

```jsp
<h1>Complete</h1>
<p>The flow has ended.</p>
```

Web Flow provides the `flowExecutionUrl` variable so the form POSTs back to the **active execution**. Buttons named `_eventId_continue`, `_eventId_back`, and `_eventId_confirm` raise the events matching the transitions in the XML. When integrating with Spring Security, POST forms must also comply with the application's CSRF protection.

This example intentionally omits form data binding so the roles of the beans and events remain clear. For real forms, declare a flow model (for example via `<var>` and `view-state`'s `model`), configure binding/validation, and then perform business processing. Do not scatter multi-step navigation logic across individual controllers.

## 4. What Happens During a Request?

Assume the context path is `/shop` and `DispatcherServlet` handles `/`:

1. The user opens `GET /shop/checkout`. `DispatcherServlet` consults its `HandlerMapping` beans; `FlowHandlerMapping` recognizes the flow with ID `checkout`.
2. `FlowHandlerAdapter` delegates the request to `FlowExecutor`. The executor retrieves the definition from `flowRegistry`, creates a new execution, and enters the `start` state.
3. The view `checkout/start` resolves to `/WEB-INF/views/checkout/start.jsp`; Web Flow generates an execution-bound URL for the next form submission.
4. The user clicks **Continue**. The form sends a POST to `flowExecutionUrl` with event `continue`. The executor restores the execution and transitions `start → review`.
5. At `review`, **Back** raises the `back` event to return to `start`; **Confirm** raises the `confirm` event to move to `complete` and finish the flow.

```mermaid
stateDiagram-v2
    [*] --> start
    start --> review: continue
    review --> start: back
    review --> complete: confirm
    complete --> [*]
```

Distinguish between two kinds of identifiers: the **flow ID** (`checkout`) used to start a type of journey, and the **flow execution key** (embedded by Web Flow into the execution URL) used to locate the exact in-progress run. The URL that starts a flow and the URL that resumes a flow should not be assumed to always be identical.

## 5. Which Beans Are Required vs. Only Needed When Extending?

| Need | Component |
| --- | --- |
| Load one or more flow XML files | `flowRegistry` |
| Launch and resume flows | `flowExecutor` |
| Access flows through `DispatcherServlet` | `FlowHandlerMapping` and `FlowHandlerAdapter` |
| Use JSP / a Spring MVC `ViewResolver` as in the example | `InternalResourceViewResolver`, `MvcViewFactoryCreator`, `flowBuilderServices` |
| Model-based form binding and validation | Flow model, appropriate binding/validator mechanisms; configured additionally as needed |
| Invoke business services inside a flow | Regular Spring service beans referenced by expressions in the flow |
| Reuse a sub-journey | Subflow registered in the registry and invoked via `subflow-state` |

You do not need to create a separate `@Controller` for each `view-state`. MVC controllers can still serve endpoints outside the flow, while steps inside the flow are coordinated by Web Flow. Conversely, the four components in the first table **do not create UI or business logic by themselves**: the registry must still locate at least one valid flow definition.

### Scope and State Storage

The Spring beans configured above are typically singletons serving many concurrent sessions. Data belonging to a single user progressing through a form should live in an execution-appropriate scope, such as `flowScope` or `viewScope`, rather than in mutable fields on a singleton service. Web Flow ties executions to session management and execution keys; therefore, session timeouts, returning via an old URL, or using two browser tabs can affect flow restoration. Design appropriate error handling or a restart path when an execution expires.

## 6. Quick Verification and Common Troubleshooting

After loading the application context, verify step by step:

1. The context starts without namespace, class, or flow-file loading errors; the `flowRegistry` bean contains ID `checkout`.
2. `GET /checkout` (including the context path if applicable) returns the `start` page, not 404.
3. Clicking `continue` reaches `review`; clicking `back` returns; clicking `confirm` reaches the completion page.
4. Inspect the form `action` URL to verify it preserves the active execution; open a new session and test an expired session to confirm how expiration is handled.

| Symptom | First Thing to Check |
| --- | --- |
| `GET /checkout` returns 404 | Does `DispatcherServlet` handle that URL? Is `FlowHandlerMapping` inside the MVC context? Does the registry contain ID `checkout`? |
| Flow definition not found error | Check `base-path`, `flow-location path`, the flow ID, and readability of `checkout-flow.xml`. |
| Handler is found but request fails to execute | Check the `FlowHandlerAdapter` bean, its `flowExecutor` reference, and library compatibility. |
| Missing JSP or wrong view rendered | Check `view="checkout/start"`, `ViewResolver`, `MvcViewFactoryCreator`, and the actual files under `/WEB-INF/views/`. |
| Event does not trigger transition | Match the `_eventId_*` parameter name in the form against the `on` attribute of `transition` in the current state. |
| Resuming an older flow fails | Check the execution key, session timeout, whether the flow has already ended, or whether a stale page was reopened. |

**Implementation principle:** first establish the full chain **registry → executor → mapping/adapter → view**, and only then add model binding, validation, business services, scopes, and subflows. That way, if a screen fails to advance, you can isolate whether the issue is in MVC configuration, execution restoration, or the flow transition itself.
