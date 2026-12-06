# FlowBuilderServices and Flow-Building Components

## 1. Why Does Spring Web Flow Need a Flow-Building Service Suite?

In **Spring Web Flow**, a multi-step web journey can be described in XML using `view-state`, `action-state`, `decision-state`, `subflow-state`, events, and `transition`s. For example, a course enrollment journey has steps for entering details, selecting a schedule, reviewing, and completing. Spring Web Flow needs to **turn that description into an executable flow object**, while also determining how expressions are parsed, form data is converted, views are created, and models are validated.

`FlowBuilderServices`, in the `org.springframework.webflow.engine.builder.support` package, is **the object that aggregates configuration and services used during flow building**. It allows multiple flow definitions to share the same policies for:

- **Expressions**: understanding expressions that access beans, models, and scopes in XML.
- **Type conversion**: converting strings from requests into Java data types, as well as formatting values for display.
- **View creation**: configuring how a `view-state` creates and renders views in Spring MVC.
- **Validation**: configuring validators and how validation hints/groups are resolved.
- **Development mode**: deciding whether to watch definition resources for changes and rebuild the flow.

This is an important extension point when an application has many wizards/forms: flows still describe **state → event → transition**, while parsing/binding/validation/rendering rules are configured centrally.

> **Boundary of responsibility:** `FlowBuilderServices` does not store user state, is not `FlowExecutor`, and is not `FlowExecutionRepository`. It provides services to **build definitions**; the corresponding services can then be attached to the definition, view factory, or binding/validation machinery for use when the flow runs.

After this lesson, you will be able to identify the flow-building pipeline, configure `FlowBuilderServices`, choose the right extension point for each issue, understand the interaction with Spring MVC, and troubleshoot common errors during flow building or execution.

## 2. Components of the Flow-Building Process

From an XML file to an executable `Flow`, there are several intermediate layers. You should not treat `FlowBuilderServices` as a single parser.

| Component | Main Function | Related Phase |
| --- | --- | --- |
| `FlowDefinitionRegistryBuilder` | Declare flow locations/IDs and the services used to build them | Application configuration |
| `FlowDefinitionRegistry` | Register and look up flow definitions by ID | Definition lookup |
| `XmlFlowModelBuilder` | Read the XML resource and build the configuration model | Resource parsing |
| `FlowModel` | Declarative structural representation of the flow before building the runnable object | Intermediate model |
| `FlowModelFlowBuilder` | Build the runtime `Flow` object from `FlowModel` | Definition building |
| `FlowBuilderContext` | Provide flow ID, locator, ApplicationContext, factory, and services needed by the builder | Build context |
| `FlowBuilderServices` | Package shared services/policies such as conversion, expression parsing, view factory, and validation | Shared configuration |
| `FlowArtifactFactory` | Create runtime execution artifacts such as `Flow`, `State`, and `Transition` | Artifact assembly |
| `FlowAssembler` | Coordinate the steps a `FlowBuilder` executes to assemble a flow | Assembly |
| `FlowExecutor` | Start/resume executions when the application handles requests | Runtime |

A conceptual diagram:

```mermaid
flowchart TD
    A["XML Resource: enrollment-flow.xml"] --> B["XmlFlowModelBuilder"]
    B --> C["FlowModel"]
    C --> D["FlowModelFlowBuilder"]
    S["FlowBuilderServices"] --> E["FlowBuilderContext"]
    F["FlowDefinitionLocator / ApplicationContext / flow ID"] --> E
    E --> D
    D --> G["FlowAssembler + FlowArtifactFactory"]
    G --> H["Flow: states, transitions, actions, view factories"]
    H --> I["FlowDefinitionRegistry"]
    I --> J["FlowExecutor"]
    J --> K["FlowExecution per user"]
```

The diagram shows **responsibility relationships**, not a guarantee that every implementation executes a linear call chain matching the arrows. Web Flow has holder/registry classes that support building on demand and, if enabled, detecting resource changes to refresh definitions.

### 2.1. How Do `FlowBuilderServices` and `FlowBuilderContext` Differ?

`FlowBuilderServices` holds **shared services**. `FlowBuilderContext` adds **information specific to a single definition being built**, such as:

- `getFlowId()`: the ID assigned to the definition.
- `getFlowDefinitionLocator()`: how to locate other flows, especially when using subflows.
- `getApplicationContext()`: the Spring context where the system is configured.
- `getFlowAttributes()`: external metadata outside XML attached to the definition.
- `getFlowArtifactFactory()`: the factory that creates runtime artifacts.
- `getConversionService()`, `getExpressionParser()`, `getViewFactoryCreator()`, `getValidator()`, `getValidationHintResolver()`: services used by the builder.

Thus, two registries can share the same `FlowBuilderServices` policy suite while producing flow definitions with different IDs, resources, and contexts. Conversely, changing the service configuration of one registry can affect all flows built by that registry.

### 2.2. `FlowArtifactFactory` Is Not `ViewFactoryCreator`

Their names sound similar, but their responsibilities differ:

- `FlowArtifactFactory` creates **state machine components** (such as `Flow`, `ViewState`, `Transition`).
- `ViewFactoryCreator` creates **factories for producing views** for a `view-state` (for example, rendering JSP/Thymeleaf through the appropriate resolver).
- `FlowBuilder` assembles the components and configures those factories into the definition.

For example, XML containing `<view-state id="enterDetails" view="enrollment/form" ...>` requires a runtime `ViewState` and a view factory that knows how to handle the view ID `enrollment/form`. The two are not created by the same abstract responsibility.

## 3. Five Key Configuration Groups of FlowBuilderServices

### 3.1. `ConversionService`: Type Conversion During Binding

HTTP forms typically send strings:

```text
email=student@example.org
startDate=2026-12-05
attendees=2
```

However, the Java model may contain `String`, `LocalDate`, and `Integer`. When a `view-state` declares a `model` and receives a valid event, Web Flow uses binding/conversion to update model properties. The conversion service can be selected from `FlowBuilderServices` configuration.

An important caveat is that **there are two similarly named types**:

- `org.springframework.binding.convert.ConversionService`: the Spring Binding/Web Flow conversion contract used by the builder.
- `org.springframework.core.convert.ConversionService` and `org.springframework.format.support.FormattingConversionService`: Spring Framework's conversion/formatting system.

In Web Flow, `org.springframework.binding.convert.service.DefaultConversionService` can **delegate** to Spring's conversion/formatting service. If an application registers custom formatters for Spring MVC, you should configure Web Flow to reference that same underlying service so regular forms and flow forms interpret data consistently.

Example of a Java factory bean (assuming the application already has an `applicationFormattingService` bean of type `FormattingConversionService`):

```java
import org.springframework.binding.convert.service.DefaultConversionService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.format.support.FormattingConversionService;

@Configuration
public class WebFlowConversionConfig {

    @Bean
    public DefaultConversionService webFlowConversionService(
            FormattingConversionService applicationFormattingService) {
        // Spring Binding adapter, delegating to Spring MVC formatters/converters.
        return new DefaultConversionService(applicationFormattingService);
    }
}
```

Then pass `webFlowConversionService` to the builder via `setConversionService(...)`. The bean name `applicationFormattingService` is illustrative: real configuration must use the actual conversion service bean used by your application.

If `startDate` reports a type conversion error, check the formatter or `@DateTimeFormat`, the date string sent by the browser, and the current locale. Do not try to fix this error by swapping `FlowExecutionRepository`.

### 3.2. `ExpressionParser`: Understanding Expressions in Definitions

Elements such as `<evaluate>` or `<set>` reference objects, beans, and scopes:

```xml
<on-start>
    <evaluate expression="enrollmentService.createDraft()"
              result="flowScope.draft" />
</on-start>

<view-state id="enterDetails" model="draft">
    <transition on="next" to="review" />
</view-state>
```

Web Flow uses `ExpressionParser` to interpret these expressions. The default builder for Spring MVC typically uses a parser based on **Spring Expression Language (SpEL)**; other integrations or versions may have different defaults. When replacing the parser, consider the expressions across **all** flows, bean access, and expression features in use.

Property typos, missing beans, or invalid method calls may surface during building or when the expression is evaluated at runtime. Do not assume every expression is executed as soon as the XML is loaded.

### 3.3. `ViewFactoryCreator`: Preparing Views for Each `view-state`

`ViewFactoryCreator` determines how a `ViewFactory` is created from a view ID in XML. With Spring MVC integration, the commonly used implementation is `MvcViewFactoryCreator` in `org.springframework.webflow.mvc.builder`. It supports the view resolvers already defined in the application.

Example:

```xml
<view-state id="review" view="enrollment/review" />
```

`enrollment/review` is a **logical view ID**. The actual template path depends on the view resolver configuration, resources, and stack version—it does not automatically map to a specific JSP file.

If you want to plug views into an existing Spring MVC infrastructure, you can provide an `MvcViewFactoryCreator` bean configured with the appropriate `ViewResolver`s and call `setViewFactoryCreator(...)` in the Java builder.

Distinguish between:

- `ViewFactoryCreator`: assembles view creation/rendering capability for the **definition**.
- `ViewResolver`: maps logical view names to renderers/templates in Spring MVC.
- `FlowHandlerMapping` and `FlowHandlerAdapter`: map **HTTP requests** and delegate handling to `FlowExecutor`. They are not part of the view services list.

### 3.4. `Validator` and `ValidationHintResolver`

When a `view-state` has a `model`, Web Flow can bind and then validate the model before proceeding. The builder lets you configure:

- `setValidator(org.springframework.validation.Validator)`: the validator applied to the model in a view state; you can use `LocalValidatorFactoryBean` to support Jakarta Bean Validation when the stack is compatible.
- `setValidationHintResolver(ValidationHintResolver)`: how hints declared in the flow are translated into validation groups or metadata used during validation.

Example of a flow applying the validation group of the current step:

```xml
<view-state id="enterDetails"
            model="draft"
            validation-hints="'details'">
    <transition on="next" to="review" />
</view-state>
```

The `validation-hints` value is an **expression**; here the string `'details'` is evaluated by the parser and interpreted by the resolver. A default resolver such as `BeanValidationHintResolver` can look up groups from nested types on the model or matching class names. Specific group placement must match the model and Bean Validation version. Hints do not replace declaring constraints themselves.

Web Flow convention-based validation can also exist (for instance, a `validateEnterDetails(...)` method on the model or a dedicated validator); Bean Validation and convention-based validation are not mutually exclusive.

A `cancel` or `back` transition may need:

```xml
<transition on="back" to="previousStep" validate="false" />
<transition on="cancel" to="cancelled" bind="false" />
```

`validate="false"` skips validation for that transition while binding may still run; `bind="false"` skips binding and its associated validation. Choose the right one based on business requirements.

### 3.5. Development Mode

In a development environment, you can enable a mode where Web Flow detects certain changes in definitions and dependent resources and rebuilds them:

```xml
<webflow:flow-builder-services
    id="flowBuilderServices"
    development="true" />
```

With the Java builder:

```java
return getFlowBuilderServicesBuilder()
        .setDevelopmentMode(true)
        .build();
```

In production, `false` is normally recommended: refreshing has overhead, requires observable resource changes, and can complicate behavior for existing executions. Development mode is **not** a user session save/restore mechanism and does not guarantee that every XML edit will automatically fix in-progress executions.

## 4. Configuring FlowBuilderServices in XML

Example of an application registering the `enrollment` flow. The resource path is a typical example for a traditional web application; it can be replaced with an appropriate classpath path when packaging another type of application.

```xml
<!-- Inside a Spring beans configuration with the webflow namespace declared -->
<webflow:flow-registry
    id="flowRegistry"
    flow-builder-services="flowBuilderServices">
    <webflow:flow-location
        path="/WEB-INF/flows/enrollment/enrollment-flow.xml"
        id="enrollment" />
</webflow:flow-registry>

<webflow:flow-builder-services
    id="flowBuilderServices"
    conversion-service="webFlowConversionService"
    validator="flowValidator"
    development="false" />

<bean id="webFlowConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationFormattingService" />
</bean>

<bean id="flowValidator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />

<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry" />
```

In this configuration:

1. `flowRegistry` knows the ID and XML file location.
2. The `flow-builder-services` attribute on the registry points to the bean holding the flow-building policies.
3. `webFlowConversionService` uses `applicationFormattingService` as the underlying service provided by the application; this bean must exist in the context.
4. `flowValidator` is an explicit validator for forms in the flows.
5. `flowExecutor` uses the registry to launch flow executions.

You do not need to declare `expression-parser` or `view-factory-creator` if the builder defaults are already suitable. This configuration style avoids duplicate configuration across multiple flows.

In a complete XML file, compatible `beans`, `webflow` namespaces, and `xsi:schemaLocation` are required. HTTP mapping also requires registering `FlowHandlerMapping` and `FlowHandlerAdapter` in Spring MVC.

## 5. Equivalent Configuration in Java

`AbstractFlowConfiguration` provides dedicated builders for Web Flow. The following pattern demonstrates wiring the registry, builder services, and Spring MVC; `flowValidator` is declared explicitly, while conversion/expression/view use defaults. The imports are Spring Web Flow 3.x APIs used with Spring MVC.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class EnrollmentWebFlowConfiguration extends AbstractFlowConfiguration {

    @Bean
    public LocalValidatorFactoryBean flowValidator() {
        return new LocalValidatorFactoryBean();
    }

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder()
                .setValidator(flowValidator())
                .setDevelopmentMode(false)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices())
                .addFlowLocation(
                        "/WEB-INF/flows/enrollment/enrollment-flow.xml",
                        "enrollment")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry());
        mapping.setOrder(0);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter() {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
```

This is a reference configuration and must be integrated with `DispatcherServlet`, view resolvers, a Bean Validation provider, and actual XML resources. For applications using the default `@Configuration` proxy, calls between bean factory methods are managed by Spring according to configuration class semantics; if you change how beans are declared, check bean lifecycles and inject dependencies explicitly.

If you want custom conversion, replace the builder call with:

```java
return getFlowBuilderServicesBuilder()
        .setConversionService(webFlowConversionService())
        .setValidator(flowValidator())
        .setDevelopmentMode(false)
        .build();
```

This snippet assumes you already have a `webFlowConversionService()` method/bean returning a compatible `org.springframework.binding.convert.ConversionService`, such as `DefaultConversionService` in the previous example.

**Avoid confusing builder names:** `org.springframework.webflow.config.FlowBuilderServicesBuilder` is for Web Flow/Spring MVC; the `org.springframework.faces.config` package has a different builder for JSF integration. Do not blindly copy `JsfViewFactoryCreator` from a JSF example into a Spring MVC-only application.

## 6. Walking Through a Multi-Step Form

Suppose the application defines an `enrollment` flow with this idea:

- `enterDetails`: the user enters an email and start date.
- `review`: review the information.
- `finished`: complete the flow.
- `cancelled`: cancel the operation.

An illustrative XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.enrollment.EnrollmentDraft" />

    <view-state id="enterDetails"
                view="enrollment/form"
                model="draft">
        <binder>
            <binding property="email" required="true" />
            <binding property="startDate" required="true" />
        </binder>
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="enrollment/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="finished" />
    </view-state>

    <end-state id="finished" />
    <end-state id="cancelled" />
</flow>
```

The `EnrollmentDraft` model is a JavaBean with a no-arg constructor, getters/setters for `email` (`String`) and `startDate` (`LocalDate`), and appropriate constraints. If executions are stored in the session or snapshotted, its data must also meet the serialization requirements of the repository mechanism in use. The XML above describes **navigation**, not actual course enrollment business logic; in a real implementation, you should invoke a business service at the confirmation step.

Analysis by phase:

| Moment | Involved Components | What Happens |
| --- | --- | --- |
| When building `enrollment` | XML model builder, flow builder, context, and services | Parses states and expressions; configures view factory and binding/validation strategy |
| When starting execution | `FlowExecutor`, `Flow` | Creates an execution, initializes `draft`, enters `enterDetails` |
| When rendering the form | `ViewFactory`/Spring MVC view | Selects template and displays model properties |
| When the user submits `next` | Binder + `ConversionService` | Converts string inputs to property types, writes to `draft` |
| After binding succeeds | Validator + hint resolver (if used) | Evaluates constraints; errors keep the user on the step to fix them |
| When transition succeeds | `FlowExecution` | Moves to `review`, retaining data for that run |
| When going back/resuming across requests | `FlowExecutionRepository` | Restores execution if a valid key/snapshot remains |

One `FlowBuilderServices` instance can serve multiple definitions. The system does **not** create a new flow-building service instance every time a user clicks `next`. Conversely, `draft` data is maintained within the appropriate execution scope; do not place an editable form object in a singleton Spring bean.

### Checking the Boundary Between Binding and Validation

Suppose `startDate` receives the string `tomorrow`, while the converter only accepts `yyyy-MM-dd`. Binding may fail **before** reaching the future-date constraint check. If the user submits a properly formatted date in the past, type conversion may succeed, and then the validator reports a business error. The two cases require different fixes:

- Parse error: check formatter, locale, `@DateTimeFormat` annotation, and input value.
- Constraint error: check Bean Validation annotations, groups/hints, and business requirements.

## 7. Common Configuration Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `getFlowDefinition("enrollment")` fails during build | File missing, invalid XML, or invalid referenced bean | Resource, namespace/XSD, root exception, and Spring beans |
| App fails to start because `flowBuilderServices` is not found | Registry references wrong bean ID or context configuration order is wrong | Bean name, `flow-builder-services` in registry, `@Bean` |
| Form fails to save `LocalDate` | Web Flow uses a conversion service without an appropriate formatter | `setConversionService(...)`, underlying Spring formatter, locale |
| Form binds, but validation annotations do not run | Missing validator/provider or service not attached properly | `setValidator(...)`, `LocalValidatorFactoryBean`, Bean Validation dependencies |
| Validation groups do not behave as expected | `validation-hints` or resolver does not point to the right group | Expression result type, `BeanValidationHintResolver`/custom resolver |
| Logical view ID does not render | View factory or Spring MVC view resolver is wrong | `MvcViewFactoryCreator`, resolver, and template path |
| XML edited, yet old flow still appears | Definition not refreshed or resource does not support change detection | `development`, deployment, flow holder, and cache |
| Request returns 404 even though flow built | HTTP mapping failed to find a handler | `FlowHandlerMapping`, servlet URL mapping, registry ID |
| Resume loses state after a long period | Execution/session expired or snapshot is gone | Repository, session, snapshot count; do not blame the builder |

Some errors are detected **when creating the definition**; others only appear **when passing through a state**. For instance, a syntactically valid expression can still fail because a method/bean does not match actual runtime data when evaluated.

### 7.1. When Should You Change FlowBuilderServices?

Use `FlowBuilderServices` when you need a shared policy, such as:

- Wizards sharing the same date/time or domain value formatters.
- All form flows needing the same Bean Validation provider or validation group resolution logic.
- All `view-state`s needing a custom view factory mechanism.
- Development environments needing definition refresh enabled.

If the problem is **a transition going to the wrong state**, you usually need to fix the flow XML or event logic. If the problem is **a request not entering the flow**, inspect the MVC handler mapping. If the problem is **failing to resume an execution**, inspect the repository/session. Do not use a change in builder services to patch misplaced responsibilities in other components.

### 7.2. Does Enabling Development Mode Replace Deployment?

No. Development mode helps detect changes in supported resources, but refreshing depends on the resource loading mechanism, application lifecycle, and existing execution state. Production should still have a stable deploy/versioning workflow. If you need to change state structures while users are inside an old flow, consider compatibility between the new definition and stored executions.

## 8. Sensible Testing for Flow-Building Configuration

Testing can be split into three layers:

**Verify context and registry.** Boot a Spring context containing `flowBuilderServices`, `flowRegistry`, XML resources, and dependent services; assert `flowRegistry.containsFlowDefinition("enrollment")` is `true` and `getFlowDefinition("enrollment")` returns a definition with the expected ID. This step catches many configuration errors early.

**Verify flow behavior.** Use Spring Web Flow's execution testing support (such as `AbstractXmlFlowExecutionTests` or the version-appropriate test API) to launch the flow, send the `next` event, and verify states and that invalid forms do not transition.

**Verify HTTP integration.** Run tests with `DispatcherServlet`, `FlowHandlerMapping`, `FlowHandlerAdapter`, view resolvers, and session/repository to verify opening URLs, submitting forms, redirects, and resuming. A test calling only the registry does not prove that the actual page renders.

Example core assertions after bootstrapping the Spring context in a test:

```java
FlowDefinitionRegistry registry =
        context.getBean("flowRegistry", FlowDefinitionRegistry.class);

assertTrue(registry.containsFlowDefinition("enrollment"));
assertEquals(
        "enrollment",
        registry.getFlowDefinition("enrollment").getId());
```

Here `context` is an `ApplicationContext` built by the test fixture, not a variable that magically exists in production. JUnit/Spring imports are also omitted to focus on the assertions. This test does not yet verify conversion or validation; for those services, add postback tests with valid and invalid inputs.

## 9. Design Principles

1. **Separate shared configuration from business journeys.** Builder services choose how to parse/bind/validate/render; XML defines states, events, transitions, and subflows.
2. **Use the right service to handle errors.** Wrong data format → conversion; failed constraints → validation; missing view → view factory/resolver; URL not found → handler mapping.
3. **Respect the Spring MVC contract.** When sharing formatters, connect Spring Binding's conversion service properly to the Spring Core/Formatting foundation; two similarly named interfaces do not substitute for each other directly.
4. **Keep flow definitions independent of executions.** One builder configuration can produce definitions for thousands of executions; form/session data must live in appropriate scopes and repositories.
5. **Account for version differences.** APIs across Spring Web Flow 2.x, 3.x, and 4.x, Jakarta/Javax Validation, Servlet APIs, and view technologies may differ; check the Javadoc for your project's version before copying whole configurations.

### Self-Check Questions

1. How do `FlowBuilderServices` and `FlowBuilderContext` differ in the data they hold?
2. Why can `FlowArtifactFactory` and `MvcViewFactoryCreator` not be considered the same component?
3. Spring MVC accepts the date `2026-12-05` properly, but a flow form reports a conversion error. Which link do you check?
4. A form binds successfully, but `@NotBlank` has no effect. Which component must be configured/checked?
5. Does enabling `development=true` help recover an expired execution? Why or why not?
6. If you want a flow to send a `back` event without validating the current form, should you change builder services or declare it on the transition?

## References

- [Spring Web Flow Reference Guide 3.0 — Flow Registry Options, Configuring Custom FlowBuilder Services](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_configuring_custom_flowbuilder_services)
- [Spring Web Flow 3.0.1 Javadoc — FlowBuilderServicesBuilder (Spring MVC)](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html)
- [Spring Web Flow 3.0.1 Javadoc — FlowBuilderContext](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/builder/FlowBuilderContext.html)
- [Spring Web Flow 3.0.1 Javadoc — FlowArtifactFactory](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/builder/FlowArtifactFactory.html)
- [Spring Web Flow 3.0.1 Javadoc — MvcViewFactoryCreator](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html)
- [Spring Web Flow Reference Guide 3.0 — Binding, Conversion and Validation](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_binding_to_a_model)

This article focuses on flow-building architecture and a representative Spring MVC configuration. Before deploying to a real system, choose compatible versions of Spring Web Flow, Spring Framework, Bean Validation, and view libraries.
