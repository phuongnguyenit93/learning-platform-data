# AbstractFacesFlowConfiguration and Equivalent Java Configuration

## 1. Why is dedicated configuration needed for Jakarta Faces?

**Spring Web Flow** models multi-step journeys through **states**, **events**, **transitions**, and **subflows**. In a service registration wizard, Web Flow decides when to move from the details entry page to the confirmation page, when to go back, and when to finish. **Jakarta Faces** (formerly JSF) manages the UI component tree, Facelets (`.xhtml`), form conversion, validation, postbacks, and Ajax.

When combining these two technologies with Spring MVC, a request to a flow usually travels through `DispatcherServlet`, while Faces components still need a `FacesContext` and the Jakarta Faces lifecycle. Merely declaring `FlowExecutor` or merely adding `FacesServlet` is not enough: the application must **wire the flow-building, lifecycle, and HTTP adapter components built for Faces**.

`org.springframework.faces.config.AbstractFacesFlowConfiguration` is the base class for writing `@Configuration`-style Java configuration for Web Flow in a JSF environment. It provides specialized builders for:

- `FlowDefinitionRegistry`: registers flow definition files and looks them up by ID.
- `FlowExecutor`: launches and resumes flow executions.
- `FlowBuilderServices`: configures flow-building services, especially the **JSF view factory**.
- Mechanism for **serving JSF resources** (component library CSS, JavaScript, images) within Spring MVC.

> **Core goal:** Use `AbstractFacesFlowConfiguration` to assemble the proper Spring Faces ecosystem instead of copying a Spring MVC/JSP configuration verbatim and expecting Facelets to work automatically.

This lesson belongs to the **JSF Integration** chapter of the `SPRING_WEB_FLOW` module. It connects to Spring MVC configuration, form binding/validation, scope and session management, Ajax, testing, and execution recovery on errors.

### What will you be able to do after this lesson?

1. Distinguish `AbstractFacesFlowConfiguration` from `AbstractFlowConfiguration` and same-named builders.
2. Write Java configuration registering `FlowBuilderServices`, `FlowDefinitionRegistry`, `FlowExecutor`, and `FlowFacesContextLifecycleListener`.
3. Connect `FlowHandlerMapping` with `JsfFlowHandlerAdapter` instead of the standard MVC adapter.
4. Understand the JSF resource handler beans registered automatically by the base class and when extra configuration is needed.
5. Bootstrap `DispatcherServlet` and `FacesServlet` using Java or equivalent Servlet configuration.
6. Create a flow using Facelets, translate action outcomes into events, and test the main execution paths.

## 2. Architecture: which layers does Java configuration wire together?

```mermaid
flowchart TD
    Browser["Browser: GET/POST /spring/registration"] --> DS["DispatcherServlet"]
    DS --> FM["FlowHandlerMapping"]
    FM --> FA["JsfFlowHandlerAdapter"]
    FA --> FE["FlowExecutor"]
    FE --> FR["FlowDefinitionRegistry"]
    FR --> XML["registration-flow.xml"]
    FE --> REPO["FlowExecutionRepository"]
    FE --> LIS["FlowFacesContextLifecycleListener"]
    LIS --> FC["FlowFacesContext"]
    FBS["JSF-specific FlowBuilderServices"] --> FR
    FC --> VF["JsfViewFactory / JsfView"]
    VF --> XHTML["Facelets: enterDetails.xhtml"]
    XHTML --> Browser
    Browser --> RES["JSF resource URL"]
    RES --> RH["JsfResourceRequestHandler"]
```

The diagram depicts **roles and dependencies**, not necessarily the exact order of every internal call. A flow may pass through multiple action/decision states before rendering a view. Definition loading may also be deferred until first lookup.

| Component | Role | Provided/configured by? |
| --- | --- | --- |
| `AbstractFacesFlowConfiguration` | Java config base class providing builders and JSF resource infrastructure | `spring-faces` |
| `FlowBuilderServices` | Defines expression parsing, conversion, JSF view creation, and validation | Java `@Bean` / JSF builder |
| `FlowDefinitionRegistry` | Binds flow IDs to XML resources | Java `@Bean` |
| `FlowExecutor` | Launches/resumes/refreshes executions against the registry | Java `@Bean` |
| `FlowFacesContextLifecycleListener` | Manages `FacesContext` for each Web Flow request | Registered on the executor |
| `FlowHandlerMapping` | Matches URLs whose ID corresponds to a flow | Spring MVC Web Flow |
| `JsfFlowHandlerAdapter` | Dispatches requests to the executor; handles JSF Ajax | Spring Faces |
| `JsfResourceRequestHandler` | Serves resources via the JSF ResourceHandler | Auto-registered by the base class |
| `FacesServlet` | Bootstraps the JSF runtime | Servlet container |
| `DispatcherServlet` | Entry point for flow URLs | Spring MVC / Servlet container |

**Key distinction:** Base-class support for **resource requests** does not mean flow requests are automatically wired to `JsfFlowHandlerAdapter`. These two HTTP routes serve different purposes and both must be configured properly.

## 3. How does AbstractFacesFlowConfiguration differ from AbstractFlowConfiguration?

| Aspect | `AbstractFacesFlowConfiguration` | `AbstractFlowConfiguration` |
| --- | --- | --- |
| Package | `org.springframework.faces.config` | `org.springframework.webflow.config` |
| Primary use case | Web Flow with Jakarta Faces UI components | Web Flow with standard Spring MVC views |
| Builder services | `org.springframework.faces.config.FlowBuilderServicesBuilder` | `org.springframework.webflow.config.FlowBuilderServicesBuilder` |
| Default ViewFactoryCreator in respective builder | `JsfViewFactoryCreator` | MVC view factory |
| JSF resources infrastructure | Pre-registered beans included | Does not add JSF resources automatically |
| Needs FacesContext listener? | **Yes**, must still be registered on executor | Not used in plain MVC |
| Handler adapter when using Faces | `JsfFlowHandlerAdapter` | Standard MVC `FlowHandlerAdapter` |

The two base classes are **two distinct classes**; do not treat `AbstractFacesFlowConfiguration` merely as an alias or subclass of `AbstractFlowConfiguration`. Choosing the **right builder package** is critical; both `FlowBuilderServicesBuilder` classes share the same name yet have different defaults.

### 3.1. Builders provided by the base class

The Spring Web Flow 3.0 Javadoc describes these protected methods:

```java
// Abbreviated signatures for architectural reading:
getFlowExecutorBuilder(FlowDefinitionLocator flowRegistry)

getFlowDefinitionRegistryBuilder()

getFlowDefinitionRegistryBuilder(
    FlowBuilderServices flowBuilderServices)

getFlowBuilderServicesBuilder()
```

The builders return configured instances once `build()` is called. These methods only construct **builders**; they do not automatically scan all flows or generate new flow definitions.

### 3.2. Inherited infrastructure beans

`AbstractFacesFlowConfiguration` defines `@Bean` factory methods such as:

```text
jsrResourceHandlerMapping()
jsfResourceRequestHandler()
httpRequestHandlerAdapter()
```

They serve JSF resource URLs via Spring MVC, where the mapping can handle paths like `/jakarta.faces.resource/**` on a Jakarta stack. The base class is not `FacesServlet` and does not replace bootstrapping the JSF runtime.

**Do not redeclare these same resource beans yourself** unless you already understand the active configuration and have a real need to customize them. Adding manual mappings that collide with those created by the base class can route resource requests to the wrong handler or cause bean name conflicts.

## 4. Prerequisites before using Java configuration

The configurations in this lesson illustrate **Spring Web Flow 3.0.x**:

- Java 17 or higher, Spring Framework 6 or higher.
- Jakarta Faces/JSF **4.0 or higher**.
- Servlet container compatible with the chosen Spring and Jakarta Faces libraries.
- `spring-faces` on the same release as `spring-webflow`; a Jakarta Faces implementation such as Mojarra or Apache MyFaces.
- Spring MVC present to route requests through `DispatcherServlet`.

With Maven, an example integration dependency group:

```xml
<!-- Choose the same version for both Web Flow modules. -->
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>3.0.2</version>
</dependency>
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-faces</artifactId>
    <version>3.0.2</version>
</dependency>
```

The version above follows the 3.0.2 documentation and **does not claim to be the latest release**. In applications using a BOM/dependency management, keep a single source of truth for versions. JSF API/implementation, Servlet API, and Bean Validation provider must match the deployment environment; do not load Mojarra and MyFaces side by side.

**Signs of mismatched dependencies:** `ClassNotFoundException`/`NoClassDefFoundError` referencing `javax.faces` in a `jakarta.faces` app; using JSF 2.x sample code/config without migrating packages; or adding `spring-faces` at a different version from Web Flow.

## 5. Complete Java configuration: registry, services, executor, and MVC bridge

Example configuring a `registration` flow backed by `/WEB-INF/flows/registration/registration-flow.xml`. It uses `@Bean` methods to make every dependency explicit.

```java
package com.example.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.faces.config.AbstractFacesFlowConfiguration;
import org.springframework.faces.webflow.FlowFacesContextLifecycleListener;
import org.springframework.faces.webflow.JsfFlowHandlerAdapter;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class RegistrationFacesFlowConfig
        extends AbstractFacesFlowConfiguration {

    @Bean
    public FlowBuilderServices facesFlowBuilderServices() {
        // JSF-specific builder, defaults to JsfViewFactoryCreator.
        return getFlowBuilderServicesBuilder()
                .setDevelopmentMode(false)
                .build();
    }

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        // Explicit ID avoids relying on filename-derived ID conventions.
        return getFlowDefinitionRegistryBuilder(facesFlowBuilderServices())
                .addFlowLocation(
                    "/WEB-INF/flows/registration/registration-flow.xml",
                    "registration")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        // Listener maintains an appropriate FacesContext for each flow request.
        return getFlowExecutorBuilder(flowRegistry())
                .addFlowExecutionListener(
                    new FlowFacesContextLifecycleListener())
                .build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping() {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry());
        mapping.setOrder(0);
        return mapping;
    }

    @Bean
    public JsfFlowHandlerAdapter jsfFlowHandlerAdapter() {
        JsfFlowHandlerAdapter adapter = new JsfFlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor());
        return adapter;
    }
}
```

### Why does this pattern work?

1. `facesFlowBuilderServices()` uses the **JSF builder** from `AbstractFacesFlowConfiguration`, so view-states receive the proper `JsfViewFactoryCreator`.
2. `flowRegistry()` attaches those services to the registry and assigns ID `registration` to the XML resource.
3. `flowExecutor()` registers `FlowFacesContextLifecycleListener` to manage `FacesContext` across Web Flow requests.
4. `flowHandlerMapping()` maps paths matching flow IDs to the flow handler.
5. `jsfFlowHandlerAdapter()` handles flow requests using JSF's Ajax mechanism instead of Spring JavaScript's default Ajax handler.
6. The JSF resource mapping/handler beans are **inherited from the base class**, so there is no need to declare them again here.

**Scope of this example:** The Spring application context must still be attached to a `DispatcherServlet`, and the server must bootstrap `FacesServlet`. You must supply real Facelets templates, a JSF runtime, service/model beans, dependencies, and security configuration. Defining these `@Bean` methods alone does not provide databases, converters, or view contents.

### 5.1. Placement of @Configuration

`RegistrationFacesFlowConfig` must be registered in **Spring MVC DispatcherServlet's application context**, or a parent context visible to `DispatcherServlet`. If the application has a root context and multiple child servlet contexts, avoid scenarios such as:

- The registry lives in the root context while the handler mapping lives in a child context that cannot see it.
- `JsfFlowHandlerAdapter` is created in another context and is not discovered by Spring MVC.
- Two `FlowExecutor` beans exist with the same or similar names, and URLs hit the wrong executor.

In the sample layout, placing flow beans and the MVC bridge in `DispatcherServlet`'s own `WebApplicationContext` is the clearest approach.

### 5.2. Why not register a regular FlowHandlerAdapter as well?

`JsfFlowHandlerAdapter` **extends** `FlowHandlerAdapter` while replacing the default Ajax handler with `JsfAjaxHandler`. If you also register a regular `FlowHandlerAdapter` for the same flows without understanding adapter ordering, JSF partial responses/redirects can break. Choose one adapter dedicated to JSF flows and verify via HTTP tests.

## 6. Registering multiple flows: explicit IDs or location patterns?

When you have multiple wizards, you can add each resource individually:

```java
@Bean
public FlowDefinitionRegistry flowRegistry() {
    return getFlowDefinitionRegistryBuilder(facesFlowBuilderServices())
            .addFlowLocation(
                "/WEB-INF/flows/registration/registration-flow.xml",
                "registration")
            .addFlowLocation(
                "/WEB-INF/flows/checkout/checkout-flow.xml",
                "checkout")
            .build();
}
```

Or use a pattern as shown in the reference guide:

```java
@Bean
public FlowDefinitionRegistry flowRegistry() {
    return getFlowDefinitionRegistryBuilder(facesFlowBuilderServices())
            .setBasePath("/WEB-INF")
            .addFlowLocationPattern("**/*-flow.xml")
            .build();
}
```

**Important difference:** With `base-path`, the ID can be derived from the **relative path segments** of the resource, not always the file name. A file `/WEB-INF/flows/registration/registration-flow.xml` in a pattern setup may receive an ID reflecting the path under `/WEB-INF`. Do not automatically assume the HTTP flow name will be `registration`.

If HTTP URLs must stay stable like `/spring/registration`, it is usually better to **register explicit IDs** and write tests asserting `registry.containsFlowDefinition("registration")`.

## 7. Java Servlet bootstrap: @Configuration does not handle everything

Even when using `AbstractFacesFlowConfiguration`, the application still needs two servlets with distinct roles:

- **`DispatcherServlet`** receives flow URLs, such as `/spring/registration`.
- **`FacesServlet`** is registered so the Jakarta Faces implementation initializes. In Spring Web Flow integration, flow requests normally **do not go directly through FacesServlet**.

A Java-only approach for Servlet/WAR applications uses `WebApplicationInitializer`:

```java
package com.example.config;

import jakarta.faces.webapp.FacesServlet;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRegistration;

import org.springframework.web.WebApplicationInitializer;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;
import org.springframework.web.servlet.DispatcherServlet;

public class RegistrationWebInitializer
        implements WebApplicationInitializer {

    @Override
    public void onStartup(ServletContext servletContext)
            throws ServletException {

        AnnotationConfigWebApplicationContext webContext =
                new AnnotationConfigWebApplicationContext();

        // WebMvcAppConfig is the app's own @Configuration,
        // containing @EnableWebMvc and required MVC beans.
        webContext.register(
                WebMvcAppConfig.class,
                RegistrationFacesFlowConfig.class);

        ServletRegistration.Dynamic dispatcher =
                servletContext.addServlet(
                        "spring", new DispatcherServlet(webContext));
        dispatcher.setLoadOnStartup(1);
        dispatcher.addMapping("/spring/*");

        ServletRegistration.Dynamic faces =
                servletContext.addServlet(
                        "Faces Servlet", new FacesServlet());
        faces.setLoadOnStartup(1);
        faces.addMapping("*.faces");

        servletContext.setInitParameter(
                "jakarta.faces.DEFAULT_SUFFIX", ".xhtml");
    }
}
```

In this example, `WebMvcAppConfig` is a `@Configuration` class that the project must define. It configures Spring MVC and additional application components; this class is not part of the Spring Web Flow API.

A minimal version could be:

```java
package com.example.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration
@EnableWebMvc
public class WebMvcAppConfig {
    // Register any additional MVC beans needed by the application.
}
```

**Bootstrap note:** This Java config is simply an alternative to `web.xml`. In Spring Boot or an app that already has a framework-managed `DispatcherServlet`, **do not add a second servlet** just because you saw an example. Integrate Web Flow beans into the existing context/servlet setup while ensuring Jakarta Faces still initializes properly.

### 7.1. Equivalent web.xml if not using WebApplicationInitializer

```xml
<!-- These snippets must be placed inside a valid web-app descriptor. -->
<servlet>
    <servlet-name>spring</servlet-name>
    <servlet-class>
        org.springframework.web.servlet.DispatcherServlet
    </servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
<servlet-mapping>
    <servlet-name>spring</servlet-name>
    <url-pattern>/spring/*</url-pattern>
</servlet-mapping>

<!-- Bootstraps the Faces implementation; not used as a flow endpoint. -->
<servlet>
    <servlet-name>Faces Servlet</servlet-name>
    <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
<servlet-mapping>
    <servlet-name>Faces Servlet</servlet-name>
    <url-pattern>*.faces</url-pattern>
</servlet-mapping>
```

If using `web.xml`, ensure `DispatcherServlet`'s context configuration actually imports `RegistrationFacesFlowConfig`; a `@Configuration` class on the classpath that is neither scanned nor imported **creates no beans**.

## 8. Flow XML that the Java config builds and executes

The `flowRegistry()` configuration above registers:

```text
WEB-INF/
└── flows/
    └── registration/
        ├── registration-flow.xml
        ├── enterDetails.xhtml
        └── review.xhtml
```

`registration-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="registration"
         class="com.example.registration.RegistrationDraft" />

    <view-state id="enterDetails" view="enterDetails.xhtml">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review" view="review.xhtml">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="submitted" />
    </view-state>

    <end-state id="submitted" />
    <end-state id="cancelled" />
</flow>
```

Here `RegistrationDraft` is a JavaBean with a no-arg constructor, appropriate getters/setters, and `fullName` and `email` properties. Note:

- `model="registration"` on `view-state` is not required in examples using **JSF component binding** because Faces binds automatically via EL.
- `<var name="registration">` creates data scoped to each flow execution; do not use a Spring singleton to hold per-user data.
- `action="next"` on a JSF button emits an outcome/event that Web Flow matches with `transition on="next"`.
- `submitted` and `cancelled` are `end-state`s; if data needs to be persisted, invoke the service in an appropriate action/transition **before ending**.

Extension exercise: replace `review` → `submitted` with `review` → `saveRegistration`, where an `action-state` invokes `registrationService.save(registration)` and handles outcomes. When a service has side effects, add transactions, authorization, and idempotency.

## 9. Facelets postback and transitions

`enterDetails.xhtml`:

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html">
<h:head>
    <title>Enter Registration Information</title>
</h:head>
<h:body>
    <h:form id="registrationForm">
        <h:messages id="messages" globalOnly="false" />

        <h:outputLabel for="fullName" value="Full name" />
        <h:inputText id="fullName"
                     value="#{registration.fullName}"
                     required="true"
                     requiredMessage="Full name is required" />
        <h:message for="fullName" />

        <h:outputLabel for="email" value="Email" />
        <h:inputText id="email"
                     value="#{registration.email}"
                     required="true" />
        <h:message for="email" />

        <h:commandButton value="Continue" action="next" />
        <h:commandButton value="Cancel"
                         action="cancel" immediate="true" />
    </h:form>
</h:body>
</html>
```

`review.xhtml`:

```xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html">
<h:head>
    <title>Confirm Information</title>
</h:head>
<h:body>
    <h:form id="reviewForm">
        <h:messages />

        <h:outputText value="#{registration.fullName}" />
        <h:outputText value=" – " />
        <h:outputText value="#{registration.email}" />

        <h:commandButton value="Back" action="back" />
        <h:commandButton value="Submit Registration" action="confirm" />
    </h:form>
</h:body>
</html>
```

### What happens when the user clicks Continue?

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant MVC as DispatcherServlet
    participant A as JsfFlowHandlerAdapter
    participant F as FlowExecutor
    participant JSF as Jakarta Faces lifecycle

    U->>B: Fill form and click Continue
    B->>MVC: POST form for execution
    MVC->>A: FlowHandler for registration
    A->>F: resume execution
    F->>JSF: Restore view / process component values
    JSF->>JSF: Conversion + validation + update model
    alt Validation fails
        JSF-->>B: Re-render enterDetails.xhtml + messages
    else Valid
        JSF-->>F: Action outcome "next"
        F->>F: Transition enterDetails → review
        F-->>B: Render or redirect to review.xhtml
    end
```

Internally, rendering may involve `JsfViewFactory`, `JsfView`, `FlowFacesContext`, and POST–Redirect–GET. The diagram illustrates the main logic, not a substitute for tracing specific requests.

### Common confusion about binding/validation

In a JSF view, `h:inputText`/`h:commandButton` use the **Jakarta Faces component lifecycle**. When values are invalid, the action outcome may not fire; Web Flow stays on the same view-state and error messages display via `h:message` or `h:messages`.

If you want cross-field business validation or Bean Validation, configure the appropriate provider and error reporting mechanism. Do not assume that merely calling `setValidator(...)` on the Web Flow builder automatically enforces every constraint on all JSF components; test the actual lifecycle.

## 10. XML namespace equivalent to Java config

To understand the Java beans in Section 5, compare them with Spring Faces XML configuration:

```xml
<webflow:flow-registry
    id="flowRegistry"
    flow-builder-services="facesFlowBuilderServices">
    <webflow:flow-location
        id="registration"
        path="/WEB-INF/flows/registration/registration-flow.xml" />
</webflow:flow-registry>

<faces:flow-builder-services
    id="facesFlowBuilderServices" />

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="facesContextListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="facesContextListener"
      class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
</bean>

<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>

<faces:resources />
```

The XML above is **content placed inside `<beans>`** with the `beans`, `webflow`, `faces`, and `xsi:schemaLocation` declarations already present. When using Java config extending the base class, `faces:resources` corresponds to **pre-registered resource handler beans**, so you do not need extra XML just to duplicate that part.

| XML | Java |
| --- | --- |
| `<faces:flow-builder-services>` | `getFlowBuilderServicesBuilder().build()` |
| `<webflow:flow-registry>` | `getFlowDefinitionRegistryBuilder(...).build()` |
| `<webflow:flow-location>` | `addFlowLocation(path, id)` |
| `<webflow:flow-executor>` | `getFlowExecutorBuilder(flowRegistry()).build()` |
| `<webflow:listener ref="...">` | `addFlowExecutionListener(new FlowFacesContextLifecycleListener())` |
| Bean `FlowHandlerMapping` | `@Bean FlowHandlerMapping` |
| Bean `JsfFlowHandlerAdapter` | `@Bean JsfFlowHandlerAdapter` |
| `<faces:resources />` | Resource mappings/handlers from `AbstractFacesFlowConfiguration` |

**Do not mix both styles just "to be extra sure".** Declaring both XML and Java beans with the same ID can cause duplicate beans or accidentally create two different registries/executors.

## 11. Customizing FlowBuilderServices for JSF

A practical requirement is enabling development mode, configuring a validator, a conversion service, or supporting legacy JSF managed beans.

Java template:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean;
import org.springframework.webflow.engine.builder.support.FlowBuilderServices;

@Bean
public LocalValidatorFactoryBean flowValidator() {
    return new LocalValidatorFactoryBean();
}

@Bean
public FlowBuilderServices facesFlowBuilderServices() {
    return getFlowBuilderServicesBuilder()
            .setValidator(flowValidator())
            .setDevelopmentMode(false)
            .build();
}
```

This is a **replacement** for the same-named factory method in Section 5, not extra code to paste alongside a duplicate `@Bean` ID. `LocalValidatorFactoryBean` requires a Bean Validation provider compatible with the Jakarta stack.

### 11.1. Notable configuration methods

`org.springframework.faces.config.FlowBuilderServicesBuilder` provides options such as:

| Method | Effect |
| --- | --- |
| `setConversionService(...)` | Selects the Web Flow/Spring Binding conversion service |
| `setExpressionParser(...)` | Selects how expressions in flows are parsed |
| `setViewFactoryCreator(...)` | Changes how the JSF view factory is created |
| `setValidator(...)` | Model validator at view-states per Web Flow's mechanism |
| `setValidationHintResolver(...)` | Resolves validation hints/groups |
| `setEnableManagedBeans(...)` | Enables resolution of legacy JSF managed beans if needed |
| `setDevelopmentMode(...)` | Watches flow definitions for changes during development |

In the **JSF** builder, the default view factory creator is `JsfViewFactoryCreator`. If you explicitly pass an MVC view factory creator to `setViewFactoryCreator(...)`, `view-state`s may fail to render Facelets properly. When customizing, always verify that JSF-specific defaults remain intact.

### 11.2. Conversion and validation exist on two layers

JSF provides conversion/validation at the **UI component** level. Web Flow also provides conversion/validation for data binding, actions, and flow models. The two layers cooperate yet are not identical:

- `h:inputText` receives form strings, converts, and validates via Jakarta Faces.
- `f:validateBean` can trigger Bean Validation per the Faces runtime/provider.
- Web Flow's builder has `setValidator(...)` where Web Flow requires a model validator.
- Business services must always check authorization, consistency, and invariants before writing data.

If the UI fails to validate, determine whether the bug is in the **component lifecycle** or **flow model validation** before altering the builder.

### 11.3. EnableManagedBeans is not a flag to enable unconditionally

`setEnableManagedBeans(true)` configures the parser to look up legacy JSF-managed beans. On modern Jakarta Faces stacks, prefer Web Flow variables, Spring-managed services, and proper dependency injection; do not turn on the flag just because you see the phrase "managed bean".

Distinguish `@Named`/CDI beans from the legacy JSF managed-bean facility and check which mechanisms your Jakarta Faces version supports.

### 11.4. Development mode

`setDevelopmentMode(true)` helps detect changes to flow resources during development. Do not use it by default in production; this mode is not a solution for keeping executions across session timeouts or migrating old snapshots to new definitions automatically.

## 12. JSF resource mapping: why is it automatic yet still prone to failure?

Per the `AbstractFacesFlowConfiguration` Javadoc, the base class registers:

- `JsfResourceRequestHandler`: forwards resource requests to Jakarta Faces `ResourceHandler`.
- `SimpleUrlHandlerMapping` for resource URLs, such as `/jakarta.faces.resource/**`.
- `HttpRequestHandlerAdapter` so Spring MVC executes those resource handlers.

Therefore, in Java config you **do not** need to add another `JsfResourceRequestHandler` bean.

However, resources can still fail if:

1. The `@Configuration` class is not imported/scanned into `DispatcherServlet`'s context.
2. `DispatcherServlet` does not receive the resource URLs generated by JSF due to an incompatible servlet mapping.
3. The JSF implementation failed to bootstrap or the component library artifact is missing.
4. URLs have an incorrect context path, servlet path, or reverse proxy prefix.
5. Application handler mappings have ordering conflicts with resource mappings.
6. Static resources are blocked by Spring Security or a proxy configuration.

For example, if a page renders HTML and JSF buttons yet lacks CSS/JavaScript: inspect the **Network** tab to see the generated resource URLs and HTTP status codes; do not jump to editing the flow state machine when the issue is actually resource routing.

## 13. Why does JSF Ajax need JsfFlowHandlerAdapter?

`JsfFlowHandlerAdapter` is a variant of `FlowHandlerAdapter` that uses `JsfAjaxHandler` instead of Spring JavaScript's default Ajax handler. It recognizes Faces Ajax requests and returns redirects/partial responses in the expected protocol.

Facelets example:

```xml
<h:form xmlns:h="jakarta.faces.html"
        xmlns:f="jakarta.faces.core"
        id="filterForm">

    <h:inputText id="keyword"
                 value="#{searchCriteria.keyword}" />

    <h:panelGroup id="results">
        <h:outputText value="#{searchCriteria.summary}" />
    </h:panelGroup>

    <h:commandButton value="Search" action="search">
        <f:ajax execute="@form" render="results" />
    </h:commandButton>
</h:form>
```

The flow can handle the `search` event directly inside `view-state` and render the fragment:

```xml
<view-state id="searchProducts" view="searchProducts.xhtml">
    <transition on="search">
        <evaluate expression="searchService.update(searchCriteria)" />
        <render fragments="filterForm:results" />
    </transition>
</view-state>
```

The example assumes `searchCriteria` is declared and `searchService` is a Spring bean. Actual fragment IDs must match the component's **JSF client ID** inside its naming container. Some UI libraries have their own Ajax/component ID conventions; inspect rendered HTML and real network responses.

**Do not invoke critical side effects inside `on-render`** just because Ajax refreshes a view: rendering can repeat on page Refresh or subsequent requests. For actions with side effects, use idempotent service operations.

## 14. Scopes, models, and sessions in Faces flows

`spring-faces` allows Facelets EL to resolve flow variables:

```xml
<var name="registration"
     class="com.example.registration.RegistrationDraft" />
```

```xml
<h:inputText value="#{registration.fullName}" />
```

| Web Flow Scope | Lifecycle | Example |
| --- | --- | --- |
| `requestScope` | Current request | Temporary calculations |
| `viewScope` | While in a single view-state | Selection state, view display data |
| `flashScope` | Short-lived data across render/transition | Operation notifications |
| `flowScope` | Within the current flow | Registration draft across multiple steps |
| `conversationScope` | Within a conversation spanning flow and subflows | Context shared across sub-processes |

Variables in `flowScope`, `viewScope`, or `conversationScope` may participate in execution repository serialization/snapshots. Therefore, do not store connections, streams, entity managers, or overly large object graphs directly inside them. If users need drafts preserved past session expiration, use business persistence rather than relying on Web Flow scopes.

### Spring-managed flow-scoped beans as an alternative

```xml
<bean id="registration"
      class="com.example.registration.RegistrationDraft"
      scope="flow" />
```

This declares a flow-scoped bean in Spring XML as an **alternative** to `<var>` when Spring bean lifecycle or AOP is needed. When using Java bean definitions, verify that the `flow` scope is registered by Web Flow and that the bean is not injected directly into a singleton at startup without an appropriate proxy/lookup.

Do not define two variables with the same name `registration` across both systems without checking EL resolution; doing so can easily produce different form objects when the user changes states.

## 15. Redirects, execution keys, and errors to handle

### 15.1. Execution key and JSF view state are two distinct concepts

- **FlowExecutionKey** identifies a run/snapshot stored by `FlowExecutionRepository`.
- **JSF view state** stores component tree and Faces lifecycle state.
- **HTTP session** is container state with its own lifetime and security context.

`FlowViewHandler` helps embed the active execution URL in `h:form` so postbacks are handled by Spring Web Flow. When a session expires, an old key cannot resume even though the browser still displays the HTML form.

### 15.2. POST–Redirect–GET and validation failure

Web Flow typically applies POST–Redirect–GET between view-states, and depending on configuration may redirect even while staying in the same view-state after a validation failure. This requires JSF view rendering/restoration across redirects to be coordinated with `FlowFacesContext`.

If a JSF implementation has trouble with redirects within the same state, you may consider `redirect-in-same-state=false` on the executor. However, that is a **targeted adjustment**, not a universal default: disabling PRG can cause browser Refresh to resubmit a POST.

### 15.3. Recovery strategies

When an execution key cannot be found, display a session-expired message and offer a way to restart. If a business action already succeeded while the response was lost, do not automatically launch a new flow and re-invoke `confirm`; instead check the business outcome via a persistent ID/operation key.

For ordering/payment flows, enforce idempotency and transactions in the service layer. `FlowExecutor`, `JsfFlowHandlerAdapter`, and JSF component validation do not replace those safeguards.

## 16. Testing Java configuration and JSF behavior

### 16.1. Testing bean wiring and registry

Example Spring test with a web environment loading `RegistrationFacesFlowConfig`:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.faces.webflow.JsfFlowHandlerAdapter;

@SpringJUnitWebConfig(classes = {
        WebMvcAppConfig.class,
        RegistrationFacesFlowConfig.class
})
class RegistrationFlowWiringTest {

    @Autowired FlowDefinitionRegistry registry;
    @Autowired FlowExecutor executor;
    @Autowired JsfFlowHandlerAdapter adapter;

    @Test
    void flowDefinitionAndAdapterExist() {
        assertNotNull(executor);
        assertNotNull(adapter);
        assertTrue(registry.containsFlowDefinition("registration"));
        assertEquals(
            "registration",
            registry.getFlowDefinition("registration").getId());
    }
}
```

This test requires `/WEB-INF/flows/...` to be loadable in the test `WebApplicationContext` and compatible JSF dependencies. It only proves beans and definitions are wired properly; it **does not** prove `FacesServlet` bootstrapping or Facelets lifecycle rendering in a real Servlet container.

### 16.2. Testing resource beans

To verify the resource infrastructure from `AbstractFacesFlowConfiguration`, you can assert that the Spring context contains `JsfResourceRequestHandler` and `HttpRequestHandlerAdapter` beans. Do not equate that with a given resource URL returning HTTP 200: you must still test servlet mappings and the real JSF `ResourceHandler`.

### 16.3. Testing flow behavior

Minimum test cases:

1. `GET /spring/registration` launches the flow and enters `enterDetails`.
2. Form renders proper `h:form`, component values, and JSF view state.
3. Submitting valid data + `next` action advances to `review`.
4. Submitting without `fullName` stays on the same state; `h:messages` shows the error.
5. `cancel` event ends the flow without being blocked by validation.
6. `back` event returns to `enterDetails` with model data preserved in the execution.
7. `confirm` event ends the flow or invokes the service if the extension exercise is implemented.
8. JSF CSS/JS resources load; Ajax partial responses have the right format and fragments.
9. Browser Refresh, session timeout, parallel tabs, and expired execution keys behave as expected.

### 16.4. Layered testing

| Test level | Target | Limitation |
| --- | --- | --- |
| Bean/wiring | Registry, executor, listener/adapter/resource beans | Does not test real JSF lifecycle |
| Flow execution test | Events, state transitions, scopes | Does not test real HTML/Ajax |
| MVC/Servlet integration | URL mapping, POST/redirect, session, and resources | Requires proper environment setup |
| End-to-end browser | Facelets rendering, component lifecycle, Ajax, timeouts | Slower, requires full JSF runtime |

## 17. Typical mistakes when writing Java configuration

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `/spring/registration` returns 404 | Wrong `DispatcherServlet` mapping or wrong registry ID | Servlet path, `FlowHandlerMapping`, `containsFlowDefinition` |
| Context starts but Faces views fail to render | Registry uses wrong MVC builder/default | `getFlowBuilderServicesBuilder()` from `AbstractFacesFlowConfiguration` |
| `FacesContext.getCurrentInstance()` invalid during flow handling | Missing listener | `addFlowExecutionListener(new FlowFacesContextLifecycleListener())` |
| JSF Ajax response broken | Standard `FlowHandlerAdapter` used instead of Faces adapter | `JsfFlowHandlerAdapter` |
| JSF CSS/JavaScript returns 404 | Wrong resource mapping/servlet path or missing runtime | `jsrResourceHandlerMapping`, `JsfResourceRequestHandler`, network tab |
| `next` button does not move to next view | JSF conversion/validation failed or wrong action outcome | `h:messages`, `action`, and `transition on` |
| Bean missing despite `@Configuration` | Config not imported into `WebApplicationContext` | `DispatcherServlet` context registration |
| Duplicate/conflicting beans | Mixing XML and Java for the same executor/registry | Bean definitions and component scanning |
| `javax.faces` errors on Jakarta stack | Dependency/version mismatch | `spring-faces`, Jakarta Faces implementation |
| Form model lost across views | Scope or execution altered/expired | `flowScope`, repository, session, execution key |
| Two adapters process the same URL | Accidentally created two flow adapters | HandlerAdapter beans and ordering |
| Pagination/Ajax does not update | Wrong fragment client ID | JSF component tree, naming container |
| Reload resubmits action | Altered PRG/redirect configuration | Redirect policy and idempotent service |

### Useful debugging order

1. Check whether the **URL** reaches `DispatcherServlet`.
2. Check whether **`FlowHandlerMapping`** resolves the flow ID.
3. Check whether the registry builds the **definition**.
4. Check whether the executor registered **`FlowFacesContextLifecycleListener`**.
5. Check whether **`JsfFlowHandlerAdapter`** handles requests and Ajax.
6. Check that the JSF runtime bootstrapped, resources load, and Facelets render.
7. Check component validation/action outcomes, flow scope, and repository.

Do not fix a failure in steps 1–3 by changing a JSF validator. Do not fix a resource 404 by editing transition XML.

## 18. Final checklist and self-check questions

**Java configuration checklist:**

- [ ] Compatible releases of Spring Web Flow, `spring-faces`, and Jakarta Faces selected.
- [ ] `AbstractFacesFlowConfiguration` subclass registered in the right MVC context.
- [ ] JSF `getFlowBuilderServicesBuilder()` used and wired into the flow registry.
- [ ] Registry contains the right flow ID and XML resource.
- [ ] `FlowExecutor` has `FlowFacesContextLifecycleListener` attached.
- [ ] `FlowHandlerMapping` and **`JsfFlowHandlerAdapter`** configured for flow requests.
- [ ] JSF resource beans provided by the base class are not redeclared.
- [ ] `DispatcherServlet` handles flow URLs; `FacesServlet` is bootstrapped.
- [ ] Model/Facelets/EL/event IDs match the flow definition.
- [ ] Tested form validation, Ajax, resource URLs, session timeouts, and side effects.

**Self-check questions:**

1. Why is `AbstractFacesFlowConfiguration` more appropriate than `AbstractFlowConfiguration` when view-states use Facelets?
2. What important package/default differences exist between the two `FlowBuilderServicesBuilder` classes?
3. Why must `FlowFacesContextLifecycleListener` still be attached even when extending `AbstractFacesFlowConfiguration`?
4. How do `FlowHandlerMapping` and `JsfFlowHandlerAdapter` differ?
5. When is `JsfResourceRequestHandler` needed? Do you need to create this `@Bean` yourself when extending the base class?
6. Why is `FacesServlet` still bootstrapped even though flow URLs go through `DispatcherServlet`?
7. If an application already has Spring Boot's `DispatcherServlet`, should you add another one with `WebApplicationInitializer`?
8. Which element in the flow XML matches `action="next"` from `h:commandButton`?
9. When JSF validation fails, is the `next` event necessarily sent to the state machine?
10. How do flow scope and JSF view state differ in responsibility and lifetime?
11. When should `setValidator(...)` be used, and why does it not replace all JSF component validation?
12. Why does a retried confirmation POST require service-level idempotency even when an execution key exists?

## References

- [Spring Web Flow Reference Guide 3.0.2 — JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_jsf_integration)
- [Spring Web Flow Reference Guide 3.0.2 — Configuring Web Flow for Use with JSF](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_configuring_web_flow_for_use_with_jsf)
- [Javadoc 3.0.1 — AbstractFacesFlowConfiguration](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/config/AbstractFacesFlowConfiguration.html)
- [Javadoc 3.0.1 — JSF FlowBuilderServicesBuilder](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/config/FlowBuilderServicesBuilder.html)
- [Javadoc 3.0.1 — JsfFlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfFlowHandlerAdapter.html)
- [Javadoc 3.0.1 — JsfResourceRequestHandler](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/faces/webflow/JsfResourceRequestHandler.html)
- [Jakarta Faces Specification](https://jakarta.ee/specifications/faces/)

The configurations and code snippets in this lesson illustrate Java configuration architecture for Spring Web Flow 3.0.x. Before applying them to a real application, verify API versions, dependencies, and Servlet/Jakarta Faces runtime details, supply real models/services/security/persistence, and test in the target deployment environment.
