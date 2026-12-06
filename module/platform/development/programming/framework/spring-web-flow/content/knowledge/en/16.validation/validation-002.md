# Configuring Bean Validation and LocalValidatorFactoryBean

## 1. Problem: validating data at every step of the flow

In **Spring Web Flow**, a registration journey may include steps for entering contact information, reviewing, and confirming. Each step is a `view-state`; when the user submits a form, Web Flow **binds data into the model**, checks validity, and only then executes a `transition` to the next state. If the data is invalid, the flow can stay on the current screen and display errors for the user to fix.

**Bean Validation** lets you place validation rules directly on model properties via annotations such as `@NotBlank`, `@Size`, `@Email`, and `@AssertTrue`. **`LocalValidatorFactoryBean`** is Spring's bridge: it initializes a Bean Validation provider (for example, Hibernate Validator) and exposes both `jakarta.validation.Validator` and `org.springframework.validation.Validator`. Spring Web Flow accepts a Spring-style validator through `FlowBuilderServices`.

A key point in the **Data Validation** chapter: configuring a validator for a Spring MVC controller with `@Valid` does not guarantee every `view-state` in Web Flow will use that same bean. To apply rules to flows, attach the validator to the **`FlowBuilderServices` actually used by `FlowDefinitionRegistry`**.

```mermaid
flowchart TD
    U["User submits form at view-state"] --> B["Bind request → flow model"]
    B --> V["FlowBuilderServices / Validator"]
    V --> C{"Binding / validation errors?"}
    C -->|Yes| E["MessageContext stores errors"]
    E --> R["Re-render view-state"]
    C -->|No| T["Execute transition"]
    T --> N["Next view-state / end-state"]
```

This guide uses **Spring Web Flow 3.x with Spring Framework 6.x, Jakarta Validation, and Jakarta Servlet** as the example. If your project uses Spring Web Flow 2.x with Spring Framework 5.x, annotations typically belong to `javax.validation.*`; use a compatible set of libraries rather than mixing `javax` and `jakarta`.

## 2. Components involved in validation

| Component | Responsibility | Scope of use |
| --- | --- | --- |
| `jakarta.validation.*` | Constraint annotations and model validation contract | Defining rules on Java beans |
| Hibernate Validator or another provider | Executes Bean Validation constraints | Runtime classpath |
| `LocalValidatorFactoryBean` | Initializes the provider and adapts `ConstraintViolation` to Spring errors | Bean in ApplicationContext |
| `FlowBuilderServices` | Supplies `org.springframework.validation.Validator` when building flow definitions | Spring Web Flow infrastructure |
| `FlowDefinitionRegistry` | Loads flows with the configured builder services | When registering flow definitions |
| `view-state model="..."` | Specifies the form object bound and validated after an event | Individual flow steps |
| `validation-hints` | Selects which constraint groups apply per state or transition | Multi-step processes |
| `MessageContext` | Holds flow binding/validation error messages | Rendering results to the user |

During binding, type conversion errors can also occur before the provider checks annotations. For example, the string `abc` failing to convert into an integer causes a binding error; adding `@Min(18)` does not replace the type conversion step.

## 3. Preparing dependencies for Bean Validation

For `LocalValidatorFactoryBean` to work, the application needs the **Bean Validation API** and **at least one compatible provider**. For a Spring Boot 3.x application, the common validation starter is:

```kotlin
// build.gradle.kts — example for Spring Boot 3.x.
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.webflow:spring-webflow")
}
```

For a Spring MVC application without starters, declare `jakarta.validation:jakarta.validation-api` and a compatible provider such as `org.hibernate.validator:hibernate-validator`, with versions managed by your project's BOM or dependency management. The snippet below only illustrates structure and does not pin versions:

```kotlin
dependencies {
    implementation("jakarta.validation:jakarta.validation-api")
    implementation("org.hibernate.validator:hibernate-validator")
}
```

Notes:

- `jakarta.validation-api` only defines the API; if **no provider** is present, validator initialization can fail.
- Spring Framework 5.x typically uses `javax.validation`; Spring Framework 6.x uses `jakarta.validation`. Annotations, provider, and Web Flow must come from the same compatible ecosystem.
- Without a BOM or version-managing plugin, the Gradle snippet above requires explicit versions before building.
- Spring's `LocalValidatorFactoryBean` can use `MessageSource` and `ConstraintValidatorFactory` to internationalize messages and support dependency injection into custom constraint validators.

## 4. Creating LocalValidatorFactoryBean via Java configuration

Minimal bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean;

@Configuration
public class ValidationConfig {

    @Bean
    public LocalValidatorFactoryBean webFlowValidator() {
        return new LocalValidatorFactoryBean();
    }
}
```

When Spring initializes the bean, `LocalValidatorFactoryBean` locates the Bean Validation provider on the classpath, builds a `ValidatorFactory`, and becomes ready to validate constraints. Creating `new LocalValidatorFactoryBean()` alone **does not automatically attach** this bean to the Spring Web Flow registry.

It can be passed into Web Flow because `LocalValidatorFactoryBean` implements both contracts:

```text
jakarta.validation.Validator
    └── Bean Validation API: validate(model, groups...)

org.springframework.validation.Validator
    └── Spring API: supports(type), validate(model, Errors)

LocalValidatorFactoryBean
    └── adapter bridging the two APIs above
```

`FlowBuilderServicesBuilder.setValidator(...)` accepts `org.springframework.validation.Validator`, so the `LocalValidatorFactoryBean` bean works directly. Do not confuse `jakarta.validation.Validator` with `org.springframework.validation.Validator` just because they share the same simple name.

### 4.1. Wiring the bean into FlowBuilderServices and FlowDefinitionRegistry

Assume the Spring MVC application configures `DispatcherServlet` and uses JSP. The Java config class below illustrates all key wiring to trace the validation flow. You can replace `InternalResourceViewResolver` with your application's actual view resolver.

```java
package com.example.config;

import java.util.Collections;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean;
import org.springframework.web.servlet.ViewResolver;
import org.springframework.web.servlet.view.InternalResourceViewResolver;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.builder.MvcViewFactoryCreator;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public LocalValidatorFactoryBean webFlowValidator() {
        return new LocalValidatorFactoryBean();
    }

    @Bean
    public ViewResolver jspViewResolver() {
        InternalResourceViewResolver resolver = new InternalResourceViewResolver();
        resolver.setPrefix("/WEB-INF/views/");
        resolver.setSuffix(".jsp");
        return resolver;
    }

    @Bean
    public MvcViewFactoryCreator mvcViewFactoryCreator(
            @Qualifier("jspViewResolver") ViewResolver viewResolver) {
        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(Collections.singletonList(viewResolver));
        return creator;
    }

    @Bean
    public FlowBuilderServices flowBuilderServices(
            @Qualifier("webFlowValidator") LocalValidatorFactoryBean validator,
            MvcViewFactoryCreator mvcViewFactoryCreator) {
        return getFlowBuilderServicesBuilder()
                .setViewFactoryCreator(mvcViewFactoryCreator)
                .setValidator(validator) // Connect Bean Validation to Web Flow.
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry(
            FlowBuilderServices flowBuilderServices) {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices)
                .addFlowLocation("/WEB-INF/flows/signup/signup-flow.xml",
                                 "signup")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        mapping.setOrder(0);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
```

**Two mandatory connection points in the example:**

```java
// The validator is actually handed to FlowBuilderServices.
.setValidator(validator)

// The registry must use the FlowBuilderServices just configured.
getFlowDefinitionRegistryBuilder(flowBuilderServices)
```

If you create a `webFlowValidator` bean yet call `getFlowDefinitionRegistryBuilder()` without passing services, you may accidentally use a different validation configuration than the bean you created. Some builder versions enable default Bean Validation automatically when a provider is present; **passing the bean explicitly** gives you full control over the message source, custom validators, and project configuration.

The `FlowHandlerMapping` and `FlowHandlerAdapter` beans must reside in a context visible to the `DispatcherServlet` handling flow URLs. If the application already has a shared `LocalValidatorFactoryBean` for MVC, you can inject and reuse it instead of registering a duplicate; when multiple `Validator` beans exist, use `@Qualifier` or clear naming.

### 4.2. Equivalent XML configuration

If the project uses XML config, the core contract is equivalent:

```xml
<bean id="webFlowValidator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean"/>

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="webFlowValidator"/>

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location id="signup"
                           path="/WEB-INF/flows/signup/signup-flow.xml"/>
</webflow:flow-registry>
```

This is a **snippet** that must be placed inside a Spring beans XML file with the `webflow` namespace and appropriate schema declared; it does not include `flow-executor`, handler mapping/adapter, or view configuration. The main takeaway is the chain `validator → flow-builder-services → flow-registry`.

## 5. Form model using Bean Validation annotations

Two-step registration flow example:

1. **`contact`:** enter full name and email; validate only constraints in the `ContactStep` group.
2. **`review`:** accept terms; upon completion, validate both `ContactStep` and `ReviewStep`.

The `RegistrationForm` model uses two marker interfaces to denote validation groups:

```java
package com.example.flow;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class RegistrationForm {

    public interface ContactStep {}
    public interface ReviewStep {}

    @NotBlank(groups = ContactStep.class,
              message = "Full name must not be blank")
    @Size(min = 2, max = 80, groups = ContactStep.class,
          message = "Full name must be between 2 and 80 characters")
    private String fullName;

    @NotBlank(groups = ContactStep.class,
              message = "Email must not be blank")
    @Email(groups = ContactStep.class,
           message = "Email format is invalid")
    private String email;

    @AssertTrue(groups = ReviewStep.class,
                message = "You must agree to the terms")
    private boolean acceptedTerms;

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public boolean isAcceptedTerms() {
        return acceptedTerms;
    }

    public void setAcceptedTerms(boolean acceptedTerms) {
        this.acceptedTerms = acceptedTerms;
    }
}
```

Explanation:

- `@NotBlank` checks that the string is not `null`, empty, or whitespace-only. `@Size` limits length; `@Email` checks email format per the provider.
- `@AssertTrue` applies to the boolean `acceptedTerms`; it defaults to `false` before the user confirms.
- The `groups` parameter lets you **select constraint sets per step**, instead of forcing the user to agree to confirmation-step terms during the email entry step.
- If a constraint **does not declare `groups`**, it belongs to the `Default` group. When requesting only the `ContactStep` group, constraints in `Default` do not automatically run as part of `ContactStep`. Group and test intentionally.

## 6. Connecting the model to view-state and validation-hints

**`/WEB-INF/flows/signup/signup-flow.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <var name="registration" class="com.example.flow.RegistrationForm"/>

    <view-state id="contact"
                view="signup/contact"
                model="registration"
                validation-hints="'ContactStep'">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review"
                view="signup/review"
                model="registration"
                validation-hints="'ContactStep,ReviewStep'">
        <transition on="back" to="contact" validate="false"/>
        <transition on="finish" to="completed"/>
    </view-state>

    <end-state id="cancelled"/>
    <end-state id="completed" view="signup/completed"/>
</flow>
```

**How it works:**

1. `<var>` creates the `registration` model in flow scope; all states operate on that same instance.
2. `model="registration"` enables binding and validation in the `view-state` lifecycle upon an appropriate postback/event.
3. `validation-hints="'ContactStep'"` is **an expression returning a string** containing the group name; Web Flow's default `BeanValidationHintResolver` resolves it to the inner interface `RegistrationForm.ContactStep`.
4. When the user sends the `next` event, data is bound; if full name/email is invalid, error messages are kept in `MessageContext` and the `contact` state re-renders.
5. In `review`, the `finish` event validates both groups to verify contact details remain valid and terms were accepted before moving to `completed`.
6. The `back` event uses `validate="false"` so the user can return to the input step without accepting terms. **Binding can still occur** with `validate="false"`; if you want to turn off binding as well on a transition, use `bind="false"`.

```mermaid
stateDiagram-v2
    [*] --> contact
    contact --> contact: next / validation error
    contact --> review: next / ContactStep valid
    contact --> cancelled: cancel / bind=false
    review --> contact: back / validate=false
    review --> review: finish / validation error
    review --> completed: finish / ContactStep + ReviewStep valid
    cancelled --> [*]
    completed --> [*]
```

The `validation-hints` attribute can also be placed on a transition as needed. The example syntax uses a string inside a SpEL expression; writing `validation-hints="ContactStep"` is not equivalent to `validation-hints="'ContactStep'"` if the parser interprets an unquoted token as a variable-access expression. If your application uses groups in an external package, you can specify the fully qualified class name and adjust `ValidationHintResolver` as needed.

## 7. Displaying errors in JSP

With `MvcViewFactoryCreator` and Spring MVC JSP form tags, the view can display errors next to the corresponding fields. Place the file at `/WEB-INF/views/signup/contact.jsp`:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Sign up - contact information</h1>

<form:form modelAttribute="registration"
           method="post"
           action="${flowExecutionUrl}">

    <label for="fullName">Full name</label>
    <form:input path="fullName" id="fullName"/>
    <form:errors path="fullName" cssClass="field-error"/>

    <label for="email">Email</label>
    <form:input path="email" id="email"/>
    <form:errors path="email" cssClass="field-error"/>

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

At `/WEB-INF/views/signup/review.jsp`, for example:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Confirm registration</h1>
<p>Review your details before finishing.</p>

<form:form modelAttribute="registration"
           method="post"
           action="${flowExecutionUrl}">
    <label>
        <form:checkbox path="acceptedTerms"/>
        I agree to the terms
    </label>
    <form:errors path="acceptedTerms" cssClass="field-error"/>
    <form:errors path="*" element="div" cssClass="form-error"/>

    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_finish">Finish</button>
</form:form>
```

`flowExecutionUrl` is the URL to resume **the current flow execution**; `_eventId_next` and `_eventId_finish` match the event names in XML. Spring form tags integrate via `MvcViewFactoryCreator` to read the model and render binding/validation errors accordingly. With Thymeleaf, JSF, or another view engine, the error-rendering mechanism will differ.

The JSP snippets focus on validation; if Spring Security is used, POST forms must include a CSRF token per your application's configuration. The completion page `/WEB-INF/views/signup/completed.jsp` must be created accordingly if the flow defines the `signup/completed` view.

## 8. Differences between validation in MVC controllers and in Web Flow

| Scenario | Validation trigger point | Result handling |
| --- | --- | --- |
| Spring MVC `@Controller` with `@Valid @ModelAttribute` | MVC argument binding and MVC validation mechanism | Usually controller `BindingResult`/`Errors` or corresponding exception |
| Spring Web Flow `view-state model="registration"` | `view-state` postback and event/transition | Errors enter Web Flow's message/binding mechanism; `view-state` typically re-renders |
| Calling `jakarta.validation.Validator.validate(...)` in a service/test | Manual API call | Set of `ConstraintViolation<?>` |
| Custom validator following Web Flow naming convention | Post-binding validation in the appropriate state | Can add errors via `ValidationContext`/`MessageContext` |

Annotation-based Bean Validation and **Web Flow convention-based validation can work together**. For instance, a model or validator bean can include a `validateContact(...)` method for state-specific business rules. If both mechanisms report the same error, the user may see duplicate messages; separate their responsibilities clearly.

As a rule of thumb:

- Bean Validation annotations fit **data validity checks**: required fields, length, format, numeric bounds.
- Business validators fit checks spanning multiple properties or policies that simple annotations cannot express.
- Business services are responsible for final checks at the moment data changes: access control, duplicate-update prevention, database consistency, and transactions. Bean Validation **does not replace** security or system integrity controls.

## 9. Error message configuration and extensibility

### 9.1. MessageSource and localized text

In the `RegistrationForm` example, messages were written inline for readability. Multilingual applications typically use message keys:

```java
@NotBlank(groups = ContactStep.class,
          message = "{registration.fullName.required}")
private String fullName;
```

Define `registration.fullName.required` in the appropriate message bundle. If you want `LocalValidatorFactoryBean` to read messages from Spring's `MessageSource`, configure `setValidationMessageSource(messageSource)` on the validator bean and verify the provider's interpolation behavior. This belongs to i18n configuration and is independent of transitions.

### 9.2. Per-step validation groups

Common mistakes with groups:

- A constraint belongs only to `Default`, yet the flow requests `ContactStep` specifically, so the constraint never runs.
- `validation-hints` misspells the inner interface name or the parser misinterprets the expression.
- The final step validates only `ReviewStep` and forgets to revalidate `ContactStep`, even though model data may have changed.
- Placing too many default `@NotNull` constraints on the model blocks the first step due to fields that only appear on later steps.

Design groups around the user journey and always test events that go back, cancel, or skip steps. With `validate="false"`, validation is disabled for that transition; with `bind="false"`, new form values are not bound for that transition.

### 9.3. Custom validators with Spring dependencies

When a `@Constraint` annotation uses a custom `ConstraintValidator` that needs to call a Spring service, `LocalValidatorFactoryBean` uses `SpringConstraintValidatorFactory` by default so validators can receive dependency injection from the ApplicationContext. Avoid opening write transactions or making slow API calls on every postback during validation; external system checks should be scheduled at the proper step.

## 10. Layered testing

Tests should separate **Bean Validation working** from **Web Flow invoking the right validator**:

| Test layer | Input | Expectation |
| --- | --- | --- |
| Standalone provider | `fullName=""`, group `ContactStep` | Violation on `fullName` |
| Standalone provider | Malformed email, group `ContactStep` | Violation on `email` |
| Standalone provider | `acceptedTerms=false`, group `ReviewStep` | Violation on `acceptedTerms` |
| Flow at `contact` | `next` event, missing full name | Remains at `contact`, field error present |
| Flow at `contact` | `next` event, valid full name and email | Transitions to `review` |
| Flow at `review` | `finish` event, terms unchecked | Remains at `review` and shows message |
| Flow at `review` | `back` event, terms unchecked | Returns to `contact` due to `validate="false"` |
| Complete flow | `finish` event, all groups valid | Transitions to `completed` |
| Context startup | Incompatible provider/API | Validator initialization failure must be caught, not masked as a pass |

You can test the Bean Validation API independently in a Spring test:

```java
// Assumes the test injected the webFlowValidator bean into the validator variable.
RegistrationForm form = new RegistrationForm();
form.setFullName("");
form.setEmail("not-an-email");

var violations = validator.validate(
        form, RegistrationForm.ContactStep.class);

// Assert violations contain fullName and email properties.
// Then integration-test that the flow stays on the contact state.
```

Calling `validate(form, groups...)` here exercises the Bean Validation API implemented by `LocalValidatorFactoryBean`; it **does not prove** the registry received the right bean. Add integration tests: open the flow URL, preserve session cookies/execution key, submit the form, and inspect the state and rendered errors. With Web Flow's `FlowExecutionTests`, you can simulate events/binding via framework test support; when verifying wiring with `DispatcherServlet`, real HTTP tests remain necessary.

## 11. Troubleshooting common issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Startup fails with `NoProviderFoundException` | Only Bean Validation API present, missing provider | Add a compatible provider and inspect dependency tree |
| `ClassNotFoundException` involving `javax.validation` or `jakarta.validation` | Mixing incompatible Spring/Servlet/Bean Validation lines | Match Spring Web Flow, Spring Framework, and provider versions |
| Annotations not checked when clicking `next` | Registry not using builder services with validator, or missing `model` | Check `setValidator(...)`, `getFlowDefinitionRegistryBuilder(flowBuilderServices)`, and `model="registration"` |
| Errors only occur on some steps | Wrong group, bad `validation-hints`, or transition disabled validation | Check group name, hint expression, `validate`, and `bind` |
| Errors recorded but not visible in the UI | View does not render message/field errors | Check view factory, Spring form tags, and error rendering |
| Validation reports duplicate messages | Bean Validation and custom `validate...` check the same rule | Review which validation mechanisms are being invoked |
| Clicking `back` is still blocked | Transition is validating a required group | Check `validate="false"` or appropriate binding policy |
| Form does not advance despite valid annotations | Data-type binding error or business action/transition | Inspect `MessageContext`, converters, events, and actions |
| MVC controller `@Valid` works normally but flow ignores it | Validator configured for MVC but not wired into Web Flow | Pass the same `LocalValidatorFactoryBean` into `FlowBuilderServices` |
| Validation errors vanish after refresh/Back | Execution/session ended or view/history unavailable | Check execution keys and recovery flow design |

When diagnosing, check in order: **classpath/provider → validator bean → flowBuilderServices → flowRegistry → model/view-state → group/transition → error rendering in view**. Tracing along the data path separates infrastructure issues from constraint or UI issues.

## 12. Practice exercise

Design a `checkout` flow with three screens: `contact`, `address`, and `confirm`. Create `ContactStep`, `AddressStep`, and `ConfirmStep` groups on a shared model; in `confirm`, revalidate all entered data. Use `LocalValidatorFactoryBean` and configure `FlowBuilderServices.setValidator(...)` so forms are validated after binding.

Create at least three invalid cases: invalid email, blank postal code, and unaccepted terms. Then test a back event without validation, a cancel event without binding, and a finish event that succeeds only when all groups are valid. For each error, ensure the screen stays in the right state and shows the message next to the relevant field.

**Expected outcome:** rules live on the model, Web Flow selects groups per state, the validator runs right after binding, and transitions execute only when required data is valid. The workflow still enforces access permissions, data consistency, and session/exception handling at the appropriate layers.

### References

- [Spring Web Flow 3.0 – Validating a Model](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#validating-a-model): integrating Bean Validation, `validation-hints`, validation by convention, and disabling validation on transitions.
- [Spring Web Flow 3.0.1 – FlowBuilderServicesBuilder](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html): `setValidator(Validator)`, `setViewFactoryCreator(...)`, and `build()` methods.
- [Spring Framework – Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): `LocalValidatorFactoryBean`, `ConstraintValidator`, Spring Validator, and Bean Validation providers.
- [Spring MVC – Validation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-config/validation.html): configuring controller validators and relationship with `@Valid`/`@Validated`.
