# FlowHandlerMapping and Flow URL Recognition in Spring MVC

When integrating **Spring Web Flow (SWF)** with Spring MVC, users typically only see a path like `/registration`. Behind that URL, Spring MVC needs to determine that the request belongs to a **registered flow**, pass it to the flow execution engine, and route the user to the appropriate `view-state`. The component connecting the HTTP entry point to the flow is **`FlowHandlerMapping`**, typically working alongside **`FlowHandlerAdapter`** and **`FlowExecutor`**.

This lesson belongs to the **Spring MVC Integration** chapter of the **SPRING_WEB_FLOW** module, focusing on modeling multi-step journeys with **states, events, transitions, and subflows** instead of writing branching navigation logic inside controllers. We will trace an HTTP request to a flow definition, distinguish three commonly confused identifiers—**flow ID, flow execution key, and event ID**—and examine how mapping interacts with controllers, form binding, sessions, and error handling.

## 1. Why Does Spring MVC Need FlowHandlerMapping?

In traditional Spring MVC, `DispatcherServlet` receives a request and queries its `HandlerMapping` instances to find an appropriate handler. A URL like `/users/new` can be handled by a `@GetMapping` method in a controller.

In Spring Web Flow, a multi-step registration journey might pass through:

```mermaid
flowchart LR
    A["contact\nContact Information"] -->|"next"| B["address\nAddress"]
    B -->|"next"| C["review\nConfirmation"]
    B -->|"back"| A
    C -->|"back"| B
    C -->|"confirm"| D["completed"]
```

Instead of creating `/contact`, `/address`, and `/review` controllers to manually decide the next page and store data in the session, we let Spring Web Flow orchestrate the states. However, HTTP requests must still pass through Spring MVC. `FlowHandlerMapping` enables **`DispatcherServlet` to recognize that a URL represents a flow**, locate the registered flow, and return the corresponding handler.

Integration diagram:

```mermaid
flowchart TD
    R["GET /registration"] --> DS["DispatcherServlet"]
    DS --> HM["List of HandlerMappings"]
    HM --> FHM{"FlowHandlerMapping\nMatching flow?"}
    FHM -->|"Yes"| FH["FlowHandler"]
    FHM -->|"No"| OTHER["Other HandlerMapping\nController, resources..."]
    FH --> FHA["FlowHandlerAdapter"]
    FHA --> FE["FlowExecutor"]
    FE --> FD["FlowDefinition\nstate + transition"]
    FD --> VIEW["View rendering / redirect"]
    VIEW --> RES["HTTP response"]
```

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| `DispatcherServlet` | Common entry point of Spring MVC; finds a handler and invokes an adapter |
| `FlowHandlerMapping` | Recognizes request URLs corresponding to a registered flow |
| `FlowDefinitionRegistry` | Stores flow definitions and IDs for lookup |
| `FlowHandler` | Handler representing a flow at the MVC boundary |
| `FlowHandlerAdapter` | Allows Spring MVC to execute a `FlowHandler` via SWF |
| `FlowExecutor` | Launches, resumes, transitions between states, and ends flow executions |
| View resolver / renderer | Renders a `view-state` into the HTTP response content |

**Core point:** `FlowHandlerMapping` resolves **which flow this request belongs to**; `FlowExecutor` resolves **which state the current execution is in and what the next event will do**.

## 2. Distinguishing Flow ID, Execution Key, State ID, and Event ID

A URL can contain multiple parts, and each part carries a different meaning.

| Concept | Example | Managed by? | Used for? |
|---|---|---|---|
| Flow ID | `registration` | Flow registry configuration | Selecting the journey definition |
| Request path | `/registration` | MVC, URL handler, and servlet mapping | Determining which URL triggers the flow |
| Execution key | `execution=<opaque-key>` | SWF execution repository | Resuming a specific flow run |
| State ID | `contact`, `review` | Flow definition | Identifying the current screen/state |
| Event ID | `next`, `back`, `confirm` | Request/action and transitions | Signaling an action so the flow transitions |

Suppose a user visits:

```http
GET /my-app/registration HTTP/1.1
Host: localhost:8080
```

`my-app` may be the application's context path; `registration` is the path resolved by the handler mapping into a flow ID according to configuration. When SWF creates a new execution, the returned page contains the **execution continuation URL**. Illustrative example:

```text
/my-app/registration?execution=e1s1
```

The value `e1s1` is only an **example of the key format**; do not construct or hardcode it manually. SWF and the repository determine the actual value. After a transition, the execution key may change depending on snapshot/history configuration.

If the form submits a `_eventId_next` button, the request represents the `next` event. The name `next` is neither a flow ID nor a state ID. The XML defines transitions to interpret that event.

### Why Separate These Concepts?

- **Flow ID** locates the *blueprint* of the journey.
- **Execution key** locates a *specific running instance* holding live data.
- **State ID** is a point within the journey managed by SWF.
- **Event ID** is an action asking SWF to process a step.

A single user can open **two executions of the same `registration` flow**. Both share the same flow ID but have different execution keys and can hold separate drafts. Therefore, session data should not be keyed solely by the flow name.

## 3. Configuring FlowHandlerMapping via XML

For a Spring MVC application using XML configuration and a compatible Spring Web Flow 2.x version, the configuration pattern usually consists of three parts: registering flows, configuring the executor, and wiring the executor into Spring MVC.

Example Spring configuration file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           http://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config
           http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <!-- 1. Define which flows can be recognized by ID. -->
    <webflow:flow-registry id="flowRegistry">
        <webflow:flow-location
            id="registration"
            path="/WEB-INF/flows/registration/registration.xml"/>
    </webflow:flow-registry>

    <!-- 2. Engine that executes registered flows. -->
    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry"/>

    <!-- 3. Spring MVC recognizes flow URLs. -->
    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
        <property name="flowRegistry" ref="flowRegistry"/>
        <property name="order" value="0"/>
    </bean>

    <!-- 4. Spring MVC delegates FlowHandler to the executor. -->
    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor"/>
    </bean>
</beans>
```

**Explanation of each part:**

1. `<webflow:flow-location>` maps the ID `registration` to the flow's XML file. This is a **definition**, not a request URI.
2. `<webflow:flow-executor>` creates the engine coordinating flow runs; it needs the registry to know which flow definitions can be executed.
3. `FlowHandlerMapping` is given the **same registry** to determine whether a request points to a registered flow.
4. `FlowHandlerAdapter` enables Spring MVC to invoke SWF's handler through the executor.

The configuration above assumes the beans are loaded in the exact **web application context** used by `DispatcherServlet` to look up `HandlerMapping` and `HandlerAdapter` beans. If the configuration only exists in a context inaccessible to MVC or is excluded from component scan/import, the URL can still return 404 even when the flow XML file is present on the classpath.

**There is no single mandatory URL for every project.** With `DefaultFlowUrlHandler`, the lookup path from the request is typically interpreted as the flow ID, though the outcome also depends on the context path, servlet mapping, and how flows are registered. The `/registration` example here assumes an appropriate application/servlet mapping. Always verify actual project URLs using HTTP requests and mapping logs during integration.

### Working with Multiple Flows

If you have both registration and checkout journeys, you can register them explicitly:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="registration"
        path="/WEB-INF/flows/registration/registration.xml"/>
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout.xml"/>
</webflow:flow-registry>
```

The registry holds two definitions, but **that does not mean** `/registration/contact` or `/checkout/pay` automatically become standalone endpoints. `contact` and `pay` are merely state IDs inside a flow. When the user moves from one state to another, SWF usually continues via the flow's own execution URL.

Large projects can use pattern-based registration for multiple flows, but you must check **the IDs generated from the directory structure**. Do not rename or move flow files while assuming old URLs remain compatible.

## 4. A Minimal Flow XML for Observing URLs

Example `/WEB-INF/flows/registration/registration.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="contact"
                view="registration/contact"
                model="draft">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review"
                view="registration/review"
                model="draft">
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="confirm" to="completed"
                    bind="false" validate="false"/>
    </view-state>

    <end-state id="completed" view="registration/completed"/>
    <end-state id="cancelled" view="registration/cancelled"/>
</flow>
```

Key observation: even when the flow transitions from `contact` to `review`, **`FlowHandlerMapping` still identifies the `registration` definition via the flow URL**. Whether the active state is `contact` or `review` is managed by `FlowExecutor` and the execution repository.

`draft` is created and lives in the execution's flow scope; `view-state` specifies the model for form binding. `FlowHandlerMapping` does **not** populate `draft.email`, run validators, or choose transitions. It only handles handler recognition at the MVC boundary.

For a complete exercise, you need to provide the `RegistrationDraft` class, view templates, and required beans. The flow example above demonstrates routing and does not model data persistence or final business checks.

## 5. Request Flow: GET to Start, POST to Resume

Let's follow two consecutive requests in a journey:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant MVC as DispatcherServlet
    participant Mapping as FlowHandlerMapping
    participant Adapter as FlowHandlerAdapter
    participant Engine as FlowExecutor

    Browser->>MVC: GET /registration
    MVC->>Mapping: Find handler for path
    Mapping-->>MVC: FlowHandler registration
    MVC->>Adapter: Handle FlowHandler
    Adapter->>Engine: Launch new flow
    Engine-->>Browser: Render contact + execution URL

    Browser->>MVC: POST action URL + next event + input
    MVC->>Mapping: Identify registration flow
    Mapping-->>MVC: FlowHandler registration
    MVC->>Adapter: Handle flow request
    Adapter->>Engine: Resume execution by key
    Engine->>Engine: Bind, validate, transition
    Engine-->>Browser: Render review or contact with errors
```

### Initial Request

The user sends `GET /registration`. If the request is mapped and has no execution key to resume an existing execution, SWF launches the corresponding journey according to the system's processing rules. Flow variables are initialized, the initial state is entered, and the view is rendered.

**Note:** A GET request containing an execution key can mean **resuming or re-rendering** an execution rather than starting a new one. Do not rely solely on the HTTP method to infer launch vs. resume behavior; the presence and validity of the key also matter.

### Subsequent Request

The HTML form receives the flow continuation URL from SWF and submits the event along with form data:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form id="contactForm"
           method="post"
           action="${flowExecutionUrl}"
           modelAttribute="draft">

    <label for="email">Email</label>
    <form:input id="email" path="email"/>
    <form:errors path="email" cssClass="field-error"/>

    <button type="submit" name="_eventId_next">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

In this JSP, `flowExecutionUrl` points to the current execution, typically including the execution identifier generated by SWF. `_eventId_next` fires the `next` event; `_eventId_cancel` fires the `cancel` event. Event parameter naming can follow SWF conventions, such as `_eventId` with the corresponding event value, as long as it is consistent with the current configuration and view.

When integrating Spring Security, ensure the CSRF token mechanism matches the form renderer and filter chain. The JSP example above only illustrates the relationship between the **action URL** and **event**; real applications must verify CSRF and authorization for every business action.

### Do Not Hardcode the Execution Key

A common mistake:

```html
<!-- Example to avoid: hardcoded key -->
<form action="/registration?execution=e1s1" method="post">
```

The key `e1s1` may not exist, may belong to another execution, or may become stale when the repository creates a new snapshot. Let the framework generate the URL and retrieve that value when rendering forms or running HTTP tests.

## 6. How URLs Are Recognized

To visualize the lookup process, consider an application with context path `/my-app` and `DispatcherServlet` mapped according to standard conventions.

| Browser-visible request | Typical role | What to verify |
|---|---|---|
| `GET /my-app/registration` | Enter the `registration` flow | Context path and lookup path are correct |
| `POST /my-app/registration?execution=...` | Resume existing execution | Valid key, same session, and valid event |
| `GET /my-app/checkout` | Enter the `checkout` flow if registered | ID exists and URL handler recognizes it |
| `GET /my-app/registration/review` | Does not automatically mean state `review` | Is there a separate mapping? |
| `GET /my-app/api/registration` | May belong to another REST controller | Mapping order and endpoint ownership |
| `GET /my-app/assets/app.css` | Static resource | Flow mapping should let resource mapping handle it |

Exact addresses depend on `contextPath`, `servletPath`, servlet mapping, reverse proxy, and the active `FlowUrlHandler`. For example, if the servlet is mapped under `/ui/*` instead of `/`, the browser-visible URL and the path segment interpreted by the URL handler can differ; never infer them directly from the XML filename.

### Where Does FlowUrlHandler Fit In?

`FlowHandlerMapping` uses SWF's URL handling mechanism, usually `DefaultFlowUrlHandler`, to resolve the flow ID from the request. `FlowUrlHandler` is also involved in creating flow launch URLs and execution continuation URLs.

When custom URL rules are needed (for example, mapping `/journeys/registration` to ID `registration`), the application can supply a **custom `FlowUrlHandler`** compatible with the SWF version, configured consistently across both handler recognition and flow URL generation.

Pay attention to **symmetry**:

- The initial request must map to the right flow ID.
- The continuation URL generated by the flow must map back to the same flow and execution.
- Redirects, query parameters, and execution keys must be preserved through proxies or custom URL rewrites.

If you change the path in `FlowHandlerMapping` while continuation URL generation still emits the old format, users may open the first step and fail immediately upon clicking `next`.

## 7. Relationship with @RequestMapping, @GetMapping, and Handler Ordering

Spring MVC can register multiple `HandlerMapping` beans. They are evaluated in **priority order**; normally a **smaller `order` value means higher priority**. In the section 3 configuration, `FlowHandlerMapping` has `order=0` to illustrate one specific choice.

However, a project might also contain:

```java
@Controller
class RegistrationController {

    @GetMapping("/registration")
    String registration() {
        return "registration/start";
    }
}
```

If flow ID `registration` is registered at the same time, you have created **two candidates** for the same URL. The result depends on which mapping is evaluated and returns a handler first. This can lead to unexpected behavior when adding libraries, upgrading Spring MVC, or changing bean configuration.

**Design should clarify endpoint ownership:**

- If `/registration` is the Spring Web Flow entry point, let the flow own the multi-step journey.
- If a REST API is needed, assign a separate path such as `/api/registrations` and let `@RestController` handle it.
- If an intro page is needed before starting the flow, use a separate URL linking to the flow's entry URL.

Do not rely on "whichever mapping happens to win" as the application's contract. In integration tests, verify the actual handler and returned content, not just that the URL does not return 404.

### When FlowHandlerMapping Cannot Find a Flow

A standard `FlowHandlerMapping` only recognizes URLs it resolves to a registered flow. If no matching flow exists, Spring MVC continues checking other mappings. If no mapping accepts the request, the application returns the appropriate error, typically **404 Not Found**.

This differs from **finding the flow but receiving an invalid execution key**: the latter belongs to execution recovery logic and may lead to an exception, an expired-session page, or a configured redirect. Distinguish these two causes during diagnosis.

## 8. Why States and Subflows Are Not Standalone URLs

Suppose a flow has three view-states:

```xml
<view-state id="contact" view="registration/contact" ... />
<view-state id="address" view="registration/address" ... />
<view-state id="review" view="registration/review" ... />
```

There is no rule that the framework automatically creates:

```text
/registration/contact
/registration/address
/registration/review
```

for each state. By default, **a flow execution determines the current state**; the browser continues via the execution URL/key. A user manually editing the URL to `/registration/review` is not a valid way to jump to the confirmation step.

With **subflows**, a parent flow can call another flow using `subflow-state`. A subflow has its own inputs, outputs, and lifecycle. Calling a subflow inside an execution does not mean every state inside it should be exposed as a public endpoint.

A flow definition can be registered for use as a subflow, while **direct URL invocation** and security policies must be configured and verified appropriately. Never rely on hiding URLs to protect operations: services must authenticate users and verify business permissions before mutating data.

## 9. Handling Errors During Mapping or Execution Resumption

Errors can be grouped into three layers corresponding to three places in the request pipeline:

| Where it happens | Symptom | What to inspect |
|---|---|---|
| Spring MVC / HandlerMapping | `GET /registration` returns 404 | Registry ID, URL lookup, servlet mapping, context path, mapping order |
| HandlerAdapter / FlowExecutor / repository | Flow opens but subsequent POST fails | Is adapter/executor registered? Is key valid? Is session intact? |
| Binding / validation / action / view | Entered flow but stuck on state, render error, or business error | Field names, event ID, validator, view resolver, Spring beans, and exception handler |

### 404 Immediately When Opening the Flow

Check in order:

1. Does `DispatcherServlet` receive this URL?
2. Is `FlowHandlerMapping` registered in the MVC context?
3. Does the URL handler resolve the exact ID `registration`?
4. Does `flowRegistry` actually contain that flow ID?
5. Did another mapping handle the request earlier and return 404?

The existence of `registration.xml` is **not sufficient** to prove that the flow is registered under the right ID.

### First Step Opens, but POST Returns an Error Page

Check whether the form `action` uses the current `flowExecutionUrl`, whether the execution key is passed intact, and whether the session is preserved across both requests. If requests pass through a reverse proxy, check rewrite/forward rules to ensure the query string is not dropped and the path is not altered.

### POST Does Not Advance the Step Despite No HTTP Error

The submit button may be sending the wrong event (`_eventId_go` while the XML only defines transition `next`), or validation may be keeping the execution on the current state. Do not immediately blame `FlowHandlerMapping`: mapping succeeded if the request reached the flow. Inspect events and view messages next.

### 403 on POST Request

If Security/CSRF is enabled, a POST missing a token or lacking permissions may be blocked **before** SWF's handler runs. This is a filter-level error/protection mechanism, distinct from flow ID lookup failure.

### 500 When Transitioning to a New State

The flow may transition properly while the view resolver cannot locate `registration/review`, or an action invokes a missing bean. To troubleshoot, read the exception and logs for that exact request. Do not alter URL mappings to mask rendering or bean errors.

## 10. Testing Flow Recognition at the MVC Layer

This lesson requires two complementary types of checks:

1. **Flow execution tests**: launch the flow directly, trigger events, and assert states, `flowScope`, and transitions. This proves the flow definition handles the journey accurately.
2. **HTTP integration tests**: send GET/POST through Spring MVC, verifying URLs, handler mapping, form actions, execution keys, sessions, security, and HTML/redirects. This proves external requests actually reach the right flow.

A flow engine test like `startFlow()` followed by `signalEvent("next")` can PASS while `GET /registration` returns 404 due to a missing `FlowHandlerMapping`. Therefore, **flow definition tests do not replace endpoint tests**.

### MockMvc Test Skeleton

With an appropriate servlet configuration, tests can be structured around `MockMvc`:

```java
// Example test structure using the Spring MVC test framework.
// Spring config, imports, security, and helpers depend on the project.

@SpringBootTest
@AutoConfigureMockMvc
class RegistrationRoutingIT {

    @Autowired
    MockMvc mvc;

    @Test
    void flowEntryIsHandled() throws Exception {
        MvcResult result = mvc.perform(get("/registration"))
                .andReturn();

        // Verify the actual status, redirect, or view
        // per the application's contract. Also verify
        // the request entered the registration flow.
        int status = result.getResponse().getStatus();
        assertThat(status).isBetween(200, 399);
    }

    @Test
    void unrelatedUrlIsNotRecognizedAsRegistrationFlow()
            throws Exception {
        mvc.perform(get("/unknown-flow-path"))
                .andExpect(status().isNotFound());
    }
}
```

This is an **illustrative sketch**, not a standalone runnable test class. `assertThat` and test annotations require appropriate imports/dependencies; `/unknown-flow-path` should only expect 404 if the real project does **not** register any mapping, fallback, or resource handler matching that path. With redirects, a 3xx result only confirms initial HTTP handling and does not prove the target flow rendered successfully.

A stronger test includes **flow-specific assertions**: view name, model attributes, form/event names, URLs containing an execution key, or HTML content. Depending on the renderer, inspect `forwardedUrl`, `view().name`, `ModelAndView` details, or the response body.

**Note on JSP:** `MockMvc` may only record a forward to a JSP **without executing the JSP to produce HTML**. If you need to assert rendered JSP HTML, use an appropriate integrated servlet environment/embedded server. With directly rendered template engines (such as Thymeleaf) and full configuration, `MockMvc` can inspect actual HTML output.

### Testing the GET → POST Sequence

Key tests should:

1. GET the flow entry URL and capture the server-created session.
2. Extract the action/execution URL from the response rather than fabricating a key.
3. POST to that exact URL with `_eventId_next`, form data, session, and CSRF token if required.
4. Follow any redirect; verify the result moved to the next state.
5. Send `_eventId_back` and assert returning to the previous state while preserving data.
6. Launch a second flow execution in the same session and assert the two flows' data do not interfere.

If JSPs are rendered outside `MockMvc`, use an HTTP client against an embedded servlet container to extract the real form action. If the application issues a new execution key after every state transition, tests must extract **the new URL from each subsequent response**.

### Essential URL Test Matrix

| ID | Request | What to prove |
|---|---|---|
| M01 | `GET /registration` | Handler resolves the right flow ID and opens the initial state |
| M02 | `GET /checkout` | Another flow is not mistakenly mapped to `registration` |
| M03 | `GET /unknown-flow-path` | Mapping does not swallow unregistered URLs |
| M04 | `POST /registration?execution=...` | Resumes the right execution, receives events and binding |
| M05 | POST with missing/invalid execution key | Handles execution errors per application policy |
| M06 | POST without CSRF token | Rejected when security requires it |
| M07 | Two executions in the same session | Two independent drafts |
| M08 | URL under a different context/servlet path | Path resolves properly in the deployment environment |
| M09 | Request to another controller URL | Not accidentally intercepted by flow mapping |
| M10 | Redirect/forward through a proxy | Flow continuation URL preserves full path and query |

## 11. Deploying with Spring Boot and Configuration Differences

Spring Boot simplifies Spring MVC setup, but do not assume that adding the Spring Web Flow dependency causes **all flows to be automatically registered and recognized**. Depending on the versions of Spring Web Flow, Spring Framework, and application configuration, you may need to explicitly declare the registry, executor, mapping, and adapter beans.

An equivalent conceptual Java configuration:

```java
// Example bean registration snippet; registry and executor
// must be created/configured beforehand per the SWF version's API.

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
```

In complete code, add the corresponding imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;
```

How `FlowDefinitionRegistry`, `FlowExecutor`, and builder services are created in Java config also depends on the library version; consult the actual API used in your project when implementing. What stays constant is that **the mapping uses the registry containing flow definitions; the adapter uses the executor that runs those definitions**.

In addition, check compatibility among Spring Framework, Jakarta/Javax Servlet, Spring Boot, and Spring Web Flow versions. An incompatible dependency can trigger class-loading or servlet API failures at startup. That is a library compatibility issue and cannot be solved by changing URLs alone.

## 12. Designing Operable URLs

When naming flows and URLs, clearly answer three questions:

- **Where is the public entry point of the journey?** For example `/registration`.
- **How is the flow ID derived from the path?** By default under the active URL handler rules or via custom mapping?
- **How are execution continuation URLs generated?** Do they preserve session, execution key, and required query parameters through reverse proxies?

Several principles:

1. Reserve a clear namespace for flows when the application has many APIs/controllers; for instance `/flows/registration` **only if the URL handler and registry configuration actually support that path**.
2. Avoid URL collisions with `@RequestMapping`, static resources, and management endpoints.
3. Do not put state IDs into URLs as a "shortcut" to bypass validation. SWF alone determines valid states.
4. Do not treat the execution key as user authentication. Endpoints still require session, CSRF, and authorization checks.
5. Do not confuse view rendering paths (such as `registration/contact`) with the flow's public URL.
6. Use framework-generated URLs for forms and redirects; avoid appending query strings manually.
7. Test both locally and in environments with different context paths, servlet mappings, or reverse proxies.

### Security and Navigation

Flow mapping is only **HTTP routing**. It cannot substitute for security. A request can have its event or fields tampered with, or be sent directly to an endpoint. Applications need:

- Spring Security/filter chain for authentication, CSRF, and URL policies.
- Authorization checks in actions/services for the current user.
- Per-state binder whitelists to prevent modifying unauthorized fields.
- Validation and business invariant checks before persisting data.
- Safe handling of requests with expired, stale, or invalid execution keys.
- Appropriate transactions and idempotency for operations with side effects.

Even when a flow is recognized properly, data and authorization errors can still occur at deeper layers. Tests should verify each boundary independently.

## 13. Hands-On Exercise: Adding a Scheduling Flow Alongside Existing Controllers

Suppose an application has:

```text
GET  /api/appointments       -> REST controller
POST /api/appointments       -> REST controller
GET  /home                   -> MVC controller
GET  /appointment-wizard     -> Spring Web Flow
```

Design an `appointment-wizard` flow with three states:

1. `selectService`: choose a service.
2. `selectTime`: choose a time slot.
3. `review`: confirm details.

**Implementation requirements:**

1. Create a flow XML with `next`, `back`, `cancel`, and `confirm` transitions.
2. Register the flow ID and path to the XML in `FlowDefinitionRegistry`.
3. Configure `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter`.
4. Choose the flow's public URL and ensure no conflict with the two REST endpoints.
5. In the first view, render the form `action` using the execution URL provided by SWF.
6. Submit `_eventId_next`, verify bound data and proper state transition.
7. Click `back`, confirming data from the previous step is retained in the same execution.
8. Send a request with a stale/expired execution key and verify how the application handles it.
9. Write HTTP tests proving `/home` and `/api/appointments` are still handled properly by MVC.
10. Start a second flow in the same session to verify the two executions' data remain isolated.

**Intentional error experiment:** Register flow ID `appointment-wizard`, but make the form POST to `/appointment-wizard/review`. Predict and verify the behavior when the URL handler does not recognize that path as a matching flow. Then fix the form to use the SWF-generated execution continuation URL.

### Review Questions

**1. Does `FlowHandlerMapping` itself decide to transition from `contact` to `review`?** No. It identifies the flow handler from the URL; state transitions belong to `FlowExecutor` and transition definitions.

**2. If `/registration` is mapped properly but POST still fails to advance, what should you check?** Check the action URL/execution key, event parameter, validation, and session before concluding the mapping is wrong.

**3. What does `FlowHandlerAdapter` need to handle a flow?** It needs a properly configured `FlowExecutor` to launch/resume executions.

**4. Why shouldn't you assume each state gets its own public URL?** States are internal stages within an execution; public paths are determined by handler mapping and the URL handler.

**5. What happens if `@GetMapping("/registration")` exists alongside flow ID `registration`?** A responsibility collision can occur for the same URL. Check handler mapping order and design so only one mechanism owns that endpoint.

**6. Do two users accessing the same flow ID share the same draft?** Not under standard flow-scope design: each execution holds its own state/data. Preserve sessions and execution keys properly so sessions never mix.

## 14. Checklist When Integrating Flow URLs with Spring MVC

- [ ] The flow is registered in the registry with the exact ID.
- [ ] `FlowHandlerMapping` sees the registry containing that definition.
- [ ] `FlowHandlerAdapter` has a valid executor.
- [ ] Mapping/adapter beans live in the MVC configuration used by `DispatcherServlet`.
- [ ] Public URLs are verified against the actual context path and servlet mapping.
- [ ] No unintended competing controller or static handler exists.
- [ ] Forms use the framework-generated flow execution URL and proper event names.
- [ ] Sessions and execution keys are preserved across requests and redirects.
- [ ] Steps requiring binding/validation work; back/cancel are not unexpectedly blocked.
- [ ] Handling is in place for expired sessions/keys and exceptions.
- [ ] Spring Security, CSRF, and authorization are tested at the appropriate layers.
- [ ] HTTP integration tests prove real routing, complementing flow execution tests.

**Key reminder:** `FlowHandlerMapping` is the bridge from **Spring MVC URLs** to **Spring Web Flow definitions**. It determines *which flow* should be processed; `FlowHandlerAdapter` and `FlowExecutor` handle *which run, which state, and which event*. Once you clearly distinguish flow ID, execution key, and event ID, you will configure URLs, design multi-step forms, diagnose 404/403/500 errors, and write integration tests far more accurately.
