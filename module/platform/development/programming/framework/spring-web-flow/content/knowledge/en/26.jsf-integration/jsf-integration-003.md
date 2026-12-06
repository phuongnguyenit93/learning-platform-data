# Initializing FacesServlet and Routing Through DispatcherServlet

In a standard **JavaServer Faces (JSF)** application, the browser sends requests to `FacesServlet` to execute the JSF lifecycle: restoring the component tree, applying request values, validation, updating the model, invoking actions, and rendering the page. When integrating JSF with **Spring Web Flow**, routing has an important nuance: **flow URLs can be handled by Spring MVC's `DispatcherServlet`**, while **`FacesServlet` still needs to be initialized to provide the JSF infrastructure**.

This is the focus of **"Initializing FacesServlet and Routing Through DispatcherServlet"** in the **JSF Integration** chapter of the **SPRING_WEB_FLOW** module. The goal is to understand exactly which servlet receives a request, how flow execution is started/resumed, how JSF participates in view rendering, and why configuring both servlets unintentionally easily causes navigation, validation, state, or Ajax errors.

After this lesson, you will be able to:

1. Explain the distinct roles of `FacesServlet`, `DispatcherServlet`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor`.
2. Initialize the JSF runtime without letting `FacesServlet` hijack URLs meant for flows.
3. Register flows and Spring Faces/JSF integration compatible with the version in use.
4. Create a flow using Facelets (`.xhtml`) and action outcomes mapped to Web Flow events.
5. Read HTTP/JSF/Ajax traffic to determine whether an error belongs to servlet mapping, lifecycle, flow execution, or view rendering.
6. Test navigation, binding/validation, scopes, access permissions, and recovery when an execution expires.

> **Version note:** examples distinguish `javax.faces.*` / `javax.servlet.*` (legacy Java EE/JSF) from `jakarta.faces.*` / `jakarta.servlet.*` (modern Jakarta EE). Artifacts, Spring Faces classes, and Web Flow configuration vary by generation; before using them, choose a compatible combination of **Spring Framework – Spring Web Flow – Spring Faces – JSF implementation – Servlet container**. The configurations below are learning templates and starting points, not guarantees to run verbatim on every Spring Boot version.

## 1. Two servlets do not mean one request must run through both

A pure JSF application typically follows this path:

```mermaid
flowchart LR
    A["Browser"] --> B["FacesServlet"]
    B --> C["JSF lifecycle"]
    C --> D["Facelets / Component Tree"]
    D --> A
```

A Spring Web Flow application using JSF views can follow a different path:

```mermaid
flowchart LR
    A["Browser: /registration"] --> B["DispatcherServlet"]
    B --> C["FlowHandlerMapping"]
    C --> D["FlowHandlerAdapter"]
    D --> E["FlowExecutor"]
    E --> F["Spring Faces / JSF integration"]
    F --> G["JSF Facelets view"]
    G --> A
    H["Initialized FacesServlet"] -. "JSF runtime / infrastructure" .-> F
```

What must be distinguished: the second diagram **does not** have a mandatory HTTP arrow from `DispatcherServlet` to `FacesServlet`. The two servlets are **two independent entry points** of the servlet container; servlet mappings determine which servlet receives a given HTTP request. When a flow is routed to `DispatcherServlet`, Spring Faces integrates with JSF to create `FacesContext`, process components/views, and render the appropriate output, rather than forwarding the request through `FacesServlet` as an intermediate controller.

| Component | Primary responsibility | Directly receives flow URLs? |
| --- | --- | --- |
| `FacesServlet` | Initializes and provides the traditional entry point for the JSF runtime; directly processes URLs mapped to it | Not necessarily; with flow-driven JSF, it may only be used to initialize JSF |
| `DispatcherServlet` | Spring MVC front controller | Yes, if flow URLs are handled by servlet mapping and handler mapping |
| `FlowHandlerMapping` | Finds the flow definition matching the request/flow ID | Yes, at the Spring MVC layer |
| `FlowHandlerAdapter` | Uses `FlowExecutor` to launch/resume flows | Yes, after mapping selects the handler |
| `FlowExecutor` | Executes states, events, transitions, and manages executions | Not an HTTP servlet |
| `JsfViewFactoryCreator` | Creates JSF views compatible with Web Flow | No, belongs to the view layer |
| `FlowFacesContextLifecycleListener` | Helps manage `FacesContext` while executing a flow | No, it is a Web Flow listener |

Depending on the project, Spring Faces classes may be configured differently or may no longer be present in a newer version combination. Without the matching dependencies/implementations, declaring the servlets alone cannot render Facelets through Web Flow.

## 2. Understand servlet mappings before writing web.xml

The servlet container determines the HTTP handler from `url-pattern` rules. For example:

- `/` is the default mapping, often assigned to Spring MVC's `DispatcherServlet`.
- `/faces/*` is a path-prefix mapping, usable for direct JSF access.
- `*.xhtml` is an extension mapping, common in traditional JSF.
- `/api/*` may belong to another servlet if the project uses multiple front controllers.

One key detail in servlet mapping rules: **exact mapping**, **longest path-prefix mapping**, **extension mapping**, and **default mapping** have specific precedence rules. The servlet declared first in `web.xml` does not automatically receive requests first.

For example:

| Request | Applied mapping in the sample configuration | Result |
| --- | --- | --- |
| `GET /registration` | DispatcherServlet `/` | Spring MVC can resolve flow `registration` |
| `POST /registration?execution=...` | DispatcherServlet `/` | Resumes flow execution |
| `GET /faces/help.xhtml` | FacesServlet `/faces/*` if declared | Handled directly by JSF |
| `GET /assets/site.css` | Depends on static resource handler configuration | Not automatically a flow view-state |
| `GET /registration.xhtml` | May be matched by `*.xhtml` if FacesServlet uses extension mapping | **Not equivalent** to flow URL `/registration` |

If you map `FacesServlet` to `*.xhtml` and then use `/registration.xhtml` as the flow URL, requests may go straight to `FacesServlet`, bypassing Spring MVC's `FlowHandlerMapping`. Therefore, plan your **URL namespace**: URLs used to launch/resume flows must not be intercepted by the JSF servlet.

## 3. Initialize FacesServlet while letting DispatcherServlet handle flows

A Java web application deployed to a servlet container can use a `web.xml` like the following (example for **Jakarta Servlet 6 / Jakarta Faces**; use compatible artifacts):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <!-- Spring MVC is the HTTP entry point for Web Flow URLs. -->
    <servlet>
        <servlet-name>springDispatcher</servlet-name>
        <servlet-class>
            org.springframework.web.servlet.DispatcherServlet
        </servlet-class>
        <load-on-startup>2</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>springDispatcher</servlet-name>
        <url-pattern>/</url-pattern>
    </servlet-mapping>

    <!-- Initializes the JSF runtime; flow requests do not need to enter this servlet. -->
    <servlet>
        <servlet-name>Faces Servlet</servlet-name>
        <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
        <load-on-startup>1</load-on-startup>
    </servlet>

</web-app>
```

Meaning:

1. `springDispatcher` is mapped to `/` to receive flow URLs such as `/registration`.
2. `FacesServlet` is declared with `load-on-startup` so the JSF runtime is ready before a JSF view is used. This is the standard pattern in traditional Spring Faces/Web Flow documentation.
3. The example intentionally **does not** map flow URLs to `FacesServlet`.
4. `load-on-startup` does not automatically route an HTTP request through both servlets; it only affects initialization.

**Deployment note:** with some JSF implementations/containers, `jakarta.faces.resource` resources or JSF pages outside flows may need an appropriate `FacesServlet` mapping, such as `/faces/*`. In that case, add a separate mapping and test the actual resource URLs. Some modern JSF implementations have their own auto-configuration/`ServletContainerInitializer`; avoid letting auto-registration run alongside duplicate servlet declarations without knowing which servlet name and mapping are active.

If the application uses the legacy stack, the servlet class in `web.xml` is:

```xml
<servlet-class>javax.faces.webapp.FacesServlet</servlet-class>
```

That is an **alternative for the `javax` stack**, not a second servlet to register alongside `jakarta.faces.webapp.FacesServlet`.

### When does FacesServlet need a mapping?

There are two distinct needs:

- **Only rendering JSF views inside flows:** you need the JSF runtime and Spring Faces integration. Requests continuing flows travel through `DispatcherServlet`. Avoid adding a JSF mapping that hijacks flow URLs.
- **Also serving non-flow JSF pages:** you may need a dedicated JSF URL area (e.g., `/faces/*`) for `FacesServlet`. JSF resource URLs must also be checked in the Network tab to confirm the mapping works.

If adding a mapping:

```xml
<!-- Use only when the project truly has standalone JSF paths. -->
<servlet-mapping>
    <servlet-name>Faces Servlet</servlet-name>
    <url-pattern>/faces/*</url-pattern>
</servlet-mapping>
```

Do not add this mapping and then assume `/registration` links will automatically run through JSF. Flow URLs still belong to `DispatcherServlet`; a standalone page under `/faces/*` uses direct JSF lifecycle and navigation unless explicitly connected to Web Flow.

## 4. Configuring Spring MVC to receive flow URLs

A `/` servlet mapping only guarantees requests reach `DispatcherServlet`. Spring MVC also needs to know **which handler** is responsible for the corresponding flow ID. Two key beans are `FlowHandlerMapping` and `FlowHandlerAdapter`.

Illustrative routing:

```text
GET /registration
      |
      v
DispatcherServlet
      |
      v
FlowHandlerMapping -> looks up FlowDefinitionRegistry["registration"]
      |
      v
FlowHandlerAdapter -> FlowExecutor.launchExecution("registration")
      |
      v
view-state "enterDetails" -> renders JSF Facelets view
```

When the user sends the next event, the path is similar, except `FlowExecutor` **resumes** the existing execution instead of launching a new one. Execution keys/URLs are managed by Web Flow; never construct key strings manually to invoke views.

An XML bean configuration for the MVC layer:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry"/>
    <property name="order" value="-1"/>
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
    <property name="ajaxHandler">
        <bean class="org.springframework.faces.webflow.JsfAjaxHandler"/>
    </property>
</bean>
```

This is a **configuration fragment** placed in `DispatcherServlet`'s Spring application context. It assumes `flowRegistry` and `flowExecutor` are already declared and that the Spring Faces dependency providing `JsfAjaxHandler` is present. Do not place this fragment directly at the top level of `web.xml` — `web.xml` configures servlets; these `<bean>` definitions belong in the Spring context.

Meaning of `order="-1"`: prioritizes checking the flow handler mapping before certain default mappings. In an application with multiple controllers, choose mapping order carefully so it does not accidentally hijack non-flow URLs.

### URLs and view IDs are two different objects

| Value | Example | Who uses it? |
| --- | --- | --- |
| Flow ID | `registration` | Registry and flow handler |
| Flow URL | `/registration` | Browser, DispatcherServlet |
| Execution URL | `/registration?execution=e1s1` (illustrative only) | Browser sending continuation events |
| State ID | `enterDetails` | Flow engine |
| JSF view ID | `/WEB-INF/views/registration/details.xhtml` | JSF/Facelets renderer |

`/WEB-INF/views/registration/details.xhtml` is a **view template**, not a URL users should access directly. Clicking "Continue" must post an event to the execution, not POST straight to `details.xhtml`.

## 5. Loading the registry and Spring Faces support configuration

For a flow to render Facelets, it needs a **JSF-capable view factory**, not merely a registered flow executor. In the Spring Faces ecosystem, common components include:

- `JsfViewFactoryCreator`: helps construct Web Flow views backed by JSF.
- `FlowFacesContextLifecycleListener`: manages the Faces context during flow execution.
- `JsfAjaxHandler`: coordinates redirects/partial responses according to JSF's Ajax protocol.
- `FlowDefinitionRegistry` and `FlowExecutor`: Web Flow structures independent of view technology.

A sample **Spring XML context** for versions using the `webflow-config` namespace and Spring Faces classes:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         http://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <!-- JSF-specific view factory for view-states -->
    <bean id="facesViewFactoryCreator"
          class="org.springframework.faces.webflow.JsfViewFactoryCreator"/>

    <webflow:flow-builder-services
        id="facesFlowBuilderServices"
        view-factory-creator="facesViewFactoryCreator"/>

    <!-- "registration" is the flow ID on the Spring MVC side. -->
    <webflow:flow-registry id="flowRegistry"
                           flow-builder-services="facesFlowBuilderServices">
        <webflow:flow-location
            id="registration"
            path="/WEB-INF/flows/registration/registration-flow.xml"/>
    </webflow:flow-registry>

    <bean id="facesContextListener"
          class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener"/>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry">
        <webflow:flow-execution-listeners>
            <webflow:listener ref="facesContextListener"/>
        </webflow:flow-execution-listeners>
    </webflow:flow-executor>
</beans>
```

This snippet is **illustrative of traditional Spring Web Flow and Spring Faces API/configuration style**; verify attribute names, XSD schemas, packages, and listener registration for your chosen version set. It also omits controllers/security, business services, and resource configuration.

If the project uses Java Config, the idea is the same: supply `FlowBuilderServices` with `JsfViewFactoryCreator`, register flow definitions, build `FlowExecutor` with the JSF listener, and configure Spring MVC mappings/adapters. **Do not merely register `FacesServlet` and expect Web Flow to render Facelets by default**, because view factories and lifecycle integration are separate responsibilities.

### Dependency diagram

```mermaid
flowchart TD
    A["FacesServlet startup"] --> B["JSF runtime ready"]
    C["DispatcherServlet"] --> D["FlowHandlerMapping"]
    D --> E["FlowHandlerAdapter"]
    E --> F["FlowExecutor"]
    F --> G["FlowDefinitionRegistry"]
    G --> H["FlowBuilderServices"]
    H --> I["JsfViewFactoryCreator"]
    F --> J["FlowFacesContextLifecycleListener"]
    B --> I
    B --> J
    I --> K["Facelets view-state"]
```

An application may create contexts differently, yet the **responsibilities** above still need to be fulfilled: flow routing, state execution, and JSF lifecycle/rendering integration.

## 6. Writing a flow definition that uses Facelets views

Consider a workshop registration journey: enter details, review, confirm. The example below uses `.xhtml` view IDs instead of JSP.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="enterDetails"
                view="/WEB-INF/views/registration/details.xhtml"
                model="registration">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review"
                view="/WEB-INF/views/registration/review.xhtml">
        <transition on="edit" to="enterDetails"/>
        <transition on="confirm" to="submitRegistration"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <action-state id="submitRegistration">
        <evaluate expression="registrationAction.submit(registration)"/>
        <transition on="success" to="completed"/>
        <transition on="soldOut" to="soldOut"/>
    </action-state>

    <view-state id="soldOut"
                view="/WEB-INF/views/registration/sold-out.xhtml">
        <transition on="chooseAgain" to="enterDetails"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed"
               view="/WEB-INF/views/registration/completed.xhtml"/>
    <end-state id="cancelled"
               view="/WEB-INF/views/registration/cancelled.xhtml"/>
</flow>
```

Key points to grasp:

- `id="enterDetails"` is the **state ID** managed by Web Flow.
- `view="/WEB-INF/views/registration/details.xhtml"` is the **JSF view ID** resolved by Facelets/view factory.
- `<var name="registration".../>` keeps the draft within the flow execution scope, supporting going back without losing data.
- `next`, `edit`, and `confirm` are **events** selecting transitions; they are not URLs for individual XHTML files.
- `action-state` invokes the service on confirmation. Authorization, transaction, and duplicate-submission rules are enforced in the service and cannot be guaranteed solely by JSF components.

### Do not mechanically mix JSP form binding with JSF component binding

In JSP/Spring MVC, we commonly use `<form:form>` and `flowExecutionUrl`. In JSF, `<h:form>`, the component tree, action outcomes, and `#{...}` EL belong to the JSF mechanism. Spring Faces integrates JSF outcomes and models into the flow context. Pick **one intentional binding/rendering approach** instead of dropping Spring Form Tags into Facelets and expecting every lifecycle phase to behave like JSP.

## 7. Creating Facelets views and firing Web Flow events

Example `details.xhtml`:

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="http://xmlns.jcp.org/jsf/html"
      xmlns:f="http://xmlns.jcp.org/jsf/core">
<h:head>
    <title>Workshop Registration</title>
</h:head>
<h:body>
    <h1>Registration Details</h1>

    <h:form id="registrationForm">
        <h:panelGrid columns="2">

            <h:outputLabel for="fullName" value="Full name"/>
            <h:panelGroup>
                <h:inputText id="fullName"
                             value="#{registration.fullName}"
                             required="true"/>
                <h:message for="fullName"/>
            </h:panelGroup>

            <h:outputLabel for="email" value="Email"/>
            <h:panelGroup>
                <h:inputText id="email"
                             value="#{registration.email}"
                             required="true"/>
                <h:message for="email"/>
            </h:panelGroup>

        </h:panelGrid>

        <h:commandButton id="next"
                         value="Review"
                         action="next"/>
        <h:commandButton id="cancel"
                         value="Cancel"
                         action="cancel"
                         immediate="true"/>
    </h:form>
</h:body>
</html>
```

Here, JSF handles the component tree, conversion, validation, and model updates according to its lifecycle. With Spring Faces integration properly configured, action outcomes such as `next` are turned into Web Flow events, and the current state determines the transition.

**Namespace note:** `http://xmlns.jcp.org/jsf/html` and `.../core` appear in JSF 2.2/2.3 (Java EE). In **Jakarta Faces 4**, taglib namespaces are standardized to `jakarta.faces.html` and `jakarta.faces.core`; projects using Jakarta must update namespaces for compatibility. Do not merely change `javax` imports to `jakarta` while keeping old namespaces and assuming all tags resolve.

A Jakarta Faces 4 Facelets snippet can begin with:

```xml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core">
    <!-- Similar h:form, h:inputText, h:commandButton content. -->
</html>
```

`<h:form>` components automatically manage the data needed for JSF view state under the integration; do not replace them with `<form action="/WEB-INF/views/...">`, as requests might fail to return to the right execution.

### Review screen using outcomes instead of state URLs

```xml
<h:form xmlns:h="http://xmlns.jcp.org/jsf/html">
    <h:outputText value="#{registration.fullName}"/>
    <h:outputText value="#{registration.email}"/>

    <h:commandButton value="Back to Edit" action="edit"/>
    <h:commandButton value="Confirm" action="confirm"/>
    <h:commandButton value="Cancel" action="cancel"/>
</h:form>
```

This is a **Facelets fragment**, not a complete XHTML page. In a properly wired JSF flow, the `confirm` action outcome reaches Web Flow in the `review` state and transitions to `submitRegistration`.

For the **Cancel** button, `immediate="true"` can bypass part of JSF's normal input-error processing so the action executes early. However, the cancellation policy should be tested alongside Web Flow's `bind="false" validate="false"` transition on your actual stack; do not assume every component/validator type always skips identically.

## 8. FacesServlet initializes the runtime, while FacesContext must be valid during flow requests

In traditional JSF, `FacesServlet` normally prepares and coordinates `FacesContext` for requests mapped to it. When requests enter `DispatcherServlet`, Spring Faces integration must ensure JSF has an appropriate **`FacesContext`** while rendering or processing JSF components.

Without proper lifecycle wiring, failures can look like:

- `FacesContext.getCurrentInstance()` returns `null` when the view tries to use JSF APIs.
- Components/views are not restored properly, causing view-state or action-processing errors.
- `#{registration.email}` fails to resolve the flow-managed model.
- JSF messages do not appear even though validation failed.
- The view renders as a static file or hits the wrong resolver instead of running JSF Facelets.

`FlowFacesContextLifecycleListener` is one of the integration components used to manage the JSF context around Web Flow execution. When debugging, verify the listener is actually registered on the **FlowExecutor handling the request**, not just declared as an unused bean.

**Do not write code that manually constructs a minimal FacesContext** solely to avoid `null`. Doing so can leave state saving, the component tree, Ajax partial responses, and resource handling inconsistent. The right fix is wiring the integration between Spring Faces and Web Flow.

## 9. Which lifecycle steps does JSF handle?

In a standard JSF request, the lifecycle has six phases:

1. Restore View.
2. Apply Request Values.
3. Process Validations.
4. Update Model Values.
5. Invoke Application.
6. Render Response.

Spring Web Flow has its own lifecycle:

1. Resolve the flow execution.
2. Determine the current state and event.
3. Perform binding/validation or JSF processing per the integration.
4. Execute transitions, invoke actions, or render the view.
5. Persist the execution/snapshot appropriately.

The two lifecycles are **not two independent pipelines stitched together over HTTP**. The integration coordinates the JSF lifecycle within the flow request so action outcomes become events at the right moment and the rendered view has the right model and context.

```mermaid
sequenceDiagram
    participant B as Browser
    participant D as DispatcherServlet
    participant A as FlowHandlerAdapter
    participant E as FlowExecutor
    participant J as Spring Faces / JSF lifecycle
    participant V as Facelets
    B->>D: POST /registration?execution=... + JSF form
    D->>A: FlowHandlerMapping selects flow handler
    A->>E: Resume flow execution
    E->>J: Process JSF view/event
    J->>J: Decode, convert, validate, update model
    J-->>E: Outcome next or error messages
    alt Validation succeeds
        E->>E: Transition enterDetails -> review
        E->>V: Render view review.xhtml
    else Validation fails
        E->>V: Re-render details.xhtml with messages
    end
    V-->>B: HTML response
```

In real deployments, exact callback ordering and state saving depend on the JSF implementation, Web Flow version, and view adapter. The diagram emphasizes **component responsibilities**, not a replacement for tracing the actual framework.

## 10. How does JSF Ajax pass through DispatcherServlet?

JSF has its own Ajax protocol, such as requests carrying the `Faces-Request: partial/ajax` header and internal component-related fields. A JSF button can update part of a screen:

```xml
<h:form xmlns:h="http://xmlns.jcp.org/jsf/html"
        xmlns:f="http://xmlns.jcp.org/jsf/core"
        id="searchForm">

    <h:inputText id="keyword" value="#{searchCriteria.keyword}"/>

    <h:commandButton value="Filter" action="filter">
        <f:ajax execute="@form" render="results messages"/>
    </h:commandButton>

    <h:messages id="messages"/>
    <h:panelGroup id="results">
        <!-- Matching results are rendered here. -->
    </h:panelGroup>
</h:form>
```

With flow-driven JSF, this request must still target a **valid execution URL** and route to Web Flow if it is a flow action. `JsfAjaxHandler` helps recognize Ajax requests and redirects in a way JSF understands. The view adapter and JSF runtime handle the **partial response**, rather than returning an arbitrary HTML fragment.

Illustrative JSF Ajax response format:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<partial-response>
    <changes>
        <update id="searchForm:results">
            <![CDATA[<span>Results updated</span>]]>
        </update>
    </changes>
</partial-response>
```

If the flow decides to redirect during an Ajax request, the JSF protocol can represent the redirect **inside the response body** as `<partial-response><redirect .../></partial-response>`. Do not write custom JavaScript that checks only for HTTP 302 expecting page navigation; the JSF Ajax runtime must process the response per the JSF contract.

**Common failure points:**

- The browser sends Ajax to `/faces/...` instead of the flow URL `/registration?...`.
- The default Ajax handler does not recognize the JSF protocol, causing redirects to be mishandled.
- The `render` target does not match the **client ID** generated by the JSF naming container.
- A form after a transition keeps using an old execution key.
- The browser receives a JSF `partial-response`, yet custom JavaScript parses it as a plain HTML fragment.

Test both HTTP requests and partial response payloads, not just the final Web Flow state.

## 11. JSF resources and mappings can cause confusion

JSF component libraries often require JavaScript, CSS, and the JSF resource handler. Resource URLs may carry `javax.faces.resource` or `jakarta.faces.resource` paths/identifiers depending on the version and servlet mapping style.

With `DispatcherServlet` on `/` and `FacesServlet` having its own mapping, verify:

1. Which resource URLs does JSF render?
2. Which servlet/handler actually receives requests to those URLs?
3. Do resources return status 200, the right MIME type, and valid content?
4. Are they mistakenly blocked by Spring Security or a CSRF filter?
5. Are they mistakenly matched as a flow ID by `FlowHandlerMapping`?

Do not rewrite all resource links to `/WEB-INF/views/...`. JSF resources must go through **JSF's resource mechanism** or a properly configured static resource handler. XHTML views inside `WEB-INF` are normally not served directly to the browser.

### Configuring two clear URL groups

A maintainable organization:

| URL Group | Expected handler | Example |
| --- | --- | --- |
| Flow URLs | `DispatcherServlet` → Web Flow | `/registration` |
| Spring MVC APIs | `DispatcherServlet` → controller/API | `/api/workshops` |
| Direct JSF pages, if any | `FacesServlet` via separate mapping | `/faces/help.xhtml` |
| JSF resources | JSF resource handling per mapping/config | `...faces.resource/...` |
| Normal static assets | Static resource handler/container | `/assets/app.css` |

Verify actual routing with the Network tab and logs instead of judging solely by `.xhtml` suffixes.

## 12. Data management: JSF view state does not replace flow scope

There are at least three kinds of data in a JSF flow:

- **Flow state:** current state ID, events/transitions, execution key, snapshots.
- **Business model:** e.g., the `registration` draft kept by Web Flow in `flowScope`.
- **JSF component/view state:** component tree, submitted values, UI state, and structure JSF needs to restore across requests.

JSF view state and the Web Flow execution key **do not replace each other**. `javax.faces.ViewState` / `jakarta.faces.ViewState` represents data for JSF view processing; the execution key identifies the flow run on the Web Flow side. Depending on the integration, the JSF form must carry the right hidden fields so both mechanisms work.

| Data | Appropriate place to manage | Note |
| --- | --- | --- |
| `registration` | `flowScope` | Retains draft across states |
| Component values and JSF messages | JSF view/lifecycle | Supports validation errors and rendering |
| Execution key | Web Flow execution repository | May change across snapshots/responses |
| Confirmed registration | Service/database | Persists outside the execution |
| Data across multiple tabs | Per-flow execution or keyed storage | Avoid shared fixed session keys |

If the user navigates back from `review`, the draft in `flowScope` should still exist. However, if the browser submits an old JSF ViewState token, restoring the component tree may fail depending on the view-state saving policy; that is a different failure from the model being cleared.

## 13. Security and transactions must not be skipped when using JSF

Flow-driven JSF must still enforce the application's security policies:

**Authentication and authorization:** the login session and security context must be present on flow requests. Write services must verify the user is authorized to register or modify that resource. Never rely on a hidden field or action outcome to conclude a user is authorized.

**CSRF:** POSTs containing JSF forms normally carry JSF's own state/token mechanism; however, when Spring Security CSRF protection is enabled, verify the filters, token repository, and actual integration. Do not assume `javax.faces.ViewState`/`jakarta.faces.ViewState` alone automatically satisfies every Spring Security CSRF configuration.

**XSS:** JSF `h:outputText` escapes data by default. Do not arbitrarily set `escape="false"` on user-supplied data; when controlled HTML is needed, sanitize it and use suitable components.

**Idempotency:** the `confirm` event can be sent multiple times due to double-clicks or lost responses. Services should use a unique request key and transactions to prevent duplicate writes. A disabled JSF button or Ajax loading indicator does not replace that safeguard.

**Sessions and timeouts:** when a flow execution expires, do not automatically launch a new flow and replay `confirm` with stale data. Inform the user clearly and let them restart or restore a persistent draft if the business workflow supports it.

## 14. Distinguishing integration error types

When a request fails, locate the failing layer before editing configuration.

| Symptom | Potentially misconfigured layer | How to check |
| --- | --- | --- |
| `GET /registration` returns 404 | Servlet/handler mapping | Does `DispatcherServlet` receive the URL? Does flow registry contain ID `registration`? |
| Request goes directly to `FacesServlet` instead of Spring MVC | Servlet URL pattern | Is a `*.xhtml` or `/faces/*` mapping intercepting the path? |
| `FacesContext` is null during render | Spring Faces lifecycle integration | Is the listener attached to the right `FlowExecutor`? |
| Cannot resolve view `details.xhtml` | JSF view factory/resource path | Are the view ID and Facelets location correct? |
| `#{registration.email}` is null | Model/EL integration | Is the `registration` variable in flow scope? |
| Clicking Next does not change flow state | JSF outcome/Web Flow event | Does outcome `next` match transition `on="next"`? |
| Validation fails but no message appears | JSF lifecycle/rendering | Are `h:message`, `required`, and `FacesContext` configured properly? |
| Ajax sends a full page request | JSF Ajax integration | Are the `Faces-Request` header, `JsfAjaxHandler`, and `f:ajax` working? |
| Ajax redirect does not change URL | Partial-response protocol | Does the JSF runtime process `<redirect>`? |
| JSF CSS/JavaScript returns 404 | Resource routing | Which servlet serves `faces.resource` URLs? |
| Refresh creates duplicate transaction | Service/action design | Are idempotency and the `confirm` transition protected? |
| Two tabs lose draft data | Scope/session design | Is a shared session attribute being used? |
| Back button reports view expired | JSF/Web Flow history/snapshot | Are both the JSF view state and execution key still valid? |
| Bean/class not found | Dependency/version | Are `javax` and `jakarta` mixed, or is Spring Faces missing? |

**A 404 at `/registration` is not necessarily caused by JSF**, because the request may never have reached the JSF rendering layer. Conversely, a JSF resource 404 can happen even when `FlowHandlerMapping` works completely properly.

### Layer-by-layer debugging method

1. Open the Network tab and inspect URL, method, status, redirects, cookies, and request body.
2. Identify which servlet receives the request (`DispatcherServlet` or `FacesServlet`).
3. If it is a flow URL, verify handler mapping resolves the flow ID.
4. Check current state, event/outcome, and execution key.
5. Verify view factory, `FacesContext`, and Facelets view ID.
6. If using Ajax, inspect `Faces-Request` and `partial-response`.
7. Check validation, scope, or transaction errors at the service layer.
8. Separately handle lost sessions, stale executions, and browser Back behavior.

Do not publicly log full JSF ViewState values, flow execution tokens, or sensitive form data.

## 15. Pre-release test scenarios

A solid test suite should cover **routing**, **flow behavior**, **JSF lifecycle**, and **business logic**. Mocking the flow engine alone does not prove real requests reach the right servlet.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T1 | Container startup | `FacesServlet` and `DispatcherServlet` initialize successfully |
| T2 | GET `/registration` | `DispatcherServlet` receives it; flow starts in `enterDetails` |
| T3 | Direct GET `/WEB-INF/views/registration/details.xhtml` | Internal view is not accessible as a public URL |
| T4 | Submit valid form, outcome `next` | Flow transitions to `review` |
| T5 | Missing email, click Next | JSF validation fails, stays on `enterDetails`, displays message |
| T6 | Click Cancel on invalid form | Cancels per design, not blocked by validation |
| T7 | Review → Edit | Returns to form, preserves draft in flow scope |
| T8 | Review → Confirm | Action/service runs when authorized and data is valid |
| T9 | Service returns `soldOut` | Flow moves to view explaining the business result |
| T10 | Two confirm requests for same submission | Service does not create duplicate records |
| T11 | `f:ajax` search/filter | Request recognized as JSF partial Ajax; DOM updates properly |
| T12 | Ajax requiring redirect | JSF partial response includes redirect directive handled by client |
| T13 | JSF resources loaded by browser | No 404, valid content type and body |
| T14 | Unauthenticated/unauthorized | Blocked at security/service layer |
| T15 | Expired flow execution | Prompts to restart; does not resume stale confirmation |
| T16 | Stale or invalid JSF ViewState | System handles view-state error clearly and safely |
| T17 | Event sent for wrong state | Does not skip steps or invoke service |
| T18 | Two tabs open two executions | Draft data does not bleed across tabs |

Example journey test pseudocode (not a specific library's test API):

```text
HTTP GET /registration
  -> handledBy == DispatcherServlet
  -> flowId == "registration"
  -> currentState == "enterDetails"
  -> response contains JSF form with correct flow execution context

HTTP POST /registration?execution=<current-execution-key>
     JSF action outcome: "next"
  -> JSF validation passes
  -> currentState == "review"
  -> persistedRegistrations == 0

HTTP POST flow execution URL
     JSF action outcome: "edit"
  -> currentState == "enterDetails"
  -> flowScope.registration.email remains unchanged

HTTP POST flow execution URL
     JSF action outcome: "confirm"
  -> registrationAction returns success
  -> currentState == "completed"
  -> persistedRegistrations == 1
```

In practice, combine flow tests using Spring Web Flow test support, unit tests for validators/actions, HTTP servlet mapping integration tests, and browser E2E tests for JSF/Ajax. **MockMvc** can test part of Spring MVC, but it does not natively simulate the full JSF lifecycle and a real servlet container; maintain at least one test suite running in an integration environment equivalent to production.

## 16. Lab exercise: fixing two conflicting servlets

Suppose a project has these two configurations:

```xml
<servlet-mapping>
    <servlet-name>springDispatcher</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>

<servlet-mapping>
    <servlet-name>Faces Servlet</servlet-name>
    <url-pattern>*.xhtml</url-pattern>
</servlet-mapping>
```

And a developer decides to use `/registration.xhtml` as the Spring Web Flow URL.

**Problem:** with extension-based servlet mapping, requests to `/registration.xhtml` can be routed straight to `FacesServlet`, so Spring MVC never sees the request to trigger `FlowHandlerMapping`. In addition, exposing XHTML view files at public URLs can allow users to bypass the flow context.

Complete these tasks:

1. Change the flow launch URL to `/registration` and keep `*.xhtml` only for direct JSF pages if the project truly needs them.
2. Verify `DispatcherServlet` receives `GET /registration` and the mapping resolves flow ID `registration`.
3. Place Facelets views under `/WEB-INF/views/registration/`, referencing them by view ID in the flow XML.
4. Register `JsfViewFactoryCreator` and the JSF listener on the proper registry/executor.
5. Switch Facelets forms to use action outcomes `next` / `edit` / `confirm`.
6. Test submitting a valid form, an invalid form, and an event invalid for the current state.
7. Enable JSF Ajax for a filter operation; verify resource URLs and partial responses.
8. Check behavior when a session/flow expires and when the user opens two tabs.
9. Write an integration test ensuring `/registration` is not handled directly by `FacesServlet`.
10. Audit dependencies so `javax.faces` and `jakarta.faces` APIs are not mixed.

### Self-assessment checklist

- [ ] Have a diagram showing which servlet receives flow URLs and which initializes JSF.
- [ ] Flow URLs do not collide with `FacesServlet` mappings.
- [ ] `FlowHandlerMapping` and `FlowHandlerAdapter` are registered in the right `DispatcherServlet` context.
- [ ] Registry contains the flow ID, the view factory matches JSF, and the listener is attached to the right executor.
- [ ] `.xhtml` views are rendered by JSF/Facelets rather than served as static HTML.
- [ ] JSF forms emit outcomes matching Web Flow events.
- [ ] Binding/validation and error messages work per the JSF lifecycle.
- [ ] Models in flow scope preserve data when going back and do not mix across executions.
- [ ] JSF Ajax and resource requests route and parse per protocol.
- [ ] Security, CSRF, transactions, retries, and idempotency are protected at the proper layers.
- [ ] Tests cover HTTP mapping, flow navigation, JSF Ajax, stale executions, and session expiration.

**Conclusion:** initializing `FacesServlet` and routing through `DispatcherServlet` are complementary yet distinct tasks. `FacesServlet` establishes the ability to run JSF; `DispatcherServlet` together with `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor` handles flow requests; Spring Faces connects the JSF lifecycle/views to the state/event/transition journey. A clean separation lets applications offer rich JSF interfaces while leveraging Spring Web Flow for draft state, multi-step navigation, and consistent error recovery.
