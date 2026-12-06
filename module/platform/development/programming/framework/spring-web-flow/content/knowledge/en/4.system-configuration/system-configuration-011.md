# Configuring Web Flow in a Spring Boot Application

In the **System Configuration** chapter, this lesson explains how to integrate Spring Web Flow into a Spring Boot application to orchestrate multi-step web journeys. The goal of the **SPRING_WEB_FLOW** module is to model flows using states, events, transitions, and subflows—combining form binding, validation, scopes, sessions, and Spring MVC so flows are testable and recoverable on error.

## 1. When Should You Use Spring Web Flow?

Spring MVC handles independent requests such as viewing a list, opening details, or saving a single form very well. When a business process involves multiple interrelated steps—such as account registration, booking, submitting an application, or checkout—controllers often start holding intermediate state, deciding next steps, and handling Back navigation. When those decisions are scattered across many controllers, controlling step ordering and testing the journey becomes harder.

Spring Web Flow (SWF) represents that journey as a **flow definition**. A flow has states, receives events from the user, follows transitions, and can invoke subflows. SWF manages the lifecycle of a flow execution and provides scopes to hold temporary data for the right duration.

For example, a registration process has steps for entering personal details, entering contact details, reviewing, and confirming. Users can go back to an earlier step, edit data, or encounter validation errors while staying on the right current step.

Choose SWF when step sequencing is an explicit part of the business domain and context must survive across requests. For simple CRUD or a standalone form, a Spring MVC controller is usually simpler.

## 2. Components When Integrating with Spring Boot

A request enters the application through `DispatcherServlet`. `FlowHandlerMapping` identifies which flow a URL belongs to; `FlowHandlerAdapter` passes the request to `FlowExecutor`. The executor looks up the definition in `FlowDefinitionRegistry`, resumes or starts a flow execution, and returns a view or completion result. Views are resolved by Spring MVC via the `ViewResolver` suited to your UI technology.

| Component | Role |
|---|---|
| `FlowDefinitionRegistry` | Registers and looks up flow definitions by flow ID. |
| `FlowExecutor` | Launches, resumes, and terminates a flow execution. |
| `FlowHandlerMapping` | Maps URLs to their corresponding flows. |
| `FlowHandlerAdapter` | Forwards Spring MVC requests/responses to SWF for processing. |
| `FlowBuilderServices` | Supplies services to the flow builder, such as view creation and validation. |
| `FlowExecutionRepository` | Stores flow execution state and snapshots so subsequent requests can resume. |

High-level processing flow:

```text
Browser
  -> DispatcherServlet
  -> FlowHandlerMapping
  -> FlowHandlerAdapter
  -> FlowExecutor
  -> FlowDefinitionRegistry
  -> state / transition / subflow
  -> ViewResolver and view
```

Flow IDs are typically derived from file locations inside the registry. For instance, `flows/registration/registration-flow.xml` is typically registered with ID `registration`, so the starting URL can be `/registration`. Always confirm the actual ID via the registry rather than guessing from URL names.

## 3. Declaring Dependencies and Organizing Resources

Spring Boot provides Spring MVC via `spring-boot-starter-web`. Add the Spring Web Flow library directly to your application; if using Bean Validation, add the validation starter as well.

Maven example (with the SWF version extracted to a property for easier management):

```xml
<properties>
    <spring-webflow.version><!-- version compatible with your project's Spring stack --></spring-webflow.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.webflow</groupId>
        <artifactId>spring-webflow</artifactId>
        <version>${spring-webflow.version}</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>
```

Do not pick an SWF version merely because Maven can download the artifact. Verify SWF compatibility against the Spring Framework, Spring MVC, Java, and Servlet API versions managed by your Spring Boot version. Let Boot manage Spring dependencies via its BOM/parent; avoid manually upgrading Spring Framework alone to work around a compatibility conflict.

You can organize resources like this:

```text
src/main/java/com/example/config/WebFlowConfiguration.java
src/main/resources/flows/
  registration/
    registration-flow.xml
  address/
    address-flow.xml
src/main/resources/templates/
  registration/
    personal.html
    contact.html
    review.html
```

View paths and names in the flow must match your application's `ViewResolver` conventions. With Thymeleaf, views such as `registration/personal` usually resolve to `templates/registration/personal.html` under the starter's default resolver settings.

## 4. Registering Flows and Connecting to Spring MVC

Create a configuration class extending `AbstractFlowConfiguration`. The registry scans files ending in `-flow.xml` under `classpath:/flows`. The executor uses this registry. Two MVC beans wire URLs to the executor.

```java
package com.example.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.execution.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class WebFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .setBasePath("classpath:/flows")
                .addFlowLocationPattern("**/*-flow.xml")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setOrder(-1);
        mapping.setFlowRegistry(flowRegistry());
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter() {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        adapter.setSaveOutputToFlashScopeOnRedirect(true);
        return adapter;
    }
}
```

`setBasePath` specifies the root folder for locating flow definitions; `addFlowLocationPattern` selects which files to register. Using `classpath:/flows` fits resources packaged inside a Boot application. If you store flows elsewhere, adjust the base path and pattern to match your actual structure.

`FlowHandlerMapping` is assigned order `-1` in the example so flow URLs are checked before standard Spring MVC request mappings. If your application has overlapping URLs, review ordering and URL conventions so each request reaches only its intended handler.

Do not add `@EnableWebMvc` solely to enable SWF in a Spring Boot application. That annotation hands full MVC configuration back to your app and disables parts of Boot's MVC auto-configuration. Use it only when you deliberately want to configure all of MVC manually.

### 4.1. Configuring a View Factory When Needed

States usually return logical view names such as `registration/personal`. SWF must know how to turn that name into a Spring MVC view. If default views fail to resolve properly, configure `MvcViewFactoryCreator` with your application's `ViewResolver`s and pass it to `FlowBuilderServices`.

```java
import java.util.List;
import org.springframework.web.servlet.ViewResolver;
import org.springframework.webflow.config.FlowBuilderServices;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;

@Bean
public MvcViewFactoryCreator mvcViewFactoryCreator(List<ViewResolver> viewResolvers) {
    MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
    creator.setViewResolvers(viewResolvers);
    creator.setUseSpringBeanBinding(true);
    return creator;
}

@Bean
public FlowBuilderServices flowBuilderServices(
        MvcViewFactoryCreator mvcViewFactoryCreator) {
    return getFlowBuilderServicesBuilder()
            .setViewFactoryCreator(mvcViewFactoryCreator)
            .build();
}
```

This is optional configuration when you need explicit integration with your application's resolvers; register only one unified view factory setup. Whether using JSP, Thymeleaf, or another view technology, ensure the matching resolver is configured and flow view names match that resolver.

## 5. Defining a Multi-Step Flow

Create `src/main/resources/flows/registration/registration-flow.xml`. The example below models entering data, reviewing, and confirming. `RegistrationForm` is a JavaBean with getters and setters for the bound properties.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="registration" class="com.example.registration.RegistrationForm"/>

    <view-state id="personal" view="registration/personal" model="registration">
        <transition on="continue" to="contact">
            <evaluate expression="registrationValidator.validate(registration, messageContext)"/>
        </transition>
    </view-state>

    <view-state id="contact" view="registration/contact" model="registration">
        <transition on="back" to="personal"/>
        <transition on="continue" to="review">
            <evaluate expression="registrationValidator.validate(registration, messageContext)"/>
        </transition>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="contact"/>
        <transition on="confirm" to="completed">
            <evaluate expression="registrationService.submit(registration)"/>
        </transition>
    </view-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/registration/done"/>
</flow>
```

A `view-state` displays a screen and waits for an event. A `transition` specifies which event leads to which state. An `end-state` terminates the flow. `evaluate` expressions reference Spring beans by bean name, so `registrationValidator` and `registrationService` must be registered in the application context.

In this example, data persistence occurs only when the user confirms. The service should execute writes inside a proper transaction and handle duplicate confirmations safely. Never put non-idempotent operations like charging a payment or creating an order in a view's `on-entry`, since the state can be re-entered when the user goes back or when the flow is restored.

### 5.1. Firing Events from Forms

The view submits forms to the flow execution URL supplied by SWF in the model. Submit buttons use names shaped `_eventId_<event-name>` so SWF matches the transition.

Thymeleaf example:

```html
<form th:action="${flowExecutionUrl}" method="post" th:object="${registration}">
    <label for="fullName">Full Name</label>
    <input id="fullName" type="text" th:field="*{fullName}">

    <button type="submit" name="_eventId_continue">Continue</button>
</form>
```

When the user clicks the button, the request sends event `continue`; SWF binds the form fields to the state's model and matches the transition. For a Back button, use `name="_eventId_back"`. Never assemble flow execution keys with hardcoded strings; always use the `flowExecutionUrl` provided by the current execution.

## 6. Form Binding and Validation

Declaring `model` on a `view-state` identifies the object receiving form data. Submitted fields must match property names on that object, and you should bind only properties the user is allowed to edit. Never expose sensitive fields or server-controlled attributes to form binding.

You can validate data in a validator and attach messages to `MessageContext`. Example:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Component;

@Component("registrationValidator")
public class RegistrationValidator {

    public void validate(RegistrationForm form, MessageContext messages) {
        if (form.getFullName() == null || form.getFullName().isBlank()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("fullName")
                    .defaultText("Please enter your full name.")
                    .build());
        }
    }
}
```

In the flow XML, the expression calls the validator before transitioning to the next step. When errors exist, messages attached to fields or the form are returned to the view so the user can fix them. In projects using Bean Validation, you can annotate the form object with `@NotBlank`, `@Email`, `@Size`, and integrate a validator compatible with your SWF version.

UI-level validation provides fast feedback; services must still enforce business invariants and authorization checks before persisting data. Never treat data merely because it passed an earlier flow step as trustworthy.

## 7. Choosing Scopes and Managing Sessions

Pick a scope based on how long the data must live:

| Scope | Lifetime and Usage |
|---|---|
| `requestScope` | Lives only for a single request; used for temporary processing data. |
| `flashScope` | Used to carry data across a single redirect. |
| `viewScope` | Tied to one `view-state`; suitable for data specific to the current screen. |
| `flowScope` | Lives for the duration of a flow execution; suitable for form objects and intermediate journey data. |
| `conversationScope` | Shared between parent flow and subflows in the same conversation; use only when sharing is genuinely needed. |

For example, `registration` in the flow above is declared via `<var>` and lives in flow scope. An object needed solely on the confirmation screen can live in view scope. Data needed across a redirect can go in flash scope.

Flow executions are typically stored via a repository backed by the HTTP session. Therefore, verify cookie/session timeout configuration, behavior upon session expiration, and session persistence across multi-instance deployments. In a cluster, sessions must be shared or routed stickily, and stored objects must be serializable if the session mechanism requires it. Avoid placing persistence-managed entities, streams, request objects, or large payloads in long-lived scopes.

SWF has its own flow scopes; do not confuse `flowScope` or `conversationScope` with the HTTP session. When external session access is needed, go through `ExternalContext` APIs or your application's session service while keeping stored data minimal and bounded in lifetime.

## 8. Splitting Processes into Subflows

When multiple journeys share a group of steps, extract them into a subflow. For example, the registration flow invokes the `address` subflow to collect an address:

```xml
<subflow-state id="addressStep" subflow="address">
    <input name="customerId" value="flowScope.customerId"/>
    <transition on="addressCompleted" to="review"/>
</subflow-state>
```

A subflow can return data upon completion:

```xml
<end-state id="addressCompleted">
    <output name="address" value="flowScope.address"/>
</end-state>
```

Inputs clarify what the parent flow passes into the subflow; outputs clarify what the subflow returns. Keep input/output contracts small and stable so subflows can be tested independently. Use `conversationScope` only when data genuinely needs direct sharing across parent and child.

## 9. Error Handling and Flow Recovery

Categorize errors by where they can be handled:

- **Input validation errors:** add messages to `MessageContext`, keep the user on the current view, and display errors near the corresponding fields.
- **Recoverable business errors:** transition to an explanatory state or let the user revise data according to business rules.
- **System errors:** log with a correlation ID, display a safe error page, and never leak stack traces or sensitive data.
- **Expired session or invalid flow execution:** guide the user to restart the flow and restore data from durable storage if business rules permit.

You can declare global transitions for well-understood exceptions with common handling:

```xml
<global-transitions>
    <transition on-exception="java.lang.IllegalArgumentException" to="invalidRequest"/>
</global-transitions>

<view-state id="invalidRequest" view="errors/invalid-request">
    <transition on="restart" to="personal"/>
</view-state>
```

Map only well-understood exceptions to appropriate states. Never catch every `Exception` and keep running a flow whose data may be in an inconsistent state. For unrecoverable errors, end the flow and require starting a new execution.

Flow continuation requests typically carry a flow execution key. Use the URL generated by SWF to resume the right execution; never store keys in user-shared storage. Test Back-button usage, refreshes, duplicate form submissions, and opening the same flow in multiple tabs, as they can produce distinct requests or executions. Never assume returning to an earlier state automatically undoes side effects already written to the database.

## 10. Security When Using Flows

- Preserve Spring Security's CSRF protection. Flow POST forms must submit the CSRF token according to your template engine integration.
- Enforce authorization on flow URLs and re-check permissions in services for every sensitive action. A flow execution key never replaces authentication or authorization.
- Bind only user-editable fields; never bind `role`, `ownerId`, computed prices, or approval statuses directly from requests.
- Never put secrets in URLs, event names, or error messages. Never dump entire forms or sessions into logs.
- When confirming data creation or payment operations, enforce transactions, authorization checks, and idempotency at the service/domain layer.

## 11. Testing Configuration and Journeys

Test across multiple layers to catch configuration defects early:

1. **Application context startup:** confirm registry, executor, handler mapping, and handler adapter beans initialize without bean or dependency conflicts.
2. **Registry verification:** verify expected flow IDs exist and all flow XML files parse cleanly.
3. **Flow execution testing:** send valid events, invalid events, Back, Forward, completion, and subflow calls; assert current states and outputs.
4. **Validation testing:** invalid inputs must produce messages and block progression past validated steps; valid inputs must advance.
5. **MVC testing with MockMvc or equivalent integration tests:** `GET` the flow URL, submit forms against the execution URL, and verify views, redirects, and session handling across requests.
6. **Recovery testing:** test expired sessions, refreshes, duplicate event submissions, multi-tab usage, and service exceptions to verify behavior matches business requirements.

Spring Web Flow includes test support for definition-level flow execution. Combine that test support with MockMvc to cover both state logic and HTTP routing. Validators and services should still have standalone unit tests covering business rules without booting a flow.

## 12. Common Issues

| Symptom | Causes to Check |
|---|---|
| Flow URL returns 404 | Flow not scanned by registry; wrong base path, pattern, flow ID, or URL. |
| Request handled by a regular controller | `FlowHandlerMapping` order or URL mapping conflicts with controller. |
| View not found | View name in state does not match template or `ViewResolver`; `FlowBuilderServices` does not use intended resolver. |
| Submit does not transition state | `_eventId_...` name does not match transition event; form action omits `flowExecutionUrl`; validation has errors. |
| Data disappears between steps | Object stored in the wrong scope, execution key not resubmitted, or session expired. |
| Class/dependency errors at startup | SWF version incompatible with Spring Framework, Java, or Servlet API. |
| Confirmation executes twice | Duplicate submit or browser refresh; business operation lacks idempotency at the service/domain layer. |

## 13. Configuration Checklist

- [ ] `spring-webflow` version is compatible with your Spring Boot and Spring Framework versions.
- [ ] Flow XML files reside under `basePath` and match the registry's location pattern.
- [ ] Registry resolves every required flow ID.
- [ ] `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter` are registered in the application context.
- [ ] Handler mapping order does not conflict with controllers.
- [ ] View names, templates, and `ViewResolver` align consistently.
- [ ] Forms use `flowExecutionUrl`; event names match transitions.
- [ ] Binding allows only valid properties; validation runs in both flow and service layers.
- [ ] Data sits in appropriate scopes; session timeout and multi-instance deployment are accounted for.
- [ ] Side effects are transactional and safe against duplicate requests.
- [ ] CSRF, authentication, and authorization remain enforced.
- [ ] Happy paths, validation failures, Back navigation, subflows, expired sessions, and service errors are tested.

## 14. Conclusion

Configuring Spring Web Flow in Spring Boot centers on three tasks: registering flow definitions, creating the executor, and connecting the executor to Spring MVC via handler mapping and adapter. Once those beans are wired, flow XML describes states, events, transitions, and subflows; views submit events via execution URLs; and scopes preserve data for the right lifetime. Validation, session management, security, and testing should be designed alongside the flow so multi-step journeys continue reliably across requests.
