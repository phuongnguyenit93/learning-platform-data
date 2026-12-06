# Configuring Validators and Required Listeners in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), a flow needs two supporting component groups to run reliably in a real application:

- **Validators** check the model after form data is bound and before the flow advances along a transition.
- **Flow execution listeners** observe or participate in milestones across a flow execution's lifecycle, such as authorization checks, persistence context management, `FacesContext` initialization, or audit logging.

These two groups are configured in two different places. Validators attach to **flow-builder-services**, which the flow registry uses when building flow definitions. Listeners attach to **flow-executor**, which creates or restores flow executions. Understanding this boundary prevents the classic mistake of declaring a bean that Web Flow never invokes.

This lesson in the **System Configuration** chapter guides you through configuring Bean Validation and convention-based Web Flow validators, registering listeners in XML and Java, choosing listeners based on application needs, and testing the integration. The examples use Spring Web Flow 2.5.x; the corresponding configuration APIs also exist in the 3.0.x line. Keep your Spring Framework, Web Flow, Bean Validation provider, and integration libraries aligned in compatible versions.

## 1. Distinguishing Validators, flow-builder-services, and Flow Execution Listeners

A flow typically runs through receiving a request, binding data to a model, validating data, processing an event, transitioning states, and rendering a view. Validators and listeners intervene at different points.

| Component | Where Is It Configured? | Responsibility | Examples |
| --- | --- | --- | --- |
| `FlowBuilderServices` | `flow-builder-services` | Provides services used when building flow definitions | Validator, conversion service, expression parser, view factory creator |
| `Validator` | `validator` attribute of `flow-builder-services` or validator bean convention | Validates the model after binding | `LocalValidatorFactoryBean`, `BookingValidator` |
| `FlowExecutionListener` | `flow-execution-listeners` inside `flow-executor` | Observes or participates in the flow execution lifecycle | Security, JPA, Hibernate, Faces, audit |
| `FlowRegistry` | `flow-registry` | Registers and builds flow definitions | Maps XML files to flow IDs |
| `FlowExecutor` | `flow-executor` | Launches, resumes, and terminates flow executions | Uses the registry together with registered listeners |

You can picture the relationship as follows:

```mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["flow-builder-services"]
    B --> C["Validator / ConversionService / ExpressionParser / ViewFactoryCreator"]
    C --> D["flow-registry"]
    D --> E["Flow definitions"]
    A --> F["flow-executor"]
    F --> G["FlowExecutionListeners"]
    D --> H["FlowExecutorBuilder / FlowExecutor"]
    G --> H
    E --> H
    H --> I["Flow execution: request, event, state, transition"]
    I --> J["Bind model"]
    J --> K["Validator checks model"]
    K --> L["Listeners observe lifecycle / security / persistence"]
```

`flow-builder-services` is **build-time** configuration for flow definitions. `flow-execution-listeners` is **runtime** configuration for flow executions. A validator bean does not automatically become a listener, and a listener does not replace model validation.

## 2. Configuring flow-builder-services for the Flow Registry

When `flow-builder-services` is omitted, Web Flow uses default implementations. When you want a custom validator, conversion service, or view factory, create builder services and attach them to the registry.

Minimal XML example:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location
            path="/WEB-INF/flows/booking/booking.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services id="flowBuilderServices" />
```

In this example, the registry uses the service bundle with ID `flowBuilderServices` to build flows. If you omit the `flow-builder-services` attribute, the registry falls back to the framework's defaults.

Services configurable on `flow-builder-services` include:

- `validator`: Spring validator used to validate models after binding.
- `validation-hint-resolver`: translates validation hints in flows into validation groups.
- `conversion-service`: converts values between data types.
- `expression-parser`: parses EL expressions inside flows.
- `view-factory-creator`: creates view factories suited to the rendering technology.

Only configure the components your application actually needs to customize. For standard JSP/Spring MVC applications, the default view factory may already suffice; for JSF, use the corresponding Spring Faces setup rather than swapping in MVC view factory examples.

## 3. Registering Bean Validation with LocalValidatorFactoryBean

Spring Web Flow supports Bean Validation (JSR-303/JSR-380 depending on your provider version) through Spring Framework's validator abstraction. The common approach is to declare `LocalValidatorFactoryBean` and reference it via the `validator` attribute.

XML configuration:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location
            path="/WEB-INF/flows/booking/booking.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="flowValidator" />

<bean id="flowValidator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />
```

Once configured, this validator is applied to `view-state` models after Web Flow performs data binding. Models can use annotations:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

public class BookingForm {

    @NotBlank
    private String guestName;

    @NotBlank
    @Email
    private String email;

    @Positive
    private Integer guestCount;

    // Getters and setters
}
```

The snippet above illustrates the Jakarta Validation namespace. With Spring Web Flow 2.5.x / Spring Framework 5 and older providers, constraint annotations typically reside in `javax.validation.constraints`. With Spring Web Flow 3.0.x / Spring Framework 6, use the corresponding Jakarta API. Never mix both namespaces in the same application.

For annotations to execute, the application must have a compatible Bean Validation API and implementation provider on the classpath. If the provider is missing or incompatible, the validator may fail to initialize when the application context starts.

## 4. Validation Groups per Flow Step

A multi-step form rarely needs to validate every field on every screen. For example:

- The guest details step validates name and email.
- The address step validates city and postal code.
- The confirmation step validates all prerequisites before creating the booking.

Bean Validation groups let you select which constraint set applies to each `view-state` or transition.

Declaring groups in Java:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public class BookingForm {

    // BeanValidationHintResolver can resolve groups nested inside the model.
    public interface GuestDetailsChecks {
    }

    public interface AddressChecks {
    }

    @NotBlank(groups = GuestDetailsChecks.class)
    private String guestName;

    @Email(groups = GuestDetailsChecks.class)
    private String email;

    @NotBlank(groups = AddressChecks.class)
    private String city;

    @NotBlank(groups = AddressChecks.class)
    private String postalCode;

    // Getters and setters
}
```

Configuring hints in the flow:

```xml
<view-state id="enterGuestDetails"
            model="booking"
            validation-hints="'GuestDetailsChecks'">
    <transition on="continue" to="enterAddress" />
</view-state>

<view-state id="enterAddress"
            model="booking"
            validation-hints="'AddressChecks'">
    <transition on="continue" to="reviewBooking" />
</view-state>
```

`validation-hints` is an expression. In the snippet, the group name string is quoted inside the expression. By default, `BeanValidationHintResolver` attempts to resolve the group name to the matching validation class; you can supply the fully qualified class name if needed. When a project has its own group naming conventions, you can plug in a custom `ValidationHintResolver` implementation via `flow-builder-services`.

Do not use validation groups as an authorization mechanism. Groups only choose which constraints run; permissions to modify or confirm data must still be enforced at the security/service layer.

## 5. Convention-Based Validators on the Model

Beyond Bean Validation, Web Flow can automatically invoke validation methods named by convention after the `view-state` ID.

If a `view-state` has ID `enterBookingDetails`, the model can declare:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public class BookingForm {

    private String guestName;
    private String email;

    public void validateEnterBookingDetails(
            ValidationContext context) {

        if (guestName == null || guestName.trim().isEmpty()) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("guestName")
                            .defaultText("Please enter the guest name.")
                            .build());
        }

        if (email == null || !email.contains("@")) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("email")
                            .defaultText("Please enter a valid email.")
                            .build());
        }
    }

    // Getters and setters
}
```

Flow:

```xml
<var name="booking"
     class="com.example.booking.BookingForm" />

<view-state id="enterBookingDetails"
            view="booking/details"
            model="booking">
    <transition on="continue" to="reviewBooking" />
</view-state>
```

Web Flow automatically finds and invokes `validateEnterBookingDetails(ValidationContext)` during the `view-state` postback lifecycle when validation is enabled. This convention works well for simple rules tightly coupled to one model and one screen.

If the model is edited across several view-states, you can declare a separate method per state. However, avoid making the model depend on repositories or complex services solely to perform validation.

## 6. Extracting Validators into Model-Convention Spring Beans

When validation needs access to services or reuse across multiple flows, place the logic in a dedicated validator bean. Web Flow looks up a bean named by the convention **model name + Validator**.

For example, if the model in the flow is `booking`, name the bean `bookingValidator`:

```java
import org.springframework.stereotype.Component;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

@Component("bookingValidator")
public class BookingValidator {

    private final BookingPolicyService bookingPolicyService;

    public BookingValidator(BookingPolicyService bookingPolicyService) {
        this.bookingPolicyService = bookingPolicyService;
    }

    public void validateEnterBookingDetails(
            BookingForm booking,
            ValidationContext context) {

        if (!bookingPolicyService.isGuestCountAllowed(
                booking.getGuestCount())) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("guestCount")
                            .defaultText("Guest count exceeds room capacity.")
                            .build());
        }
    }

    public void validate(BookingForm booking,
                         ValidationContext context) {
        // Common rules for every view-state using the booking model.
    }
}
```

Resolution rules:

- Model expression `booking` maps to bean `bookingValidator`.
- State ID `enterBookingDetails` maps to method `validateEnterBookingDetails`.
- The state-specific method runs before the default `validate` method if both are declared.
- The default method runs whenever that model is validated, unless the transition disables validation.
- The validator must be a Spring bean so Web Flow can resolve it by convention.

Do not confuse this convention with the `validator` attribute on `flow-builder-services`. The `bookingValidator` bean is discovered by model and method name; the `flowValidator` bean in `flow-builder-services` is a general Spring Validator applied to models after binding. Both mechanisms can run together, so avoid duplicating the same rule in both places.

The two validator contracts also differ:

| Mechanism | Type / API | Typical Signature |
| --- | --- | --- |
| `flow-builder-services validator` | Spring Framework's `org.springframework.validation.Validator` | `validate(Object target, Errors errors)` |
| Convention-based validation | Method on model or `${model}Validator` bean | `validate${state}(Model, ValidationContext)` |

`ValidationContext` belongs to Spring Binding and exposes `MessageContext`, the current event, and the user principal. `Errors` belongs to Spring Framework and is used by existing Spring Validators. Do not pass one context in place of the other; to reuse an existing validator, rely on the `Errors` signature supported by Web Flow or write a suitable adapter.

## 7. ValidationContext and MessageContext

Convention-based validation methods receive a `ValidationContext`, which provides information about the current validation pass:

- `getMessageContext()` to record errors or informational messages.
- `getUserEvent()` to inspect which event triggered validation.
- `getUserPrincipal()` to inspect the current user identity.
- `getUserValue(property)` to read the user-submitted value for a bound property.

Example recording a field-bound error:

```java
context.getMessageContext().addMessage(
        new MessageBuilder()
                .error()
                .source("email")
                .defaultText("Invalid email address.")
                .build());
```

An error tied to `source("email")` lets the view render the message next to the email field. You can add a global message by omitting `source`.

Use `getUserPrincipal()` to obtain the identity, then call an authorization service to verify real permissions. A principal alone does not prove ownership of a booking, and browser-submitted data can never substitute for backend authorization checks.

## 8. Controlling When Binding and Validation Run

Binding, validation, and transitions are related yet separate steps.

Example:

```xml
<view-state id="editBooking"
            view="booking/edit"
            model="booking">
    <binder>
        <binding property="guestName" required="true" />
        <binding property="email" required="true" />
        <binding property="guestCount" />
    </binder>

    <transition on="continue"
                to="reviewBooking"
                bind="true"
                validate="true" />

    <transition on="back"
                to="previousStep"
                validate="false" />

    <transition on="cancel"
                to="bookingCancelled"
                bind="false" />
</view-state>
```

| Configuration | Binding | Model Validation | Use Case |
| --- | --- | --- | --- |
| Default | Yes | Yes | Normal form submission |
| `validate="false"` | Yes | Skipped | Going back while the form is still incomplete |
| `bind="false"` | Skipped | Skipped | Cancelling the form or leaving the screen |
| `bind="true" validate="true"` | Yes | Yes | Making the transition contract explicit |

Conversion errors and required-binding errors are caught during the binding step. Business validators run after binding in the `view-state` lifecycle when validation is enabled. Do not expect a validator to process a value that failed to bind into its Java type.

Never disable validation on a confirmation event just to let users move forward. If you support a branch such as saving a draft with incomplete data, explicitly define the minimum invariants that the draft-saving service must enforce.

## 9. Registering Listeners in flow-executor

`FlowExecutionListener` is the interface for components that observe or react to a flow execution's lifecycle. Listeners are registered inside `flow-executor`, not inside `flow-builder-services`.

XML example:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener" />
        <webflow:listener ref="bookingAuditListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener" />
```

A flow executor can accept multiple listeners. The framework attaches them to flow executions whenever an execution is created or restored from the repository. Register listeners when configuring the executor rather than trying to attach them dynamically mid-flow.

You can restrict a listener to specific flow IDs:

```xml
<webflow:flow-execution-listeners>
    <webflow:listener ref="securityFlowExecutionListener"
                      criteria="booking,checkout" />
    <webflow:listener ref="bookingAuditListener"
                      criteria="booking" />
</webflow:flow-execution-listeners>
```

This filtering is helpful when a listener applies only to flows with specific security or business concerns. The `criteria` value is a comma-separated list of flow IDs.

## 10. Key Callbacks of FlowExecutionListener

A listener can observe numerous lifecycle milestones:

| Callback | Timing | Suitable Work |
| --- | --- | --- |
| `sessionCreating` | Before creating a flow session | Veto launch if flow-level preconditions fail |
| `sessionStarting` | Session created, before starting | Prepare flow inputs/attributes |
| `sessionStarted` | After the start state has been entered | Record that the flow started |
| `requestSubmitted` | Client submits a request to continue the flow | Track request submissions |
| `eventSignaled` | Event signaled, before transition runs | Audit navigation events |
| `transitionExecuting` | Transition matched, before executing | Track upcoming transition |
| `stateEntering` | Before entering a new state | Check entry conditions; may veto |
| `stateEntered` | After transitioning into a state | Record the new state |
| `viewRendering` / `viewRendered` | Before/after rendering a view | Measure timing or capture rendering issues |
| `exceptionThrown` | When a flow throws an exception, before exception handlers | Record incidents |
| `paused` / `resuming` | When an execution pauses and resumes | Track cross-request lifecycle |
| `sessionEnding` / `sessionEnded` | Before/after the session ends | Record outcome and outputs |

Callbacks receive `RequestContext` to access information about the current processing cycle. A listener can override only the callbacks it cares about; the remaining default methods do not need implementation.

Listeners are extension hooks for cross-cutting flow concerns such as auditing, security, or resource management. Keep core business logic in flow actions and services so business sequencing and outcomes remain visible in the flow definition.

## 11. SecurityFlowExecutionListener: Securing Flows with Spring Security

Declaring `<secured>` inside a flow alone does not enforce security rules. Your application must combine all three:

1. Configure Spring Security to authenticate users and grant authorities.
2. Place `<secured>` on the flows, states, or transitions to protect.
3. Register `SecurityFlowExecutionListener` on the flow executor.

Example flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="reviewBooking" view="booking/review">
        <secured attributes="ROLE_USER" />
        <transition on="confirm" to="bookingConfirmed">
            <secured attributes="ROLE_BOOKING_MANAGER" />
        </transition>
    </view-state>

    <end-state id="bookingConfirmed" />
</flow>
```

Listener:

```xml
<bean id="securityFlowExecutionListener"
      class="org.springframework.webflow.security.SecurityFlowExecutionListener" />
```

If the user lacks the required authority, the listener can throw `AccessDeniedException`. Let that exception propagate up to Spring Security so the framework handles denial or authentication redirection; do not catch and swallow it inside a generic audit listener.

`SecurityFlowExecutionListener` adds protection at the flow level. It does not replace the Spring Security filter chain, URL authorization, or service-layer permission checks when accessing sensitive data.

## 12. JpaFlowExecutionListener and HibernateFlowExecutionListener

If your application uses a **flow-managed persistence context**, the corresponding listener manages the persistence context across the flow lifecycle. Web Flow provides:

- `JpaFlowExecutionListener` for JPA.
- `HibernateFlowExecutionListener` for Hibernate.

For JPA, configure the listener:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="jpaFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="jpaFlowExecutionListener"
      class="org.springframework.webflow.persistence.JpaFlowExecutionListener">
    <constructor-arg ref="entityManagerFactory" />
    <constructor-arg ref="transactionManager" />
</bean>
```

The flow must declare a persistence context:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <persistence-context />

    <view-state id="editBooking" view="booking/edit" />
    <end-state id="bookingConfirmed" commit="true" />
</flow>
```

The listener creates and manages an `EntityManager` for the flow; when an `end-state` specifies `commit="true"`, changes are committed under flow-managed persistence rules. For Hibernate, use the corresponding Hibernate listener.

Use this pattern only when the application intentionally keeps a persistence context open across an entire flow. If your service layer already manages transactions and works with detached objects in the standard way, do not add a persistence listener merely because the application uses JPA or Hibernate.

Flow-managed persistence also does not replace transaction boundaries or optimistic locking policies. Test happy-path completion, cancellation, exceptions, and session timeouts to confirm data commits or rolls back as designed.

## 13. FlowFacesContextLifecycleListener for JSF Applications

When integrating Spring Web Flow with JSF, `FlowFacesContextLifecycleListener` manages a `FacesContext` for the duration of a Web Flow request.

Bean declaration:

```xml
<bean id="facesContextListener"
      class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener" />
```

Executor registration:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="facesContextListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

This listener is specifically for JSF environments. It is unnecessary in applications using only Spring MVC/JSP or Thymeleaf. Each Web Flow request has its own `FacesContext` lifecycle; the listener does not hold a single `FacesContext` open across an entire multi-request flow.

In a JSF application, you also need the corresponding Spring Faces flow builder services and view factory. Adding the listener alone does not complete JSF configuration.

## 14. Writing a Custom Listener to Audit Events and Exceptions

When you need navigation auditing or error tracking, implement `FlowExecutionListener`. From Spring Web Flow 2.5 onward, the interface provides default methods so your class only needs to override the callbacks it cares about.

Example:

```java
package com.example.booking.audit;

import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.FlowExecutionException;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.RequestContext;

public class BookingAuditListener implements FlowExecutionListener {

    private final AuditService auditService;

    public BookingAuditListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @Override
    public void eventSignaled(RequestContext context, Event event) {
        auditService.recordEvent(event.getId());
    }

    @Override
    public void exceptionThrown(
            RequestContext context,
            FlowExecutionException exception) {
        auditService.recordFlowException(
                exception.getClass().getSimpleName());
    }
}
```

Registering the listener:

```xml
<bean id="bookingAuditListener"
      class="com.example.booking.audit.BookingAuditListener">
    <constructor-arg ref="auditService" />
</bean>

<webflow:flow-execution-listeners>
    <webflow:listener ref="bookingAuditListener"
                      criteria="booking" />
</webflow:flow-execution-listeners>
```

The `exceptionThrown` callback fires before the flow's exception handlers process the exception. Thus, the listener can record an incident even if the flow subsequently transitions to a recovery state.

In real applications, audit logs should capture correlation IDs, flow IDs, events/states, and user identities per your logging policy. Never log passwords, tokens, sensitive form inputs, or entire model objects.

Listener beans are typically shared across many flow executions. Keep listeners stateless or thread-safe; never store `RequestContext`, the current event, or request-specific data in instance fields.

## 15. Java Configuration: Connecting Validators, Registry, and Listeners

If your application uses Java configuration, declare both builder services and the executor in a subclass of `AbstractFlowConfiguration`.

Example:

```java
package com.example.booking.config;

import com.example.booking.audit.AuditService;
import com.example.booking.audit.BookingAuditListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean;

import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.security.SecurityFlowExecutionListener;

@Configuration
public class WebFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public LocalValidatorFactoryBean flowValidator() {
        return new LocalValidatorFactoryBean();
    }

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder()
                .setValidator(flowValidator())
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices())
                .addFlowLocation("/WEB-INF/flows/booking/booking.xml")
                .build();
    }

    @Bean
    public SecurityFlowExecutionListener securityFlowExecutionListener() {
        return new SecurityFlowExecutionListener();
    }

    @Bean
    public BookingAuditListener bookingAuditListener(
            AuditService auditService) {
        return new BookingAuditListener(auditService);
    }

    @Bean
    public FlowExecutor flowExecutor(
            SecurityFlowExecutionListener securityListener,
            BookingAuditListener auditListener) {
        return getFlowExecutorBuilder(flowRegistry())
                .addFlowExecutionListener(securityListener)
                .addFlowExecutionListener(auditListener)
                .build();
    }
}
```

This structural example highlights the two registration points:

- `setValidator(...)` attaches a Spring Validator to `flow-builder-services`.
- `addFlowExecutionListener(...)` attaches listeners to the flow executor.

In real applications, use constructor injection for configuration class dependencies or reference beans via your project's DI conventions. Ensure `AuditService` and all required beans are declared. If you want to filter a listener by flow ID, use the `addFlowExecutionListener(listener, "booking")` overload when supported by your version's API.

## 16. Choose Listeners by Need, Not Mechanically

| Need | Component to Configure | Notes |
| --- | --- | --- |
| Validate annotations on the model | `LocalValidatorFactoryBean` via `flow-builder-services` | Requires a Bean Validation provider |
| Per-view-state validation | `validate${state}` method or `${model}Validator` | Automatically invoked by Web Flow convention |
| Flow-level authorization | `SecurityFlowExecutionListener` and `<secured>` | Configure Spring Security alongside it |
| Flow-managed JPA persistence | `JpaFlowExecutionListener` and `<persistence-context>` | Use only for flow-managed persistence |
| Flow-managed Hibernate sessions | `HibernateFlowExecutionListener` | Use when relying on Hibernate flow-managed persistence |
| JSF integration | `FlowFacesContextLifecycleListener` | Requires full Spring Faces setup |
| Auditing, tracking events and exceptions | Custom `FlowExecutionListener` implementation | Keep stateless and avoid logging sensitive data |
| Custom type conversion | Conversion service in `flow-builder-services` | Not a listener |
| Custom view technology | View factory creator in `flow-builder-services` | Not a listener |

There is no universal mandatory list of listeners for every application. Choose listeners according to your actual persistence architecture, security setup, and view technology. An MVC application with service-layer transactions might only need a security listener and an audit listener; a JSF or flow-managed JPA app will add specialized listeners.

## 17. Common Configuration Mistakes

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Bean Validation annotations do not run | `validator` not configured in `flow-builder-services` or missing provider | Check `LocalValidatorFactoryBean` bean and dependencies |
| Convention validator not invoked | Bean name does not follow `${model}Validator` or method has wrong state name | Compare model name, bean ID, and `view-state` ID |
| Validation errors appear twice | Both Bean Validation and convention validator check the same rule | Review constraints and validator methods |
| Validation group is not applied | Wrong hint expression or resolver cannot locate group | Check `validation-hints` and group class |
| Listener is not invoked | Listener not attached to the right flow executor | Check `flow-execution-listeners` |
| Security rules have no effect | `<secured>` present without `SecurityFlowExecutionListener` or Spring Security | Verify all three security pieces |
| JPA listener fails to create persistence context | Flow lacks `<persistence-context/>` or bean lacks factory/transaction manager | Check flow XML and constructor arguments |
| JSF reports missing `FacesContext` | `FlowFacesContextLifecycleListener` not registered on executor | Check listener and JSF integration |
| Audit listener writes duplicate records | Same listener registered twice or callback logs in multiple places | Audit executor config and callbacks |
| Flow fails when listener accesses dependency | Listener bean not initialized in application context | Check component scan, constructor injection, and bean lifecycle |
| Request data leaks across flows | Singleton listener stores state in instance fields | Move request data to local variables or the current context |
| Flow slows down on submit | Listener performs synchronous I/O or slow service calls | Time each callback and offload auxiliary tasks appropriately |

When debugging, record the flow ID, state ID, event, callback, selected validator, and error messages. Avoid overly verbose logging in production if logs might capture personal data.

## 18. Testing Validators and Listeners

Test at both the validator level and the flow execution level.

### Validator Unit Tests

Verify:

- Valid models produce no errors.
- Invalid models attach errors to the right fields.
- Validation groups select the right constraints.
- State-specific and default methods do not duplicate the same rule.
- Validators do not retain request models or contexts in instance fields.

### Validator Integration Tests

Launch a flow with a `view-state` having a model, register the validator in the application context, and send a postback event. Confirm Web Flow actually invokes the validator and keeps the flow in the `view-state` when errors occur.

### Listener Integration Tests

| Scenario | Expected Outcome |
| --- | --- |
| Launch flow | Session-start callbacks are invoked |
| Submit continuation event | Listener receives the right event ID |
| State transition | State transition callbacks are invoked |
| Flow throws exception | Exception callback fires before the exception handler |
| Flow ends | `sessionEnding`/`sessionEnded` callbacks are invoked |
| Listener with `criteria` | Only matching flow IDs are observed |
| Authorized security user | Flow enters the protected state |
| Unauthorized security user | Access is denied and handled by Spring Security |
| JPA flow-managed persistence | Context is created and committed per `end-state` policy |
| JSF request | `FacesContext` is managed within the Web Flow request |

Use the flow test framework to assert states and outcomes, and use web integration tests when you need to verify the Spring Security filter chain, servlet container, or JSF runtime. Unit-testing a listener alone only proves its callback logs properly; it does not prove the listener is registered in the executor.

## 19. Exercise: Why Does Validation Run While the Security Listener Does Nothing?

An application has the following configuration:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location path="/WEB-INF/flows/booking/booking.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="flowValidator" />

<bean id="flowValidator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />
```

Flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="reviewBooking" view="booking/review">
        <secured attributes="ROLE_BOOKING_MANAGER" />
    </view-state>
</flow>
```

Bean Validation runs when a user submits the form, yet an unauthorized user can still enter the protected flow state.

**Questions:**

1. At which configuration layer is the validator attached?
2. Why is Bean Validation still working?
3. Which listener is missing from the flow executor?
4. Is adding the listener alone enough to protect the application's URLs?
5. What integration tests should you write to prove the security rule is truly enforced?

**Solution hints:**

- `flowValidator` is configured in `flow-builder-services` and used by the registry when building flows.
- Bean Validation runs after binding because `LocalValidatorFactoryBean` was registered properly.
- The flow executor is missing `SecurityFlowExecutionListener` under `flow-execution-listeners`.
- You also need the Spring Security filter chain and web-level authorization rules; the listener enforces `<secured>` rules inside the flow.
- Test with users both having and lacking `ROLE_BOOKING_MANAGER`, verifying authorized users enter the state while unauthorized users are rejected via Spring Security.

**Key takeaway:** Validators belong to **flow-builder-services** and run during the `view-state` binding/validation lifecycle. Listeners belong to **flow-executor** and observe or participate in the flow execution lifecycle. Configure validators via Bean Validation or conventions as appropriate, and register listeners according to security, persistence, Faces, and audit needs. Testing both groups at the flow-execution level keeps system configuration clear and maintainable.

## Official References

- [Spring Web Flow 2.5.1 Reference Guide — Rendering Views, Validation](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/views.html)
- [Spring Web Flow 2.5.1 Reference Guide — System Setup](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html)
- [Spring Web Flow 2.5.1 Reference Guide — Securing Flows](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/security.html)
- [FlowExecutionListener API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/execution/FlowExecutionListener.html)
- [FlowBuilderServicesBuilder API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html)
- [FlowBuilderServicesBuilder API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html)
- [JpaFlowExecutionListener API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html)
- [SecurityFlowExecutionListener API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/security/SecurityFlowExecutionListener.html)

Cross-check documentation and APIs against the exact version you are using, especially regarding Bean Validation namespaces, Spring Security, and persistence listeners.
