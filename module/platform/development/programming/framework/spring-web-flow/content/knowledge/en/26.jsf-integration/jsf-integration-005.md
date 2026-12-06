# JsfFlowHandlerAdapter and Faces View Factory in Spring Web Flow

When using **Spring Web Flow** (`SPRING_WEB_FLOW`) with **JavaServer Faces (JSF)** or **Jakarta Faces**, the application must coordinate two control mechanisms: Web Flow manages states, events, transitions, and the lifecycle of a flow execution; Faces manages the component tree, postback processing, validation, and view rendering. These two mechanisms must meet at the right moment during an HTTP request.

In that integration, two components often mentioned together are **`JsfFlowHandlerAdapter`** and the **Faces view factory**. They are related yet do not perform the same job:

- `JsfFlowHandlerAdapter` is the Spring MVC adapter for requests entering Web Flow; it replaces the default Ajax handler with `JsfAjaxHandler` so Ajax responses are handled in a JSF-compatible way.
- `JsfViewFactoryCreator` creates `JsfViewFactory` instances for view-states. This factory coordinates with the JSF lifecycle to restore and create views.
- `FlowFacesContextLifecycleListener` manages a `FacesContext` for each Web Flow request.
- `faces:flow-builder-services` wires the JSF view factory into flow building; `faces:resources` forwards JSF resource requests to the resource handler.

This lesson in the **JSF Integration** chapter explains responsibility boundaries, XML and Java configurations, how view-states emit events through Facelets, Ajax handling, and testing steps. It clearly distinguishes Spring Web Flow 2.5 (legacy JSF) from 3.0 (Jakarta Faces); choose the configuration matching your application's actual version.

## 1. Integration architecture: which components does a request pass through?

Suppose an application has a booking flow:

```text
enterBookingDetails -> reviewBooking -> bookingConfirmed
                     \-> bookingCancelled
```

The user opens the screen to enter guest details, clicks **Continue**, reviews the information, and confirms. With JSF, the form is built from components such as `h:inputText` and `h:commandButton`. On submit, JSF must process the postback; Web Flow needs to know which event occurred and which state is active.

Participating components:

| Component | Responsibility | Question it answers |
| --- | --- | --- |
| `DispatcherServlet` | Receives requests mapped to Spring MVC | Where do Web Flow requests enter Spring? |
| `JsfFlowHandlerAdapter` | Spring MVC adapter handling flow requests with JSF Ajax handler | How does the Web Flow adapter use the proper JSF Ajax mechanism? |
| `FlowExecutor` | Resumes or launches flow executions, handles events and transitions | Which state is the user in and where does an event lead? |
| `FlowFacesContextLifecycleListener` | Manages the `FacesContext` lifecycle during a Web Flow request | Is a JSF context available throughout request processing? |
| `JsfViewFactoryCreator` | Creates the specialized view factory for JSF | How will each view-state create/restore views? |
| `JsfViewFactory` / `JsfView` | Coordinates the JSF lifecycle with Web Flow views | How are the component tree restored, postbacks processed, and views rendered? |
| `faces:resources` / `JsfResourceRequestHandler` | Serves resources managed by JSF | How are component library CSS, JavaScript, and images loaded? |

`JsfFlowHandlerAdapter` is not a view renderer. Nor does `JsfViewFactoryCreator` replace the flow executor. A request works properly when the **adapter, executor, listener, and view factory** are all configured within the same integration setup.

```mermaid
flowchart TD
    A["Browser: JSF form / Ajax postback"] --> B["DispatcherServlet"]
    B --> C["JsfFlowHandlerAdapter"]
    C --> D["FlowExecutor"]
    D --> E["FlowExecutionListener"]
    E --> F["FlowFacesContextLifecycleListener"]
    D --> G["Flow state + event + transition"]
    G --> H["JsfViewFactoryCreator"]
    H --> I["JsfViewFactory / JsfView"]
    I --> J["JSF lifecycle: restore, process, render"]
    J --> K["HTML or partial response"]
    L["JSF resource request"] --> M["faces:resources / JsfResourceRequestHandler"]
```

The diagram shows the primary responsibilities, not every internal call per phase. The key point is that flow requests are received by Spring MVC, while views are processed by the JSF lifecycle through the proper view factory.

## 2. What does JsfFlowHandlerAdapter do?

`JsfFlowHandlerAdapter` belongs to package:

```java
org.springframework.faces.webflow.JsfFlowHandlerAdapter
```

This class **extends `FlowHandlerAdapter`** from Spring Web Flow. Its documented difference is replacing the default `AjaxHandler` with `JsfAjaxHandler`. As a result, when JSF components send Ajax requests, the adapter can process requests/responses according to JSF's Ajax mechanism.

It acts at the **Spring MVC request-handling layer**:

- Receives requests routed by Spring MVC to the flow handler.
- Uses the configured `FlowExecutor` to launch or resume flows.
- Uses the JSF-specific Ajax handler for Ajax responses.
- Coordinates returning flow execution results to the client as supported by the adapter.

The adapter **does not build the JSF component tree itself** and does not define view templates. Creating and restoring views is handled by `JsfViewFactory` and the JSF lifecycle.

Common XML configuration:

```xml
<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

This is the Spring MVC-side configuration of JSF integration. Within the same application context, a `flowExecutor` bean must be configured with its registry and required listeners.

Do not register two competing adapters for the same mapping unintentionally. If the application still handles some flows with a regular `FlowHandlerAdapter`, inspect ordering and how Spring MVC picks handler adapters; in a JSF environment, the JSF adapter must be used for corresponding flow requests.

## 3. What do JsfViewFactoryCreator and JsfViewFactory do?

Spring Web Flow uses an SPI called `ViewFactoryCreator` to create a `ViewFactory` for each view-state. In a JSF environment, the Faces integration provides:

- `JsfViewFactoryCreator`: JSF-specific implementation of `ViewFactoryCreator`.
- `JsfViewFactory`: `ViewFactory` implementation that creates/restores JSF views.
- `JsfView`: represents a JSF view participating in a flow execution.

`JsfViewFactoryCreator` builds view factories using the view ID expression, expression parser, conversion service, binder configuration, and validator from flow builder services. It also supplies the convention for deriving a view ID from a state ID when the flow does not declare an explicit view ID.

`JsfViewFactory` is responsible for running the **RESTORE_VIEW** part of the JSF lifecycle at the start of a request and creating the next view when the flow transitions. `JsfView` coordinates the rest of the lifecycle: handling postbacks/user events and rendering the response.

You can picture the boundary as follows:

| Step | Primary component | Role |
| --- | --- | --- |
| Determine which view-state to display | Flow engine | Selects state and view ID |
| Create/restore view tree | `JsfViewFactory` | Performs RESTORE_VIEW work |
| Process postback | `JsfView` and JSF lifecycle | Applies request values, conversion, validation, model update, and action events |
| Advance flow | `FlowExecutor` | Receives flow events and runs transitions |
| Render | `JsfView` / JSF lifecycle | Performs RENDER_RESPONSE |

**The view factory is selected when flows are built.** Therefore, `flow-builder-services` configuration must be attached to the `flow-registry` building JSF flows. Simply creating a `JsfViewFactoryCreator` bean without wiring it into builder services does not guarantee view-states will use that factory.

## 4. FlowFacesContextLifecycleListener maintains FacesContext per request

`FacesContext` is the central object in the JSF lifecycle, providing request info, the view root, messages, response, and component processing state. In Web Flow integration, `FlowFacesContextLifecycleListener` manages a `FacesContext` for the duration of **a single Web Flow request**.

The class lives in package:

```java
org.springframework.faces.webflow.FlowFacesContextLifecycleListener
```

The listener is attached to `FlowExecutor` via `flow-execution-listeners`. It ensures Web Flow and JSF components can access an appropriate context during the current request.

Do not misinterpret this as "keeping one FacesContext alive across an entire multi-day flow." Each time the browser sends a request to continue the flow, the server handles a new HTTP request; the listener manages the context for that request. Flow executions and scoped data have their own lifecycles, distinct from `FacesContext`.

Listener configuration in XML:

```xml
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="facesContextListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="facesContextListener"
      class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener" />
```

If the listener is missing or registered on the wrong executor, errors may surface only when a JSF view accesses the context, processes a postback, or renders. Therefore check both startup and live requests.

## 5. Configuring flow-builder-services for Faces

`flow-builder-services` holds the services Web Flow uses when building flows, including the **view factory creator**. The custom `faces` namespace provides the element:

```xml
<faces:flow-builder-services id="flowBuilderServices" />
```

In a JSF setup, this element provides a Faces-compatible configuration; `JsfViewFactoryCreator` is selected by default in Faces builder services. Then the registry must reference that exact ID:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices"
                       base-path="/WEB-INF">
    <webflow:flow-location-pattern value="**/*-flow.xml" />
</webflow:flow-registry>
```

If the flow registry uses the default Spring MVC builder services, view-states may be built with an MVC view factory instead of the JSF view factory. Symptoms can include Web Flow looking for a JSP/view resolver when the flow expects a JSF view, or the lifecycle not being invoked as expected.

### When should you customize the view factory creator?

Normally, `<faces:flow-builder-services/>` alone is enough. When an application has special rendering requirements, you can customize `ViewFactoryCreator` through flow builder services configuration.

In Spring Web Flow 3.x's Java API, `org.springframework.faces.config.FlowBuilderServicesBuilder` provides `setViewFactoryCreator(...)`. This builder defaults to `JsfViewFactoryCreator`; replace it only when you have a custom implementation and have tested it thoroughly.

Do not instantiate `JsfViewFactory` manually inside a controller or action and attach it directly to the request. Web Flow needs the view factory integrated at the flow builder layer so every view-state is configured consistently.

## 6. Complete XML configuration for Spring Web Flow and JSF

The following example combines flow executor, listener, registry, and builder services in an application context. This is a reference structure for Spring Web Flow lines with corresponding JSF support:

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

    <webflow:flow-executor id="flowExecutor">
        <webflow:flow-execution-listeners>
            <webflow:listener ref="facesContextListener" />
        </webflow:flow-execution-listeners>
    </webflow:flow-executor>

    <webflow:flow-registry id="flowRegistry"
                           flow-builder-services="flowBuilderServices"
                           base-path="/WEB-INF">
        <webflow:flow-location-pattern value="**/*-flow.xml" />
    </webflow:flow-registry>

    <faces:flow-builder-services id="flowBuilderServices" />

    <bean id="facesContextListener"
          class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener" />

</beans>
```

This configuration does three things:

1. `flowExecutor` gets the listener that manages `FacesContext`.
2. `flowRegistry` uses JSF builder services when building flows.
3. `faces:flow-builder-services` provides JSF-appropriate view rendering configuration.

The application must still declare service beans, view templates, servlet mappings, a JSF implementation, and the Spring MVC adapter. The example above does not replace the entire web application configuration.

## 7. Registering JsfFlowHandlerAdapter and the JSF resource handler

In Spring MVC configuration, use `JsfFlowHandlerAdapter` and register the resource handler:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:faces="http://www.springframework.org/schema/faces"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           https://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/faces
           https://www.springframework.org/schema/faces/spring-faces.xsd">

    <faces:resources />

    <bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor" />
    </bean>

</beans>
```

`faces:resources` delegates JSF resource requests to the JSF `ResourceHandler`, such as component library CSS, JavaScript, and images. In Java configuration extending `AbstractFacesFlowConfiguration`, `JsfResourceRequestHandler` is registered automatically by the framework-provided base configuration.

Two points to distinguish:

- `JsfFlowHandlerAdapter` handles requests entering flows and uses `JsfAjaxHandler`.
- `faces:resources` handles resource requests; it does not replace the view factory and does not define states/transitions.

If component resources fail to load, check resource mappings and resource handler responses, not just the flow XML.

## 8. DispatcherServlet and FacesServlet in web.xml

With Spring Web Flow's JSF integration, flow requests are typically routed through **Spring MVC DispatcherServlet**. Spring Web Flow documentation instructs configuring `FacesServlet` so the JSF implementation initializes properly, even though in this model flow requests normally do not pass through `FacesServlet`.

Example mapping structure:

```xml
<servlet>
    <servlet-name>Spring MVC Dispatcher Servlet</servlet-name>
    <servlet-class>org.springframework.web.servlet.DispatcherServlet</servlet-class>
    <init-param>
        <param-name>contextConfigLocation</param-name>
        <param-value>/WEB-INF/web-application-config.xml</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>Spring MVC Dispatcher Servlet</servlet-name>
    <url-pattern>/spring/*</url-pattern>
</servlet-mapping>

<!-- FacesServlet is declared so the JSF implementation bootstraps. -->
<servlet>
    <servlet-name>Faces Servlet</servlet-name>
    <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>Faces Servlet</servlet-name>
    <url-pattern>*.faces</url-pattern>
</servlet-mapping>
```

Here, URLs starting with `/spring/` are received by Spring MVC. The `*.faces` mapping illustrates configuring `FacesServlet` for implementation bootstrap; it does not mean every Web Flow request must pass through this servlet.

**Choose the right package for your version:**

| Integration line | FacesServlet class | Reference requirement |
| --- | --- | --- |
| Spring Web Flow 2.5.x with JSF 2.x | `javax.faces.webapp.FacesServlet` | `javax`-era JSF API |
| Spring Web Flow 3.0.x with Jakarta Faces | `jakarta.faces.webapp.FacesServlet` | Jakarta Faces API |

Do not mix `javax.faces` and `jakarta.faces` in the same integration stack. The Servlet container, Spring Framework, Spring Web Flow, JSF implementation, and component libraries must belong to a compatible combination.

## 9. Defining flows and view-states using Facelets

A booking flow can declare a flow-level model for views to share:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterBookingDetails">

    <var name="booking"
         class="com.example.booking.BookingForm" />

    <view-state id="enterBookingDetails"
                view="booking/enterBookingDetails.xhtml">
        <transition on="continue" to="reviewBooking" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <view-state id="reviewBooking"
                view="booking/reviewBooking.xhtml">
        <transition on="revise" to="enterBookingDetails" />
        <transition on="confirm" to="bookingConfirmed" />
    </view-state>

    <end-state id="bookingConfirmed" />
    <end-state id="bookingCancelled" />
</flow>
```

In Facelets, flow variables can be referenced via EL. Illustrative example for Jakarta Faces 4:

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html">
<h:head>
    <title>Booking Information</title>
</h:head>
<h:body>
    <h:form id="bookingForm">
        <h:outputLabel for="guestName" value="Guest name" />
        <h:inputText id="guestName"
                     value="#{booking.guestName}"
                     required="true" />
        <h:message for="guestName" />

        <h:commandButton value="Continue"
                         action="continue" />
        <h:commandButton value="Cancel"
                         action="cancel"
                         immediate="true" />
    </h:form>
</h:body>
</html>
```

Here:

- `#{booking.guestName}` accesses the flow-declared `booking` variable; you do not necessarily need a `flowScope` prefix in EL because Web Flow provides a variable resolver for scopes.
- `action="continue"` produces a JSF action outcome that Web Flow integration turns into the `continue` flow event.
- Transition `on="continue"` handles that event and advances to `reviewBooking`.
- `required="true"` is JSF-side validation on the component; it can be displayed via `h:message`.

This example uses Jakarta Faces 4 component namespaces. With JSF 2.x, Facelets namespaces typically use legacy URIs per that JSF version's documentation. Do not copy namespaces mechanically across generations.

## 10. View IDs, naming conventions, and the view factory

The `view` attribute on `view-state` is the view identifier processed by the view factory. With JSF, the view ID is typically a Facelets path, such as `booking/enterBookingDetails.xhtml` or an absolute path depending on how templates and flows are laid out.

`JsfViewFactoryCreator` provides `getViewIdByConvention(viewStateId)` to derive a view ID by convention when the flow does not specify an explicit view ID. If the project uses custom directories or suffixes, declaring `view` explicitly makes lookups easier to inspect.

For example:

```xml
<view-state id="enterBookingDetails"
            view="booking/enterBookingDetails.xhtml" />
```

If the view factory cannot find a view, check:

1. Which resource the flow definition was loaded from.
2. The actual view ID supplied by the state.
3. Whether the Facelets file is in a location discoverable by the JSF `ViewHandler`.
4. Whether the context path or servlet mapping alters the path.
5. Whether the flow registry's view factory creator is the JSF type.

Do not just rename files or add suffixes at random. Determine the exact view ID Web Flow passed and compare it with JSF's template layout.

## 11. Handling JSF action events with transitions

JSF components can emit action events without requiring a managed bean solely for page navigation:

```xml
<h:commandButton value="Continue" action="continue" />
```

In the flow:

```xml
<view-state id="enterBookingDetails">
    <transition on="continue" to="reviewBooking" />
</view-state>
```

Web Flow receives the `continue` event and decides the transition. This keeps navigation rules inside the flow definition instead of splitting them across `faces-config.xml` and managed beans.

Two useful event patterns:

**In-page events:** a transition without a `to` attribute can run an action and re-render the same view-state.

```xml
<view-state id="reviewHotels">
    <on-render>
        <evaluate expression="bookingService.findHotels(searchCriteria)"
                  result="viewScope.hotels"
                  result-type="dataModel" />
    </on-render>

    <transition on="next">
        <evaluate expression="searchCriteria.nextPage()" />
    </transition>
</view-state>
```

**Events navigating to another view:** a transition with `to` changes state and can assign data before leaving the view.

```xml
<view-state id="reviewHotels">
    <transition on="select" to="reviewHotel">
        <set name="flowScope.hotel" value="hotels.selectedRow" />
    </transition>
</view-state>
```

In the JSF table example, `result-type="dataModel"` can use Spring Faces' converter to wrap a list into a `DataModel` supporting row-selection tracking. Then a command link's action event can read the selected row via `hotels.selectedRow`. Verify the converter alias and `DataModel` type in your actual version; do not assume every `List` automatically exposes a `selectedRow` property.

## 12. Ajax, partial rendering, and redirects

JSF component libraries can send Ajax postbacks and render part of a page. `JsfFlowHandlerAdapter` uses `JsfAjaxHandler` to integrate Ajax handling with flow requests.

A Facelets component can use:

```xml
<h:commandButton value="Next Page"
                 action="next">
    <f:ajax execute="@form" render="results" />
</h:commandButton>
```

If the flow needs to specify fragments to render from the flow definition, use `<render>` inside the transition:

```xml
<view-state id="reviewHotels">
    <transition on="next">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="hotels:searchResultsFragment" />
    </transition>
</view-state>
```

Fragment names must match the component naming/identifiers used by the JSF view and Web Flow integration. Do not guess render IDs; inspect the component tree and actual responses.

### Redirecting within the same state

Web Flow typically uses POST-REDIRECT-GET when entering a view-state so Refresh/Back does not resubmit a POST. For Ajax requests, the flow usually does not need to redirect the same way. Some older JSF implementations/listeners may assume `FacesContext` spans the lifecycle cleanly and have trouble with redirects within the same view-state.

If you encounter a specific error related to redirecting within the same state, Web Flow allows configuring `redirect-in-same-state` on the flow executor:

```xml
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-attributes>
        <webflow:redirect-in-same-state value="false" />
    </webflow:flow-execution-attributes>
</webflow:flow-executor>
```

Only change this option after reproducing the issue and testing its effect on Back/Refresh. Disabling redirects can alter navigation behavior and trigger browser form-resubmission warnings.

## 13. Distinguishing the JSF lifecycle from the Web Flow lifecycle

A common integration mistake is thinking JSF and Web Flow share a single lifecycle. In reality, each framework manages a different concern:

| JSF lifecycle / components | Web Flow lifecycle |
| --- | --- |
| Restores view/component tree | Restores flow execution and state |
| Apply Request Values | Reads postback data into components |
| Process Validations | Runs JSF converters/validators |
| Update Model Values | Updates models referenced by components |
| Invoke Application | Fires JSF action events |
| Render Response | Renders the JSF view |
| Does not govern the full business workflow | Receives events, runs transitions/actions, and picks next state |

`JsfViewFactory` and `JsfView` coordinate the necessary phases so JSF views participate in the flow. When an action event fires, Web Flow processes the event according to the current state's transitions.

For example, a JSF required field can fail validation before the action event is invoked. In that case, the flow never receives `continue` as a valid submission. Looking only at Web Flow logs without checking JSF messages might mislead you into thinking a transition is missing.

Conversely, passing JSF component validation does not guarantee the entire flow's business rules are satisfied. Web Flow services/validators must still verify data per business requirements.

## 14. Common errors and how to investigate

| Symptom | Where to check | Remediation path |
| --- | --- | --- |
| Flow opens but JSF view does not render | `flow-builder-services` and `JsfViewFactoryCreator` | Confirm registry uses Faces builder services and valid view IDs |
| `FacesContext.getCurrentInstance()` returns null in action | `FlowFacesContextLifecycleListener` | Verify listener is attached to the right `FlowExecutor` |
| JSF action does not trigger transition | Component action outcome and event mapping | Compare `action="continue"` with `transition on="continue"` |
| Ajax postback returns wrong response | `JsfFlowHandlerAdapter` / `JsfAjaxHandler` | Check which adapter Spring MVC picks and whether request is true JSF Ajax |
| Component CSS/JS/images fail to load | `faces:resources` / resource handler | Check resource URLs, handler mapping, and response status |
| Facelets template not found | View ID and file location | Cross-check `view`, conventions, and template layout |
| Validation shows error yet flow does not move | JSF lifecycle/messages | Inspect conversion/validation before Invoke Application |
| Back/Refresh causes resubmission | PRG, execution key, and redirects | Check redirect responses, Ajax vs. non-Ajax |
| `ClassNotFoundException` for `javax.faces` or `jakarta.faces` | JSF and Spring Faces versions | Align namespaces, API, implementation, and container |
| Custom component does not work | Component library and JSF version | Check compatibility matrix and lifecycle extensions |

Enable selective logging when needed:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.faces=DEBUG
logging.level.org.springframework.webflow.mvc.servlet=DEBUG
```

Exact logger names and log verbosity may vary by version. When debugging, collect flow ID, state ID, event, view ID, HTTP method, Ajax/non-Ajax status, and the deepest exception. Do not write full sessions or user data into shared logs.

## 15. Choosing the right JSF and Jakarta Faces release line

JSF integration depends tightly on the API generation supported by Spring Web Flow:

| Spring Web Flow Line | Documented requirement | Faces Package |
| --- | --- | --- |
| Spring Web Flow 2.5.x | JSF 2.2 or higher | `javax.faces.*` |
| Spring Web Flow 3.0.x | JSF/Jakarta Faces 4.0 or higher | `jakarta.faces.*` |

Spring Web Flow 3.0.x documentation also specifies a baseline of Java 17 and Spring Framework 6.0 or higher. Therefore, when upgrading, align consistently:

- `spring-webflow` and `spring-faces` versions from the same release line.
- Spring Framework and JDK.
- JSF implementation, Servlet container, and Servlet API.
- Component libraries such as PrimeFaces or third-party extensions.
- Namespaces in `web.xml`, Facelets, and custom converters/validators.
- Legacy libraries depending on `javax.faces` or `javax` Servlet APIs.

Do not mix older `spring-faces` lines with Jakarta Faces merely by rewriting imports. The two API generations define distinct Java types; a class compiled against `javax.faces.context.FacesContext` does not become compatible with `jakarta.faces.context.FacesContext`.

If the application still uses JSF 2.x, lock down a compatible combination before upgrading. When moving to Web Flow 3.x, verify all Jakarta Faces 4.0+ requirements and Servlet/Jakarta runtime changes.

## 16. Integration testing from request to view factory

A configuration that starts without errors does not yet prove the JSF lifecycle and Web Flow transitions work together properly. Test at minimum:

| Scenario | Action | Expected verification |
| --- | --- | --- |
| Open flow | GET flow start URL | `DispatcherServlet` and `JsfFlowHandlerAdapter` select the right flow |
| Render view | Enter state with Facelets view | `JsfViewFactory` restores/creates the view and renders the template |
| Postback | Submit a valid field | JSF updates the model and action emits event |
| Transition | Click Continue | Web Flow receives event and moves to expected state |
| JSF validation | Leave required field blank | JSF displays message; action/transition does not run as valid submit |
| Flow validation | JSF validation passes but business rule fails | Web Flow validator/service blocks transition or reports designed error |
| In-page event | Click pagination | Transition without `to` updates model and re-renders same view |
| Ajax | Send request via `f:ajax` | Valid partial response and expected fragment updated |
| Resources | Load component CSS/JavaScript | Resource handler serves assets successfully |
| Back/Refresh | Go back or refresh | Execution keys, redirects, and snapshots follow policy |
| Session timeout | Resume old URL after timeout | Handled safely as expired |
| Version compatibility | Deploy exact dependency set | No mixing of `javax.faces` and `jakarta.faces` classes |

When testing flows at the engine layer, you can use Spring Web Flow's test utilities to verify states and events. However, add **web integration tests** to confirm `DispatcherServlet`, the adapter, JSF lifecycle, view factory, and resource handler work together. Unit-testing transitions does not replace testing Faces postbacks.

## 17. Lab exercise: finding why JSF views fail to be created

An application has this flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterProfile">

    <var name="profile" class="com.example.ProfileForm" />

    <view-state id="enterProfile" view="profile/edit.xhtml">
        <transition on="continue" to="reviewProfile" />
    </view-state>

    <view-state id="reviewProfile" view="profile/review.xhtml" />
</flow>
```

Spring MVC receives the request and the flow executor finds the flow. However, upon entering `enterProfile`, the application tries to resolve the view using an MVC view resolver even though the template is Facelets. The current configuration uses Spring MVC's default builder services.

**Questions:**

1. Why can `FlowExecutor` find the flow while the view still fails to render?
2. Which component needs to be configured in `flow-builder-services`?
3. Does `JsfFlowHandlerAdapter` replace `JsfViewFactoryCreator`?
4. Which listener must be attached to `FlowExecutor` to manage `FacesContext`?
5. What else should be verified in Spring MVC and JSF resource mappings?

**Solution hints:**

- The registry loaded the flow definition, yet the view-state was built with a view factory unsuitable for JSF.
- Configure `<faces:flow-builder-services id="flowBuilderServices"/>` and attach `flow-builder-services="flowBuilderServices"` to the flow registry to use the Faces configuration with `JsfViewFactoryCreator`.
- `JsfFlowHandlerAdapter` is only a Spring MVC adapter extending `FlowHandlerAdapter` and using `JsfAjaxHandler`. It does not replace the view factory creator.
- Register `FlowFacesContextLifecycleListener` in the executor's `flow-execution-listeners`.
- Check `DispatcherServlet` mapping, verify the `JsfFlowHandlerAdapter` bean points to the right executor, check `faces:resources`/`JsfResourceRequestHandler`, and verify view IDs match Facelets templates.

**Key takeaway:** `JsfFlowHandlerAdapter` connects Spring MVC requests to Web Flow and handles JSF Ajax; `JsfViewFactoryCreator`/`JsfViewFactory` creates and restores views per the JSF lifecycle; `FlowFacesContextLifecycleListener` manages `FacesContext` for Web Flow requests. Configuring all three boundaries properly ensures flow states, JSF components, postbacks, validation, and transitions work reliably together.

## Official References

- [Spring Web Flow 3.0.x Reference Guide — JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [Spring Web Flow 2.5.x Reference Guide — JSF Integration](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/spring-faces.html)
- [JsfFlowHandlerAdapter API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfFlowHandlerAdapter.html)
- [JsfViewFactoryCreator API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfViewFactoryCreator.html)
- [JsfViewFactory API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfViewFactory.html)
- [FlowBuilderServicesBuilder API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/config/FlowBuilderServicesBuilder.html)

Always verify against documentation for your exact version. Details such as `javax.faces` vs. `jakarta.faces` packages, XML schemas, servlet mappings, and component libraries must be consistent within the same runtime stack.
