# AbstractFlowConfiguration and the @Bean Methods to Declare

In **Spring Web Flow**, registering a flow XML file is not enough for a browser to execute a multi-step journey. The application also needs a registry holding flow definitions, an executor controlling each run, and integration with Spring MVC's `DispatcherServlet`. With Java configuration, the `AbstractFlowConfiguration` class provides helper methods for building those components.

This lesson in the **System Configuration** chapter guides you through declaring the beans manually with `@Configuration` and `@Bean`, establishing the foundation for states, events, transitions, subflows, form binding, validation, scope/session management, and flow error recovery. The examples use Spring MVC with JSP so you can trace the entire path from HTTP request to flow; applications using Thymeleaf or another view technology can substitute the corresponding `ViewResolver`.

> **Version scope:** `AbstractFlowConfiguration` and its builders were introduced in Spring Web Flow 2.4 and continue into the 3.x line. Choose a Spring Web Flow version compatible with your project's Spring Framework, Servlet API (`javax.*` or `jakarta.*`), and Java versions. These snippets focus on the Web Flow configuration API; they do not automatically turn an MVC application into Spring Boot.

## 1. What Does AbstractFlowConfiguration Actually Provide?

`org.springframework.webflow.config.AbstractFlowConfiguration` is a base class for Java configuration. It implements `ApplicationContextAware` and lets subclasses call the following `protected` methods:

| Inherited Method | Returned Builder Type | Used to Create |
| --- | --- | --- |
| `getFlowDefinitionRegistryBuilder()` | `FlowDefinitionRegistryBuilder` | A registry containing flow definitions with default services |
| `getFlowDefinitionRegistryBuilder(flowBuilderServices)` | `FlowDefinitionRegistryBuilder` | A registry using a customized flow-building service bundle |
| `getFlowExecutorBuilder(flowRegistry)` | `FlowExecutorBuilder` | The engine that launches, resumes, and terminates flows |
| `getFlowBuilderServicesBuilder()` | `FlowBuilderServicesBuilder` | Services for building flows, integrating views, binding, validation, and conversion |

**Common pitfall:** `AbstractFlowConfiguration` **does not automatically declare the beans** `flowRegistry`, `flowExecutor`, or `flowBuilderServices`. The methods above return *builders*; your subclass must call `build()` inside `@Bean` methods so Spring registers the corresponding beans. Simply writing `extends AbstractFlowConfiguration` will not make flow URLs work.

```java
@Configuration
public class WebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation("/WEB-INF/flows/registration/registration-flow.xml",
                                 "registration")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }
}
```

This is the **minimal Web Flow core**: one definition registered under ID `registration` and an executor to run it. However, to handle `GET /registration` through Spring MVC, you must add `FlowHandlerMapping` and `FlowHandlerAdapter`. To reuse MVC's JSP resolver, declare `MvcViewFactoryCreator` and `FlowBuilderServices` and pass them into the registry.

## 2. Complete Java Configuration Example for Spring MVC

Assume the project runs a Servlet application with Spring MVC `DispatcherServlet`. Illustrative directory structure:

```text
src/main/
├── java/com/example/config/
│   ├── WebMvcConfig.java
│   ├── WebFlowConfig.java
│   └── WebAppInitializer.java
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

### 2.1. Configuring WebFlowConfig

Place this class in `com.example.config`, and **load it into the DispatcherServlet WebApplicationContext**. Injecting dependencies via `@Bean` method parameters makes bean relationships explicit and avoids accidentally calling a separate instance.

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

    // Spring MVC resolves view name "registration/enter"
    // to "/WEB-INF/views/registration/enter.jsp".
    @Bean
    public ViewResolver jspViewResolver() {
        InternalResourceViewResolver resolver = new InternalResourceViewResolver();
        resolver.setPrefix("/WEB-INF/views/");
        resolver.setSuffix(".jsp");
        return resolver;
    }

    // Allows Web Flow to use Spring MVC's ViewResolver.
    @Bean
    public MvcViewFactoryCreator mvcViewFactoryCreator(
            @Qualifier("jspViewResolver") ViewResolver jspResolver) {
        MvcViewFactoryCreator creator = new MvcViewFactoryCreator();
        creator.setViewResolvers(Collections.singletonList(jspResolver));
        return creator;
    }

    // Services used when building flow definitions.
    @Bean
    public FlowBuilderServices flowBuilderServices(
            MvcViewFactoryCreator mvcViewFactoryCreator) {
        return getFlowBuilderServicesBuilder()
                .setViewFactoryCreator(mvcViewFactoryCreator)
                .build();
    }

    // Register the flow file with an explicit ID.
    @Bean
    public FlowDefinitionRegistry flowRegistry(
            FlowBuilderServices flowBuilderServices) {
        return getFlowDefinitionRegistryBuilder(flowBuilderServices)
                .addFlowLocation(
                        "/WEB-INF/flows/registration/registration-flow.xml",
                        "registration")
                .build();
    }

    // Controls the lifecycle of flow executions.
    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }

    // Maps HTTP paths to flow IDs in the registry.
    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        mapping.setOrder(0);
        return mapping;
    }

    // Bridge allowing DispatcherServlet to run FlowExecutor.
    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
```

The bean names `flowRegistry` and `flowExecutor` here come from the `@Bean` method names. You can choose other names as long as dependencies are wired properly. `@Qualifier("jspViewResolver")` disambiguates which bean to use when the application defines multiple `ViewResolver` beans.

| `@Bean` | Needed For | What Happens If Missing? |
| --- | --- | --- |
| `flowRegistry` | Storing the `registration` definition and any subflows | Executor has no flow definition to look up by ID |
| `flowExecutor` | Running states, events, and transitions | MVC cannot launch or resume executions |
| `flowHandlerMapping` | Recognizing flow URLs in Spring MVC | `GET /registration` may fall through to 404 or another handler |
| `flowHandlerAdapter` | Dispatching requests from MVC to the executor | Handler is found, but no adapter can process it |
| `jspViewResolver` | Resolving JSPs by logical view name | Views may not be located at the expected path |
| `mvcViewFactoryCreator` | Bridging Web Flow views to MVC | Cannot reuse the configured JSP resolver |
| `flowBuilderServices` | Attaching the view factory and builder services to the registry | Registry falls back to default services without the custom view config above |

The `jspViewResolver`, `mvcViewFactoryCreator`, and `flowBuilderServices` components are **extensions shown for JSP rendering**; the minimal Web Flow engine setup is registry/executor, plus mapping/adapter when receiving requests via MVC. If the application already has an MVC resolver, use the existing bean instead of creating a duplicate.

### 2.2. Ensuring DispatcherServlet Loads the Configuration

In a traditional Servlet application using a Java initializer, you can declare:

```java
package com.example.config;

import org.springframework.web.servlet.support.AbstractAnnotationConfigDispatcherServletInitializer;

public class WebAppInitializer
        extends AbstractAnnotationConfigDispatcherServletInitializer {

    @Override
    protected Class<?>[] getRootConfigClasses() {
        return null; // Separate service/application config if needed.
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

Minimal `WebMvcConfig` example:

```java
package com.example.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration
@EnableWebMvc
public class WebMvcConfig {
    // Add interceptors, formatters, or resource handlers if needed.
}
```

If the project already has a `DispatcherServlet` or uses Spring Boot, simply make sure `WebFlowConfig` is component-scanned or `@Import`ed into **the right Spring MVC application context**. Do not create an extra `DispatcherServlet` just for Web Flow. Some applications use parent/child contexts; `FlowHandlerMapping` and `FlowHandlerAdapter` must be visible to the `DispatcherServlet` context handling that URL.

## 3. Sample Flow to Verify Wiring

**`/WEB-INF/flows/registration/registration-flow.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <view-state id="enter" view="registration/enter">
        <transition on="continue" to="review"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="enter"/>
        <transition on="finish" to="complete"/>
    </view-state>

    <end-state id="complete" view="registration/complete"/>
</flow>
```

The flow begins at `enter`; the **Continue** button fires event `continue` and moves to `review`; from there the user can go back or finish. This example omits data binding so the bean configuration problem remains separate from business logic.

**`/WEB-INF/views/registration/enter.jsp`**:

```jsp
<h1>Registration - Enter Step</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_continue">Continue</button>
</form>
```

**`/WEB-INF/views/registration/review.jsp`**:

```jsp
<h1>Registration - Review Step</h1>
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_finish">Finish</button>
</form>
```

**`/WEB-INF/views/registration/complete.jsp`**:

```jsp
<h1>Registration Complete</h1>
```

The `flowExecutionUrl` variable supplied by Web Flow routes the request back to **the exact current execution**. Button names starting with `_eventId_` indicate which event to fire; for example, `_eventId_finish` matches `on="finish"` in the XML. In applications using Spring Security, every POST form must also carry a CSRF token according to your security setup.

### From HTTP Request to Flow Execution

```mermaid
flowchart LR
    A["GET /registration"] --> B["DispatcherServlet"]
    B --> C["FlowHandlerMapping"]
    C --> D["FlowDefinitionRegistry"]
    B --> E["FlowHandlerAdapter"]
    E --> F["FlowExecutor"]
    F --> D
    D --> G["registration-flow.xml"]
    F --> H["enter / review / complete"]
    H --> I["MvcViewFactoryCreator"]
    I --> J["JSP ViewResolver"]
```

Open `GET /registration` (plus the context path if configured) to launch the flow. `FlowHandlerMapping` resolves the ID `registration`; `FlowHandlerAdapter` invokes `FlowExecutor`; the executor retrieves the definition from the registry, creates an execution, and renders `registration/enter`. When the user submits an event, the adapter resumes the corresponding execution, the engine applies the transition, and the target state is rendered.

Do not confuse the **flow ID** (`registration`, identifying the type of journey) with the **flow execution key** (identifying a specific in-progress run, tied to the user's URL/session). Multiple sessions can run the same `registration` definition concurrently while holding different in-progress states.

## 4. Extending @Beans for Real-World Applications

A multi-step journey typically grows to include branching conditions, binding/validation, and subflows. You do not need to move all navigation logic into controllers; configure shared services in Java and declare states/transitions in the flow.

### 4.1. Form Binding and Validation

`FlowBuilderServices` supports configuring type conversion services, expression parsers, validators, and the view factory. For example, the builder provides:

| Extension | Purpose |
| --- | --- |
| `setViewFactoryCreator(mvcViewFactoryCreator)` | Use Spring MVC resolvers/views |
| `setConversionService(customConversionService)` | Handle dates, currencies, enums, or domain types |
| `setValidator(customValidator)` | Supply a custom validator if the application has specific needs |
| `setValidationHintResolver(customHintResolver)` | Customize how validation groups are resolved per action |
| `setDevelopmentMode(true)` | Automatically detect flow definition changes during development |

When adding a validator, pass your project's actual `Validator` or conversion service into the `@Bean` method parameter and set it on the builder before calling `build()`. For form models, a flow can declare a `flowScope` variable and bind it with `view-state model="..."`; when a transition event arrives, binding and validation run according to configuration. Validation should only check input data; writing business data typically belongs in a service bean called by an appropriate action.

Do not leave `setDevelopmentMode(true)` enabled by default in production; that setting is intended for development when you want flow XML edits picked up automatically.

### 4.2. FlowExecutor and Session Scope

`FlowExecutor` is responsible for launching and resuming executions; Web Flow manages execution state through the appropriate repository, conversation, and session mechanisms. If a user closes the page, returns after session expiration, or uses an old execution key, a resume request may fail to restore as expected.

Advanced executor options live on `FlowExecutorBuilder`, such as registering a `FlowExecutionListener` to observe lifecycle events or tuning execution/snapshot storage policies. These options are not required beans for the initial example. When adding logging or persistence integration, configure them based on business requirements and test multi-tab, Back-button, and Refresh behavior.

Avoid storing mutable form data in fields of singleton `@Bean`s. Data belonging to a journey should be placed in an appropriate Web Flow scope such as `flowScope`; screen-only data can use `viewScope`, while session-wide data should weigh `sessionScope` lifetime and concurrency conflicts carefully.

### 4.3. Registering Multiple Flows and Subflows

If the registration process calls an information verification flow as a subflow, **the subflow definition must also be discoverable by the registry**:

```java
@Bean
public FlowDefinitionRegistry flowRegistry(
        FlowBuilderServices flowBuilderServices) {
    return getFlowDefinitionRegistryBuilder(flowBuilderServices)
            .addFlowLocation(
                    "/WEB-INF/flows/registration/registration-flow.xml",
                    "registration")
            .addFlowLocation(
                    "/WEB-INF/flows/verification/verification-flow.xml",
                    "verification")
            .build();
}
```

The parent flow definition can then use `<subflow-state subflow="verification">` and declare transitions based on subflow outcomes. `flowRegistry` is where flows are located; subflow invocation, inputs/outputs, and transitions remain defined in the journey's XML.

### 4.4. HandlerMapping Order

The `mapping.setOrder(0)` value on `FlowHandlerMapping` affects handler lookup order in Spring MVC. If a controller's `@RequestMapping("/registration")` also uses this path, the two mechanisms can compete for the same URL. Choose unique paths for flows and verify mapping precedence rather than relying on an untested default order.

## 5. Self-Checking Configuration and Troubleshooting

After the application starts, check along the dependency chain:

1. **Context:** `WebFlowConfig` is loaded within `DispatcherServlet`'s visibility; all of its beans are created successfully.
2. **Registry:** `flowRegistry` loads `/WEB-INF/flows/registration/registration-flow.xml` under ID `registration`.
3. **Executor:** the `flowExecutor` bean references the right registry and initializes without error.
4. **MVC:** `FlowHandlerMapping` and `FlowHandlerAdapter` are present, and `/registration` falls under the servlet mapping.
5. **View:** the resolver resolves to the JSPs in `/WEB-INF/views/registration/`; all three views exist.
6. **Journey:** events `continue → review`, `back → enter`, and `finish → complete` work; test opening a new tab and resuming from an older URL.

| Symptom | Where to Check |
| --- | --- |
| `NoSuchBeanDefinitionException` for registry/executor | Missing `@Bean`, `WebFlowConfig` not loaded, or beans in the wrong context scope |
| Registry cannot find the flow | File path, filename, WAR deployment location, or ID passed to `addFlowLocation` |
| `GET /registration` returns 404 | `DispatcherServlet` not mapped to the URL, missing `FlowHandlerMapping`, or mismatched flow ID |
| MVC cannot find an adapter for the handler | Missing `FlowHandlerAdapter` or bean placed in a different context |
| JSP fails to render | Wrong view name, `jspViewResolver`, `MvcViewFactoryCreator`, or JSP file path |
| Button click stays on the same state | Wrong `_eventId_*` name, missing matching transition, or form not POSTing to `flowExecutionUrl` |
| Cannot resume a previous session | Stale flow execution key, session timeout, flow already ended, or repository/snapshot policy issue |
| Multiple handlers match the same URL | Conflict between controller and flow or incorrect `HandlerMapping` order |

**Layered testing:** first confirm the registry loads definitions; next verify `DispatcherServlet` selects the right handler and adapter; only then inspect events, model binding, validation, session state, and exception recovery. This order keeps you from editing flow XML when the real problem is an unloaded bean.

## 6. Summary and Reference Documentation

`AbstractFlowConfiguration` is a **configuration toolkit**, not an auto-enabled complete setup. With Java config, the two foundational `@Bean`s are `FlowDefinitionRegistry` and `FlowExecutor`; integrating HTTP via Spring MVC adds `FlowHandlerMapping` and `FlowHandlerAdapter`. `FlowBuilderServices` and `MvcViewFactoryCreator` let you customize views, binding, validation, and presentation integration. Once the beans are wired properly, a multi-step journey can grow into multiple states, transitions, and subflows without scattering navigation across standalone controllers.

Official references:

- [Spring Web Flow Reference Guide – System Setup](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#system-setup) – Java configuration, registry, executor, and flow-building services.
- [Spring Web Flow Reference Guide – Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#spring-mvc-integration) – mapping, adapter, and view handling mechanisms.
- [JavaDoc AbstractFlowConfiguration](https://docs.spring.io/spring-webflow/docs/3.0.x/api/org/springframework/webflow/config/AbstractFlowConfiguration.html) – builder methods of the base class.
