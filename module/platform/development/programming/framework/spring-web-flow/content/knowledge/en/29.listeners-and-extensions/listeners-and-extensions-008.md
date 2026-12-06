# Customizing ViewFactoryCreator When Integrating UI Technologies

In a multi-step registration journey, Spring Web Flow decides when to display an input page, when to move to a confirmation page, and when to finish. The view technology decides how HTML is built. `ViewFactoryCreator` is the extension point enabling the flow builder to create view factories suited to that view technology.

This lesson belongs to the **Listeners and Extensions** chapter of the **SPRING_WEB_FLOW** module. The goal is to integrate a UI layer while keeping states, events, transitions, and subflows in the flow definition—and preserving form binding, validation, and per-execution state.

Examples use **Spring Web Flow 3.0.1**, Spring MVC, and JSP APIs as illustrative anchors. This is a choice for the examples, not an assertion about your learning project's version. When applying this to another version, check the corresponding API signatures and Servlet dependencies.

## 1. Distinguishing Similarly Named Components

There are two `View` types to distinguish:

- `org.springframework.web.servlet.View`: Spring MVC's rendering object.
- `org.springframework.webflow.execution.View`: the interface participating in the Web Flow lifecycle, including rendering and processing user events.

A template rendering HTML solves only the presentation side. For a form to advance the journey, Web Flow also must receive events, bind data, and manage state after postback. The Web Flow `View` contract expresses these responsibilities through methods such as `render()`, `processUserEvent()`, and `getFlowEvent()`. [View API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/View.html)

| Component | Role | Question to Answer |
| --- | --- | --- |
| `ViewFactoryCreator` | SPI used when building flows to create `ViewFactory` | What kind of factory will the view-state use? |
| `ViewFactory` | Obtains a Web Flow `View` for the current request | Given this `RequestContext`, which view serves the request? |
| `FlowViewResolver` | Resolves an MVC `View` within a flow context | How is the view name mapped? |
| MVC `ViewResolver` | Resolves a view name per the MVC technology | Which template corresponds to the logical name? |

`ViewFactory.getView(RequestContext)` is the per-request view-acquisition point; never reuse a view bound to an old request across all flow sessions. [ViewFactory API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/ViewFactory.html)

```mermaid
flowchart TD
    A[Flow definition and view-state] --> B[FlowBuilderServices]
    B --> C[ViewFactoryCreator]
    C --> D[ViewFactory attached to view-state]
    E[Current RequestContext] --> D
    D --> F[Web Flow View]
    F --> G[MVC View and template]
    H[Form submit with event] --> F
    F --> I[Binding and validation]
    I --> J[Event processed by flow]
    J --> K[Transition to next state]
```

This diagram is a conceptual model: factory creation and request processing happen at different times. The creator is not a controller handling individual button clicks.

## 2. Choosing the Appropriate Level of Customization

With Spring MVC, the starting point is `MvcViewFactoryCreator`. By default it supports view resources relative to the flow; it also lets you reuse existing MVC `ViewResolver` beans. [MvcViewFactoryCreator API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html)

| Practical Need | Implementation Approach to Consider |
| --- | --- |
| Use JSPs located alongside the flow definition | Keep flow-relative resolution |
| Share a template directory with MVC controllers | Configure `setViewResolvers(...)` |
| Apply a default naming convention for states omitting `view` | Override `getViewIdByConvention(...)` |
| Choose an MVC view based on request or flow details | Provide a custom `FlowViewResolver` |
| Change the fundamental nature of UI interaction | Consider implementing `ViewFactoryCreator` and a matching view lifecycle |

For example, moving JSPs from the flow directory to `/WEB-INF/views/registration/` is only a change in how templates are located. You do not need to rewrite event handling or data validation for that requirement.

By contrast, making the UI use a completely different postback protocol may require deeper extension. In that case, the responsibilities to examine do not stop at `ViewResolver`.

## 3. Two View Resolution Strategies

### 3.1. Templates Placed Relative to the Flow

Suppose the flow and its pages are organized like this:

```text
/WEB-INF/flows/registration/
    registration-flow.xml
    details.jsp
    review.jsp
```

With the relative-resource strategy, a `view-state` without a `view` attribute can use the convention built from the state ID and default `.jsp` suffix. `FlowResourceFlowViewResolver` creates an MVC internal-resource view to render resources like JSPs. [FlowResourceFlowViewResolver API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/builder/FlowResourceFlowViewResolver.html)

```xml
<view-state id="details">
    <transition on="next" to="review"/>
</view-state>
```

This layout is convenient when you want to package each journey together with its own pages.

### 3.2. Using Logical Names via MVC `ViewResolver`

Another application uses a centralized template repository:

```text
/WEB-INF/flows/registration/registration-flow.xml
/WEB-INF/views/registration/details.jsp
/WEB-INF/views/registration/review.jsp
/WEB-INF/views/registration/completed.jsp
```

In this case, the flow should use logical names:

```xml
<view-state id="details" view="registration/details">
    <transition on="next" to="review"/>
</view-state>
```

The creator is wired to the MVC resolver chain. `DelegatingFlowViewResolver` is the component bridging to that resolver chain. [DelegatingFlowViewResolver API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/builder/DelegatingFlowViewResolver.html)

In this example, the desired mapping is:

```text
registration/details
    + prefix /WEB-INF/views/
    + suffix .jsp
    = /WEB-INF/views/registration/details.jsp
```

Do not add `.jsp` to the logical name if the resolver already appends the suffix. If you write `view="registration/details.jsp"`, the resulting path can become `details.jsp.jsp`.

Changing the suffix to `.html` also does not automatically install a template engine capable of rendering HTML. You must have a resolver and rendering technology matching the chosen template type.

## 4. Wiring the Creator into the Right Configuration Chain

Having an `MvcViewFactoryCreator` bean in the context is not enough to prove the flow uses it. You must wire the creator into `FlowBuilderServices`, and then use those services to build the flow registry.

Core configuration example for the logical-name strategy:

```java
package example.webflow;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.view.InternalResourceViewResolver;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;

@Configuration
public class RegistrationFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public InternalResourceViewResolver jspViewResolver() {
        InternalResourceViewResolver resolver = new InternalResourceViewResolver();
        resolver.setPrefix("/WEB-INF/views/");
        resolver.setSuffix(".jsp");
        return resolver;
    }

    @Bean
    public MvcViewFactoryCreator mvcViewFactoryCreator(
            InternalResourceViewResolver jspViewResolver) {
        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(List.of(jspViewResolver));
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
                .setBasePath("/WEB-INF/flows")
                .addFlowLocationPattern("/**/*-flow.xml")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }
}
```

The builders are provided by `AbstractFlowConfiguration`; the configuration class must declare the beans it needs. [AbstractFlowConfiguration API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/AbstractFlowConfiguration.html)

`setViewFactoryCreator(...)` selects the creator for `FlowBuilderServices`. If the project already has a custom conversion service, validator, or expression parser, keep those settings in the same services bean rather than accidentally replacing them with a stripped-down bean. [FlowBuilderServicesBuilder API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html)

The snippet assumes the application already has the Spring MVC infrastructure to route requests into Web Flow, including `DispatcherServlet`, `FlowHandlerMapping`, and `FlowHandlerAdapter` pointing to the corresponding registry/executor. It illustrates only the creator-related configuration, not a full standalone runnable application. The environment must also support JSP and the Spring form tag library.

If the application already has a shared MVC resolver, pass that exact bean into the creator. There is no need to create a second resolver with different prefixes, suffixes, or locale settings just for flows.

### Resolver Order Matters

With multiple resolvers, pass the list in the order you want tried. In the 3.0.1 implementation, the chain stops as soon as a non-`null` MVC `View` is returned; an exception from a resolver is not treated as a signal to try the next resolver. [DelegatingFlowViewResolver 3.0.1 source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/mvc/builder/DelegatingFlowViewResolver.java)

`InternalResourceViewResolver` should sit last in the chain because it can accept a view name even when the target resource does not exist. Do not expect a missing JSP to automatically trigger a fallback resolver. [InternalResourceViewResolver API](https://docs.spring.io/spring-framework/docs/6.0.23/javadoc-api/org/springframework/web/servlet/view/InternalResourceViewResolver.html)

Also avoid chaining `setViewResolvers(...)`, `setDefaultViewSuffix(...)`, and `setFlowViewResolver(...)` as if they stack three fallback layers. In the 3.0.1 source code, these methods replace the resolution strategy held inside the creator. Choose one explicit strategy for the final configuration. [MvcViewFactoryCreator 3.0.1 source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.java)

## 5. Form Example: The UI Must Honor the Flow Contract

Assume the form class `example.webflow.RegistrationForm` is a JavaBean with a no-arg constructor, properties `fullName`, `email`, and `newsletter`, and matching getters/setters. If the execution storage mechanism requires serialization, the form class and data it references must satisfy that requirement.

Illustrative flow definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="form" class="example.webflow.RegistrationForm"/>

    <view-state id="details" view="registration/details" model="form">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
            <binding property="newsletter"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="registration/review" model="form">
        <transition on="back" to="details" bind="false"/>
        <transition on="confirm" to="completed" bind="false"/>
    </view-state>

    <end-state id="completed" view="registration/completed"/>
    <end-state id="cancelled"/>
</flow>
```

This is a navigation example without persistence logic for saving the registration. In a real application, the confirm action must call a service and handle the result before ending the flow. `required="true"` in the binder also does not replace email format validation or business rules.

The `/WEB-INF/views/registration/details.jsp` page contains a form like this:

```jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="form" method="post" action="${flowExecutionUrl}">
    <div>
        <label for="fullName">Full name</label>
        <form:input path="fullName" id="fullName"/>
        <form:errors path="fullName"/>
    </div>
    <div>
        <label for="email">Email</label>
        <form:input path="email" id="email"/>
        <form:errors path="email"/>
    </div>
    <div>
        <form:checkbox path="newsletter" id="newsletter"/>
        <label for="newsletter">Receive news updates</label>
    </div>
    <button type="submit" name="_eventId" value="next">Continue</button>
    <button type="submit" name="_eventId" value="cancel">Cancel</button>
</form:form>
```

The form in `review.jsp` only needs to submit the back or confirm event:

```jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="form" method="post" action="${flowExecutionUrl}">
    <p>Please verify your information before confirming.</p>
    <form:input path="fullName" readonly="true" htmlEscape="true"/>
    <form:input path="email" readonly="true" htmlEscape="true"/>
    <button type="submit" name="_eventId" value="back">Back</button>
    <button type="submit" name="_eventId" value="confirm">Confirm</button>
</form:form>
```

The read-only fields are for display; `bind="false"` on the review page's transitions ensures this example does not rebind data from them. Never treat `readonly` as a server-side data protection constraint. `completed.jsp` can be a static confirmation page for this example.

When customizing the creator, preserve three contracts:

1. **URL and execution session:** the form posts to `flowExecutionUrl` of the current render pass. Never hard-code an old execution key or post directly to a JSP path.
2. **Events and transitions:** values `next`, `cancel`, `back`, and `confirm` must match the events handled by the flow. If you rename the parameter via `setEventIdParameterName(...)`, the UI must change accordingly.
3. **Model and errors:** `model="form"`, the model name in the form tag, JavaBean properties, and binder configuration must align. Errors must render on the page so the user can fix invalid input.

For checkboxes, preserve the field marker mechanism so unchecking a box can be distinguished from the field not being submitted. When writing raw HTML instead of form tags, test that behavior specifically.

## 6. Customizing Naming Conventions via Subclassing

Suppose the team agrees that any `view-state` omitting the `view` attribute will use a logical name starting with `journeys/`. For this pure naming convention requirement, you can subclass the MVC creator:

```java
package example.webflow;

import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;

public final class JourneyViewFactoryCreator extends MvcViewFactoryCreator {

    @Override
    public String getViewIdByConvention(String viewStateId) {
        return "journeys/" + viewStateId;
    }
}
```

In the configuration from section 4, replace creator instantiation with:

```java
JourneyViewFactoryCreator creator = new JourneyViewFactoryCreator();
creator.setViewResolvers(List.of(jspViewResolver));
return creator;
```

This keeps using the configured MVC resolver chain. With the state:

```xml
<view-state id="registrationDetails" model="form">
    <transition on="next" to="review"/>
</view-state>
```

The default name becomes `journeys/registrationDetails`, and the resolver looks up `/WEB-INF/views/journeys/registrationDetails.jsp`.

This is a standalone variant illustrating the convention; it does not override explicit `view="registration/details"` names declared in the earlier example.

`getViewIdByConvention(String)` receives only the state ID. It has no `RequestContext`, flow ID, or current user parameter. Therefore, never rely on this hook to select tenants or per-session themes. The SPI contract also separates convention-based naming from creating factories out of view ID expressions. [ViewFactoryCreator 3.0.1 API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/builder/ViewFactoryCreator.html)

The convention above also risks name collisions: two flows both having a `details` state will both resolve to `journeys/details`. Use sufficiently distinct state IDs or declare `view` explicitly when each flow needs a different template.

## 7. When You Need to Implement the SPI Directly

Implementing `ViewFactoryCreator` directly only makes sense when the built-in MVC class and its hooks cannot satisfy your requirements. Inputs to `createViewFactory(...)` in 3.0.1 include:

| Input | What to Preserve When Forwarding |
| --- | --- |
| `Expression viewId` | Expression selecting the view; avoid forcing to a string too early |
| `ExpressionParser` | How view/model expressions are parsed |
| `org.springframework.binding.convert.ConversionService` | Value conversion and formatting in Web Flow's binding system |
| `BinderConfiguration` | Fields and binding constraints declared by the flow |
| Spring `Validator` | Model validation |
| `ValidationHintResolver` | Resolving validation hints |

Do not confuse the conversion service in `org.springframework.binding.convert` with the similarly named interface in Spring Core. If you must bridge between the two systems, use a proper adapter rather than swapping imports to silence compile errors.

The signature used here includes `ValidationHintResolver`; older version docs may have different signatures. When upgrading, check this extension point along with related view classes. [ViewFactoryCreator contract](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/builder/ViewFactoryCreator.html), [2.3.3 API for comparing older signatures](https://docs.spring.io/spring-webflow/docs/2.3.3.RELEASE/api/org/springframework/webflow/engine/builder/ViewFactoryCreator.html)

If you merely wrap a standard creator to add conventions or observation, forward all arguments to the delegate. Dropping the validator can let the page render normally while silently losing part of data validation; dropping `BinderConfiguration` can make bound fields differ from the flow definition.

`MvcViewFactoryCreator` also provides the `createMvcViewFactory(...)` hook. However, when replacing a factory yourself, you must understand both how the factory obtains views and how Web Flow views handle postbacks. The MVC factory holds validator and validation hint resolver configuration; a replacement class must preserve required settings. [AbstractMvcViewFactory API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/view/AbstractMvcViewFactory.html)

In particular, never return a raw MVC `View` where the contract expects a Web Flow `View`. The two interfaces have different responsibilities despite sharing the same short name.

## 8. Scope, Shared State, and Error Recovery

A creator is typically a bean reused across many flows and sessions. Design it as a stateless configuration component that holds no user data:

- Keep prefixes, resolver lists, and resolution policies fixed in configuration.
- Obtain request data from `RequestContext` in layers that support request context.
- Store journey models in the proper scope; never add `currentForm` or `currentUser` fields to a singleton creator.
- Never mutate the resolver list on a shared bean while handling requests.

For example, two registration tabs hold two distinct models. If the creator stores the latest model in an instance field, a request from the first tab could end up using the second tab's data. That is a shared-state bug, not a missing-template issue.

Recovery also requires distinguishing error types:

| Situation | How to Handle in Application Design |
| --- | --- |
| User enters invalid data | Stay in the `view-state`, display errors and data to correct |
| Missing template or misconfigured resolver | Fix configuration/packaging; log view name and state for diagnostics |
| Expired or missing execution key | Handle at the flow integration layer; guide restart where appropriate |
| Confirmation service fails | Model error outcome or exception handler in the flow per business policy |

Never turn a view-resolution failure into a confirmation-success event. Likewise, never assume displaying an arbitrary error page will magically restore a lost execution's model.

When diagnosing issues, prefer logging flow ID, state ID, logical view name, and selected resolver. There is no need to dump full form data or execution keys to explain a template path error.

## 9. How to Test Integration Changes

Testing a creator can be split into three levels, each answering a different question.

### Is the Naming Convention Right?

A small unit test for the subclass from section 6:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class JourneyViewFactoryCreatorTest {

    @Test
    void prefixesDefaultViewName() {
        JourneyViewFactoryCreator creator = new JourneyViewFactoryCreator();

        assertEquals("journeys/registrationDetails",
                creator.getViewIdByConvention("registrationDetails"));
    }
}
```

This test verifies only name construction. It does not prove the template exists or that Web Flow is actually using the bean.

### Is the Configuration Chain Using the Right Creator?

In a context integration test, load the same configuration deployed in production and run a representative flow. Verify the view name passed to the resolver and the template chosen. A stub resolver can record the requested view name and return a minimal MVC view to verify wiring.

Include both a case with an explicit `view` and a case omitting `view`. Testing only one case might hide that the creator was bypassed or that the convention applies only to default names.

### Does the Form Journey Still Work?

| Scenario | Outcome to Observe |
| --- | --- |
| Open new flow | Renders the `details` page with a valid continuation URL |
| Click continue with required field empty | Does not advance to `review`; field error is shown |
| Submit valid data | Advances to `review` with model preserved |
| Uncheck a previously checked checkbox | Model value becomes `false` |
| Go back from `review` | Returns to `details` with existing data |
| Cancel while form still has errors | Not blocked by binding if transition disables binding |
| Two independent sessions or tabs | No data crossover |
| Wrong template name | Produces a diagnosable error, never silently enters success state |

If the system uses Spring Security/CSRF, run tests with that configuration enabled. Tokens and request filters must integrate per your application's setup while forms still submit events and flow continuation data properly.

## 10. Common Mistakes When Customizing

| Symptom | Cause to Check First |
| --- | --- |
| New creator has no effect | Registry was built using a different `FlowBuilderServices` |
| Looks up template next to the flow by mistake | Creator is still using the relative-resource strategy |
| Path has a double suffix | Flow specifies file extension while MVC resolver also appends suffix |
| Fallback template engine is never tried | Earlier resolver returned a view or threw an exception |
| Page renders but clicking button does not advance | Missing event, wrong parameter name, or wrong continuation URL |
| Validation disappears after wrapping creator | Forgot to forward validator/hint resolver or lost model config |
| Unchecked checkbox stays `true` | Missing field marker or mismatched prefix configuration |
| Two flows accidentally share the same page | Convention depends only on state ID and produces colliding names |
| Works for one user, breaks with multiple sessions | Request/model data stored in a shared bean |

Suggested practice: start with the MVC resolver configuration from section 4, make the flow use explicit view names, and only then enable the subclass convention on one test state. Observe the logical view name before and after the change, then walk through the full journey including invalid input, corrections, going back, and cancelling. This isolates whether a change affects view resolution or Web Flow's interaction contract.
