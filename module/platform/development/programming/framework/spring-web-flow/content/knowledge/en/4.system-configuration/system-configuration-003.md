# Creating FlowBuilderServices with Java Configuration

## 1. Why Does Spring Web Flow Need FlowBuilderServices?

In a **Spring Web Flow** application, a process such as account registration, checkout, or application approval may span multiple screens. Each screen is a `view-state`; the user raises an `event` to trigger a `transition` to the next state, go back, or call a `subflow`. When a flow definition file is loaded, Web Flow must know how to parse expressions, build views, convert form data, and apply validation.

**`FlowBuilderServices`** (type `org.springframework.webflow.engine.builder.support.FlowBuilderServices`) bundles the services that support **building flow definitions**. In Java configuration, you typically create this bean using `getFlowBuilderServicesBuilder()` inherited from `AbstractFlowConfiguration`, then pass it into the `FlowDefinitionRegistry` builder.

Here is the foundational relationship:

```mermaid
flowchart TD
    MVC["Spring MVC ViewResolver"] --> VFC["MvcViewFactoryCreator"]
    VFC --> FBS["FlowBuilderServices"]
    CONV["ConversionService / Validator (optional)"] --> FBS
    FBS --> REG["FlowDefinitionRegistry"]
    FILE["XML flow definitions"] --> REG
    REG --> EXEC["FlowExecutor"]
    EXEC --> RUNTIME["Flow execution: state / event / transition"]
```

`FlowBuilderServices` is **not** `FlowExecutor`:

| Component | Primary Responsibility | When Does It Participate? |
| --- | --- | --- |
| `FlowBuilderServices` | Provides services for compiling/building flow definitions, such as view creation and conversion | When the registry builds or loads flows |
| `FlowDefinitionRegistry` | Stores and looks up `FlowDefinition` instances by ID | When loading and locating flows |
| `FlowExecutor` | Launches, restores, resumes, and ends an execution | When users interact with a flow |
| `FlowHandlerMapping` | Maps URLs in Spring MVC to registered flows | When MVC receives a request |
| `FlowHandlerAdapter` | Translates an MVC request into actions on `FlowExecutor` | When MVC processes a flow request |

The key point is that **registering a `FlowBuilderServices` bean alone is not enough for a flow to work**. The registry must be built with `getFlowDefinitionRegistryBuilder(flowBuilderServices)`, and to handle HTTP requests, MVC also needs the mapping and adapter.

## 2. How to Create a Basic FlowBuilderServices Bean

`AbstractFlowConfiguration` (in package `org.springframework.webflow.config`) provides builders for Java configuration. Simplest example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;

@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowBuilderServices flowBuilderServices() {
        return getFlowBuilderServicesBuilder().build();
    }
}
```

Calling `build()` produces the object Spring registers under the name `flowBuilderServices`. The snippet above uses the builder's default values. It is useful for understanding bean creation, but in Spring MVC applications using JSP or Thymeleaf, you usually need to specify a **view factory** so Web Flow shares MVC's `ViewResolver`.

Two common configuration levels:

| Case | Configuration |
| --- | --- |
| Use defaults to test service initialization | `getFlowBuilderServicesBuilder().build()` |
| Use Spring MVC's view resolver | `getFlowBuilderServicesBuilder().setViewFactoryCreator(mvcViewFactoryCreator).build()` |

You can add `setDevelopmentMode(true)` during development to pick up flow definition changes automatically; **do not enable it by default in production**. For specialized type conversion and validation, configure the additional services supported by your version of Spring Web Flow.

## 3. Complete Java Configuration Example with Spring MVC and JSP

Assume the application has registration input and confirmation pages at `/registration`. The goal is to configure the following beans:

1. `jspViewResolver`: resolves JSP paths.
2. `mvcViewFactoryCreator`: exposes Spring MVC views to Web Flow.
3. `flowBuilderServices`: uses the view factory from step 2.
4. `flowRegistry`: loads the flow XML definition file using those builder services.
5. `flowExecutor`: executes flows in the registry.
6. `flowHandlerMapping` and `flowHandlerAdapter`: integrate the flow with `DispatcherServlet`.

### 3.1. WebFlowConfig.java

This example uses the API of a Spring Web Flow release that supports `AbstractFlowConfiguration`. Your Spring Framework, Spring Web Flow, and Servlet API dependencies must be **mutually compatible versions**; if you use Spring Web Flow 2.x in a `javax.servlet` application, do not copy those dependencies verbatim to a `jakarta.servlet` stack.

```java
package com.example.config;

import java.util.Collections;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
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

    // Configure where the JSP pages used by the flow live.
    @Bean
    public ViewResolver jspViewResolver() {
        InternalResourceViewResolver resolver =
                new InternalResourceViewResolver();
        resolver.setPrefix("/WEB-INF/views/");
        resolver.setSuffix(".jsp");
        return resolver;
    }

    // Let Web Flow create views through Spring MVC's ViewResolver.
    @Bean
    public MvcViewFactoryCreator mvcViewFactoryCreator(
            @Qualifier("jspViewResolver") ViewResolver jspViewResolver) {
        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(
                Collections.singletonList(jspViewResolver));
        return creator;
    }

    // Central bean of this lesson.
    @Bean
    public FlowBuilderServices flowBuilderServices(
            MvcViewFactoryCreator mvcViewFactoryCreator) {
        return getFlowBuilderServicesBuilder()
                .setViewFactoryCreator(mvcViewFactoryCreator)
                .build();
    }

    // Register the flow file using the services created above.
    @Bean
    public FlowDefinitionRegistry flowRegistry(
            FlowBuilderServices flowBuilderServices) {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices)
                .addFlowLocation(
                        "/WEB-INF/flows/registration/registration-flow.xml",
                        "registration")
                .build();
    }

    // Manage the lifecycle of flow executions.
    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }

    // Let Spring MVC recognize the /registration URL as a flow.
    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        mapping.setOrder(0);
        return mapping;
    }

    // Let Spring MVC dispatch requests to FlowExecutor.
    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
```

**Two critical lines to understand:**

```java
// 1. Builder services know how to create views.
return getFlowBuilderServicesBuilder()
        .setViewFactoryCreator(mvcViewFactoryCreator)
        .build();

// 2. The registry uses those exact builder services when loading XML.
return getFlowDefinitionRegistryBuilder(flowBuilderServices)
        .addFlowLocation("/WEB-INF/flows/registration/registration-flow.xml",
                         "registration")
        .build();
```

If you accidentally change the second call to `getFlowDefinitionRegistryBuilder()`, the registry will use a default services instance instead of your customized `flowBuilderServices`. As a result, the bean still exists in the context, yet your custom JSP configuration may not be used as expected.

### 3.2. DispatcherServlet Must See the Web Flow Beans

In a Java-configured Spring MVC application using `AbstractAnnotationConfigDispatcherServletInitializer`, you can load `WebFlowConfig` alongside the MVC configuration:

```java
package com.example.config;

import org.springframework.web.servlet.support.AbstractAnnotationConfigDispatcherServletInitializer;

public class WebAppInitializer
        extends AbstractAnnotationConfigDispatcherServletInitializer {

    @Override
    protected Class<?>[] getRootConfigClasses() {
        return null;
    }

    @Override
    protected Class<?>[] getServletConfigClasses() {
        return new Class<?>[] { WebMvcConfig.class, WebFlowConfig.class };
    }

    @Override
    protected String[] getServletMappings() {
        return new String[] { "/" };
    }
}
```

```java
package com.example.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration
@EnableWebMvc
public class WebMvcConfig {
}
```

If the application already uses Spring Boot or already has a `DispatcherServlet`, use component scanning or `@Import` appropriate for the existing context. The practical requirement is that `FlowHandlerMapping` and `FlowHandlerAdapter` must be accessible to the `DispatcherServlet` handling the URL.

### 3.3. Resource File Structure

```text
src/main/
├── java/com/example/config/
│   ├── WebAppInitializer.java
│   ├── WebMvcConfig.java
│   └── WebFlowConfig.java
└── webapp/WEB-INF/
    ├── flows/
    │   └── registration/
    │       └── registration-flow.xml
    └── views/
        └── registration/
            ├── enter.jsp
            ├── review.jsp
            └── complete.jsp
```

## 4. A Small Flow to Verify FlowBuilderServices

**`/WEB-INF/flows/registration/registration-flow.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <view-state id="enter" view="registration/enter">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="enter"/>
        <transition on="confirm" to="complete"/>
    </view-state>

    <end-state id="complete" view="registration/complete"/>
</flow>
```

With the `InternalResourceViewResolver` from Section 3, the view name `registration/enter` maps to `/WEB-INF/views/registration/enter.jsp`. This is the direct result of the chain `ViewResolver → MvcViewFactoryCreator → FlowBuilderServices → flowRegistry`.

**`enter.jsp`**:

```jsp
<h1>Enter Information</h1>
<form action="${flowExecutionUrl}" method="post">
    <button type="submit" name="_eventId_next">Continue</button>
</form>
```

**`review.jsp`**:

```jsp
<h1>Confirm</h1>
<form action="${flowExecutionUrl}" method="post">
    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_confirm">Finish</button>
</form>
```

**`complete.jsp`**:

```jsp
<h1>Registration Process Complete</h1>
```

`flowExecutionUrl` is the URL to resume **the current execution**, provided to the view by Web Flow. A button named `_eventId_next` fires event `next` to trigger the matching transition; `_eventId_confirm` fires event `confirm`. In a system with CSRF protection enabled, POST forms must include a CSRF token according to your Spring Security configuration.

Processing sequence:

```mermaid
sequenceDiagram
    participant U as Browser
    participant M as DispatcherServlet
    participant H as Mapping/Adapter
    participant E as FlowExecutor
    participant R as FlowDefinitionRegistry
    U->>M: GET /registration
    M->>H: Find flow handler
    H->>E: Launch flow
    E->>R: Get registration definition
    R-->>E: enter / review / complete
    E-->>U: Render enter.jsp
    U->>M: POST event next + execution key
    M->>H: Select flow handler
    H->>E: Resume flow
    E-->>U: Render review.jsp
```

This diagram clarifies the separation of responsibilities: builder services participate in **preparing definitions** and setting up the view factory; when the user fires an event, **FlowExecutor** continues running the flow based on the definition managed by the registry.

## 5. Customizing FlowBuilderServices as the Application Grows

### 5.1. ViewFactoryCreator and Multiple ViewResolvers

`MvcViewFactoryCreator` accepts a list of Spring MVC `ViewResolver`s. If the application already has a JSP or Thymeleaf resolver bean, reuse that resolver instead of creating two competing ones. Resolver ordering and view resolution capability matter when combining multiple UI technologies.

```java
@Bean
public MvcViewFactoryCreator mvcViewFactoryCreator(
        @Qualifier("jspViewResolver") ViewResolver jspResolver) {
    MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
    creator.setViewResolvers(Collections.singletonList(jspResolver));
    return creator;
}
```

If a template engine provides its own Spring MVC `ViewResolver`—such as Thymeleaf—you can pass that resolver into `MvcViewFactoryCreator`. Keep the view paths in your XML consistent with your actual resolver configuration.

### 5.2. ConversionService for Form Binding

HTML forms submit data primarily as strings. When a form binds to a model object containing `LocalDate`, `BigDecimal`, or a domain value type, Web Flow needs a conversion service to convert values to the property types.

Some Spring Web Flow versions use the **Spring Binding** conversion service (for example `org.springframework.binding.convert.service.DefaultConversionService`); do not assume you can substitute `org.springframework.core.convert.ConversionService` directly, as the two APIs may differ. Check the `setConversionService(...)` signature and package in your version.

Configuration concept:

```java
// Inside @Bean flowBuilderServices(...), once you have a conversion service
// compatible with Spring Web Flow:
return getFlowBuilderServicesBuilder()
        .setViewFactoryCreator(mvcViewFactoryCreator)
        .setConversionService(webFlowConversionService)
        .build();
```

This illustrates **an extension hook**, where `webFlowConversionService` is a compatible bean created and registered by your project; it is not a built-in framework bean name. In practice, register converters/formatters for your data types and test invalid inputs.

### 5.3. Validation: Separating Engine Configuration from Business Rules

A form model object can be declared in flow XML:

```xml
<var name="registrationForm" class="com.example.flow.RegistrationForm"/>

<view-state id="enter"
            view="registration/enter"
            model="registrationForm">
    <transition on="next" to="review"/>
</view-state>
```

The snippet above is an **excerpt** placed inside `<flow>`, not a standalone XML file. Inputs are bound to `registrationForm` by the view state; model/transition validation should follow per-step rules. You can configure a compatible validator at the services layer or declare model validation according to your version's API. Do not put business persistence logic such as saving orders, creating accounts, or updating the database directly inside a validator.

| Responsibility | Appropriate Place |
| --- | --- |
| Converting form strings into typed values | Conversion service |
| Checking formats, required fields, cross-field constraints | Validator and flow validation rules |
| Deciding which state to move to next | Transitions / decision states |
| Invoking business logic or persisting data | Spring service called by the flow/action |
| Storing data across a journey | `flowScope` / flow model |

Only add validator or converter beans when there is a clear use case; a basic configuration does not require all of these extensions.

### 5.4. Development Mode and Runtime Environments

While developing flow XML files, you can enable:

```java
@Bean
public FlowBuilderServices flowBuilderServices(
        MvcViewFactoryCreator mvcViewFactoryCreator) {
    return getFlowBuilderServicesBuilder()
            .setViewFactoryCreator(mvcViewFactoryCreator)
            .setDevelopmentMode(true)
            .build();
}
```

Development mode is intended for development; in production, configure it appropriately to avoid overhead or unintended behavior from reloading flow definitions. If controlled by Spring profiles, enable it only in your project's development profile.

### 5.5. Scopes, Sessions, and Execution Restoration

`FlowBuilderServices` does not manage active executions in place of `FlowExecutor`. Data in `flowScope` or `viewScope` is managed by Web Flow along the appropriate lifecycle; expired sessions, invalid execution keys, or already-ended flows can all prevent an old request from resuming. Execution storage policies, listeners, repositories, and error handling are tuned in the executor/application infrastructure—not by registering a new `FlowBuilderServices` per user.

**Never store mutable in-progress form data in fields of a singleton `@Configuration` or singleton service.** Each user needs state scoped to their own execution.

## 6. Common Configuration Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `FlowBuilderServices` bean exists, yet views still use default configuration | Registry was built without passing custom services | Check `getFlowDefinitionRegistryBuilder(flowBuilderServices)` |
| `GET /registration` returns 404 | Mapping absent from MVC context, mismatched ID, or servlet mapping mismatch | Check `FlowHandlerMapping`, `DispatcherServlet`, and flow ID |
| JSP not found error | View name and resolver do not match | Compare `view="registration/enter"` with resolver prefix/suffix |
| Flow XML loading error | Registry points to wrong path, or invalid flow XML | Check `addFlowLocation(...)` and packaged file inside WAR |
| Button click does not advance | Event does not match transition or form POSTs to wrong execution | Check `_eventId_*`, `on="..."`, and `flowExecutionUrl` |
| Form type conversion fails | Converter not registered or wrong conversion service type | Check field types, converters, and matching API signature |
| Validation does not run as expected | Model not declared or validation setup incompatible with state | Check `model`, form object, and validator |
| Multiple `ViewResolver` or `HandlerMapping` beans compete for the same URL/view | Duplicate config, unclear mapping/resolver order | Inspect actual beans, controller URLs, and `order` values |
| Returning after a long pause fails to resume | Session/flow execution expired or stale key | Handle recovery errors and guide the user to restart the flow |

### Ordered Verification Checklist

1. **Context startup:** confirm `WebFlowConfig` and its `@Bean`s initialize cleanly.
2. **Dependency wiring:** `flowBuilderServices` holds the expected view factory; `flowRegistry` was created with that bean.
3. **Flow loading:** the registry contains the `registration` definition and reads the XML file.
4. **MVC routing:** `GET /registration` reaches `FlowHandlerMapping`/`FlowHandlerAdapter`.
5. **View rendering:** `enter.jsp` renders; test `next`, `back`, and `confirm` events.
6. **Edge cases:** submit malformed form data, expire the session, open two tabs, and test an old execution URL to verify recovery behavior.

## 7. Practice Exercise

You have a `checkout` flow with two screens, `shipping` and `review`. The project already defines a `thymeleafViewResolver` bean. Design the Java configuration yourself:

- Reuse the existing `thymeleafViewResolver` bean in `MvcViewFactoryCreator`.
- Create `flowBuilderServices` via `getFlowBuilderServicesBuilder()` and pass the view factory to the builder.
- Register `/WEB-INF/flows/checkout/checkout-flow.xml` under ID `checkout` via `getFlowDefinitionRegistryBuilder(flowBuilderServices)`.
- Configure `flowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter` so `GET /checkout` works.
- Verify the `next` and `back` events as well as session expiration behavior.

**Completion criteria:** the application opens the initial screen properly, events transition states according to the XML, views are rendered by MVC's active resolver, and each browser maintains its own execution. If `GET /checkout` returns 404, check mapping/registry first; if only rendering fails, check the view factory/resolver first.

## 8. Key Takeaways

- `FlowBuilderServices` is a **service bundle for building flow definitions**, typically created via a `@Bean` method in a subclass of `AbstractFlowConfiguration`.
- To reuse Spring MVC views, wire `MvcViewFactoryCreator` into `getFlowBuilderServicesBuilder().setViewFactoryCreator(...)`.
- Then **you must pass those exact services into** `getFlowDefinitionRegistryBuilder(flowBuilderServices)` before registering flow XML files.
- `FlowExecutor` runs states, events, and transitions; `FlowHandlerMapping` and `FlowHandlerAdapter` allow `DispatcherServlet` to receive and execute requests.
- When journeys involve forms, add conversion, validation, and scopes as needed. For session recovery failures, inspect runtime/execution configuration rather than only adjusting the builder.

Together, these steps establish a clean configuration foundation for building multi-step web journeys with form binding, validation, and subflows—without scattering navigation logic across multiple Spring MVC controllers.
