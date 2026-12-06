# Referencing Scoped Data with Faces EL

## 1. Combining Faces EL with Spring Web Flow data

When using **Spring Web Flow with JavaServer Faces (JSF)**, Facelets handles the component UI while Web Flow drives the journey through view-states, events, and transitions. A screen may render multiple times across postbacks; the user enters data, clicks buttons, views results, and moves to the next step. Consequently, the objects JSF components read and write need lifetimes matching that journey.

In Facelets, **Expression Language (EL)** typically appears as:

```xhtml
<h:inputText value="#{searchCriteria.keyword}"/>
<h:outputText value="#{booking.confirmationNumber}"/>
```

In plain JSF, names like `searchCriteria` and `booking` are usually JSF- or CDI-managed beans. When integrated with Spring Web Flow, flow-managed variables and Spring-managed beans can also be accessed through Faces EL. Web Flow exposes the `view`, `flow`, `flash`, and `conversation` scopes via the JSF EL resolver.

This lets you place models in the exact workflow lifetime they belong to:

- Data for the entire journey lives in `flowScope`.
- Data belonging only to the current screen lives in `viewScope`.
- Notifications shown on the next render live in `flashScope`.
- Data shared between a parent flow and subflows lives in `conversationScope`.

You can reference variables directly by name, such as `#{searchCriteria.keyword}`. When you need to avoid name collisions, qualify them explicitly as `#{flowScope.searchCriteria}`.

## 2. How does the EL resolver find variables?

### 2.1. Using a variable name directly

Suppose a flow declares:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="searchCriteria"
         class="com.example.catalog.SearchCriteria"/>

    <view-state id="search" view="catalog/search.xhtml"/>
</flow>
```

In the Facelets view `catalog/search.xhtml`, you can write:

```xhtml
<h:form id="searchForm">
    <h:outputLabel for="keyword" value="Keyword"/>
    <h:inputText id="keyword"
                 value="#{searchCriteria.keyword}"/>
    <h:commandButton value="Search" action="search"/>
</h:form>
```

You do not need to write `#{flowScope.searchCriteria.keyword}` because Web Flow's variable resolver searches available scopes. This concise syntax keeps the view loosely coupled to where the model is stored. If you later move the variable from flow scope to view scope, `#{searchCriteria.keyword}` can stay unchanged as long as only one matching variable exists at render time.

### 2.2. Specifying the scope explicitly when needed

If variables share names or you want to make the data lifetime explicit, qualify the scope:

```xhtml
<h:inputText value="#{flowScope.searchCriteria.keyword}"/>
<h:outputText value="#{viewScope.resultCount}"/>
<h:outputText value="#{conversationScope.checkout.customerName}"/>
<h:outputText value="#{flashScope.notice}"/>
```

Here `flowScope`, `viewScope`, `flashScope`, and `conversationScope` are **Spring Web Flow** scopes integrated into Faces EL. They are not beans you have to declare yourself in `faces-config.xml`.

### 2.3. Lookup order when scope is omitted

When using an unqualified variable name, Web Flow searches scopes in this order:

1. `requestScope`
2. `flashScope`
3. `viewScope`
4. `flowScope`
5. `conversationScope`

For instance, if both `viewScope.searchCriteria` and `flowScope.searchCriteria` exist, `#{searchCriteria}` resolves to the view-scope variable first. That is why you should avoid declaring two variables with the same name across multiple scopes unless truly necessary.

When name collisions are a risk, be explicit:

```xhtml
<h:inputText value="#{flowScope.searchCriteria.keyword}"/>
<h:outputText value="#{viewScope.searchCriteria.keyword}"/>
```

Unqualified names work well for a primary model with a single clear home. Scope prefixes are useful when you want to read a specific variable among overlapping scopes or make data lifetimes immediately obvious during code review.

## 3. Distinguishing Web Flow scopes from standard JSF scopes

JSF and Spring Web Flow both have request/view/flash concepts, yet they serve different management mechanisms. In Web Flow integration, know which object is being accessed.

| Name | Meaning in JSF/Web Flow | Lifetime and purpose |
| --- | --- | --- |
| `flowScope` | Web Flow flow-session scope | Lives from flow start until flow end |
| `viewScope` | Web Flow view-state scope | Created upon entering a view-state and destroyed upon leaving it |
| `flashScope` | Web Flow flash scope | Kept until the next view render, then cleared |
| `conversationScope` | Web Flow top-level flow scope | Shared between parent flow and subflows; ends when the top-level flow ends |
| `requestScope` | JSF has an implicit request map; flow definitions also have their own request scope | Only for temporary per-request data; unsuitable for multi-step models |
| `sessionScope` | Standard JSF/Servlet scope | Lives in the HTTP session, potentially outliving a single flow |
| `applicationScope` | Standard JSF/Servlet scope | Shared application-wide data, usually not per-user models |
| `flash` | Standard JSF flash object | Faces' built-in flash mechanism, with separate rules from Web Flow flash scope |

### 3.1. flowScope is not sessionScope

`flowScope` is tied to a single flow execution. A user can open multiple independent flows within the same HTTP session; each flow gets its own data. JSF's `sessionScope` is tied to the user's entire session.

Do not place an ordering workflow's model in session scope merely to keep data across screens. When a flow ends, flow-scoped data is cleaned up with the flow lifecycle; session-scoped data can linger and corrupt a new workflow if not cleaned up manually.

### 3.2. conversationScope is not CDI conversation scope

Spring Web Flow's `conversationScope` starts with the top-level flow and is shared with subflows in that conversation. It is a Web Flow mechanism, not the CDI conversation context.

For example, a `checkout` flow calls a `selectAddress` subflow. If both need to read the same `checkoutContext` object, it can live in conversation scope. If data only needs to pass from parent to child or back once, subflow input/output mappings are usually clearer.

### 3.3. Web Flow's viewScope is not another view-state

Web Flow's `viewScope` is tied to **one view-state**. It persists across postbacks or in-page events while the flow stays in that state, and is destroyed when the flow transitions to another state.

JSF also has a view map via `UIViewRoot.getViewMap()` and `@ViewScoped` beans. Both mechanisms can coexist in a JSF app, but do not assume they share the same owner or destruction timing. When a model should live for a flow's view-state, prefer declaring `<var>` inside `<view-state>` so Web Flow manages its lifecycle.

### 3.4. Use requestScope carefully in Facelets

In a flow definition, `requestScope` is Web Flow's temporary scope. In JSF, `requestScope` is also the standard implicit map representing Servlet request attributes. Web Flow exposes the `flowRequestContext` EL variable, allowing explicit access to the flow's `RequestContext` when you need to disambiguate.

Do not use request scope to hold models across postbacks or states. If a variable belongs only to one screen, use `viewScope`; if it spans multiple steps, use `flowScope`. For Servlet request attributes, `#{requestScope.someAttribute}` is standard JSF access. Inside a flow definition, `requestScope` always refers to Web Flow's request scope.

To explicitly access Web Flow's request scope from Faces EL without colliding with JSF's implicit request map, go through the flow context variable:

```xhtml
<h:outputText value="#{flowRequestContext.requestScope.notice}"/>
```

Similarly, JSF's `#{flash}` and Web Flow's `#{flashScope.notice}` should not be treated as the same map. Choose the exact mechanism your application uses and test behavior across redirects/renders.

## 4. Declaring flow variables for Facelets to use

### 4.1. Flow-level variables

Declare `<var>` at the flow level to create a variable in flow scope:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="searchCriteria"
         class="com.example.catalog.SearchCriteria"/>

    <view-state id="search" view="catalog/search.xhtml">
        <transition on="search" to="results"/>
    </view-state>

    <view-state id="results" view="catalog/results.xhtml"/>
</flow>
```

Facelets can reference the variable directly:

```xhtml
<h:form>
    <h:inputText id="keyword"
                 value="#{searchCriteria.keyword}"/>
    <h:inputText id="category"
                 value="#{flowScope.searchCriteria.category}"/>
    <h:commandButton value="Search" action="search"/>
</h:form>
```

`searchCriteria` survives the search request, the results display request, and navigating back to views within the same flow execution. Once the flow ends, the variable is no longer part of that flow.

### 4.2. Variables scoped to a single view-state

If a model is only needed on the search screen and not after moving to another state, declare `<var>` inside the `view-state`:

```xml
<view-state id="search" view="catalog/search.xhtml">
    <var name="suggestions"
         class="com.example.catalog.SearchSuggestions"/>

    <transition on="search" to="results"/>
</view-state>
```

In Facelets:

```xhtml
<h:panelGroup id="suggestions">
    <h:outputText value="#{suggestions.summary}"/>
</h:panelGroup>
```

This variable belongs to `search`'s view scope. When the flow transitions to `results`, `search`'s view scope is destroyed. If `suggestions` is needed on the results state, copy required data to flow scope before leaving the state, or reload it from a service.

### 4.3. Specifying scopes in flow definitions vs. Facelets

Flow definitions use standard expressions without `#{...}` delimiters:

```xml
<on-render>
    <evaluate expression="catalogService.findSuggestions(searchCriteria)"
              result="viewScope.suggestions"/>
</on-render>
```

Facelets, by contrast, uses JSF EL syntax:

```xhtml
<h:outputText value="#{viewScope.suggestions.summary}"/>
```

Do not confuse the two contexts:

- In flow XML, `expression="..."` is a standard Web Flow expression.
- In Facelets, component attributes contain EL expressions wrapped in `#{...}`.

## 5. Using flowScope in JSF forms

### 5.1. JSF components update the flow model directly

In JSF, components read/write the model via value expressions:

```xhtml
<h:form id="bookingForm">
    <h:messages id="messages"/>

    <h:outputLabel for="guestName" value="Guest name"/>
    <h:inputText id="guestName"
                 value="#{flowScope.booking.guestName}"
                 required="true"/>
    <h:message for="guestName"/>

    <h:outputLabel for="email" value="Email"/>
    <h:inputText id="email"
                 value="#{flowScope.booking.email}"
                 required="true"/>
    <h:message for="email"/>

    <h:commandButton id="review"
                     value="Review"
                     action="review"/>
</h:form>
```

The flow must declare `booking` in flow scope:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.Booking"/>

    <view-state id="enterDetails" view="booking/details.xhtml">
        <transition on="review" to="reviewBooking"/>
    </view-state>

    <view-state id="reviewBooking" view="booking/review.xhtml"/>
</flow>
```

JSF processes inputs per its standard lifecycle: decode request, convert/validate components, update model values, and fire the action event. When component validation fails, the navigation action event normally does not execute in that request; the view re-renders with component errors.

### 5.2. Do not mix two binding mechanisms

With standard Spring MVC views, Web Flow can bind request parameters to a model via `view-state`'s `model` attribute. With JSF, the **standard JSF component lifecycle** performs binding and validation. Do not assume Web Flow will re-bind JSF fields the way it handles an MVC form view.

Let JSF components bind to the model via `value="#{...}"`, and match component action events to flow transitions. For example:

```xml
<view-state id="enterDetails" view="booking/details.xhtml">
    <transition on="review" to="reviewBooking"/>
</view-state>
```

```xhtml
<h:commandButton value="Review" action="review"/>
```

The action name `review` is the event Web Flow receives to select `transition on="review"`.

### 5.3. Component-level vs. model-level validation

JSF can validate individual fields on components via `required`, converters, or validators. When cross-field rules are needed, call a model method in a transition and pass `messageContext`:

```xml
<view-state id="enterDetails" view="booking/details.xhtml">
    <transition on="review" to="reviewBooking">
        <evaluate expression="flowScope.booking.validate(messageContext)"/>
    </transition>
</view-state>
```

The model or service can add errors to `MessageContext`; those messages are integrated so they display alongside Faces messages in the view. This keeps the domain model free of direct dependencies on `FacesContext`.

`MessageContext` is a channel for validation messages; adding messages does not automatically replace flow navigation rules. If data is invalid, the transition must enforce keeping the user on the current view or routing to a correction state based on the validation outcome.

## 6. Using viewScope for in-page data and Ajax

### 6.1. One view-state can handle multiple requests

JSF often supports multiple interactions on the same screen: paging a table, filtering results, expanding a section, or loading a fragment. These requests can stay within the same `view-state`.

For example, view `reviewHotels` keeps search criteria and the current page:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="searchCriteria"
         class="com.example.booking.SearchCriteria"/>

    <view-state id="reviewHotels" view="hotels/review.xhtml">
        <on-render>
            <evaluate expression="bookingService.findHotels(searchCriteria)"
                      result="viewScope.hotels"
                      result-type="dataModel"/>
        </on-render>

        <transition on="next">
            <evaluate expression="searchCriteria.nextPage()"/>
        </transition>

        <transition on="select" to="reviewHotel">
            <set name="flowScope.hotel" value="hotels.selectedRow"/>
        </transition>
    </view-state>

    <view-state id="reviewHotel" view="hotels/detail.xhtml"/>
</flow>
```

The example assumes subflow `addressSelection` ends in end-state `addressSelected` and declares an output named `address`. The parent can then read `currentEvent.attributes.address` in the matching transition.

In Facelets:

```xhtml
<h:form id="hotelResults">
    <h:dataTable id="hotels"
                 value="#{hotels}"
                 var="hotel"
                 rendered="#{hotels.rowCount gt 0}">
        <h:column>
            <f:facet name="header">Hotel</f:facet>
            <h:outputText value="#{hotel.name}"/>
        </h:column>
        <h:column>
            <f:facet name="header">City</f:facet>
            <h:outputText value="#{hotel.city}"/>
        </h:column>
        <h:column>
            <h:commandLink value="Details" action="select"/>
        </h:column>
    </h:dataTable>

    <h:commandButton value="Next Page" action="next"/>
</h:form>
```

When the `next` event fires on a transition without `to`, the flow remains in `reviewHotels`. `searchCriteria.nextPage()` advances the page; `on-render` runs again and loads the new result page into view scope. When the user picks a row, the `DataModel` tracks the selected row; the `select` transition reads `hotels.selectedRow` and places the selected object into `flowScope.hotel`.

### 6.2. Why use DataModel instead of a raw List?

`result-type="dataModel"` converts the `List` result into a JSF `DataModel` provided by Spring Faces. This `DataModel` supports:

- Compatibility with `h:dataTable`.
- Preserving view-friendly state across postbacks.
- Accessing the selected row via `selectedRow`.
- Single-row selection tracking via `OneSelectionTrackingListDataModel`.

`FacesConversionService` registers `DataModelConverter` under the `dataModel` alias. That is why `result-type="dataModel"` in flow XML works with this converter. When tracking multiple selected rows is required, Spring Faces provides `ManySelectionTrackingListDataModel`; the application must register the matching converter.

Avoid keeping a huge list in view scope just to render a table. Query page by page and load only the slice needed for display.

### 6.3. Ajax events still belong to the view-state

JSF can send Ajax postbacks and re-render part of the component tree. Web Flow still receives action events from components and runs `view-state` transitions. For example:

```xhtml
<h:form id="hotelSearch">
    <h:inputText value="#{searchCriteria.city}"/>
    <h:commandButton value="Filter" action="filter">
        <f:ajax execute="@form" render="results messages"/>
    </h:commandButton>

    <h:panelGroup id="results">
        <h:dataTable value="#{hotels}" var="hotel">
            <h:column>
                <h:outputText value="#{hotel.name}"/>
            </h:column>
        </h:dataTable>
    </h:panelGroup>
    <h:messages id="messages"/>
</h:form>
```

The flow can process the `filter` event inside the state, update criteria, and re-render data:

```xml
<view-state id="reviewHotels" view="hotels/review.xhtml">
    <on-render>
        <evaluate expression="bookingService.findHotels(searchCriteria)"
                  result="viewScope.hotels"
                  result-type="dataModel"/>
    </on-render>
    <transition on="filter">
        <evaluate expression="searchCriteria.resetPage()"/>
    </transition>
</view-state>
```

For Ajax requests, Web Flow coordinates via `JsfFlowHandlerAdapter` and `JsfAjaxHandler`. If a component library has custom rules for partial execute/render, inspect which events the request actually sends and which components are processed.

## 7. Using flashScope for post-action notices

Web Flow's `flashScope` is suited for short-lived data shown on the next view:

```xml
<action-state id="saveProfile">
    <evaluate expression="profileService.save(flowScope.profile)"/>
    <set name="flashScope.notice"
         value="'Profile saved successfully'"/>
    <transition on="success" to="profileSaved"/>
</action-state>

<view-state id="profileSaved" view="profile/saved.xhtml"/>
```

Facelets:

```xhtml
<h:panelGroup rendered="#{not empty flashScope.notice}">
    <h:outputText value="#{flashScope.notice}"/>
</h:panelGroup>
```

Web Flow's flash scope is cleared after each view render. Therefore, if the user refreshes or submits another request after the notice has already rendered, do not expect it to persist.

For validation messages, use JSF `FacesMessage` or Web Flow `MessageContext` through the integration; do not use flash scope to replace the component message lifecycle.

## 8. Using conversationScope when parent flow and subflows share data

Conversation scope lives from when the top-level flow starts until the top-level flow ends. Subflows in that conversation can read the same data.

Parent flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="customerId" type="long" required="true"/>

    <on-start>
        <evaluate expression="checkoutService.createContext(customerId)"
                  result="conversationScope.checkoutContext"/>
    </on-start>

    <subflow-state id="chooseAddress" subflow="addressSelection">
        <input name="customerId"
               value="conversationScope.checkoutContext.customerId"/>
        <transition on="addressSelected" to="reviewOrder">
            <evaluate
                expression="conversationScope.checkoutContext.setAddress(currentEvent.attributes.address)"/>
        </transition>
    </subflow-state>

    <view-state id="reviewOrder" view="checkout/review.xhtml"/>
</flow>
```

This example assumes subflow `addressSelection` ends in end-state `addressSelected` and declares an output named `address`. The parent can then read `currentEvent.attributes.address` in the matching transition.

Facelets in child flows can read conversation data if needed:

```xhtml
<h:outputText value="#{conversationScope.checkoutContext.customerName}"/>
```

However, sharing a scope is not the only way to exchange data. If a subflow only needs `customerId` and returns `address`, using input/output mappings makes the contract between both flows clearer. Use conversation scope when multiple steps across the conversation genuinely need to read/write the same context.

By default, conversation scope is stored in the HTTP session. Objects that must survive execution snapshots or session replication should be serializable. Never put `FacesContext`, `HttpServletRequest`, `EntityManager`, streams, or thread-bound resources into conversation scope.

## 9. Combining flow variables with Spring scoped beans

### 9.1. Use flow variables when a model belongs solely to a flow

Declaring `<var>` in a flow is the natural choice when a model serves only one journey:

```xml
<var name="booking"
     class="com.example.booking.Booking"/>
```

Spring Web Flow manages this variable's lifecycle. In Facelets, you can use `#{booking}` or `#{flowScope.booking}`.

### 9.2. Use Spring scoped beans when AOP or container features are needed

If a model needs Spring AOP, proxies, or other `ApplicationContext` features, declare a Spring bean with a Web Flow scope:

```xml
<bean id="searchCriteria"
      class="com.example.catalog.SearchCriteria"
      scope="flow"/>
```

The bean is lazily initialized when first accessed via EL. In Facelets:

```xhtml
<h:inputText value="#{searchCriteria.keyword}"/>
```

Do not declare both a flow variable and a Spring scoped bean with the same name without a clear reason. When the resolver looks up `searchCriteria`, two objects sharing a name make it hard for readers to know which model is being updated.

### 9.3. Legacy JSF managed beans and Spring beans

Web Flow includes integration support for referencing legacy JSF managed beans in migrating applications. For new designs, however, prefer:

- Flow variables for models tied to the flow lifecycle.
- Spring beans for services and business dependencies.
- Spring scoped beans when you need a container-managed object with a Web Flow scope.

Avoid maintaining two managed-bean systems owning the same business model. If an application still uses beans declared in `faces-config.xml`, check the flow builder services and EL resolver configuration for your exact version.

## 10. Configuring Faces EL to see Web Flow scopes

### 10.1. XML configuration

Web Flow needs JSF-specific flow builder services and the listener managing `FacesContext`:

```xml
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
            <webflow:listener ref="facesContextListener"/>
        </webflow:flow-execution-listeners>
    </webflow:flow-executor>

    <webflow:flow-registry id="flowRegistry"
                           flow-builder-services="flowBuilderServices"
                           base-path="/WEB-INF">
        <webflow:flow-location-pattern value="**/*-flow.xml"/>
    </webflow:flow-registry>

    <faces:flow-builder-services id="flowBuilderServices"/>

    <bean id="facesContextListener"
          class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener"/>

    <faces:resources/>

    <bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor"/>
    </bean>
</beans>
```

`FlowFacesContextLifecycleListener` creates an appropriate `FacesContext` for the duration of a Web Flow request and releases it once the request completes. `faces:flow-builder-services` configures view factories and conversion for JSF. `JsfFlowHandlerAdapter` replaces the default Web Flow adapter so Ajax is handled compatibly with JSF.

### 10.2. Java configuration

You can use the dedicated Faces configuration base class:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.faces.config.AbstractFacesFlowConfiguration;
import org.springframework.faces.webflow.FlowFacesContextLifecycleListener;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class FacesWebFlowConfiguration
        extends AbstractFacesFlowConfiguration {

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

`AbstractFacesFlowConfiguration` provides the appropriate setup for JSF integration. In an application that already defines `FlowExecutor` and `FlowDefinitionRegistry`, add Faces integration to the existing configuration instead of creating two separate executors.

### 10.3. JSF bootstrap and request path

With Spring Web Flow 3.0:

- JSF 4.0 or higher is required.
- `FacesServlet` must still be declared to bootstrap JSF, even though Web Flow requests are usually dispatched through Spring MVC `DispatcherServlet`.
- Facelets typically uses `.xhtml` files and the `jakarta.faces.DEFAULT_SUFFIX` context parameter.
- Flow requests are handled through `JsfFlowHandlerAdapter`.

Example suffix declaration:

```xml
<context-param>
    <param-name>jakarta.faces.DEFAULT_SUFFIX</param-name>
    <param-value>.xhtml</param-value>
</context-param>
```

Do not route flow requests through a different servlet path from the one configured with `JsfFlowHandlerAdapter`; if requests bypass Web Flow JSF integration, the flow EL resolver and `FacesContext` lifecycle may not behave as expected.

## 11. EL in Facelets vs. EL in flow definitions

The two places use different expression syntax:

| Location | Syntax | Example |
| --- | --- | --- |
| Facelets component | JSF EL wrapped in `#{...}` | `value="#{flowScope.booking.guestName}"` |
| Flow XML `expression` | Standard expression, unwrapped | `bookingService.load(bookingId)` |
| Flow XML `result` | Scope and target variable name | `flowScope.booking` |
| Flow XML `value` | Source expression | `flowScope.booking.id` |
| Flow XML template expression | Static text plus delimited expressions | `view="booking-#{externalContext.locale}.xhtml"` |

Example:

```xml
<on-render>
    <evaluate expression="bookingService.load(bookingId)"
              result="flowScope.booking"/>
</on-render>
```

```xhtml
<h:outputText value="#{flowScope.booking.confirmationNumber}"/>
```

Do not wrap `expression` in `#{ }` inside flow XML where a standard expression is expected. Conversely, do not omit `#{...}` from Facelets component value expressions.

## 12. Distinguishing request parameters from scoped variables

JSF has the `param` implicit object, while Web Flow has `requestParameters`. Both let you read client-sent data, yet neither is a flow model:

```xhtml
<h:outputText value="#{param.campaign}"/>
```

In flow XML:

```xml
<set name="flowScope.campaignCode"
     value="requestParameters.campaign"/>
```

Values from URL or form parameters remain untrusted input. Validate format, check permissions, and move them into flow scope only when the flow genuinely needs them across requests.

For user-entered data in JSF forms, bind directly to a declared model:

```xhtml
<h:inputText value="#{flowScope.booking.campaignCode}"/>
```

Do not re-read raw request parameters to overwrite model values already converted/validated by JSF. Doing so can bypass component conversion, validation, and binding rules.

## 13. Serialization and resource considerations

Flow executions are often snapshotted to support resuming and browser back. Therefore, objects in flow scope, view scope, or conversation scope may need to be serializable depending on the default repository.

When referencing data with Faces EL, avoid storing:

- `FacesContext`, `UIComponent`, `UIViewRoot`, or objects tied to a single render.
- `HttpServletRequest`, `HttpServletResponse`, `ExternalContext`, or runtime request objects.
- `EntityManager`, Hibernate Session, JDBC Connections, streams, or file handles.
- Huge object graphs or lazy proxies that cannot reattach after a context closes.
- Sensitive secrets that do not need to live inside a flow snapshot.

Prefer serializable DTOs, IDs, and small, well-defined data objects. When re-querying is needed, store the ID and call the service on the next render rather than keeping a full entity graph.

## 14. Common errors when referencing scopes in Faces EL

| Symptom | Cause | How to fix |
|---|---|---|
| `#{searchCriteria.keyword}` evaluates to null | Variable not declared or not created in active scope | Declare `<var>` on flow or view-state and check active state |
| EL resolves the wrong object with same name | Multiple scopes hold variables of same name | Qualify with a prefix like `#{flowScope.searchCriteria}` |
| `#{flowScope.booking}` fails to resolve | Request bypassed JSF/Web Flow integration or Faces resolver misconfigured | Check `JsfFlowHandlerAdapter`, flow builder services, and `FacesContext` listener |
| Model lost when moving to next view | Model was placed in view scope | Copy required data to flow scope before transitioning |
| Model shared across two flows | Stored mistakenly in session/application scope or mutable singleton bean | Use flow scope or conversation scope appropriately |
| Notice disappears after render | Flash scope cleared per lifecycle | Re-set notice in appropriate action or use message context |
| Table does not know which row was selected | Used raw `List` or lacked selection-tracking model | Use `result-type="dataModel"` and verify converter |
| `selectedRow` is null | Event did not originate from row action or `DataModel` missed selection | Inspect component action and selection tracking |
| Ajax fails to update data | Component outside execute or render regions | Check `f:ajax execute`/`render` and transition events |
| `ClassCastException` after postback | EL binding or converter returned unexpected type | Inspect property types, converters, and models |
| Data corrupted after resuming flow | Scoped object cannot serialize/restore | Use serializable DTOs or store IDs to reload |
| Two same-named variables cause unpredictable behavior | Resolver searches scopes in fixed order | Use distinct names or explicit scope prefixes |

### Diagnostic procedure

1. Verify whether the request is actually handled by `JsfFlowHandlerAdapter`.
2. Check which `view-state` the flow is currently in.
3. Check whether the variable is declared with `<var>` at flow level or inside `view-state`.
4. Check if another scope holds a variable with the same name.
5. Test an explicit scope prefix in EL to see which scope the resolver reads.
6. Check whether the JSF component completes the full lifecycle and updates the model.
7. If errors appear only after postback or resume, check serialization and view-state snapshots.

## 15. Testing scope references

Test the real lifecycle rather than merely checking that EL throws no errors.

| Scenario | Action | Expectation |
| --- | --- | --- |
| Flow variable | Open flow and render Facelets | `#{searchCriteria}` reads variable declared in flow scope |
| Form binding | Enter keyword and submit event | Value is updated in model by JSF before transition runs |
| View variable | Send multiple postbacks in same `view-state` | View-scoped variable persists |
| Leave `view-state` | Transition to another state | Variable scoped only to old `view-state` is destroyed |
| Flow scope | Move across multiple `view-state`s and back | Flow-scoped model persists |
| Conversation scope | Parent invokes subflow | Both parent and child read shared conversation data |
| Flash scope | Write notice and render next view | Next view reads it; subsequent renders do not assume it persists |
| Name collision across scopes | Declare same name in view and flow scopes | Explicit prefix reads the intended variable |
| `DataModel` | Render table, select row, fire event | `selectedRow` returns the selected object |
| Ajax postback | Send in-page event and render fragment | Current `view-state` and view scope are preserved |
| Resume snapshot | Resume flow on a new request | Scoped objects restore properly |

For XML flows, you can use `AbstractXmlFlowExecutionTests` to verify states, events, and actions. To test Facelets EL and the JSF component lifecycle, add integration tests running real Faces configuration or tests on a compatible container. Pure flow unit tests do not prove JSF components bind properly.

## 16. Practice exercise

Build a three-screen hotel search flow:

1. `criteria`: user enters city and check-in/check-out dates.
2. `results`: displays results table, supports paging and selecting a hotel.
3. `details`: displays the selected hotel and allows confirmation.

Requirements:

- Declare `searchCriteria` in flow scope to preserve search criteria across multiple `view-state`s.
- Declare `hotels` in view scope of the `results` state.
- In `on-render`, call the search service with `result-type="dataModel"`.
- In Facelets, bind form inputs via `#{searchCriteria.city}` and `#{searchCriteria.checkIn}`.
- Use `h:dataTable` with `#{hotels}` and a `select` event to pick a row.
- In the `select` transition, copy `hotels.selectedRow` into `flowScope.selectedHotel`.
- Display `#{flowScope.selectedHotel.name}` in the `details` view.
- Write a notice to `flashScope` when the user confirms successfully.
- Write tests for in-state postbacks, view-state transitions, row selection, and flow resumption.

**Completion criteria:** explain why search criteria belong in flow scope, table results belong in view scope, how Facelets EL resolves unprefixed variables, how scope prefixes avoid collisions, and how `DataModel` retains the selected row across postbacks.

## 17. Summary

- Web Flow integrates `view`, `flow`, `flash`, and `conversation` scopes with Faces EL via JSF's EL resolver.
- Flow variables can be referenced directly as `#{searchCriteria.keyword}`; use `#{flowScope.searchCriteria.keyword}` when explicit scoping is needed.
- Without a prefix, the resolver searches request, flash, view, flow, and then conversation scope; avoid declaring same-named variables across multiple scopes.
- Web Flow's `viewScope` is bound to one `view-state`, persists across that state's postbacks, and is destroyed on exit.
- `flowScope` retains models across multiple `view-state`s; `conversationScope` shares data between a top-level flow and subflows.
- Web Flow's `flashScope` is cleared after a view renders; do not confuse it with JSF's `flash`.
- The JSF component lifecycle handles conversion, validation, and model updates; Web Flow receives action events to pick transitions.
- `result-type="dataModel"` supports `h:dataTable` and tracks selected rows via `selectedRow`.
- Store serializable DTOs/IDs in scopes; never store `FacesContext`, requests, connections, or runtime resources inside flow snapshots.
- Spring Web Flow 3.0 requires JSF 4.0 or higher; configure Faces flow builder services, `FlowFacesContextLifecycleListener`, and `JsfFlowHandlerAdapter` for complete integration.

### References

- [Spring Web Flow 3.0 Reference Guide – JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#jsf-integration): integrating Facelets, flow variables, scoped Spring beans, `DataModel`, and JSF events.
- [Spring Web Flow 3.0 Reference Guide – Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#variable-scopes): lifecycles of flow, view, request, flash, and conversation scopes.
- [Spring Web Flow 3.0 Reference Guide – Scope Searching Algorithm](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#scope-searching-algorithm): lookup order when scope is omitted.
- [FlowELResolver Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/FlowELResolver.html): EL resolver for Web Flow-specific expressions in JSF.
- [ImplicitFlowVariableELResolver Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/expression/el/ImplicitFlowVariableELResolver.html): implicit variables such as `flowScope`, `viewScope`, `flashScope`, and `conversationScope`.
- [Spring Web Flow 3.0.1 – FlowBuilderServicesBuilder](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/config/FlowBuilderServicesBuilder.html): configuring flow builder services for JSF.
