# MvcViewFactoryCreator and the ViewResolver Chain

In Spring Web Flow, a `view-state` defines when a journey needs to display a screen. However, the state only needs to know a logical view name; it should not depend on physical paths of JSPs, Thymeleaf templates, or prebuilt views. When integrating with Spring MVC, `MvcViewFactoryCreator` connects flow views with the `ViewResolver` mechanism to turn a logical name into a `View` object capable of rendering a response.

Understanding this relationship helps you organize views by UI technology, change prefixes/suffixes without modifying flow definitions, and coordinate multiple resolvers in a clear order. This is part of Spring MVC integration in Spring Web Flow: the flow orchestrates states, while Spring MVC handles resolving and rendering views.

## 1. Distinguishing Components in the Rendering Process

Participating components have distinct responsibilities:

| Component | Responsibility | Example |
|---|---|---|
| `view-state` | Declares a screen to show in the flow and the events it can emit | State `enterCustomer` renders the customer form |
| `MvcViewFactoryCreator` | Creates a view factory for Spring MVC from configured `ViewResolver` beans | Connects the flow to JSP or template resolvers |
| `ViewResolver` | Receives a logical view name and locale, returns a matching `View` or declines | Resolves `booking/customer` into a JSP view |
| `View` | Renders actual content to the response using the provided model | Renders `/WEB-INF/views/booking/customer.jsp` |
| `FlowHandlerAdapter` and `FlowExecutor` | Receive flow requests, launch or resume executions | Handles the `continue` event of the booking flow |

`FlowHandlerMapping` and `FlowHandlerAdapter` handle routing requests to the flow. `MvcViewFactoryCreator` handles creating the view factory so the flow can display screens. `ViewResolver` resolves view names into view objects. These three roles are connected yet never replace one another.

## 2. Where MvcViewFactoryCreator Fits in the Architecture

When a user opens a flow URL, Spring MVC finds the appropriate handler. The flow handler adapter passes the request to `FlowExecutor`. The flow advances to a `view-state`; at render time, the view factory creator creates the view based on the view name and configured resolvers. The resolved view then renders content to the response.

```mermaid
sequenceDiagram
    participant B as Browser
    participant M as Spring MVC
    participant H as FlowHandlerAdapter
    participant E as FlowExecutor
    participant F as Flow
    participant C as MvcViewFactoryCreator
    participant R as ViewResolver chain
    participant V as View

    B->>M: Flow URL request
    M->>H: Forward request to flow handler
    H->>E: Launch or resume execution
    E->>F: Run state and event
    F->>C: Request view creation for view-state
    C->>R: Resolve logical view name and locale
    R-->>C: Return matching View
    C->>V: Build view factory / render view
    V-->>B: HTML or matching response
```

For instance, a flow can request view name `booking/customer`. It does not need to know whether this view is implemented as a JSP at `/WEB-INF/views/booking/customer.jsp` or via another template engine. Mapping logical names to concrete resources belongs to resolver configuration.

## 3. Configuring MvcViewFactoryCreator

In XML configuration, declare `MvcViewFactoryCreator`, provide a list of view resolvers, and attach the creator to `flow-builder-services`:

```xml
<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.servlet.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="beanNameViewResolver" />
            <ref bean="jspViewResolver" />
        </list>
    </property>
</bean>

<webflow:flow-builder-services
        id="flowBuilderServices"
        view-factory-creator="mvcViewFactoryCreator" />
```

Crucially, `flow-builder-services` must reference this creator. If the creator is declared as a bean but not wired into flow builder services, flows may continue using the default view creation mechanism instead of your resolver chain.

The `viewResolvers` property accepts the resolvers that the creator will consult. You can configure resolvers for multiple view types, but specify their order clearly so a general-purpose resolver does not intercept view names before a specialized resolver gets a chance.

## 4. Configuring a ViewResolver Chain

A `ViewResolver` accepts a logical view name and locale and returns a `View` object. If the resolver does not handle that name, it can return `null` so the next resolver can try. Thus, a chain of resolvers can combine multiple rendering technologies.

Example configuring `BeanNameViewResolver` and `InternalResourceViewResolver`:

```xml
<bean id="beanNameViewResolver"
      class="org.springframework.web.servlet.view.BeanNameViewResolver">
    <property name="order" value="0" />
</bean>

<bean id="jspViewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/" />
    <property name="suffix" value=".jsp" />
    <property name="order" value="1" />
</bean>
```

`BeanNameViewResolver` looks up a Spring bean whose name matches the view name. If the application defines a view bean named `booking/customer`, this resolver returns that view. If no matching bean exists, the next resolver handles it.

`InternalResourceViewResolver` combines prefix, view name, and suffix to build the JSP path. For `booking/customer`, the configuration above produces:

```text
/WEB-INF/views/booking/customer.jsp
```

`InternalResourceViewResolver` typically constructs an `InternalResourceView` for the requested name without verifying upfront whether the JSP file actually exists. Therefore, place this resolver after resolvers capable of rejecting view names outside their scope. If placed too early, it can accept every name and block downstream resolvers from being tried.

The order in the `viewResolvers` list passed to `MvcViewFactoryCreator` must reflect your intended priority. The `order` property should also be configured consistently when resolvers are managed or sorted in the same Spring MVC context. Never rely on arbitrary bean ordering.

## 5. Connecting View Names in Flows with Resolvers

In a flow definition, a `view-state` can declare an explicit logical view name:

```xml
<view-state id="enterCustomer" view="booking/customer">
    <transition on="continue" to="reviewBooking" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

Here, `booking/customer` is the logical name passed to the view factory. The JSP resolver turns this name into `/WEB-INF/views/booking/customer.jsp`. The flow does not embed the `/WEB-INF/views/` prefix or `.jsp` suffix, making it possible to switch to another template engine by changing resolver config without touching view names in the flow.

If the `view` attribute is omitted, Spring Web Flow can derive the view name from the state name by convention. This is handy when state names and template names match, though declaring `view` explicitly is preferable when decoupling navigation names from UI structure or sharing a view across flows.

View names should be logical names, not filesystem paths. Avoid writing `.jsp` extensions or physical paths directly into flow definitions unless a custom resolver convention explicitly requires it. Keeping logical names stable reduces the flow's coupling to UI technologies.

## 6. Combining Multiple View Technologies

An application can use multiple resolvers: prebuilt view beans for certain screens, a template engine for new UIs, and JSPs for the rest. `MvcViewFactoryCreator` accepts the list of resolvers to resolve flow views.

An example resolution order:

| Priority | Resolver | Suitable scope |
|---:|---|---|
| 1 | `BeanNameViewResolver` | Views declared as Spring beans |
| 2 | Template engine resolver | View names belonging to newer templates |
| 3 | `InternalResourceViewResolver` | Traditional JSPs as fallback |

The exact template resolver class depends on the Spring version and template engine in use. Whether using Thymeleaf, FreeMarker, or another technology, the principle holds that specialized resolvers must run before general-purpose resolvers that match any name.

Not every `ViewResolver` present in the Spring MVC context automatically enters the list used by `MvcViewFactoryCreator`. Explicitly configure the `viewResolvers` list on the creator and verify the active configuration in the application context. If the application uses the same resolvers for MVC controllers and flows, share the resolver beans to avoid maintaining two separate configurations.

## 7. Relationship with FlowHandlerMapping and FlowHandlerAdapter

In servlet integration, request handling and view resolution are two distinct configuration branches:

- `FlowHandlerMapping` maps URLs to a flow handler or flow ID.
- `FlowHandlerAdapter` receives mapped requests and works with `FlowExecutor` to launch/resume the flow.
- `MvcViewFactoryCreator` creates the view factory using Spring MVC for view-states.
- `ViewResolver` turns logical view names into `View` objects for rendering.

A minimal handler adapter configuration typically looks like:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

This is the routing and execution side. It does not replace `MvcViewFactoryCreator` configuration and does not decide which JSP or template gets rendered. When a URL fails to enter the flow, inspect the handler mapping and adapter; when the flow enters the right state but fails to render a view, inspect the view factory creator and resolver chain.

In applications with annotated controllers, handler mapping order must also prevent URL conflicts. For instance, an MVC controller should not capture a URL meant for a flow if the requirement is for `FlowHandlerMapping` to handle it.

## 8. Complete Integration Configuration Example

The following snippet connects registry, executor, handler adapter, and view factory creator to illustrate the main wiring points. `flowRegistry`, resolvers, and views must be declared to fit your application.

```xml
<webflow:flow-registry id="flowRegistry" base-path="/WEB-INF/flows">
    <webflow:flow-location path="/booking/booking-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry" />

<bean id="beanNameViewResolver"
      class="org.springframework.web.servlet.view.BeanNameViewResolver">
    <property name="order" value="0" />
</bean>

<bean id="jspViewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/views/" />
    <property name="suffix" value=".jsp" />
    <property name="order" value="1" />
</bean>

<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.servlet.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="beanNameViewResolver" />
            <ref bean="jspViewResolver" />
        </list>
    </property>
</bean>

<webflow:flow-builder-services
        id="flowBuilderServices"
        view-factory-creator="mvcViewFactoryCreator" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

In this example, `flowRegistry` locates flow definitions, `flowExecutor` manages executions, handler mapping/adapter bridge HTTP to the flow, and `mvcViewFactoryCreator` uses the resolver list to render view-states. If your project uses namespaces or Java config to register handler mappings and adapters, avoid registering duplicate equivalent beans.

## 9. Choosing View Names and Organizing Resources

Adopt a consistent convention for flow view names and UI directory structure. For example:

```text
Flow definition:
  booking/customer
  booking/review
  booking/confirmation

JSP resources:
  /WEB-INF/views/booking/customer.jsp
  /WEB-INF/views/booking/review.jsp
  /WEB-INF/views/booking/confirmation.jsp
```

Logical view names reflect screen purpose, while physical paths are determined by resolvers. This structure lets the UI team organize templates by feature and lets readers of the flow understand screens without hunting down resource paths.

Placing JSPs under `/WEB-INF` generally prevents direct browser access; views are rendered through Spring MVC's forward mechanism. With other template engines, resource locations and packaging rules depend on that engine.

If multiple flows share a screen, they can share the same view name or view bean, provided the model supplied by each flow matches what the view expects. The resolver only locates and returns the view; it does not automatically convert an arbitrary flow model into a compatible business model.

## 10. Locale and Displayed Content

`ViewResolver` receives the locale alongside the view name. This lets resolvers or views use the locale to pick appropriate resources when supported by the view technology. Spring MVC's locale configuration must remain consistent across flow requests, especially if the user switches languages mid-journey.

Do not encode language into view names, such as `booking/customer_vi` and `booking/customer_en`, if the sole goal is translating text. Let the message source, locale resolver, and templates handle localization. Use distinct view names only when UI layouts genuinely differ.

## 11. Common Issues and Diagnosis

**Flow reaches the right state but reports view not found:** inspect `view` on `view-state`, state name if using defaults, the `MvcViewFactoryCreator` bean, and its `viewResolvers` property. Confirm the creator is wired into `flow-builder-services`.

**Resolver cannot find the JSP:** check prefix, suffix, logical view name, case sensitivity, and packaging location. In the JSP example above, `booking/customer` must map to `/WEB-INF/views/booking/customer.jsp`.

**Wrong resolver picks up the view:** check resolver order. A general-purpose resolver such as `InternalResourceViewResolver` usually belongs at the end because it creates views for almost any requested name.

**MVC controller receives a URL meant for the flow:** check `FlowHandlerMapping`, URL mappings, and handler mapping order. This is a request routing issue, not a `ViewResolver` bug.

**View renders but misses data:** check the model passed into `view-state`, flow scope data, and the contract expected by the template. `ViewResolver` only resolves view names; it does not populate business data automatically.

**Updated resolver not reflected in flow:** verify `MvcViewFactoryCreator` actually references the updated resolver list and the flow builder uses the right `flow-builder-services`. When multiple application contexts exist, ensure the beans live in the context used by the flow builder.

## 12. Testing the ViewResolver Chain

Verify view resolution using integration tests against the application's Spring MVC/Web Flow configuration. Key test cases:

1. Launch the flow and walk through each `view-state`; confirm the right view name is selected.
2. Verify a view name handled by `BeanNameViewResolver` returns the expected view bean.
3. Verify a view name declined by a specialized resolver falls through to the next resolver.
4. Verify JSP names combine properly with prefix/suffix and the resource renders.
5. Test a non-existent view name to confirm errors are surfaced clearly rather than masked by a catch-all resolver.
6. Test locale handling when views or resolvers support localized content.
7. Verify flow URLs are still handled by `FlowHandlerMapping` when other MVC controllers exist.

When using multiple resolvers, include tests for priority ordering. A configuration can start up cleanly yet return the wrong view type if a general-purpose resolver precedes a specialized one.

## 13. Design Principles

1. Use logical view names in `view-state`; let resolvers decide paths and rendering technologies.
2. Configure `MvcViewFactoryCreator` with an explicit `ViewResolver` list.
3. Wire the creator into `flow-builder-services` so flows use the intended view creation mechanism.
4. Order specialized resolvers before general-purpose resolvers; place `InternalResourceViewResolver` at the end of the JSP chain when appropriate.
5. Keep URL routing to flows separate from resolving view names into `View` objects.
6. Maintain consistent view naming conventions and resource layouts between flow definitions and the view layer.
7. Test selected views, resolver order, missing resources, and interactions with handler mappings.

`MvcViewFactoryCreator` is the bridge between Spring Web Flow's `view-state` and Spring MVC's view system. When flows rely solely on logical view names, the creator is configured with a clearly ordered resolver chain, and handler mapping is kept distinct from view resolution, an application can change UI technologies while keeping its business journeys intact.
