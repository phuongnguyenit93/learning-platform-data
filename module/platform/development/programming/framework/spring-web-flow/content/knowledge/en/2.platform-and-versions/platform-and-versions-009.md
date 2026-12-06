# Organizing Java Code, Flow Definitions, Views, and Resources

*Chapter: Platform and Versions · Module: SPRING_WEB_FLOW*

Spring Web Flow helps model a multi-step web journey using states, events, transitions, and subflows. Instead of letting controllers manually decide the next screen, you declare the journey in a flow definition, keep business logic in Java classes, and let Spring MVC connect HTTP requests to the flow execution engine. This structure is especially useful for registration, booking, checkout, approval, or multi-screen data entry workflows.

In the `SPRING_WEB_FLOW` module, the goal is to understand how a Spring Web Flow application is organized: Java code handles business logic and configuration; flow definitions describe states and navigation; views display data and emit events; and supporting resources provide messages, static UI assets, and tests. This lesson focuses on how those pieces sit side by side and collaborate in a Spring MVC application.

After this lesson, you will be able to:

- Distinguish a flow definition from a user's flow execution.
- Organize Java packages, flow folders, views, and resources using a discoverable convention.
- Explain the roles of `FlowDefinitionRegistry`, `FlowExecutor`, and Spring MVC integration components.
- Read and build XML flows with view states, action states, transitions, and end states.
- Connect form binding, validation, scopes, and subflows with Java classes.
- Choose appropriate locations for configuration, templates, messages, and tests.

## 1. Dividing Responsibilities Across Java, Flows, and Views

A Spring Web Flow application typically has three primary responsibility layers:

| Component | Responsibility | Example |
|---|---|---|
| Java code | Holds domain models, business logic, data access, validators, and Spring configuration | `OrderDraft`, `CheckoutService`, `ShippingValidator`, `WebFlowConfig` |
| Flow definition | Describes states, events, transitions, actions, and subflows of the journey | `checkout-flow.xml` |
| View | Displays data, accepts form input, and sends events back to the flow | `cart.jsp`, `shipping.jsp`, `review.jsp` |

Other resources support those three layers. Properties files hold labels and localized messages; CSS, JavaScript, and images form the UI; Spring MVC configuration defines how views are located and requests handled; tests verify each branch of the journey.

Avoid stuffing all business logic into expressions inside XML. A flow definition should read like a process blueprint. When you need to calculate pricing, save an order, check permissions, or call an external system, the flow invokes a clearly scoped Spring bean. This keeps flows readable and allows business logic to be tested independently.

The diagram below illustrates the typical path of a request:

~~~mermaid
flowchart TD
    A[Browser sends request or event] --> B[FlowHandlerMapping]
    B --> C[FlowHandlerAdapter]
    C --> D[FlowExecutor]
    D --> E[FlowDefinitionRegistry]
    E --> F[Flow definition and current state]
    F --> G[Java service or validator]
    F --> H[ViewResolver]
    H --> I[View template]
    I --> A
~~~

`FlowHandlerMapping` matches the URL to a flow. `FlowHandlerAdapter` hands the request to `FlowExecutor`. The executor looks up the definition in the registry, resumes the active execution, runs required actions, and returns the result to a view. Bean names and registration style may differ between Java and XML config, yet these responsibilities remain the foundation of the architecture.

## 2. Reference Directory Structure

For a small checkout application, you can start with the following layout:

~~~text
src/
├── main/
│   ├── java/com/acme/checkout/
│   │   ├── config/
│   │   │   ├── WebMvcConfig.java
│   │   │   └── WebFlowConfig.java
│   │   ├── domain/
│   │   │   ├── OrderDraft.java
│   │   │   └── ShippingAddress.java
│   │   ├── service/
│   │   │   └── CheckoutService.java
│   │   ├── validation/
│   │   │   └── ShippingValidator.java
│   │   └── repository/
│   │       └── OrderRepository.java
│   ├── resources/
│   │   ├── messages.properties
│   │   └── messages_vi.properties
│   └── webapp/WEB-INF/
│       ├── flows/
│       │   └── checkout/
│       │       ├── checkout-flow.xml
│       │       ├── cart.jsp
│       │       ├── shipping.jsp
│       │       ├── review.jsp
│       │       └── complete.jsp
│       └── views/
│           └── error.jsp
└── test/
    └── java/com/acme/checkout/
        ├── service/CheckoutServiceTests.java
        └── flow/CheckoutFlowTests.java
~~~

This is a reference convention, not a mandatory structure imposed by Spring Web Flow. What matters is being able to tell at a glance where business code lives, where journey definitions live, and where journey views live.

Helpful organizational principles:

- Organize Java packages by responsibility or business domain. Services should not depend on JSP; domain objects should not know flow state IDs.
- Group flow definition files and their related views in the same flow folder so a journey is easy to trace.
- Place flow definitions where the app can load them while browsers cannot fetch them directly. For traditional servlet apps, a folder under `WEB-INF` is a common choice.
- Keep static assets and message bundles in separately configured locations. Never put flow XML files inside a public static directory.
- Keep flow tests separate from service unit tests, as the two test suites verify two different layers of behavior.

If the project uses Thymeleaf or another template engine, templates can live in the resource folder expected by your project's view resolver, such as `src/main/resources/templates`. There is no need to force every project onto JSP; what must stay consistent is that view names in flows map to the right templates through the view resolver.

## 3. Flow Definition, Flow Execution, and Runtime Components

Three concepts are frequently confused:

A **Flow definition** is the blueprint of a workflow. It defines which states can appear, which events change states, and which actions must run. Multiple users can execute the same flow definition concurrently.

A **Flow execution** is one specific running instance of that definition. Each user can be in a different state, hold separate data in scopes, and carry a distinct execution key to resume the journey across requests.

A **Flow ID** is the identifier used to look up a flow definition in the registry. A **State ID** is the name of a state inside a definition. These two IDs belong to different levels: the flow ID identifies the journey, while the state ID identifies the current position within that journey.

Runtime components collaborate as follows:

| Component | Role |
|---|---|
| `FlowDefinitionRegistry` | Registers and looks up flow definitions by flow ID |
| `FlowExecutor` | Launches, resumes, and terminates flow executions |
| `FlowHandlerMapping` | Maps Spring MVC requests to the corresponding flow |
| `FlowHandlerAdapter` | Dispatches mapped requests to `FlowExecutor` |
| `ViewResolver` / view factory | Turns view names in flows into renderable templates or view objects |
| `FlowExecutionRepository` | Stores or restores execution state between requests, per repository configuration |

For example, the registry may register a flow ID named `checkout`. When a user opens the URL mapped to that flow, `FlowExecutor` starts an execution and places the user in the initial state. After the view emits the `continue` event, the next request carries execution metadata so the executor restores the right session state and applies the matching transition.

Therefore, avoid creating a separate controller per screen merely to step to the next screen. Controllers remain useful for standard endpoints like lookup pages or APIs, while multi-step journeys belong in a flow when states, data, and branching transitions need centralized management.

## 4. Flow Definitions and Transitions

Flow definitions are typically written in XML. The following example describes a simplified checkout workflow:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="checkoutService.createDraft()"
                  result="flowScope.order"/>
    </on-start>

    <view-state id="cart" view="checkout/cart">
        <transition on="continue" to="shipping"/>
    </view-state>

    <view-state id="shipping" view="checkout/shipping">
        <transition on="back" to="cart"/>
        <transition on="continue" to="review"/>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="saveOrder"/>
    </view-state>

    <action-state id="saveOrder">
        <evaluate expression="checkoutService.confirm(flowScope.order)"/>
        <transition to="complete"/>
    </action-state>

    <end-state id="complete" view="checkout/complete"/>
</flow>
~~~

This example includes common state types:

- **view-state** renders a view and waits for an event from the user. The `view` attribute is a logical name passed to the view creation mechanism.
- **action-state** executes one or more server-side actions. It fits operations like confirming an order or calling a service.
- **end-state** terminates the flow. An end state may point to a result view displaying a completion notice.

**transition** specifies an event and a target state. For instance, event `continue` in `cart` moves the execution to `shipping`. Event `back` in `shipping` takes the user back to `cart`. Event names sent by the view must match the transition's `on` attribute; the target state name must exist in the same flow definition.

**on-start** runs when a flow execution starts. It is the right place to initialize starting data or load needed context. Operations that can fail should live in services with clear error handling, rather than writing long chains of business expressions in XML.

In the example, `checkoutService` is a Spring bean registered by the application. The flow invokes the bean via an expression, while draft creation and order confirmation stay in Java classes. This separation lets you adjust the workflow without stuffing all business logic into controllers.

### How Do Views Emit Events?

A view must send an event whose name matches a transition. With JSP and Spring form tags, a concise example looks like:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="order" method="post">
    <label for="recipient">Recipient</label>
    <form:input path="shippingAddress.recipient" id="recipient"/>

    <label for="street">Address</label>
    <form:input path="shippingAddress.street" id="street"/>

    <button type="submit" name="_eventId_continue">Continue</button>
    <button type="submit" name="_eventId_back">Back</button>
</form:form>
~~~

Under Spring Web Flow's event submission convention, button names like `_eventId_continue` emit the `continue` event. Form fields bind to the object exposed by the flow to the view. The `modelAttribute` name and property paths must match the actual object and data structure. When using Thymeleaf or plain HTML, how the request is constructed may vary, yet the submitted event name must still match a transition.

Do not confuse view names with state IDs. State `shipping` can render view `checkout/shipping`; the two names serve distinct purposes. Keeping them separate lets you change templates without necessarily changing state logic.

## 5. Registering Flows and Spring MVC Integration

A flow definition can only run once discovered by the registry. In Java configuration, a typical setup looks like:

~~~java
package com.acme.checkout.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Bean;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.config.EnableWebFlow;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;

@Configuration
@EnableWebFlow
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .setBasePath("/WEB-INF/flows")
                .addFlowLocationPattern("/**/*-flow.xml")
                .build();
    }
}
~~~

In this example, the registry scans for files ending in `-flow.xml` under the base path. `checkout/checkout-flow.xml` is a matching candidate. How the flow ID is derived depends on location and registration conventions; verify the ID generated by the registry and use that exact ID in URLs, subflow calls, and tests. Do not guess the ID from the filename alone.

The `@EnableWebFlow` annotation and Spring Web Flow's base configuration class provide the integration components required for flow execution. The application still needs Spring MVC configuration and a `ViewResolver` matching the active UI technology. If the project uses XML configuration instead of Java config, the flow registry and flow executor can be declared using the Spring Web Flow XML namespace; choose one consistent configuration style to avoid duplicate bean registrations.

For example, if the view resolver uses prefix `/WEB-INF/flows/` and suffix `.jsp`, view name `checkout/cart` maps to `/WEB-INF/flows/checkout/cart.jsp`. This is only an illustrative setup: actual paths must match your application's prefix, suffix, and view resolver type. When a view fails to render, check both the view name in the flow and the path produced by the resolver.

Flows are usually accessed via URLs managed by `FlowHandlerMapping`. Flow IDs, URL mappings, and registry patterns must stay aligned. If the app also uses controller mappings, check mapping order so requests intended for a flow are not intercepted first by another handler.

### Declaring Dependencies

The application needs the Spring Web Flow library at runtime; flow tests can use the corresponding test-support library:

~~~xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

This example omits versions because versions should be managed centrally via the project's parent POM or dependency management. Before upgrading, verify compatibility among Spring Web Flow, Spring Framework, Spring MVC, Java, the servlet container, and integrated libraries such as Spring Security. Do not pick a Web Flow version in isolation while ignoring the running Spring platform.

## 6. Binding and Validation Inside a View State

A view state can declare which properties are permitted to bind from a form. Example:

~~~xml
<view-state id="shipping" view="checkout/shipping">
    <binder>
        <binding property="shippingAddress.recipient"/>
        <binding property="shippingAddress.street"/>
        <binding property="shippingAddress.postalCode"/>
    </binder>

    <transition on="continue" to="review">
        <evaluate expression="shippingValidator.validate(flowRequestContext, messageContext)"/>
    </transition>
</view-state>
~~~

Properties in `<binder>` must exist on the model object used by the view state. Explicit binding declarations restrict which data is accepted from forms and make form structure easy to audit. Never bind arbitrary properties of a domain object blindly, especially prices, payment statuses, or ownership fields controlled by the server.

`ShippingValidator` is a Spring bean responsible for validating data. It can use `MessageContext` to return errors with appropriate field names and messages to the view. Illustrative example:

~~~java
package com.acme.checkout.validation;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.RequestContext;

import com.acme.checkout.domain.OrderDraft;

@Component("shippingValidator")
public class ShippingValidator {

    public void validate(RequestContext context, MessageContext messages) {
        OrderDraft order = (OrderDraft) context.getFlowScope().get("order");
        String postalCode = order.getShippingAddress().getPostalCode();

        if (postalCode == null || postalCode.trim().isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("shippingAddress.postalCode")
                    .defaultText("Please enter a postal code.")
                    .build());
        }
    }
}
~~~

This is a simple example showing how to read data from `flowScope` and add an error to `MessageContext`. In a real application, handle cases where `order` or `shippingAddress` is uninitialized, normalize inputs before checking, and align error source names with form fields. Also test that on error, the user stays on the right screen and sees the message; only when data is valid does the transition proceed to `review`.

Distinguish three verification layers:

1. Binding controls how request data is populated into the model.
2. Validation checks whether data satisfies business format and input rules.
3. Services verify conditions requiring authoritative data or system access, such as inventory, current pricing, and action authorization.

Do not rely on UI validation as the sole safeguard. Services must still re-verify critical conditions before persisting data.

## 7. Managing Scopes and Structuring Subflows

Spring Web Flow provides multiple scopes to retain data for the appropriate duration. Choosing too broad a scope keeps data alive longer than necessary; choosing too narrow a scope loses data when users change states.

| Scope | Typical lifetime | Suitable data |
|---|---|---|
| `requestScope` | Within the current request | Temporary values used only while processing one request |
| `flashScope` | Across the next request, often for passing notices | Success or error notice after a transition |
| `viewScope` | While the current view state remains active | Auxiliary data dedicated to a single screen |
| `flowScope` | Throughout one flow execution | Drafts or multi-step journey data |
| `conversationScope` | Across the root conversation and related subflows | Data shared between parent flows and child flows |

The checkout example keeps `OrderDraft` in `flowScope` because the data must survive from the cart screen to the confirmation screen. A brief post-save notice can go into `flashScope`. Avoid putting large payloads, secrets, or easily reloadable data into scopes purely for convenience.

### When to Extract a Subflow?

Subflows are useful when part of a process is reusable or has its own lifecycle. For instance, checkout can invoke a shipping-address subflow, while an account registration flow reuses the same address-selection step. The parent flow passes inputs to the subflow and receives an event plus outputs when the subflow ends.

In the parent flow:

~~~xml
<subflow-state id="collectAddress" subflow="address">
    <input name="customer" value="flowScope.customer"/>
    <transition on="completed" to="review"/>
</subflow-state>
~~~

In the address flow, an end state can expose output data:

~~~xml
<end-state id="completed">
    <output name="address" value="flowScope.address"/>
</end-state>
~~~

The subflow name must match a registered flow ID. Inputs and outputs form the contract between parent and child flows: pass only the data the child actually needs, choose clear names, and define distinct completion or cancellation events. If a subflow can finish in multiple ways, the parent flow should declare separate transitions per event so behavior stays readable.

Do not split out a subflow merely to break a long XML file into smaller files. Only extract one when that segment has independent meaning, is reusable, or needs isolated testing. If splitting makes data flow and event tracking harder, keeping the states in the parent flow may be simpler.

## 8. Views, Messages, and Static Resources

Views are the presentation layer. A view receives the model provided by the flow, displays data, and emits events. Views should not decide the next state directly or call repositories to mutate business state.

View names inside flows are logical names. The view resolver or view factory determines whether that name points to a JSP, Thymeleaf template, or another view type. Therefore, when a view is not found, check in order:

1. Does the view state's `view` attribute match the logical name?
2. Is the view resolver registered in Spring MVC and wired to the flow?
3. Do prefix, suffix, and template location match the directory structure?
4. Is the template packaged inside the deployed artifact?

UI labels and validation messages should live in resource bundles, such as `messages.properties` and `messages_vi.properties`. Using message codes instead of hardcoding every sentence in JSP or flow XML makes localization and copy updates much easier.

CSS, JavaScript, and images should be served via Spring MVC or servlet container static resource mechanisms. They typically live in `src/main/resources/static`, `src/main/webapp/resources`, or an equivalent configured location. Flow XML files and internal views should reside outside direct browser access, such as under `WEB-INF` in servlet apps.

## 9. Testing Flows and Testing Java Code

A `CheckoutService` unit test should verify business rules such as calculating totals, checking inventory, and persisting orders. A flow test should verify the journey: initial state, valid events, transitions, validation, subflows, and end states.

Spring Web Flow supplies helper classes for testing XML flows. The following test skeleton illustrates loading a flow definition and asserting the initial state:

~~~java
import org.junit.Test;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;
import org.springframework.webflow.test.execution.FlowDefinitionResource;
import org.springframework.webflow.test.execution.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;

public class CheckoutFlowTests extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createResource(
                "file:src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml");
    }

    @Test
    public void startsAtCart() {
        MockExternalContext context = new MockExternalContext();
        startFlow(context);
        assertCurrentStateEquals("cart");
    }
}
~~~

The resource path in the test must match where the project stores flow definitions. Depending on test library versions and setup, a project may use different assertion helpers or test APIs; check the APIs for your active version. When expanding the test, fire the `continue` event to verify the `shipping` state, submit invalid data to verify validation, and test cancellation and completion branches.

A useful test suite should cover at minimum:

- Flow starts in the expected initial state and initializes starting data properly.
- Every valid event navigates to the expected target state.
- Undeclared events do not move the execution to an unintended state.
- Binding and validation handle missing, malformed, and valid inputs.
- Subflows receive proper inputs, emit proper completion events, and return expected outputs.
- Service errors are handled per application policy without leaving users stuck in an unrecoverable state.
- Expired flows or missing executions lead to a clean recovery experience.

## 10. Common Organizational Mistakes

| Symptom | Common cause | Where to check |
|---|---|---|
| Flow not found | Registry pattern or base path does not match XML location | Check pattern, packaged path, and flow ID |
| URL opens wrong controller | Another handler mapping claims the request first | Check mapping rules and Spring MVC handler order |
| View not found | View name does not match view resolver | Compare view ID, prefix, suffix, and template |
| Form does not transition | Submitted event name differs from transition name | Check submit button name and `on` attribute |
| Data lost between steps | Data placed in a scope with too short a lifetime | Pick scope matching the required lifetime |
| Bean not invoked | Service or validator not registered in application context | Check component scan and bean name in expression |
| Flow runs but fails to save | Service error, transaction issue, or invalid input | Check logs, transaction boundaries, and error handling |
| Subflow fails to open | Subflow ID missing from registry or missing required input | Check flow ID, input mapping, and output contract |

Another design mistake is scattering navigation logic across controllers, views, and services simultaneously. When no single place describes the workflow, adding a step or error branch easily breaks consistency across screens. Let the flow own the sequence of states and events; let services own business rules; let views own presentation.

## 11. Workflow for Creating a New Flow

When adding a new journey, follow this order:

1. Outline the user steps and identify the initial state, end states, back branches, cancellation, and error paths.
2. Identify data that must persist across steps; pick appropriate scopes and create Java domain objects.
3. Build services for business logic and validators for input rules; register them in the Spring context.
4. Write the flow XML, declaring states, events, transitions, actions, and any subflows needed.
5. Create the corresponding views, bind the right properties, and emit events matching transitions.
6. Verify the registry finds the flow, URLs map properly, and the view resolver locates templates.
7. Write flow tests for the happy path, validation errors, back navigation, cancellation, and service errors.
8. Run the application end-to-end across the journey to verify real HTTP requests, sessions, security, and recovery on expired executions.

## Conclusion

A Spring Web Flow application stays maintainable when each layer has clear boundaries: Java holds models and business logic; flow definitions describe states, events, and transitions; views present data and emit events; and resources provide templates, messages, and static assets. The registry and executor bind those definitions to individual flow executions, while Spring MVC handles request routing and view rendering.

When code is organized around these responsibilities, teams can read the entire journey in the flow definition, test business rules independently in Java, and verify navigation branches with flow tests. That provides a solid foundation for scaling multi-step workflows while keeping data, errors, and user experience under control.
