# ViewFactory and View Creation

In Spring Web Flow, a `view-state` represents a step where the user sees a screen and submits an event to continue the journey. The flow engine needs to know which view to display, how to create or restore that view on the next request, how to decode events from the request, and how to render the view. This work is organized through two abstractions: **`ViewFactoryCreator`** and **`ViewFactory`**.

`ViewFactoryCreator` participates when the flow definition is built. It creates a `ViewFactory` for each `view-state`. At runtime, `ViewFactory` supplies a `View` object appropriate for the current request. In a Spring MVC application, `MvcViewFactoryCreator` connects Web Flow to Spring MVC `ViewResolver`s; in a JSF application, `JsfViewFactoryCreator` connects to the JSF lifecycle and component tree.

Distinguishing these two phases helps diagnose errors such as view not found, templates resolved from the wrong directory, MVC resolvers ignored by Web Flow, or a view factory configuration mismatched with the UI technology.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `ViewFactoryCreator`, `ViewFactory`, and `View`.
2. Distinguish flow build time from flow execution time.
3. Describe how a `view-state` obtains a view factory and uses it to render views.
4. Understand how Web Flow infers a view ID from the state ID or reads it via the `view` attribute.
5. Distinguish flow-relative, absolute, and logical view IDs.
6. Configure `MvcViewFactoryCreator` with existing Spring MVC view resolvers.
7. Know when to use `JsfViewFactoryCreator` in JSF integrations.
8. Customize suffixes, event parameters, data binding, and message code resolvers when needed.
9. Troubleshoot common errors during view resolution and rendering.

## 2. Where ViewFactory Sits in the Execution Architecture

A flow XML file defines states and transitions. For each `view-state`, the flow builder must create an object capable of providing views at runtime. `ViewFactoryCreator` is the extension point enabling the flow builder to create that object without depending directly on JSP, Thymeleaf, JSF, or any specific view library.

The diagram below separates the two phases:

```mermaid
flowchart TD
    subgraph BUILD["Flow build phase"]
        A["Flow XML"] --> B["FlowBuilder"]
        C["FlowBuilderServices"] --> B
        D["ViewFactoryCreator"] --> B
        B --> E["ViewState"]
        E --> F["ViewFactory attached to state"]
    end
    subgraph RUN["Execution phase"]
        G["HTTP request / FlowExecutor"] --> H["Flow execution enters ViewState"]
        H --> I["ViewFactory.getView(RequestContext)"]
        I --> J["View implementation"]
        J --> K["ViewResolver or JSF ViewHandler"]
        K --> L["Render response"]
        L --> M["Browser displays and fires event"]
        M --> G
    end
    F --> H
```

At build time, the flow builder reads `view-state`, determines the view ID, and invokes `ViewFactoryCreator` to create the factory. The factory is attached to the state inside the flow definition.

At runtime, the flow enters `view-state` or restores a state awaiting an event. The factory supplies a `View` for the current request. The `View` implementation handles rendering and event decoding according to the UI technology in use.

## 3. Distinguishing the Three Abstractions

| Component | Role | Question Answered |
| --- | --- | --- |
| `ViewFactoryCreator` | Creates `ViewFactory` during flow build time | For this view technology, which kind of factory is needed? |
| `ViewFactory` | Creates or restores `View` for a request context | For the current request, which view participates in flow execution? |
| `View` | Renders the UI and participates in handling view-state events | What response should be sent, and which event was fired? |

### 3.1. ViewFactoryCreator

`ViewFactoryCreator` is a Web Flow SPI (Service Provider Interface). It hides view factory implementation details from the flow builder. Its key methods include:

- `createViewFactory(...)`: creates a factory capable of providing views for a view ID.
- `getViewIdByConvention(viewStateId)`: determines the default view ID when the flow does not declare a `view` attribute.

When creating a factory, the flow builder passes needed metadata such as:

- The view ID expression.
- `ExpressionParser` to evaluate expressions.
- `ConversionService` for data conversion/formatting.
- `BinderConfiguration` describing the view-state's binding configuration.
- Validator and `ValidationHintResolver` for model validation.

Receiving these services ensures the created factory has a configuration consistent with `FlowBuilderServices`.

### 3.2. ViewFactory

`ViewFactory` is a runtime factory. Its primary contract is:

```java
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.execution.View;

public interface ViewFactory {
    View getView(RequestContext context);
}
```

`getView` receives the current execution's `RequestContext` and returns the `View` to render. The factory encapsulates how the `View` implementation is created or restored, including applying request values to determine user-fired events.

A `view-state` holds a `ViewFactory`, not a fixed HTML document. This allows Web Flow to create an appropriate view each time the flow resumes across a new request.

### 3.3. View

`View` is an abstraction closer to the presentation layer. Depending on integration, it can be a Spring MVC view wrapped by Web Flow or a JSF view working with `UIViewRoot` and the JSF lifecycle.

The view is responsible for coordinating rendering with the request context and decoding events per the view technology. For example, a Spring MVC view may read the `_eventId` or `_eventId_submit` request parameter; a JSF view receives events via the JSF component/action lifecycle.

## 4. When the Flow Builder Creates a ViewFactory

Suppose a flow has two screens:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="enterBookingDetails">
        <transition on="submit" to="reviewBooking" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="bookingConfirmed" />
    </view-state>

    <end-state id="bookingConfirmed" />
</flow>
```

During flow build time:

1. The flow builder reads `enterBookingDetails`.
2. Because the state omits `view`, the builder asks `ViewFactoryCreator` for a view ID by convention from the state ID.
3. The builder calls `createViewFactory(...)` to create a factory for that view ID.
4. The factory is attached to `enterBookingDetails`.
5. The builder reads `reviewBooking`, takes the explicit view ID `booking/review`, and creates its corresponding factory.

Thus, two states can use different view IDs while sharing the same kind of view factory. If the application changes view technologies, you can configure a new creator/resolver without altering transition logic in the flow.

## 5. How Web Flow Determines the View ID

A `view-state` can derive its view ID by convention or declare it explicitly via the `view` attribute.

### 5.1. View ID by Convention

When `view` is omitted, Web Flow uses the view-state's ID as the default view ID:

```xml
<view-state id="enterBookingDetails" />
```

With the default `MvcViewFactoryCreator`, relative views are looked up in the flow's working directory. The default suffix of `FlowResourceFlowViewResolver` is `.jsp`, so a flow located at:

```text
/WEB-INF/flows/booking/booking.xml
```

can use the template:

```text
/WEB-INF/flows/booking/enterBookingDetails.jsp
```

Convention keeps flow XML short and readable when state names match template names.

### 5.2. Flow-Relative View ID

The `view` attribute can specify a path relative to the flow's working directory:

```xml
<view-state id="reviewBooking" view="booking/review.jsp" />
```

If the flow lives at `/WEB-INF/flows/booking/booking.xml`, that path is resolved relative to `/WEB-INF/flows/booking/`.

### 5.3. Absolute View ID

You can specify an absolute path within the web application:

```xml
<view-state id="reviewBooking"
            view="/WEB-INF/views/booking/review.jsp" />
```

This approach is helpful when multiple flows share views located in a central directory.

### 5.4. Logical View ID

When using a Spring MVC `ViewResolver`, the view ID can be a logical name rather than a file path:

```xml
<view-state id="reviewBooking" view="booking/review" />
```

An `InternalResourceViewResolver`, `ThymeleafViewResolver`, or other resolver can map `booking/review` to an actual template. When using logical IDs, make sure the corresponding resolver is wired into `MvcViewFactoryCreator`.

| View ID Type | Example | Resolution Mechanism |
| --- | --- | --- |
| Convention | `id="enterBookingDetails"` | Derives view ID from state ID |
| Flow-relative | `view="booking/review.jsp"` | Relative to flow directory |
| Absolute | `view="/WEB-INF/views/booking/review.jsp"` | Path within the web application |
| Logical | `view="booking/review"` | Resolved by Spring MVC `ViewResolver` |

## 6. MvcViewFactoryCreator in Spring MVC

`MvcViewFactoryCreator` creates view factories backed by Spring MVC's view system. It is the right choice when flows render JSP, Thymeleaf, FreeMarker, or another view technology integrated with Spring MVC.

By default, the creator can resolve flow-relative resources such as JSPs inside the flow's working directory. It also supports reusing `ViewResolver`s already declared in the Spring MVC application context.

### 6.1. Using an Existing View Resolver

Suppose the application has a `ViewResolver` named `mvcViewResolver`. You can wire it into `MvcViewFactoryCreator`:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location
        path="/WEB-INF/flows/booking/booking.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services
    id="flowBuilderServices"
    view-factory-creator="mvcViewFactoryCreator" />

<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="mvcViewResolver" />
        </list>
    </property>
</bean>
```

Crucially, `flow-registry` must reference the right `flow-builder-services`. If you declare an `MvcViewFactoryCreator` bean without wiring it into the flow builder services used by the registry, flows may still be built using the default creator.

When multiple Spring MVC view resolvers exist, pass them in the desired priority order. The creator uses that resolver chain sequentially to resolve view IDs.

### 6.2. Configuration in Java

With Java configuration, you can create the creator and pass it into `FlowBuilderServices`:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.ViewResolver;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.engine.builder.ViewFactoryCreator;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;

@Configuration
public class BookingFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public ViewFactoryCreator mvcViewFactoryCreator(
            ViewResolver mvcViewResolver) {

        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(List.of(mvcViewResolver));
        return creator;
    }

    @Bean
    public FlowBuilderServices flowBuilderServices(
            ViewFactoryCreator mvcViewFactoryCreator) {

        return getFlowBuilderServicesBuilder()
                .setViewFactoryCreator(mvcViewFactoryCreator)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry(
            FlowBuilderServices flowBuilderServices) {

        return getFlowDefinitionRegistryBuilder(flowBuilderServices)
                .addFlowLocation("/WEB-INF/flows/booking/booking.xml")
                .build();
    }
}
```

`FlowBuilderServices` is the suite of services used during flow building. Here, the registry is built with the exact `FlowBuilderServices` carrying `MvcViewFactoryCreator`, so view-states in the flow are configured with the chosen resolver.

The application still needs to declare `FlowExecutor` and HTTP adapter/mapping integration per standard Spring Web Flow configuration. `FlowExecutor` drives flow execution at runtime; it does not replace the flow builder's job of creating view factories.

## 7. Common Options on MvcViewFactoryCreator

Not every application needs to customize every property. Start with your existing resolver and configure extras only when specific requirements arise.

| Property/Method | Meaning | When Needed |
| --- | --- | --- |
| `setViewResolvers(...)` | Sets the Spring MVC `ViewResolver` chain | Using logical view IDs or reusing application resolvers |
| `setDefaultViewSuffix(...)` | Changes the default suffix for flow-relative resources; default `.jsp` | Convention templates use `.html`, `.ftl`, or another suffix |
| `setFlowViewResolver(...)` | Supplies a custom `FlowViewResolver` | Need full control over how Web Flow resolves `View`s |
| `setUseSpringBeanBinding(true)` | Uses Spring `BeanWrapper` for data binding | Want Spring MVC's bean binding behavior |
| `setEventIdParameterName(...)` | Renames the request parameter carrying the event ID; default `_eventId` | Views/clients use a custom event parameter protocol |
| `setFieldMarkerPrefix(...)` | Sets the prefix for empty-field markers; default `_` | Customizing detection of unchecked checkboxes / empty fields |
| `setMessageCodesResolver(...)` | Customizes how message codes are generated for binding/validation errors | Want message codes consistent with Spring MVC controllers |

`setUseSpringBeanBinding(true)` is optional, not a prerequisite for using Spring MVC views. Its default is `false`; when enabled, Web Flow uses Spring's `BeanWrapper` for binding.

If no `MessageCodesResolver` is configured, Web Flow uses `WebFlowMessageCodesResolver`. You can provide `DefaultMessageCodesResolver` if you want message code conventions consistent with Spring MVC controllers.

## 8. FlowBuilderServices and FlowRegistry

`ViewFactoryCreator` is not configured per request. It is one of the services used by the flow builder when constructing flow definitions.

Flow-building services can include:

- `ConversionService`: converts data types when processing inputs, action results, and binding.
- `ExpressionParser`: evaluates expressions inside flow definitions.
- `ViewFactoryCreator`: creates factories for `view-state`s.
- Validator and `ValidationHintResolver`: support model validation.

`FlowRegistry` manages registered flow definitions. When the registry is created, it uses `FlowBuilderServices` to build flows from XML or other definition sources.

`FlowExecutor` is the central service that executes flows. In a Spring MVC application, `FlowHandlerMapping` and `FlowHandlerAdapter`/`FlowController` route HTTP requests to the executor. These components operate at runtime after flow definitions have already been built.

```mermaid
flowchart LR
    A["Flow XML"] --> B["FlowRegistry"]
    C["FlowBuilderServices"] --> B
    C --> D["ViewFactoryCreator"]
    D --> E["ViewFactory per view-state"]
    B --> F["FlowExecutor"]
    F --> G["Flow execution"]
    G --> E
    E --> H["View"]
    H --> I["Spring MVC ViewResolver"]
```

When `flow-builder-services` is omitted, Web Flow uses default services. When `flow-builder-services` is declared, you only need to reference the services you want to override; the rest continue using defaults.

## 9. JSF Uses JsfViewFactoryCreator

JSF does not resolve views using Spring MVC `ViewResolver`s. It has its own component tree, `FacesContext`, `ViewHandler`, and lifecycle. Therefore, JSF integration uses `JsfViewFactoryCreator` to produce JSF-specific `ViewFactory` instances.

In a JSF configuration, `JsfViewFactoryCreator` is the default creator of the JSF-specific `FlowBuilderServicesBuilder`. You can specify the creator explicitly to make configuration clear:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.faces.config.AbstractFacesFlowConfiguration;
import org.springframework.faces.webflow.JsfViewFactoryCreator;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;

@Configuration
public class FacesFlowConfiguration extends AbstractFacesFlowConfiguration {

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder()
                .setViewFactoryCreator(new JsfViewFactoryCreator())
                .build();
    }
}
```

`JsfViewFactoryCreator` creates `JsfViewFactory`, which in turn provides JSF-specific `View`s. It collaborates with the JSF lifecycle to restore views and handle component events.

In a full JSF application, you also need to configure `FlowFacesContextLifecycleListener` on the flow executor and use `JsfFlowHandlerAdapter` for request integration. The snippet above illustrates only selecting the creator in `FlowBuilderServices`.

Do not wire `MvcViewFactoryCreator` into a JSF-based flow simply because the application also contains Spring MVC beans. Pick the creator that matches the view technology actually used by the flow.

## 10. Creating Views Per Request

Once a flow definition has its `ViewFactory` instances, runtime uses the factory whenever a state needs to display a view.

A simple cycle:

1. The user opens the flow; the flow transitions into the first `view-state`.
2. The `view-state` asks its factory for a `View` given the `RequestContext`.
3. The view is rendered using the configured UI technology.
4. The browser sends the next request with the user's chosen event.
5. The `View` implementation decodes the event and returns it to the flow execution.
6. The flow handles binding/validation/actions and transitions.
7. If the flow stays on the current `view-state`, the factory supplies the view for the next render; if the flow transitions to another state, the new state's factory is used.

With Spring MVC, the `View` implementation collaborates with Spring MVC's `ViewResolver` and `View`. With JSF, `JsfViewFactory` works with JSF views/lifecycle. The flow engine does not need to know details about the template engine or component library.

### 10.1. A View-State Can Render Multiple Times

A `view-state` may render initially, then re-render after an event or Ajax request. Therefore, `ViewFactory` must support restoring views and processing subsequent requests for the same flow execution.

For instance, a search state can keep `searchCriteria` in `viewScope`. When the user clicks Next, the event updates the results page and the view re-renders. The factory supplies a view corresponding to the current state to present the new data.

### 10.2. View ID and Event ID Are Two Different Concepts

- View ID identifies the template or logical view to render, such as `booking/review`.
- Event ID identifies the user action just fired, such as `confirm`.

Changing the view ID does not automatically change transitions. Likewise, renaming the event parameter does not make a template resolve to a different file.

## 11. Complete Example: Booking Flow Using a Spring MVC Resolver

Suppose the application uses `InternalResourceViewResolver` to render JSPs. The flow defines two screens:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="enterBookingDetails"
                view="booking/enterBookingDetails">
        <transition on="submit" to="reviewBooking" />
    </view-state>

    <view-state id="reviewBooking"
                view="booking/reviewBooking">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="revise" to="enterBookingDetails" />
    </view-state>

    <end-state id="bookingConfirmed" />
</flow>
```

MVC resolver:

```xml
<bean id="mvcViewResolver"
      class="org.springframework.web.servlet.view.InternalResourceViewResolver">
    <property name="prefix" value="/WEB-INF/jsp/" />
    <property name="suffix" value=".jsp" />
</bean>
```

`MvcViewFactoryCreator` using that resolver:

```xml
<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="mvcViewResolver" />
        </list>
    </property>
</bean>
```

When the flow requests the logical view ID `booking/enterBookingDetails`, the resolver maps it to:

```text
/WEB-INF/jsp/booking/enterBookingDetails.jsp
```

Similarly, `booking/reviewBooking` is mapped to `/WEB-INF/jsp/booking/reviewBooking.jsp`.

In this example, the `view-state` does not need to know the resolver's prefix or suffix. The flow only holds the logical view ID; Spring MVC is responsible for finding the physical template.

## 12. When Should You Write a Custom ViewFactoryCreator?

Most applications should use the existing `MvcViewFactoryCreator` or `JsfViewFactoryCreator`. You only need to implement `ViewFactoryCreator` yourself when your view technology is unsupported by the built-in integrations, or when the application has custom view creation/restoration rules.

A custom implementation must solve at least two tasks:

1. Choose a default view ID from the state ID when the flow does not specify `view`.
2. Create a `ViewFactory` from the view ID and the flow-building services passed in.

Skeleton example showing the extension point:

The following code is an SPI skeleton; imports and the internal implementation of `CustomViewFactory` are omitted because they depend on the view technology your application chooses.

```java
public class CustomViewFactoryCreator implements ViewFactoryCreator {

    @Override
    public String getViewIdByConvention(String viewStateId) {
        return "custom/" + viewStateId;
    }

    @Override
    public ViewFactory createViewFactory(
            Expression viewId,
            ExpressionParser expressionParser,
            ConversionService conversionService,
            BinderConfiguration binderConfiguration,
            Validator validator,
            ValidationHintResolver validationHintResolver) {

        // Create a factory suitable for your application's view technology.
        // The factory will provide Views via getView(RequestContext).
        return new CustomViewFactory(
                viewId,
                expressionParser,
                conversionService,
                binderConfiguration,
                validator,
                validationHintResolver);
    }
}
```

`CustomViewFactory` here is an application-implemented class, not a built-in Spring Web Flow class. In a real implementation, the factory must handle creating/restoring views, rendering responses, and decoding events per the `View` contract.

If you only need to change how view names are resolved in Spring MVC, consider `setViewResolvers(...)` or `setFlowViewResolver(...)` before writing an entirely new creator.

## 13. Testing View-Creation Configuration

Testing can be divided into two layers:

**Flow execution testing**

- The flow definition loads successfully from the registry.
- The view-state starts on the expected state.
- Events are processed and transition to the expected states.
- View-state models/binding/validation still work after changing the creator.

`AbstractXmlFlowExecutionTests` is suitable for testing XML flows and state transitions. However, a simple execution test does not prove that the real `ViewResolver` renders the right template.

**View integration testing**

- Load the Spring application context with `FlowBuilderServices`, the registry, and the actual resolver.
- Send requests to the flow through the adapter/mapping.
- Verify that logical view IDs map to the expected templates.
- Verify that the response contains the expected view content.
- Submit events from the view and verify the flow advances to the right state.

If using JSF, also test the JSF lifecycle and view restoration. If using Ajax/fragments, test response fragments and DOM targets at the browser layer; do not only assert flow state.

## 14. Common Errors When Creating and Resolving Views

| Symptom | Common Cause | How to Check or Fix |
| --- | --- | --- |
| Flow reports view not found | Convention view ID does not match template name | Check state ID, flow directory, and suffix |
| Template exists but Web Flow cannot find it | Flow uses flow-relative ID while file sits in another directory | Use the right relative path or an absolute ID |
| MVC controller renders fine, but flow fails to render | Flow builder does not use MVC's resolver | Pass the resolver into `MvcViewFactoryCreator` |
| Creator declared as a bean but has no effect | `flow-registry` does not reference `flow-builder-services` containing that creator | Check `flow-builder-services` on the registry |
| Logical view ID treated as a resource path | `ViewResolver` chain not configured | Use `setViewResolvers(...)` or a resource-style view ID |
| Resolver picks the wrong template | Multiple resolvers configured in the wrong order | Order resolvers by priority |
| JSP looked up with wrong suffix | `defaultViewSuffix` mismatch or wrong resolver prefix/suffix | Check suffix configuration and paths |
| Binding behaves differently from Spring MVC | `useSpringBeanBinding` is disabled while app expects `BeanWrapper` | Check `setUseSpringBeanBinding(true)` |
| Message codes differ from MVC controllers | Web Flow uses `WebFlowMessageCodesResolver` by default | Configure `DefaultMessageCodesResolver` if matching rules are needed |
| JSF view fails to restore properly | MVC creator/resolver used for a JSF flow | Use `JsfViewFactoryCreator` and JSF integration |
| View renders on first pass but fails on postback | View factory/view implementation mishandles view restoration or event decoding | Inspect request events and the view technology's lifecycle |
| Typo in flow view ID | `view` attribute does not match logical name or resource | Check the view ID and resolver mappings |

## 15. Practice Exercise

Create a `support-request` flow with three screens:

1. `enterContactDetails`: enter email and contact info.
2. `describeIssue`: describe the issue.
3. `reviewRequest`: review and submit the request.

Requirements:

- Use convention for `enterContactDetails`.
- Use a flow-relative view ID for `describeIssue`.
- Use the logical view ID `support/review` for `reviewRequest`.
- Configure `MvcViewFactoryCreator` with a Spring MVC `ViewResolver`.
- Wire the creator into `FlowBuilderServices` and the registry.
- Verify the resolver maps all three views correctly.
- Try changing the default suffix and observe how convention view IDs change.
- Write an integration test checking the response of each view and state transition events.

**Self-Check Questions:**

- Is `ViewFactoryCreator` called during flow build time or on every HTTP request?
- Why does `ViewFactory` take `RequestContext` when creating a view?
- When should you use a logical view ID instead of a JSP path?
- How does `MvcViewFactoryCreator` differ from `JsfViewFactoryCreator`?
- If `FlowRegistry` does not use the configured `FlowBuilderServices`, what happens?
- Why is a flow execution test insufficient to prove a template renders properly?

## 16. ViewFactory Configuration Checklist

- [ ] Every `view-state` has a valid view ID via convention or the `view` attribute.
- [ ] Each view ID is clearly identified as flow-relative, absolute, or logical.
- [ ] `ViewFactoryCreator` matches the application's view technology.
- [ ] If using Spring MVC, required resolvers are wired into `MvcViewFactoryCreator`.
- [ ] Resolvers are ordered properly when multiple resolvers are present.
- [ ] `FlowRegistry` uses the `FlowBuilderServices` containing the desired creator.
- [ ] Default suffix matches templates when using flow-relative resources.
- [ ] Data binding, conversion, and validators are passed through the appropriate flow-building configuration.
- [ ] If using JSF, flows are built with `JsfViewFactoryCreator`/JSF integration.
- [ ] Integration tests verify that real views are resolved and rendered.

## 17. Key Takeaways

- `ViewFactoryCreator` is the SPI used by the flow builder to create `ViewFactory` instances for `view-state`s.
- `ViewFactory` provides `View` instances for a `RequestContext`; it encapsulates view creation/restoration and event decoding.
- `View` is the abstraction that renders UI according to a specific view technology.
- `view-state` uses the state ID as the view ID by convention if `view` is omitted.
- A view ID can be a flow-relative path, an absolute path, or a logical name resolved by a Spring MVC `ViewResolver`.
- `MvcViewFactoryCreator` connects flows to Spring MVC's view system; `JsfViewFactoryCreator` uses JSF views/lifecycle.
- `FlowBuilderServices` holds `ViewFactoryCreator` and other flow-building services; `FlowRegistry` must use that `FlowBuilderServices`.
- `FlowExecutor` drives flows at runtime; it does not replace the flow builder's job of creating view factories at build time.
- Only write a custom creator when built-in creators/resolvers cannot support your application's view technology.
- Testing must verify both flow transitions and real template/view rendering.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_rendering_views)
- [Spring Web Flow 3.0.2 Reference Guide — Configuring Custom FlowBuilder Services](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_configuring_custom_flowbuilder_services)
- [Spring Web Flow 3.0.2 Reference Guide — Spring MVC View Resolution](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_view_resolution)
- [Spring Web Flow 3.0.1 API — MvcViewFactoryCreator](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html)
- [Spring Web Flow 3.0.1 API — JsfViewFactoryCreator](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfViewFactoryCreator.html)
- [Spring Web Flow 3.0.0 API — ViewFactory](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/ViewFactory.html)
- [Spring Web Flow 3.0.2 API — ViewFactoryCreator](https://docs.spring.io/spring-webflow/docs/3.0.2/api/org/springframework/webflow/engine/builder/ViewFactoryCreator.html)
