# Role of spring-faces and Jakarta Faces in a Web Flow Application

## 1. Why do we need Spring Faces when we already have Spring Web Flow?

**Spring Web Flow** uses *state*, *event*, *transition*, and *subflow* to model multi-step web journeys. For example, a service registration workflow has steps to enter details, validate data, review, and confirm. Instead of scattering navigation conditions across multiple controllers, we describe the steps with a flow definition.

**Jakarta Faces** (formerly JavaServer Faces/JSF) is a server-side UI framework based on a **component tree**. It provides Facelets (`.xhtml` files), `h:form`, `h:inputText`, `h:commandButton` tags, conversion, validation, action event handling, and Ajax/partial rendering.

**`spring-faces`** is the bridge module between Jakarta Faces and Spring Web Flow / Spring MVC. It allows a `view-state` in a flow to use Jakarta Faces components, while the journey and transitions remain orchestrated by Web Flow.

> **Separation of responsibilities:** Jakarta Faces handles components, forms, validation, and rendering. Spring Web Flow manages flow state, events, step transitions, and execution scope. Spring Faces coordinates the lifecycle of both frameworks. Spring services continue to handle business logic, transactions, and data access.

This lesson belongs to the **JSF Integration** chapter of the `SPRING_WEB_FLOW` module and connects to topics on form binding, validation, scope/session management, Spring MVC integration, testing, and flow recovery on errors.

After this lesson, you will be able to:

1. Distinguish the roles of `spring-webflow`, `spring-faces`, Spring MVC, and the Jakarta Faces runtime.
2. Explain why `FlowFacesContextLifecycleListener`, `JsfViewFactoryCreator`, and `JsfFlowHandlerAdapter` are needed.
3. Configure a flow that uses Facelets with XML or Java configuration.
4. Connect JSF component actions to events/transitions in Web Flow.
5. Handle models, validation, scopes, Ajax resources, and expired session/flow execution scenarios.

## 2. How do the components work together?

| Component | Responsibility | Example |
| --- | --- | --- |
| **Spring MVC / DispatcherServlet** | Receives URLs and dispatches requests to handlers | `/spring/registration` |
| **Spring Web Flow** | Builds, registers, and executes flow definitions; manages executions | `enterDetails → review → finished` |
| **spring-faces** | Connects the JSF lifecycle with Web Flow; supports view factory, EL, Ajax, resources | Renders `enterDetails.xhtml` and handles the `next` event |
| **Jakarta Faces runtime** | Processes component tree, conversion, validation, and postback | `h:inputText`, `h:messages` |
| **Spring service** | Handles business logic and persistent data storage | `registrationService.register(...)` |
| **FlowExecutionRepository** | Saves/restores an execution and issues execution keys | Resumes a wizard across HTTP requests |

Request diagram:

```mermaid
flowchart TD
    A["Browser: /spring/registration"] --> B["Spring MVC DispatcherServlet"]
    B --> C["FlowHandlerMapping"]
    C --> D["JsfFlowHandlerAdapter"]
    D --> E["FlowExecutor"]
    E --> F["FlowDefinitionRegistry"]
    F --> G["registration-flow.xml"]
    E <--> H["FlowExecutionRepository"]
    E --> I["FlowFacesContextLifecycleListener"]
    I --> J["FlowFacesContext"]
    J --> K["JSF lifecycle + JsfView"]
    K --> L["Facelets XHTML + response"]
    L --> A
```

This is a responsibility map, not a sequence of every internal method call. A request to a flow is typically received by `DispatcherServlet`, `FlowHandlerMapping` resolves the flow ID, and `JsfFlowHandlerAdapter` translates it into an operation on `FlowExecutor`. The listener sets up the JSF context, and the view-state uses the JSF view factory to restore/render the component tree.

**A Flow ID and an execution key are not the same.** `registration` is the flow definition ID reused across many users. An execution key identifies a single paused run; it may change depending on repository and snapshot policies. Do not construct execution keys manually from a user ID or URL.

## 3. Version compatibility and dependencies

The official Spring Web Flow **3.0.x** documentation requires **JSF/Jakarta Faces 4.0 or higher**. The 3.0.x line is built for Java 17+ and Spring Framework 6+. The following examples use the `jakarta.faces.*` APIs.

JSF 2.x tutorials commonly use `javax.faces.*`. Copying `javax.faces.webapp.FacesServlet` or Javax-based support libraries verbatim onto a Jakarta stack can cause `ClassNotFoundException`, method signature errors, or version conflicts.

Maven integration dependency:

```xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-faces</artifactId>
    <version>3.0.2</version>
</dependency>
```

The application also needs a compatible **Jakarta Faces implementation**, such as Mojarra or Apache MyFaces, and a Servlet container/Spring dependencies matching the chosen version. Some Jakarta EE servers already provide the runtime; if packaging a WAR, check the deployment model so two implementations are not loaded simultaneously.

Keep `spring-faces` and `spring-webflow` on compatible releases. `spring-faces` handles the integration, while the Jakarta Faces API and implementation provide the actual component lifecycle. Adding only `spring-webflow` together with a Jakarta Faces runtime without `spring-faces` is not sufficient for view-states that use JSF.

## 4. Key integration classes

| Class | Role |
| --- | --- |
| `AbstractFacesFlowConfiguration` | Provides JSF-specific Java builder/configuration; supports JSF resource handler |
| `FlowFacesContextLifecycleListener` | Creates and releases `FlowFacesContext` around a flow-processing request |
| `FlowFacesContext` | Wrapper for `FacesContext`, integrates messages and handles rendering/redirects |
| `JsfViewFactoryCreator` | Creates a JSF-compatible view factory |
| `JsfViewFactory` | Restores or creates the JSF view root when entering a view-state |
| `JsfView` | Renders a view-state response using Jakarta Faces mechanisms |
| `JsfFlowHandlerAdapter` | Specialized Spring MVC adapter replacing `FlowHandlerAdapter` when using JSF |
| `JsfAjaxHandler` | Recognizes JSF Ajax requests and partial responses |
| `FlowViewHandler` | Appends the FlowExecutionKey to JSF form action URLs |
| `FlowELResolver` | Allows JSF expressions to access flow variables and scopes |
| `JsfResourceRequestHandler` | Serves scripts/styles/resources via the JSF ResourceHandler |
| `FlowLifecycle` | Coordinates event/validation processing of the JSF lifecycle within Web Flow |

### Why must FacesContext be created manually in a Web Flow request?

Plain JSF lets `FacesServlet` handle requests directly. In Spring Faces integration, flow URLs normally pass through **`DispatcherServlet`**. Therefore, `FlowFacesContextLifecycleListener` must provide a `FacesContext` for JSF components and clean it up when the request ends.

`FlowFacesContext` bridges Web Flow messages with `FacesMessage` / display in `h:messages`; it also supports POST → REDIRECT → GET behavior when JSF rendering spans multiple requests.

### Is the JSF lifecycle replaced?

JSF normally has six phases: **Restore View**, **Apply Request Values**, **Process Validations**, **Update Model Values**, **Invoke Application**, and **Render Response**. When integrated, `JsfViewFactory` handles restore view, `FlowLifecycle` coordinates the intermediate processing phases, and `JsfView` renders the response. Web Flow still decides **which state is active** and **which transition is executed**.

If conversion or validation fails on a JSF component, the state-transition action may not fire. Therefore, clicking the `next` button does not guarantee the flow advances to the next step.

## 5. web.xml: DispatcherServlet handles flows, FacesServlet bootstraps

For a WAR application, you can map `/spring/*` for flows and a separate mapping to bootstrap Jakarta Faces:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <servlet>
        <servlet-name>spring</servlet-name>
        <servlet-class>
            org.springframework.web.servlet.DispatcherServlet
        </servlet-class>
        <init-param>
            <param-name>contextConfigLocation</param-name>
            <param-value>/WEB-INF/web-application-config.xml</param-value>
        </init-param>
        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>spring</servlet-name>
        <url-pattern>/spring/*</url-pattern>
    </servlet-mapping>

    <!-- Initializes Jakarta Faces; flows normally do not go through this mapping. -->
    <servlet>
        <servlet-name>Faces Servlet</servlet-name>
        <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
        <load-on-startup>1</load-on-startup>
    </servlet>
    <servlet-mapping>
        <servlet-name>Faces Servlet</servlet-name>
        <url-pattern>*.faces</url-pattern>
    </servlet-mapping>

    <context-param>
        <param-name>jakarta.faces.DEFAULT_SUFFIX</param-name>
        <param-value>.xhtml</param-value>
    </context-param>
</web-app>
```

This is an example for a Servlet/Jakarta `web.xml` version matching a supported server; the schema/version may differ by environment. Two key points:

- `/spring/registration` belongs to **`DispatcherServlet` + Web Flow**, and does not automatically run through `FacesServlet`.
- `FacesServlet` is still declared so the JSF implementation initializes, even though flow requests are normally dispatched by Spring MVC.

An application can serve both traditional JSF pages and Web Flow during a migration phase, but URL mappings must be designed clearly so requests are not dispatched to the wrong servlet.

## 6. Spring XML configuration for Spring Faces

An XML example using the `webflow` and `faces` namespaces, along with registry, executor, listener, adapter, and resources:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xmlns:faces="http://www.springframework.org/schema/faces"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd
         http://www.springframework.org/schema/faces
         https://www.springframework.org/schema/faces/spring-faces.xsd">

    <webflow:flow-registry id="flowRegistry"
                           flow-builder-services="flowBuilderServices">
        <webflow:flow-location
            path="/WEB-INF/flows/registration/registration-flow.xml"
            id="registration" />
    </webflow:flow-registry>

    <faces:flow-builder-services id="flowBuilderServices" />

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry">
        <webflow:flow-execution-listeners>
            <webflow:listener ref="facesContextListener" />
        </webflow:flow-execution-listeners>
    </webflow:flow-executor>

    <bean id="facesContextListener"
          class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener" />

    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
        <property name="flowRegistry" ref="flowRegistry" />
        <property name="order" value="0" />
    </bean>

    <bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor" />
    </bean>

    <faces:resources />
</beans>
```

**Four particularly significant decisions:**

1. `<faces:flow-builder-services>` provides the JSF view factory and integration policies; this is not the default MVC builder configuration used for JSP/Thymeleaf.
2. `FlowFacesContextLifecycleListener` manages `FacesContext` for flow requests.
3. `JsfFlowHandlerAdapter` replaces the standard Web Flow MVC adapter and uses `JsfAjaxHandler` to handle Jakarta Faces Ajax properly.
4. `<faces:resources />` delegates resource requests to the JSF resource API so components can load scripts/styles.

If HTML renders but Ajax does not return a partial response or JS/CSS fails to load, inspect the adapter and resource mapping before modifying the business flow.

## 7. Java configuration with AbstractFacesFlowConfiguration

`AbstractFacesFlowConfiguration` is a specialized base class for JSF, analogous to `AbstractFlowConfiguration` in standard Web Flow. Java template:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.faces.config.AbstractFacesFlowConfiguration;
import org.springframework.faces.webflow.FlowFacesContextLifecycleListener;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class RegistrationFacesFlowConfig
        extends AbstractFacesFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                    "/WEB-INF/flows/registration/registration-flow.xml",
                    "registration")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry())
                .addFlowExecutionListener(
                    new FlowFacesContextLifecycleListener())
                .build();
    }
}
```

Per the Spring Web Flow guide, the `AbstractFacesFlowConfiguration` base class provides the appropriate builder and registers `JsfResourceRequestHandler`. When customizing Spring MVC infrastructure yourself, ensure `FlowHandlerMapping` and **`JsfFlowHandlerAdapter`** are still present for flow requests; do not create two competing adapters if another base class or configuration already provides them.

XML and Java configuration are two ways to express the same design. Choose one consistently across the application and check bean names to avoid colliding registries, executors, or listeners.

## 8. Flow definition: service registration across two view-states

Suppose `/spring/registration` opens the `registration` flow with two steps: entry and review. The resources:

```text
WEB-INF/flows/registration/
├── registration-flow.xml
├── enterDetails.xhtml
└── review.xhtml
```

`registration-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="registration"
         class="com.example.registration.RegistrationDraft" />

    <view-state id="enterDetails" view="enterDetails.xhtml">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="review.xhtml">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="saveRegistration" />
    </view-state>

    <action-state id="saveRegistration">
        <evaluate expression="registrationService.register(registration)" />
        <transition on="success" to="finished" />
        <transition on="error" to="review" />
    </action-state>

    <end-state id="finished" />
    <end-state id="cancelled" />
</flow>
```

`RegistrationDraft` is a JavaBean with `fullName`, `email` properties, and getters/setters. `registrationService` is a Spring bean handling registration persistence. The `success`/`error` outcomes must match the action result and the application's exception handling policy; this example focuses on the journey, not real transaction semantics.

### Facelets enterDetails.xhtml

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core">
<h:head>
    <title>Service Registration</title>
</h:head>
<h:body>
    <h:form id="registrationForm">
        <h:messages id="messages" globalOnly="false" />

        <h:outputLabel for="fullName" value="Full name" />
        <h:inputText id="fullName"
                     value="#{registration.fullName}"
                     required="true"
                     requiredMessage="Please enter your full name" />
        <h:message for="fullName" />

        <h:outputLabel for="email" value="Email" />
        <h:inputText id="email"
                     value="#{registration.email}"
                     required="true" />
        <h:message for="email" />

        <h:commandButton value="Continue" action="next" />
        <h:commandButton value="Cancel"
                         action="cancel" immediate="true" />
    </h:form>
</h:body>
</html>
```

The expression `#{registration.fullName}` is resolved through Spring Faces' EL integration. `h:commandButton action="next"` emits action outcome `next`; Web Flow matches it with `<transition on="next" to="review"/>`. The `immediate="true"` attribute on the cancel button illustrates how to prevent input validation from blocking a cancel action; behavior with actual components must be tested.

### Facelets review.xhtml

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html">
<h:head>
    <title>Confirm Information</title>
</h:head>
<h:body>
    <h:form id="reviewForm">
        <h:messages />
        <h:outputText value="#{registration.fullName}" />
        <h:outputText value=" - " />
        <h:outputText value="#{registration.email}" />

        <h:commandButton value="Back" action="back" />
        <h:commandButton value="Confirm" action="confirm" />
    </h:form>
</h:body>
</html>
```

Here JSF provides the components, and Web Flow holds the navigation logic. The `back` button returns to `enterDetails`, while `confirm` executes the action-state before ending. There is no need to create a separate JSF navigation rule for every wizard transition.


## 9. How does a JSF action become a Web Flow event?

In Jakarta Faces, a component receives the request, converts and validates data, updates the model when valid, then fires an `ActionEvent` and processes the `action` value. Spring Faces connects that action outcome to the event the Web Flow view-state is waiting for. The flow definition selects the matching transition by `on`.

```mermaid
sequenceDiagram
    actor User as User
    participant UI as Facelets / Jakarta Faces
    participant SF as spring-faces
    participant WF as Spring Web Flow
    participant S as RegistrationService

    User->>UI: Enter data and click Continue
    UI->>UI: Convert + validate input
    alt Invalid
        UI-->>User: Render enterDetails + messages
    else Valid
        UI->>SF: Action outcome "next"
        SF->>WF: Event next
        WF->>WF: enterDetails → review
        WF-->>User: Render review.xhtml
        User->>UI: Click Confirm
        UI->>SF: Action outcome "confirm"
        SF->>WF: Event confirm
        WF->>S: register(registration)
        S-->>WF: Service result
        WF-->>User: End-state / error message
    end
```

**A submit button does not always emit a state-transition event.** If the user enters invalid data, Jakarta Faces may stop at the validation phase and render messages right on the current view. In that case, you cannot assume the `on="next"` transition executed.

Some actions only update data on the same page. Web Flow allows transitions **without a `to` attribute**:

```xml
<view-state id="review" view="review.xhtml">
    <transition on="reloadSummary">
        <evaluate expression="registrationService.refreshSummary(registration)" />
    </transition>
    <transition on="confirm" to="saveRegistration" />
</view-state>
```

The `reloadSummary` action updates the model and stays in `review`. This brings rich interactive UI behavior into the same event/transition model without creating artificial extra states.

## 10. Binding, conversion, and validation with Jakarta Faces

### 10.1. Differences from pure Spring MVC form binding

In a flow using MVC views such as JSP/Thymeleaf, Web Flow can directly use Spring Binding for request parameters. When the view is Jakarta Faces, **JSF UI components** are primarily responsible for conversion, validation, and model updates according to the Faces lifecycle.

For example, `h:inputText value="#{registration.email}"` performs component/EL-based binding. Jakarta Faces provides:

- `required="true"`, `requiredMessage`, `h:message`, and `h:messages`.
- Jakarta Faces converters and validators, including custom converters.
- `f:validateLength`, `f:validateRegex`, and `f:validateBean` when a Bean Validation provider is present at runtime.
- Ajax events and partial processing/rendering via `f:ajax`.

If the form is blocked at `Process Validations`, the `next` action may not have run. Do not automatically blame the Web Flow transition or registry.

### 10.2. Model-level and business validation

Per-input validation is not enough for cross-field rules such as start date must precede end date or checking whether a service plan has capacity. Web Flow provides `MessageContext` so domain/validation logic can add errors to the message system, which Spring Faces can then present via `h:messages`.

Architectural example:

```xml
<view-state id="enterDetails" view="enterDetails.xhtml">
    <transition on="next" to="review">
        <evaluate expression="registrationValidator.validateDraft(registration, messageContext)" />
    </transition>
</view-state>
```

This is an **extension point** example, where `registrationValidator` is an application-provided bean. Validator rules must be designed to report errors through `messageContext` using the proper API, and you should test whether errors prevent the transition. When only simple constraints are needed, using Bean Validation with JSF components can be easier to understand.

In all cases, a service that persists real data **must still** check authorization, data integrity, and business state. UI validation is not a security boundary.

### 10.3. Do not confuse the JSF form model with the session

The JSF component tree/view state, Web Flow `FlowExecution`, and HTTP session have different lifecycles:

| Concept | What does it store? | Who manages it? |
| --- | --- | --- |
| JSF view/component state | Component tree state, part of render/postback state | Jakarta Faces |
| Web Flow execution | Active state, scopes, and transition context | Spring Web Flow/Repository |
| HTTP session | Server-side session information per servlet environment | Servlet container / application |

An error restoring a JSF view is not necessarily a lost flow definition; conversely, an expired execution key cannot be fixed by recreating a JSF component.

## 11. Models and scopes for multi-step journeys

A common reason to use Web Flow with Jakarta Faces is needing a scope between request and session. `spring-faces` integrates EL so `#{registration.fullName}` can access the flow variable `registration`.

### 11.1. Flow variables

```xml
<var name="registration"
     class="com.example.registration.RegistrationDraft" />
```

With the form:

```xml
<h:inputText value="#{registration.fullName}" />
```

The `registration` variable lives within the flow execution, serving both `enterDetails` and `review`. Once the execution ends, it is no longer a place to store a long-lived business draft.

### 11.2. Spring beans using flow scope

Besides `<var>`, you can declare a Spring bean managed with flow scope:

```xml
<bean id="registration"
      class="com.example.registration.RegistrationDraft"
      scope="flow" />
```

This is an **alternative approach** if you need dependency injection or Spring container support. Do not arbitrarily declare both `<var name="registration">` and a `registration` bean without clearly determining EL resolution precedence. Shared Spring services should generally be stateless; per-user data belongs in flow/view/conversation scope or a business store.

| Web Flow Scope | Typical lifecycle | Example data |
| --- | --- | --- |
| `requestScope` | Single request | Temporary calculation data |
| `flashScope` | Short-lived data for rendering/transition per Web Flow rules | Operation notification |
| `viewScope` | Current view-state | Filter results or pagination for one screen |
| `flowScope` | One flow | Registration draft across multiple steps |
| `conversationScope` | Flow and subflows in a conversation | Shared data coordinated across multiple flows |

### 11.3. DataModel for JSF DataTable

spring-faces supports conversion to `DataModel` for `h:dataTable`:

```xml
<on-render>
    <evaluate expression="registrationService.findPlans()"
              result="viewScope.plans"
              result-type="dataModel" />
</on-render>
```

```xml
<h:dataTable value="#{plans}" var="plan">
    <h:column>
        <h:outputText value="#{plan.name}" />
    </h:column>
</h:dataTable>
```

The `FacesConversionService` infrastructure includes a converter for the `dataModel` alias and selection-tracking implementations. When datasets are large, paginate in the service instead of keeping the entire result set in the execution snapshot.

## 12. Ajax, partial rendering, and JSF resources

Jakarta Faces supports Ajax via `f:ajax`. spring-faces needs the proper adapter so Ajax requests are recognized and return partial responses according to the Jakarta Faces protocol:

```xml
<h:form xmlns:h="jakarta.faces.html"
        xmlns:f="jakarta.faces.core"
        id="reviewForm">
    <h:panelGroup id="summary">
        <h:outputText value="#{registration.fullName}" />
    </h:panelGroup>

    <h:commandButton value="Refresh" action="reloadSummary">
        <f:ajax execute="@form" render="summary" />
    </h:commandButton>
</h:form>
```

In the flow, you can also request fragment rendering on the server side:

```xml
<transition on="reloadSummary">
    <evaluate expression="registrationService.refreshSummary(registration)" />
    <render fragments="reviewForm:summary" />
</transition>
```

The fragment ID must match the actual **client ID** in the JSF naming container. `reviewForm:summary` is just one example based on the defined component tree. If an Ajax response fails to update the expected region, inspect the request, response, and rendered client IDs.

### What is special about resources?

JSF UI component libraries typically load JavaScript, CSS, and images using Jakarta Faces' `ResourceHandler`. Because flow requests go through Spring MVC, a bridge is needed to handle those resource URLs. In XML:

```xml
<faces:resources />
```

In Java configuration with `AbstractFacesFlowConfiguration`, `JsfResourceRequestHandler` support is registered by the base configuration. Without this mapping, the HTML page may appear while component library styles/scripts or Ajax behavior break.

## 13. Redirects, flow execution keys, and session recovery

### 13.1. POST–Redirect–GET

Web Flow normally uses **POST–Redirect–GET** between steps to prevent accidental refresh/back from repeating a POST. `FlowFacesContext` is designed to preserve JSF rendering semantics even though processing pauses across a redirect.

For Ajax or embedded flows on a page, redirects are usually undesirable; Web Flow has an embedded mode and supports partial rendering. Actual behavior should be verified with the component library in use.

Some JSF implementations may encounter issues when `FacesContext` is retained/cached during a redirect within the same view-state. Web Flow provides an option:

```xml
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-attributes>
        <webflow:redirect-in-same-state value="false" />
    </webflow:flow-execution-attributes>
</webflow:flow-executor>
```

This is a workaround for a **specific edge case**, not a mandatory setting for every project. Avoid disabling PRG before understanding the consequences for refresh/back and double submission.

### 13.2. Form postback returning to the right execution

`FlowViewHandler` helps generate form action URLs with the current execution key so postbacks return to the right Web Flow execution. If the key is stale, the session has expired, or the repository no longer holds the snapshot, the request may fail to resume.

Recovery strategies:

1. Inform the user that the session expired and let them start a new execution.
2. If drafts must persist long-term, save them through a database/service at an appropriate step rather than relying solely on `flowScope`.
3. Authorize access to resources based on real identity; do not treat the execution key as proof of authorization.
4. Design the final action to withstand retries (transactions, idempotency keys, unique constraints).
5. Test submissions from multiple tabs, reloads, session timeouts, and navigating back to old snapshots.

### 13.3. Multipart file upload

With upload components from some JSF libraries, JSF needs control over parsing multipart requests. Spring MVC's `MultipartResolver` can conflict with how the component's parser works. When implementing uploads, carefully check the JSF implementation/component library documentation and test the actual request path.

Do not store large streams/files in the flow execution snapshot; save files to storage and put a suitable temporary token/ID in the model with clear lifetime and access permissions.

## 14. Integration testing and troubleshooting

Three groups of tests are needed:

**Configuration checks:** The Spring context has a registry recognizing the `registration` ID, the executor has the listener wired, adapter/resources are of the right types, and runtime dependencies do not conflict.

**State machine tests:** Launch into `enterDetails`, send `next`/`back`/`confirm`, and verify transitions and service invocations. Testing the flow alone does not prove that JSF converters/validators/rendering ran.

**HTTP + Jakarta Faces tests:** Open the real URL, submit the form, verify `h:messages`, partial Ajax, JSF resource URLs, JSF view state, execution key, session timeout, and two tabs.

Troubleshooting table:

| Symptom | Common cause | Where to check |
| --- | --- | --- |
| `/spring/registration` returns 404 | Wrong servlet mapping or flow ID/handler mapping | `web.xml`, `FlowHandlerMapping`, registry |
| Cannot find `FacesContext` | Missing lifecycle listener or wrong request path | `FlowFacesContextLifecycleListener`, adapter |
| Facelets do not render | Using MVC builder, wrong file/view ID, or Faces runtime issue | `faces:flow-builder-services`, view factory, resources |
| Clicking `next` stays on the form | JSF conversion/validation failed, action did not fire | `h:messages`, JSF lifecycle, action/transition |
| AJAX does not update | Wrong adapter or mismatched client ID | `JsfFlowHandlerAdapter`, `JsfAjaxHandler`, partial response |
| JSF CSS/JS returns 404 | Missing resource handler | `faces:resources`, `JsfResourceRequestHandler` |
| Model data lost on next view | Wrong scope or execution key/session | `flowScope`, repository, postback URL |
| `ClassNotFoundException: javax.faces...` | Mixing JSF 2.x libraries with Jakarta Faces 4 | Maven dependency tree |
| Confirm action runs twice | Retry/back/multiple tabs and service lacks idempotency | Service, transaction, database |
| Upload does not receive file | Two multipart handlers colliding | JSF upload component, MultipartResolver |

## 15. Implementation guide and self-check questions

Recommended workflow:

1. Choose compatible versions of Spring Web Flow, `spring-faces`, Jakarta Faces, and Servlet container.
2. Route flow URLs through `DispatcherServlet`; configure `FacesServlet` to bootstrap the runtime.
3. Register the flow registry, JSF-specific builder services, context listener, handler adapter, and resource handler.
4. Write the flow definition with view-states/events/transitions; build Facelets using `h:form` and matching action outcomes.
5. Test conversion, validation, and messages on each view, then verify model-level validation.
6. Choose appropriate scopes, limit data in snapshots, and move long-lived drafts to persistence.
7. Test Ajax/resources, redirects, timeouts, browser back, two tabs, and business action retries.

Self-check questions:

1. What three different parts do Spring Web Flow, spring-faces, and Jakarta Faces manage?
2. Why is `FacesServlet` still needed even though flow requests go through `DispatcherServlet`?
3. What does `FlowFacesContextLifecycleListener` do during each request?
4. If `h:commandButton` has `action="next"`, which XML decides to navigate to `review`?
5. Does a form with invalid data necessarily emit the Web Flow `next` event?
6. Why should `JsfFlowHandlerAdapter` be used when combining Web Flow with JSF Ajax?
7. How do JSF view state, FlowExecutionKey, and HTTP session differ?
8. Which integration component should you check first when component CSS/JavaScript returns 404?
9. Why can `flowScope` not replace a long-term business draft store?
10. Why must double-submit protection also be handled at the service/database level?

## References

- [Spring Web Flow 3.0.2 Reference Guide — JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_jsf_integration)
- [Spring Web Flow 3.0.2 Reference Guide — Configuring Web Flow for Use with JSF](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_configuring_web_flow_for_use_with_jsf)
- [Javadoc — spring-faces package org.springframework.faces.webflow](https://docs.spring.io/spring-webflow/docs/3.0.2/api/org/springframework/faces/webflow/package-summary.html)
- [Javadoc — JsfFlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/3.0.2/api/org/springframework/faces/webflow/JsfFlowHandlerAdapter.html)
- [Javadoc — FlowFacesContextLifecycleListener](https://docs.spring.io/spring-webflow/docs/3.0.2/api/org/springframework/faces/webflow/FlowFacesContextLifecycleListener.html)
- [Jakarta Faces Specification](https://jakarta.ee/specifications/faces/)

The code snippets above focus on architecture and a representative configuration. When applying them, add actual models/services, security, transactions, and runtime files, and use APIs corresponding to your project's Spring Web Flow and Jakarta Faces versions.
