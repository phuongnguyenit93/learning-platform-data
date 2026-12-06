# Facelets, View Identifiers, and UI Resources in Spring Web Flow

## 1. The role of Facelets in a multi-step flow

Spring Web Flow (SWF) models web journeys using flow definitions, states, events, and transitions. Each `view-state` is a pause point that renders a UI, receives user actions, and continues the flow. When using JavaServer Faces (JSF), the UI can be built with **Facelets**: an XHTML template format declaring components such as `h:form`, `h:inputText`, `h:commandButton`, `h:dataTable`, and UI library widgets.

The two frameworks handle two cooperating halves:

- **Spring Web Flow** manages flow execution, current state, events, scopes, transitions, and when views are displayed.
- **JSF/Facelets** builds the component tree, runs the JSF lifecycle, binds component values to models, renders HTML, and manages resources such as CSS, JavaScript, and images.

For example, a booking flow has steps `enterDetails`, `review`, and `completed`. State `enterDetails` points to a Facelets page where the user enters the guest name and check-in date. When they click Continue, JSF processes the component tree and fires an action event; Spring Faces integration converts that action into a flow event. The flow selects the matching transition and can move to state `review`, which renders another Facelets view.

What this lesson clarifies is **view identifiers**. An XHTML page may be referenced by several kinds of IDs: flow ID, state ID, JSF view ID, component ID, JSF-generated client ID, and flow execution key. They mean different things. Mixing them up lets the application build the flow cleanly yet fail to find the XHTML file, fail to post back to the right execution, or fail to update the right component via Ajax.

After this lesson, you will be able to:

1. Distinguish flow ID, state ID, JSF view ID, Facelets resource path, component ID, client ID, and flow execution key.
2. Use `view-state` defaults by convention or declare the `view` attribute with relative/absolute paths.
3. Organize Facelets pages, templates, `ui:define`, `ui:insert`, and `ui:include` in a maintainable layout.
4. Configure Spring Web Flow JSF integration with `faces:flow-builder-services`, `FlowFacesContextLifecycleListener`, `JsfFlowHandlerAdapter`, and `faces:resources`.
5. Understand the role of `FlowViewHandler`, JSF view state, and execution URLs during postbacks.
6. Serve CSS, JavaScript, and images through the JSF `ResourceHandler`, distinguishing resource URLs from flow view URLs.
7. Diagnose view-not-found errors, wrong suffixes, form postback failures, resource 404s, Ajax partial rendering issues, and `javax` vs. `jakarta` namespace mismatches.

## 2. Map of identifier types

Before configuring anything, distinguish the identifiers that commonly appear in an application.

| Identifier | Example | Who manages it? | Role |
|---|---|---|---|
| Flow ID | `booking` | Flow registry | Selects the flow definition to launch. |
| State ID | `enterDetails` | Flow definition | Uniquely identifies a state within the flow. |
| JSF view ID | `/WEB-INF/flows/booking/enterDetails.xhtml` | JSF `ViewHandler` | Context-relative path identifying the view to create/restore. |
| Facelets resource path | `resources/css/booking.css` or `/WEB-INF/layout/main.xhtml` | JSF Facelets/ResourceHandler | File location of XHTML, CSS, JavaScript, or images. |
| Component ID | `guestName` | JSF component tree | Local ID of a component inside a view. |
| Client ID | `bookingForm:guestName` | JSF naming container | Final ID used in HTML/JSF Ajax after prepending naming containers. |
| Flow execution key | SWF-generated key | Flow execution repository | Identifies an execution or snapshot so postbacks resume the right journey. |

Examples:

- `booking` is not an XHTML filename.
- `enterDetails` is a state ID, not necessarily the page name.
- `/WEB-INF/flows/booking/enterDetails.xhtml` is the JSF view ID pointing to the template.
- `guestName` is a component ID inside XHTML, not a state.
- `bookingForm:guestName` can be the client ID when the form is a naming container.
- The execution key is managed by SWF; never name it yourself after a state or component.

```mermaid
flowchart TD
    F["Flow ID: booking"] --> S1["State ID: enterDetails"]
    F --> S2["State ID: review"]
    S1 --> V1["JSF view ID<br/>/WEB-INF/flows/booking/enterDetails.xhtml"]
    S2 --> V2["JSF view ID<br/>/WEB-INF/flows/booking/review.xhtml"]
    V1 --> T["Facelets template tree"]
    T --> C["Component ID: guestName"]
    C --> CID["Client ID: bookingForm:guestName"]
    E["Flow execution key"] -. "embedded in form postback" .-> T
```

The diagram shows conceptual relationships. JSF may generate different client IDs depending on naming containers, composite components, or UI libraries. The execution key is not part of the view filename.

## 3. view-state and how JSF view IDs are resolved

### 3.1. Default convention: state ID maps to view

A `view-state` can omit the `view` attribute. In that case, SWF uses the state ID by convention to look up the template in the flow's working directory.

Example flow definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDetails">

    <var name="booking"
         class="com.example.booking.BookingForm" />

    <view-state id="enterDetails" model="booking">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

Suppose the flow definition is located at:

```text
/WEB-INF/flows/booking/booking-flow.xml
```

By convention, state `enterDetails` can map to template:

```text
/WEB-INF/flows/booking/enterDetails.xhtml
```

and state `review` can map to:

```text
/WEB-INF/flows/booking/review.xhtml
```

This convention is handy when each state has a template of the same name. However, in applications with many views, many fragments, or feature-organized filenames, declaring the `view` attribute explicitly is usually clearer.

### 3.2. View ID relative to the flow directory

The `view` attribute can be a path relative to the flow's working directory:

```xml
<view-state id="enterDetails"
            view="bookingDetails.xhtml"
            model="booking">
    <transition on="next" to="review" />
</view-state>
```

If the flow sits in `/WEB-INF/flows/booking/`, the corresponding view is:

```text
/WEB-INF/flows/booking/bookingDetails.xhtml
```

You can point into subdirectories:

```xml
<view-state id="review"
            view="pages/bookingReview.xhtml" />
```

Here, the path resolves relative to the flow's working directory. If you move the flow definition to a different folder, re-check all relative view IDs.

### 3.3. Absolute view ID within the web application

To specify a full path from the web application root, start with `/`:

```xml
<view-state id="enterDetails"
            view="/WEB-INF/views/booking/enterDetails.xhtml"
            model="booking">
    <transition on="next" to="review" />
</view-state>
```

This decouples the flow XML location from the Facelets page location. It works well when multiple flows share a view folder or when the UI team manages templates in a separate directory structure.

On the other hand, absolute paths couple the flow tightly to the web application's directory layout. When renaming or moving files, update the corresponding view IDs and run rendering tests.

### 3.4. Logical view IDs vs. JSF resource paths

SWF supports various view ID styles depending on the view framework. With a Spring MVC view resolver, an ID might be a logical name like `bookingDetails`. With JSF/Facelets, interpret the view ID per the JSF contract: a context-relative path identifying the view-building resource, usually an XHTML file.

| Configuration | Meaning |
|---|---|
| `view="bookingDetails.xhtml"` | View relative to the flow's working directory. |
| `view="/WEB-INF/views/bookingDetails.xhtml"` | Absolute view from the web application root. |
| `view="bookingDetails"` | Logical name usable with some MVC ViewResolvers; not automatically a Facelets file. |
| `view="/WEB-INF/views/bookingDetails.xhtml"` in JSF | Explicit path to the Facelets view. |

Do not put a Thymeleaf/JSP logical view name into a JSF flow and expect JSF to locate the file automatically. Check the `ViewFactory`/view technology configured on `flow-builder-services`.

### 3.5. State IDs do not need to match filenames

A flow can name states after business behavior while naming view files after UI structure:

```xml
<view-state id="collectGuestInformation"
            view="forms/guest-details.xhtml"
            model="booking">
    <transition on="continue" to="reviewBooking" />
</view-state>

<view-state id="reviewBooking"
            view="summary/booking-review.xhtml">
    <transition on="edit" to="collectGuestInformation" />
    <transition on="confirm" to="completed" />
</view-state>
```

This naming makes state IDs reflect **navigation semantics**, while view IDs reflect **UI resources**. When reading flow logs, developers see `collectGuestInformation`; when inspecting the filesystem, they look up `forms/guest-details.xhtml`.

## 4. Organizing Facelets and resource directories

A sample structure:

```text
src/main/webapp/
└── WEB-INF/
    ├── flows/
    │   └── booking/
    │       ├── booking-flow.xml
    │       ├── enterDetails.xhtml
    │       ├── review.xhtml
    │       └── messages.properties
    ├── views/
    │   └── shared/
    │       └── error.xhtml
    └── layout/
        ├── main.xhtml
        └── fragments/
            ├── header.xhtml
            └── footer.xhtml

src/main/webapp/resources/
├── css/
│   └── booking.css
├── js/
│   └── booking.js
└── images/
    └── hotel-placeholder.svg
```

Meaning:

- `WEB-INF/flows/booking/` holds the flow definition and flow-specific Facelets pages.
- `WEB-INF/layout/` holds shared layout templates and fragments.
- `WEB-INF/views/shared/` can hold internal views that should not be directly reachable by URL.
- `resources/` is the standard location for JSF web resources such as CSS, JavaScript, and images.
- `messages.properties` can hold the flow-scoped message bundle if the resource/message source is configured accordingly.

Placing XHTML files under `WEB-INF` prevents direct access over normal URLs; pages render through JSF/SWF. Resources that browsers must load directly—such as CSS, JavaScript, and images—must be served via the JSF `ResourceHandler` or an appropriate static resource handler.

Never store configuration files, secrets, user data, or uploaded files inside public resource directories.

## 5. Platform configuration for JSF and Spring Web Flow

Spring Web Flow 3.0 requires **Jakarta Faces 4.0 or higher**. Therefore examples in this section use Jakarta namespaces and `jakarta.*` packages. SWF 2.x or older JSF projects use `javax.*` with different configuration; do not mix dependencies or namespaces across generations.

### 5.1. Configuring DispatcherServlet and FacesServlet

In JSF integration with SWF 3.0, flow requests are normally routed through Spring MVC's `DispatcherServlet` and `JsfFlowHandlerAdapter`. `FacesServlet` must still be declared so the JSF implementation initializes properly, though it usually does not directly receive runtime flow requests.

Abbreviated `web.xml` example:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <context-param>
        <param-name>jakarta.faces.DEFAULT_SUFFIX</param-name>
        <param-value>.xhtml</param-value>
    </context-param>

    <servlet>
        <servlet-name>spring</servlet-name>
        <servlet-class>org.springframework.web.servlet.DispatcherServlet</servlet-class>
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

    <!-- Declared so the JSF implementation bootstraps; runtime flows go through DispatcherServlet. -->
    <servlet>
        <servlet-name>Faces Servlet</servlet-name>
        <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>Faces Servlet</servlet-name>
        <url-pattern>*.faces</url-pattern>
    </servlet-mapping>
</web-app>
```

`jakarta.faces.DEFAULT_SUFFIX=.xhtml` declares the default Facelets view template suffix in this sample configuration. Depending on the app, other standard Facelets parameters may control view mappings, development refresh, or tag library files. Declare only the parameters you need and verify against your exact Jakarta Faces version.

The `/spring/*` mapping is an example for `DispatcherServlet`. Actual paths depend on your application's URL strategy and `FlowUrlHandler`. Avoid overlapping mappings that cause `FacesServlet` or another servlet to intercept flow requests before Spring MVC sees them.

### 5.2. Configuring flow builder services for JSF

When using JSF, `flow-builder-services` must be configured from the `faces` namespace so the flow registry uses a JSF-compatible view factory.

Spring XML example:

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

Key components:

- `faces:flow-builder-services` configures flow-building services for JSF, including the proper view factory.
- `FlowFacesContextLifecycleListener` manages a `FacesContext` for the duration of a flow request and releases it after the request finishes.
- `flowRegistry` uses these builder services when constructing flow definitions.
- `base-path="/WEB-INF"` and `flow-location-pattern` illustrate organizing flow XMLs under `WEB-INF`.

If the registry uses Web Flow's default builder services instead of JSF-specific builder services, flows may be created for a different view technology and fail to render Facelets as intended.

### 5.3. Using JsfFlowHandlerAdapter and the JSF resource handler

In the Spring MVC context, JSF integration needs a dedicated adapter:

```xml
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

`JsfFlowHandlerAdapter` extends `FlowHandlerAdapter` and replaces the default Ajax handler with `JsfAjaxHandler`, suited for JSF Ajax requests. `faces:resources` registers forwarding of resource requests to the JSF `ResourceHandler`.

When using Java configuration extending `AbstractFacesFlowConfiguration`, SWF registers `JsfResourceRequestHandler` automatically; therefore do not duplicate that same handler in XML if the base configuration already provides it.

### 5.4. Java configuration

A typical Java configuration extending `AbstractFacesFlowConfiguration`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.faces.config.AbstractFacesFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.execution.FlowExecutor;
import org.springframework.faces.webflow.FlowFacesContextLifecycleListener;

@Configuration
public class WebFlowConfig extends AbstractFacesFlowConfiguration {

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry())
                .addFlowExecutionListener(
                        new FlowFacesContextLifecycleListener())
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .setBasePath("/WEB-INF")
                .addFlowLocationPattern("**/*-flow.xml")
                .build();
    }
}
```

This is the flow/JSF configuration per SWF 3.x APIs; add Spring MVC configuration and register `JsfFlowHandlerAdapter` according to your application's setup. Exact imports and builder signatures must match the minor release in your dependency tree. Do not use an `AbstractFacesFlowConfiguration` class from a different SWF version than the running `spring-webflow`.

## 6. Facelets XHTML: composition, templates, and component tree

### 6.1. Standalone Facelets page

Facelets uses well-formed XHTML. With Jakarta Faces 4, namespaces can be declared as:

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core"
      xmlns:ui="jakarta.faces.facelets">

<h:head>
    <title>Enter Booking Information</title>
    <h:outputStylesheet library="css" name="booking.css" />
    <h:outputScript library="js" name="booking.js" target="body" />
</h:head>

<h:body>
    <h:form id="bookingForm">
        <h:messages id="messages" />

        <h:outputLabel for="guestName" value="Guest name" />
        <h:inputText id="guestName"
                     value="#{booking.guestName}"
                     required="true" />
        <h:message for="guestName" />

        <h:commandButton id="next"
                         value="Continue"
                         action="next" />
    </h:form>
</h:body>
</html>
```

In this example, `booking` is a flow variable exposed by Spring Faces' integrated JSF EL resolver. The `h:commandButton` emits action outcome `next`; Spring Web Flow receives that action event and matches `<transition on="next">` in the view-state.

Do not write `action="booking/review.xhtml"` on a command button to navigate directly like a plain JSF app. When using a flow, state transitions should be governed by the flow definition.

### 6.2. Using templates with ui:composition

An application can use a shared layout for headers, navigation, footers, and each flow view's custom content.

Layout file `/WEB-INF/layout/main.xhtml`:

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:ui="jakarta.faces.facelets">

<h:head>
    <title>
        <ui:insert name="title">Booking Portal</ui:insert>
    </title>
    <h:outputStylesheet library="css" name="site.css" />
</h:head>

<h:body>
    <header>
        <ui:include src="/WEB-INF/layout/fragments/header.xhtml" />
    </header>

    <main>
        <ui:insert name="content" />
    </main>

    <footer>
        <ui:include src="/WEB-INF/layout/fragments/footer.xhtml" />
    </footer>
</h:body>
</html>
```

Facelets page `/WEB-INF/flows/booking/enterDetails.xhtml`:

```xml
<ui:composition xmlns="http://www.w3.org/1999/xhtml"
                xmlns:h="jakarta.faces.html"
                xmlns:f="jakarta.faces.core"
                xmlns:ui="jakarta.faces.facelets"
                template="/WEB-INF/layout/main.xhtml">

    <ui:define name="title">Booking Information</ui:define>

    <ui:define name="content">
        <h:form id="bookingForm">
            <h:messages id="messages" />

            <h:outputLabel for="guestName" value="Guest name" />
            <h:inputText id="guestName"
                         value="#{booking.guestName}"
                         required="true" />
            <h:message for="guestName" />

            <h:commandButton id="next"
                             value="Continue"
                             action="next" />
        </h:form>
    </ui:define>
</ui:composition>
```

`ui:composition` defines a composition using a template; `ui:define` supplies sections inserted into the layout via `ui:insert`; `ui:include` reuses XHTML fragments. Fragments are part of the same JSF view/component tree, not independent flow states.

### 6.3. Structuring fragments for Ajax support

Example room-search results fragment:

```xml
<ui:composition xmlns="http://www.w3.org/1999/xhtml"
                xmlns:h="jakarta.faces.html"
                xmlns:ui="jakarta.faces.facelets">

    <h:panelGroup id="roomResults" layout="block">
        <h:dataTable value="#{rooms}" var="room">
            <h:column>
                <h:outputText value="#{room.name}" />
            </h:column>
            <h:column>
                <h:outputText value="#{room.price}" />
            </h:column>
        </h:dataTable>
    </h:panelGroup>
</ui:composition>
```

If a flow transition requests fragment rendering:

```xml
<view-state id="searchRooms" view="searchRooms.xhtml">
    <on-render>
        <evaluate expression="roomService.search(criteria)"
                  result="viewScope.rooms"
                  result-type="dataModel" />
    </on-render>

    <transition on="nextPage">
        <evaluate expression="criteria.nextPage()" />
        <render fragments="searchForm:roomResults" />
    </transition>
</view-state>
```

Fragment names in `render` must match the component/client ID conventions used by the integrated view framework. In JSF, component IDs can be prefixed by naming containers—for example, form `searchForm` containing panel `roomResults` yields `searchForm:roomResults`. Inspect the rendered HTML IDs and test Ajax live; do not guess IDs from XHTML filenames.

## 7. ViewHandler and JSF postbacks within a flow

### 7.1. Why must forms submit to the exact execution URL?

In a pure JSF app, `ViewHandler` determines the action URL and JSF state submitted with a form. With SWF, postbacks must return to the active flow execution, not merely a generic XHTML path.

Spring Faces provides `FlowViewHandler`, a wrapper around JSF's `ViewHandler`. It supplies the right action URL for JSF forms, including the flow execution URL and current execution key, so SWF recognizes postbacks and resumes the right execution.

Therefore, with standard JSF/SWF setup, use `h:form` normally:

```xml
<h:form id="bookingForm">
    <h:inputText id="guestName" value="#{booking.guestName}" />
    <h:commandButton id="next" value="Continue" action="next" />
</h:form>
```

Do not hard-code `action="/spring/booking"` on the form, do not append execution keys manually, and do not tamper with the hidden `jakarta.faces.ViewState` input. Those details are managed by `FlowViewHandler`, `FlowResponseStateManager`, and Spring Faces' view-state saving mechanism.

### 7.2. JSF view state and Web Flow view scope

Spring Faces integrates JSF state management with Web Flow. `FlowRenderKit` uses Web Flow's response state manager to store JSF state in a Web Flow-managed view-scoped variable; the flow execution key serves as the state token value when identifying postbacks.

This binds view state to the flow execution and `view-state` lifecycle instead of keeping a separate JSF state store disconnected from the flow.

Consequences:

- Never copy a hidden `jakarta.faces.ViewState` from another page into the current form.
- Never reuse the same form action URL across multiple flow executions by hard-coding it.
- Never store a JSF component tree or `FacesContext` inside a Spring singleton.
- If the view-state has been left behind or the execution key is no longer valid, an old postback may fail to restore; handle it per the application's expired-execution/error policy.

### 7.3. Action outcomes are flow events

A command component can emit an event via an action string:

```xml
<h:commandButton id="continue"
                 value="Continue"
                 action="next" />
<h:commandButton id="cancel"
                 value="Cancel"
                 action="cancel" />
```

The flow definition handles matching events:

```xml
<view-state id="enterDetails" view="enterDetails.xhtml" model="booking">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>

<view-state id="review" view="review.xhtml">
    <transition on="back" to="enterDetails" />
    <transition on="confirm" to="completed" />
</view-state>
```

`action="next"` is an outcome/action event bridged by Spring Faces to the flow. It is not a page navigation URL. Flow transitions decide the destination state.

### 7.4. In-view events vs. events transitioning to another view

A transition without `to` can handle an event and re-render the same view:

```xml
<view-state id="searchHotels" view="search.xhtml">
    <on-render>
        <evaluate expression="hotelService.findHotels(criteria)"
                  result="viewScope.hotels"
                  result-type="dataModel" />
    </on-render>

    <transition on="nextPage">
        <evaluate expression="criteria.nextPage()" />
    </transition>

    <transition on="select" to="reviewHotel">
        <set name="flowScope.hotel" value="hotels.selectedRow" />
    </transition>
</view-state>
```

In Facelets:

```xml
<h:commandLink id="nextPage" value="Next Page" action="nextPage" />
<h:commandLink id="select" value="View Hotel" action="select" />
```

`nextPage` updates data and stays in the same `view-state`; `select` moves to `reviewHotel`. Thus the flow definition controls navigation while Facelets simply emits meaningful action outcomes.

## 8. CSS, JavaScript, and image resources

### 8.1. Use JSF ResourceHandler instead of hard-coding URLs

JSF provides `ResourceHandler` to resolve resources from the web application or classpath-packaged libraries. Standard declarations in Facelets:

```xml
<h:head>
    <h:outputStylesheet library="css" name="booking.css" />
    <h:outputScript library="js" name="booking.js" target="body" />
</h:head>

<h:body>
    <h:graphicImage library="images"
                    name="hotel-placeholder.svg"
                    alt="Hotel placeholder image" />
</h:body>
```

A common layout in a web application:

```text
src/main/webapp/resources/
    css/booking.css
    js/booking.js
    images/hotel-placeholder.svg
```

The `library` attribute designates the resource group, and `name` is the filename. JSF generates a resource URL matching the context and `ResourceHandler`. Avoid hard-coding `/resources/css/booking.css` in templates, as it can break under a different context path or when referencing resource libraries from dependency JARs.

### 8.2. Resources inside JARs

A UI library or shared module can package resources under:

```text
META-INF/resources/
    theme/
        theme.css
    images/
        logo.svg
```

The JSF `ResourceHandler` can locate both web application and classpath resources according to JSF resource rules. This makes it easy to share CSS, JavaScript, images, and component resources across applications.

Do not confuse JSF resource libraries with the directory holding Facelets views. `h:outputStylesheet` produces resource URLs; `view-state view="..."` selects view templates. The two mechanisms resolve different kinds of resources.

### 8.3. faces:resources and JsfResourceRequestHandler

In Spring Web Flow JSF integration, the configuration element:

```xml
<faces:resources />
```

delegates resource requests to the JSF `ResourceHandler`. `JsfResourceRequestHandler` handles requests by calling `ResourceHandler`, serving web application and classpath resources such as CSS, JavaScript, and images.

If using Java config with `AbstractFacesFlowConfiguration`, SWF registers `JsfResourceRequestHandler` automatically. If using XML, include `<faces:resources />` in the MVC application context per the JSF integration guide.

If CSS or JavaScript returns 404, check:

1. Whether the rendered HTML contains the JSF-generated resource URLs.
2. Whether requests to those URLs reach `JsfResourceRequestHandler` or are intercepted by another servlet/controller.
3. Whether the resource exists under the exact `library` and `name`.
4. Whether the file resides in the proper `resources/` or `META-INF/resources/` directory.
5. Whether context path, reverse proxy prefixes, and caching alter URLs.
6. Whether the response has the right status and content type, rather than returning an HTML error page under a `.js` or `.css` URL.

### 8.4. Facelets resource paths via Spring Resources

Spring Faces provides `FlowResourceHandler`, which supports resolving Facelets resources via Spring Resource paths, such as `classpath:foo.xhtml`. This is an advanced integration capability useful when templates are packaged inside libraries or outside the web root.

Do not assume every `classpath:` path automatically works simply because Spring has a `ResourceLoader`. Verify that the active version's view factory and resource handler actually support that path. For simple flows, placing Facelets pages under `WEB-INF` and using relative/absolute view IDs is easier to verify.

## 9. Reusable UI resources and view structures

### 9.1. One layout, multiple flow views

A single Facelets layout can be shared across multiple flows:

```text
/WEB-INF/layout/main.xhtml
/WEB-INF/flows/booking/enterDetails.xhtml
/WEB-INF/flows/booking/review.xhtml
/WEB-INF/flows/refund/enterReason.xhtml
/WEB-INF/flows/refund/reviewRefund.xhtml
```

Each `view-state` simply points to its corresponding view:

```xml
<view-state id="enterDetails"
            view="enterDetails.xhtml"
            model="booking" />

<view-state id="review"
            view="review.xhtml" />
```

Facelets pages specify `template="/WEB-INF/layout/main.xhtml"`. The layout owns shared CSS/JS and navigation fragments; flow states only care which view appears at each step.

### 9.2. Placing flow navigation in layouts intentionally

A layout may include a navigation bar, but each button's action must align with the active flow's transitions. For example:

```xml
<h:form id="globalActions">
    <h:commandLink id="home" value="Home" action="home" />
    <h:commandLink id="help" value="Help" action="help" />
</h:form>
```

If the flow definition declares a global transition:

```xml
<global-transitions>
    <transition on="help" to="help" />
</global-transitions>
```

then the `help` action can be handled from multiple view-states. Without a matching transition, the command action may fail to navigate as expected.

Do not link directly to internal states using XHTML file URLs. Users must continue flows through execution URLs and events rather than bypassing the flow lifecycle by opening view files directly.

### 9.3. Separating presentation fragments from business logic

Facelets fragments should focus on components and presentation:

- Rendering form fields, labels, and messages.
- Rendering data tables.
- Rendering result panels or notifications.
- Reusing headers/footers/layouts.
- Declaring stylesheet and script resources.

The flow definition manages states, transitions, scopes, events, and actions. The service layer performs business logic. Never place DB queries, authorization checks, or write transactions inside Facelets EL.

## 10. JSF lifecycle, validation, and view messages

### 10.1. JSF processes components before the flow transitions

When a Facelets form posts back, the JSF lifecycle runs phases such as apply request values, process validations, update model values, and invoke application. Spring Faces integrates this lifecycle with Web Flow so action events become flow events.

If a field is invalid, JSF may skip updating the model and the action event may not trigger a normal transition. The current page is then re-rendered with validation messages.

For example:

```xml
<h:form id="bookingForm">
    <h:messages id="messages" />

    <h:outputLabel for="email" value="Email" />
    <h:inputText id="email"
                 value="#{booking.email}"
                 required="true">
        <f:validateLength minimum="5" />
    </h:inputText>
    <h:message for="email" />

    <h:commandButton id="next"
                     value="Continue"
                     action="next" />
</h:form>
```

Component-level validation suits single-field checks. Multi-field business rules—such as check-out date must follow check-in date—can be handled in a model validator or transition action inside the flow.

### 10.2. MessageContext and h:messages

Spring Web Flow has a `MessageContext` independent of JSF APIs. When services/actions add errors to `MessageContext`, Spring Faces can forward those messages into `FacesContext` so Facelets displays them via `h:messages`.

Flow:

```xml
<view-state id="enterDetails" model="booking">
    <transition on="next" to="review">
        <evaluate expression="booking.validateDates(messageContext)" />
    </transition>
</view-state>
```

Facelets:

```xml
<h:messages id="messages" globalOnly="true" />
<h:message for="checkinDate" />
```

In the model/action, add messages with a source matching the field name so component-level messages appear in the right spot. The domain model does not need to depend on `FacesMessage`; `MessageContext` decouples business validation from JSF UI classes.

### 10.3. Flow-scoped resource bundles

You can place `messages.properties` in the flow directory to hold flow-specific messages. In Facelets, Web Flow's `resourceBundle` variable allows reading messages:

```xml
<h:outputText value="#{resourceBundle.bookingTitle}" />
```

Example file:

```properties
bookingTitle=Booking Information
checkinDate.invalid=Invalid check-in date
checkoutDate.afterCheckin=Check-out date must be after check-in date
```

Ensure the application's and flow's message sources are configured properly. If Facelets cannot find a message, check the bundle name, locale, file location, and keys; do not alter view IDs to fix a message bundle lookup issue.

## 11. Ajax and partial rendering in Facelets

JSF supports Ajax via `f:ajax`:

```xml
<h:form id="searchForm">
    <h:inputText id="keyword" value="#{searchCriteria.keyword}" />

    <h:commandButton id="search"
                     value="Search"
                     action="search">
        <f:ajax execute="@form"
                render="messages resultsPanel" />
    </h:commandButton>

    <h:messages id="messages" />

    <h:panelGroup id="resultsPanel" layout="block">
        <ui:include src="/WEB-INF/flows/catalog/results.xhtml" />
    </h:panelGroup>
</h:form>
```

In the flow, you can declare a transition event handled within the same `view-state` and request fragment rendering:

```xml
<view-state id="searchCatalog" view="search.xhtml">
    <on-render>
        <evaluate expression="catalogService.search(searchCriteria)"
                  result="viewScope.results"
                  result-type="dataModel" />
    </on-render>

    <transition on="search">
        <evaluate expression="searchCriteria.resetPage()" />
        <render fragments="searchForm:resultsPanel" />
    </transition>
</view-state>
```

`JsfFlowHandlerAdapter` uses `JsfAjaxHandler` to recognize JSF Ajax requests and return appropriate redirect instructions when the flow redirects. This prevents JSF Ajax requests from being treated as full HTML responses in all cases.

When partial rendering fails, inspect three layers:

1. Actual JSF component ID and client ID after rendering.
2. `execute` and `render` attributes on `f:ajax`.
3. Fragment ID requested by the flow transition via `<render fragments="...">`.

A common mistake is `render="resultsPanel"` working at component scope while the flow specifies a fragment ID without the naming container prefix or different from what the view factory expects. Inspect the rendered HTML and actual request payload to determine the exact ID.

## 12. Common errors with view IDs and resources

| Symptom | Common cause | How to check |
|---|---|---|
| Flow builds but rendering reports view not found | Relative `view` wrong directory or XHTML file missing | Check flow working directory, file path, and suffix. |
| `view-state id` is right yet wrong template loads | Confusing state ID with overridden view ID | Check `view` attribute and convention mapping. |
| Page found but Facelets reports tag/namespace error | Legacy namespaces or incompatible JSF library | Verify Jakarta Faces 4 and `jakarta.faces.*` namespaces. |
| `.xhtml` file served as static resource | Request hit wrong servlet or view handler | Check `DispatcherServlet`, `FacesServlet`, and `FlowHandlerAdapter`. |
| Form postback starts new execution or loses flow | Form action lacks proper execution URL | Check `FlowViewHandler`, `h:form`, state token, and execution key. |
| `jakarta.faces.ViewState` is invalid | JSF state mismatches flow execution/view scope | Check `FlowRenderKit`, response state manager, and session/execution lifecycle. |
| CSS/JS returns 404 | Wrong resource library/name or request misses JSF ResourceHandler | Check output components, `faces:resources`, and actual URLs. |
| Images disappear under a different context path | Hard-coded resource paths | Use `h:graphicImage` and JSF resource libraries. |
| Ajax returns full page or broken redirect | Handler not using `JsfFlowHandlerAdapter` or wrong Ajax handler | Check registered adapter and whether request is true JSF Ajax. |
| `h:message` omits model-level errors | Message not added to `MessageContext` or mismatched source | Check validation action, message source, and component ID. |
| Fragment does not update | Wrong naming container/client ID | Check rendered HTML and ID passed to `render`. |
| Works in one environment, fails in another | Mixed `javax.*`/`jakarta.*` or incompatible JSF/SWF versions | Inspect dependency tree, servlet API, and JSF implementation. |
| Views inside `WEB-INF` cannot open directly | Normal protective behavior | Launch flow via SWF-managed URL, not direct file path. |

### 12.1. Procedure for investigating view not found

1. Identify the flow ID and state ID in logs.
2. Check whether `view-state` declares `view` or uses the state ID convention.
3. Determine the flow definition's working directory.
4. Resolve relative paths against the flow directory, or verify absolute paths from the web root.
5. Verify the XHTML file is packaged in the built WAR/artifact.
6. Verify the JSF view handler and JSF-specific flow builder services are active.
7. Open the flow in a test/integration container and inspect `UIViewRoot.getViewId()`.

Do not rename a state ID just to match a filename if the state ID carries clear business meaning. Update the `view` path when the resource file lives elsewhere.

### 12.2. Procedure for investigating resource 404s

1. Inspect HTML source to grab the exact CSS/JS/image URL rendered by JSF.
2. Verify the URL has the right context path, resource library, and resource name.
3. Check the file exists under `src/main/webapp/resources` or dependency `META-INF/resources`.
4. Verify `faces:resources` or `JsfResourceRequestHandler` is registered.
5. Check whether security filters block resource requests.
6. Verify proxies/caches do not rewrite paths.
7. Verify response status, content type, and payload; ensure an HTML login/error page is not served under a `.js` or `.css` URL.

If a CSS request returns HTML for a login or error page, the fault lies in routing/security/handlers rather than the CSS contents.

## 13. Testing view IDs, Facelets, and resources

### 13.1. Testing the flow definition

Flow tests should verify:

- Flow registry locates the flow XML.
- Initial state has the expected state ID.
- View-states resolve the expected view IDs.
- Flow transitions according to JSF events.
- `viewScope` and `flowScope` respect their lifecycles.
- Invalid events do not navigate to non-existent views.

Pure flow tests can use `AbstractXmlFlowExecutionTests` or test support matching your SWF version. They verify flow definitions and transitions, though they do not replace testing the JSF component tree.

### 13.2. Testing JSF integration

A servlet/container integration test should verify:

1. Launching the flow through `DispatcherServlet`.
2. Response renders the right Facelets XHTML view.
3. Form action contains the execution continuation URL generated by `FlowViewHandler`.
4. Hidden JSF view-state is emitted per Spring Faces' mechanism.
5. Postback of `h:commandButton action="next"` produces event `next` and executes the transition.
6. Input validation errors re-render the view with `h:messages`/`h:message`.
7. Transitioning to `review` renders the right Facelets view ID.
8. Clicking Back returns to the prior view per flow history.
9. Ajax events update only the intended fragment.
10. Requests for CSS/JS/images return the right resources and content types.

### 13.3. Test matrix

| ID | Scenario | Outcome to prove |
|---|---|---|
| F01 | State ID by convention, XHTML file in flow directory | View resolves accurately. |
| F02 | Relative view ID to subdirectory | Resource resolved relative to flow working directory. |
| F03 | Absolute view ID under `/WEB-INF` | JSF ViewHandler opens the right view. |
| F04 | State ID differs from filename with explicit `view` | Navigation uses right state and renders right file. |
| F05 | `ui:composition` template and `ui:include` | Layout/fragments assemble a valid component tree. |
| F06 | `h:commandButton action="next"` | Flow receives event `next`. |
| F07 | JSF field validation fails | Model does not transition and message displays. |
| F08 | Flow model validation adds to `MessageContext` | `h:messages` displays business message. |
| F09 | `h:outputStylesheet` and `h:outputScript` | Resource URLs return 200 with right content type. |
| F10 | Resource in `META-INF/resources` | JSF ResourceHandler locates resource from JAR. |
| F11 | JSF Ajax renders a fragment | Only the requested fragment updates. |
| F12 | Flow postback across multiple requests | Execution key and JSF view state stay synchronized. |
| F13 | Expired session/execution | Stale postback handled per expired execution policy. |
| F14 | Upgrading from `javax` to `jakarta` | Dependencies and namespaces are not mixed. |

This is a recommended project matrix, not test results executed on a specific application.

## 14. Practice exercise

### Context

The `hotel-booking` application has a `booking` flow with steps:

- `enterDetails`: enter guest name and check-in date.
- `review`: review information.
- `completed`: finish booking.

The UI uses Facelets and a shared layout. CSS/JavaScript live in a JSF resource library. The app uses Spring Web Flow 3.0 and Jakarta Faces 4.

### Requirements

1. Create the flow XML at `/WEB-INF/flows/booking/booking-flow.xml`.
2. Declare `view-state id="enterDetails"` and point explicitly to `enterDetails.xhtml`.
3. Create `review.xhtml` using template `/WEB-INF/layout/main.xhtml`.
4. Distinguish state ID `review` from view ID `/WEB-INF/flows/booking/review.xhtml`.
5. Build a Facelets form with `h:inputText`, `h:message`, `h:messages`, and button `h:commandButton action="next"`.
6. Configure `faces:flow-builder-services`, `FlowFacesContextLifecycleListener`, `JsfFlowHandlerAdapter`, and `faces:resources`.
7. Create CSS `resources/css/booking.css` and register it with `h:outputStylesheet`.
8. Create a `nextPage` event that stays in the same `view-state` and renders a results fragment.
9. Write a test proving form postbacks retain the active flow execution and transition states.
10. Intentionally change a view path to `wrong/review.xhtml`; record the error and identify the cause.
11. Intentionally change `library="css"` to `library="style"`; inspect the resource URL and 404 response.
12. Compare `jakarta.faces.*` namespaces with a legacy JSF project using `javax.*`, and list dependencies that must be upgraded together.

### Self-assessment questions

- Must `view-state id` match the XHTML filename?
- Which directory is a relative view ID resolved from?
- Why is a JSF view ID not a component client ID?
- What role does `FlowViewHandler` play for `h:form` action URLs?
- Why declare `FacesServlet` even though flow requests normally pass through `DispatcherServlet`?
- How does `JsfFlowHandlerAdapter` differ from `FlowHandlerAdapter`?
- Which component does `faces:resources` forward resource requests to?
- How do CSS/JavaScript in `resources/` differ from Facelets views in `WEB-INF`?
- When should you use `ui:include` versus `ui:composition`?
- Why should you not hard-code a flow execution key inside a form?
- When does an Ajax fragment require a naming container prefix?
- Why is `javax.faces.*` not directly compatible with `jakarta.faces.*`?

The exercise is complete when you can trace **flow ID → state ID → JSF view ID → Facelets component tree → flow execution URL → postback event**, while separately tracing CSS/JavaScript delivery through the JSF `ResourceHandler`.

## 15. Implementation checklist

| Check | Expected evidence |
|---|---|
| Compatible SWF and JSF versions | SWF 3.0 paired with Jakarta Faces 4.0+ |
| Same-generation namespaces | Uses `jakarta.faces.*`, no `javax.*` mixed in |
| Right `DispatcherServlet` mapping | Flow requests enter Spring MVC |
| `FacesServlet` bootstrapped | JSF implementation initializes cleanly |
| Right Facelets suffix | `.xhtml` recognized by JSF |
| Flow registry uses faces builder services | `faces:flow-builder-services` attached to registry |
| `FacesContext` lifecycle managed | Listener attached to `FlowExecutor` |
| Right adapter | `JsfFlowHandlerAdapter` wired to the right `FlowExecutor` |
| Right resource handler | `faces:resources` or Java config registers handler |
| Explicit view IDs | Relative/absolute paths point to real files |
| Valid component tree | Well-formed XHTML, right namespaces |
| No hard-coded form action | `FlowViewHandler` produces postback URLs |
| JSF state tied to flow | View state managed through Spring Faces |
| Resource URLs verified | CSS/JS/images return right status and content type |
| Right Ajax fragment IDs | Verified client ID / naming container |
| Postback tested with real execution | Events trigger right transitions and preserve model |

## 16. Summary and references

Facelets is JSF's component presentation layer; Spring Web Flow drives the journey and decides which state to display. The `view` attribute on `view-state` defines the **JSF view ID**; when omitted, SWF can use the state ID by convention to look up the template in the flow directory. Relative view IDs resolve against the flow's working directory; absolute view IDs start from the web application root.

When integrating SWF 3.0 with Jakarta Faces 4, configure JSF-specific flow builder services, the `FacesContext` lifecycle listener, `JsfFlowHandlerAdapter`, and the JSF resource handler. `FlowViewHandler` generates proper action URLs on JSF forms so postbacks return to the current execution. `h:outputStylesheet`, `h:outputScript`, and `h:graphicImage` use the JSF `ResourceHandler` for CSS, JavaScript, and images; they follow a separate request path from Facelets views rendered by `view-state`s.

Keep identifier types clear, structure templates/fragments cleanly, never hard-code execution keys, and test both postbacks and resource requests. That forms the foundation for Facelets UIs to work reliably across multi-step flows.

### Official references

1. [Spring Web Flow 3.0.x Reference Guide — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — conventions mapping state IDs to views, relative/absolute/logical view IDs, and view scope.
2. [Spring Web Flow 3.0.x Reference Guide — JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — `web.xml`, `FacesServlet`, Facelets, JSF-specific builder services, events, and Ajax configuration.
3. [Spring Web Flow 3.0.1 API — FlowViewHandler](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/FlowViewHandler.html) — JSF form action URLs and flow execution keys.
4. [Spring Web Flow 3.0.1 API — JsfFlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfFlowHandlerAdapter.html) — integration adapter and JSF Ajax handler.
5. [Spring Web Flow 3.0.1 API — JsfResourceRequestHandler](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfResourceRequestHandler.html) — forwarding resource requests to the JSF `ResourceHandler`.
6. [Spring Web Flow 3.0.0 API — org.springframework.faces.webflow](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/faces/webflow/package-summary.html) — `FlowViewHandler`, `FlowResourceHandler`, `FlowRenderKit`, `FlowResponseStateManager`, and JSF integration components.
7. [Jakarta Faces 4.0 Specification](https://jakarta.ee/specifications/faces/4.0/) — view IDs, `ViewHandler`, Facelets, and resource handling in Jakarta Faces.
