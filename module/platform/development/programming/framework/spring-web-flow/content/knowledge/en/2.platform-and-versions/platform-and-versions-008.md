# Choosing a Compatible Servlet Application and UI Technology

Spring Web Flow (SWF) is designed to orchestrate multi-step web journeys in a **Servlet environment**, typically integrated through **Spring MVC**. When selecting a platform, check the Java version, Spring Framework, Servlet API, Java EE/Jakarta EE namespace, and view-rendering technology simultaneously. An application can run Spring MVC cleanly yet still be incompatible with SWF if it mixes `javax.*` and `jakarta.*` generations, or runs on a Servlet container below the SWF version's baseline.

This lesson belongs to the **Platform and Versions** chapter of the **SPRING_WEB_FLOW** module. The module teaches modeling web journeys with states, events, transitions, and subflows; practicing form binding, validation, scopes/sessions, Spring MVC integration, testing, and error recovery. We will select a suitable Servlet foundation, then choose JSP, Thymeleaf, FreeMarker, JSF, or a JavaScript UI based on how the application needs to render and resume flows.

Versions in this lesson are cross-checked against official documentation as of **November 25, 2026**. At this time, Spring Web Flow **4.0.2** is the latest release listed in the project's release repository.

## 1. Determine Whether the Application Fits Spring Web Flow

SWF fits when a business workflow has a journey with a clear start, intermediate steps, navigation events, and endpoints. For example:

- Hotel booking: search rooms → guest details → payment → confirmation.
- Loan application: personal info → income → documents → underwriting.
- Onboarding workflow: account info → verification → configuration → completion.
- Checkout: address → shipping → payment → confirmation.

SWF is not a standalone UI library. The flow engine integrates with **Spring Web MVC**, processes requests inside the Servlet stack, and uses views to render each `view-state`.

~~~mermaid
flowchart TD
    B["Browser / HTTP client"] --> C["Servlet container"]
    C --> D["Spring Security filters"]
    D --> E["DispatcherServlet"]
    E --> F["FlowHandlerMapping"]
    F --> G["FlowHandlerAdapter"]
    G --> H["FlowExecutor"]
    H --> I["FlowRegistry + flow definition"]
    I --> J["state / event / transition"]
    J --> K["ViewFactory + ViewResolver"]
    K --> L["JSP / Thymeleaf / FreeMarker / JSF"]
    L --> B
~~~

In this chain:

- The Servlet container accepts requests and supplies the Servlet API.
- `DispatcherServlet` dispatches requests in Spring MVC.
- `FlowHandlerMapping` matches URLs to flows.
- `FlowHandlerAdapter` hands requests to `FlowExecutor`.
- `FlowExecutor` starts or resumes an execution per the flow definition.
- The view factory works with the view resolver to render the current state's UI.

Therefore, the primary platform choice is a Servlet application capable of running compatible Spring MVC and Spring Web Flow versions. UI technology is chosen next through Spring MVC's view mechanism or Spring Faces' dedicated integration.

### 1.1. Distinguishing Servlet MVC from Reactive WebFlux

Spring Web Flow is built on the Servlet request/response model and integrates via Spring MVC's `DispatcherServlet`. It is not an adapter you can plug directly into a purely reactive Spring WebFlux application.

If the current app uses WebFlux as its primary web stack, do not add `spring-webflow` expecting flows to run directly on `DispatcherHandler`. You can deploy a separate Servlet/MVC application for workflows requiring SWF, or pick a different architecture for the reactive side. Running two web stacks inside one process requires dedicated design and testing per deployment model; do not treat it as a default configuration.

### 1.2. When to Use a Regular Controller Instead?

Not every multi-step page needs SWF. A simple two-endpoint form or a stateless REST API can usually use standard controllers/services. SWF shines when you need execution management, states, events, subflows, scopes, per-view validation, and structured navigation.

## 2. Check Version Baselines Before Choosing Technologies

Different SWF generations align with different Spring and Servlet generations. The table below summarizes key milestones:

| SWF Line | Minimum Java | Spring Framework | Servlet baseline | Namespace | Integrated JSF |
|---|---:|---|---|---|---|
| 2.5.1 | Java 8 | Spring 5.0+ | Servlet 3.1+ per 2.5 requirements | `javax.*` | JSF 2.2+ |
| 3.0.2 | Java 17 | Spring 6.0+; 3.0.2 uses Framework 6.2.19 | Jakarta Servlet 5.0+; Servlet 6.0 under EE 10 | `jakarta.*` | JSF 4.0+ |
| 4.0.2 | Java 17 | Spring Framework 7.0 baseline; 4.0.2 bumps to 7.0.11 | Servlet 6.1 | `jakarta.*` | JSF 4.1+ |

Points to read accurately:

- The SWF 2.5.1 reference guide lists Java 8+ and Spring Framework 5.0+; SWF 2.5 release notes require Servlet 3.1 and JSF 2.2 or higher.
- The SWF 3.0.2 reference guide lists Java 17+ and Spring Framework 6.0+; the 3.0 line uses Jakarta EE and JSF 4.0+.
- The SWF 4.0.2 reference guide states baselines of Java 17+, Spring Framework 7.0, and Servlet 6.1; JSF integration requires JSF 4.1+.
- SWF 3.0.2 upgrades dependencies to Spring Framework 6.2.19 and Spring Security 6.5.11. SWF 4.0.2 upgrades to Spring Framework 7.0.11 and Spring Security 7.0.9.

These figures are starting baselines for evaluation. In real deployments, inspect the POM/BOM and dependency tree of the exact patch version, as releases may upgrade dependencies beyond the minimum stated in the reference guide.

### 2.1. Why Can't `javax.*` and `jakarta.*` Be Mixed Arbitrarily?

Spring Framework 5.x belongs to the Java EE generation using `javax.servlet.*`. Spring Framework 6.x moved to Jakarta EE 9+ with `jakarta.servlet.*`. Spring Framework 7.x uses a Jakarta EE 11 baseline, continuing in the `jakarta.*` namespace.

This is a difference in package names and API types at the bytecode level. A class compiled against `javax.servlet.http.HttpServletRequest` is not the same type as `jakarta.servlet.http.HttpServletRequest`, even though the two APIs have near-identical class names.

Example:

~~~java
// Java EE generation / Spring Framework 5
import javax.servlet.http.HttpServletRequest;

// Jakarta EE generation / Spring Framework 6+
import jakarta.servlet.http.HttpServletRequest;
~~~

You cannot fix compatibility errors merely by swapping Tomcat versions. You must upgrade the framework, integration libraries, Servlet container, and application code referencing old APIs in lockstep.

### 2.2. Choosing a Version Line Based on System Status

- **Maintaining a legacy system:** if the app runs Java 8/11, Spring 5, and `javax.*` libraries, SWF 2.5.x may be an appropriate maintenance path. This is a choice for legacy systems; evaluate support status and security upgrade plans.
- **Already on Jakarta EE 9/10:** SWF 3.0.x fits Java 17+, Spring 6, and Servlet 5/6. Check specific patch releases and Framework 6.2 support policies.
- **New projects on Jakarta EE 11:** evaluate SWF 4.0.2 first with Java 17+, Spring Framework 7.0.x, and Servlet 6.1.

As of November 25, 2026, Spring Framework 5.3 ended open-source support in August 2024 and the 6.2 line ended open-source support in June 2026; commercial support options may differ. Therefore, do not pick an older line for new projects simply because it runs easily on an existing container.

## 3. Choosing a Compatible Servlet Container

The Servlet container must support at least the Servlet API required by the Spring Framework/SWF line. Common examples:

| Platform | Typical containers | Notes |
|---|---|---|
| Java EE 8 / Servlet 4.0 | Tomcat 9, Jetty 9.4 | `javax.*` ecosystem; fits legacy Spring 5 apps |
| Jakarta EE 9 / Servlet 5.0 | Tomcat 10.0, Jetty 11, Jakarta edition Undertow 2.2 | `jakarta.*` ecosystem; fits initial Spring 6 baseline |
| Jakarta EE 10 / Servlet 6.0 | Tomcat 10.1, Jetty 12, Undertow 2.3 | Fits Spring 6.2 stack |
| Jakarta EE 11 / Servlet 6.1 | Tomcat 11, Jetty 12.1 | Fits Spring Framework 7 and SWF 4 baseline |

Container names and versions are starting suggestions for verification. Confirm the exact Servlet API, JDK runtime, connectors, and Spring version used by your app. Never choose a container merely because its version number is higher.

### 3.1. Embedded Server or WAR Deployment?

Spring Boot can run a Servlet app with an embedded server or package a WAR for deployment to an external container. SWF does not require Spring Boot; traditional Spring MVC applications using `DispatcherServlet` can also integrate SWF.

Choose an embedded server when you want a self-contained runnable package, simpler configuration, and runtime bundled with the app. Choose a WAR/external container when your organization standardizes on application servers, shares operations infrastructure, or uses view technologies tied to the container.

### 3.2. JSP Considerations When Using Spring Boot

JSP has several limitations when running Spring Boot with an embedded servlet container:

- With Tomcat and Jetty, JSP can work when packaged as a WAR; executable WARs can still run via `java -jar`.
- JSP is not supported in executable JARs.
- Undertow does not support JSP.

If the target is an executable JAR, consider Thymeleaf or FreeMarker to avoid depending on a JSP engine. If the project already has a large JSP codebase, a WAR on Tomcat/Jetty is usually a more practical deployment target.

## 4. Choosing a UI Technology Based on Spring MVC Rendering

Spring Web Flow uses view IDs inside `view-state`. SWF's view factory connects to Spring MVC's view rendering mechanism. You can keep your existing `ViewResolver` and configure `MvcViewFactoryCreator` so SWF uses the same view resolution system.

~~~mermaid
flowchart LR
    A["view-state view='booking/review'"] --> B["ViewFactoryCreator"]
    B --> C["MvcViewFactoryCreator"]
    C --> D["Spring MVC ViewResolver"]
    D --> E["Template / View"]
    E --> F["HTML response"]
~~~

The SWF 4.0.2 reference guide notes the default MVC view factory can render JSP, Velocity, and FreeMarker. When using other technologies, you can configure a corresponding `ViewResolver` via `MvcViewFactoryCreator`. Spring MVC also supports view integrations like Thymeleaf, Groovy Markup, JSP/JSTL, FreeMarker, and others.

### 4.1. JSP and JSTL

JSP fits when:

- The app already has many JSP pages.
- The team knows JSTL and tag libraries.
- The system deploys as a WAR on Tomcat/Jetty.
- You want to reuse the existing view structure.

Check the JSP engine, JSTL, and packaging per container. If targeting a Spring Boot executable JAR, JSP is not a suitable choice.

### 4.2. Thymeleaf

Thymeleaf is a strong choice for new server-rendered Spring MVC applications:

- HTML templates remain readable in editors/browsers.
- Integrates with Spring MVC via `ThymeleafViewResolver`.
- Easy to build layouts and fragments.
- Can render SWF `view-state` views once the view resolver is configured in `MvcViewFactoryCreator`.

SWF does not automatically make every template engine compatible. Configure the resolver and verify view names, model attributes, event parameters, and form action URLs provided by SWF.

### 4.3. FreeMarker

FreeMarker is a server-side template option usable with SWF's MVC view factory. It fits when the app already has FTL templates, wants to separate data from HTML, or aims to reuse existing layouts.

When firing events, templates must generate forms/links adhering to SWF's HTTP contract, such as `_eventId_next` parameters or the current execution URL. The template engine is only responsible for rendering; the flow definition still decides events and transitions.

### 4.4. JSF and Facelets

SWF includes a dedicated integration module, **Spring Faces**, for apps requiring JSF's component/event model. This is not merely dropping XHTML files into Spring MVC; you must use the right JSF version and configure the corresponding adapter/lifecycle.

| SWF Line | Minimum JSF version |
|---|---|
| 2.5.x | JSF 2.2 |
| 3.0.x | JSF 4.0 |
| 4.0.x | JSF 4.1 |

With SWF 4, JSF uses the `jakarta.faces.*` namespace. Integration docs require configuring `FacesServlet` for JSF initialization, yet Web Flow–controlled requests normally route through Spring's `DispatcherServlet` rather than going straight to `FacesServlet` like a pure JSF app. Register `FlowFacesContextLifecycleListener`, configure `faces:flow-builder-services`, and use `JsfFlowHandlerAdapter` per your version's guide.

Choose JSF when the app already uses a JSF component library, has a skilled team and matching components, or is upgrading an existing JSF system. If a new project only needs multi-step HTML forms, Spring MVC with Thymeleaf/FreeMarker is usually simpler.

### 4.5. Tiles and Legacy Layout Technologies

Do not use Tiles examples in SWF 2.x documentation as proof that Tiles works with every newer line. When SWF 3 moved to Spring Framework 6/Jakarta EE, Tiles was not migrated to Jakarta; the SWF 3 release announcement notes Tiles was removed from the booking-mvc sample and replaced with Thymeleaf Layouts.

If an application still uses Tiles, plan layout replacement before upgrading to SWF 3/4. You can keep the legacy system on a compatible stack during transition, yet should not introduce Tiles into a new Jakarta EE–based architecture.

### 4.6. SPA Frontends with React, Vue, or Angular

An SPA can use JavaScript to call HTTP endpoints and render UI slices, yet it is not a Spring MVC `ViewResolver`. SWF manages execution state on the server and supplies execution URLs/events to continue the journey.

SWF documentation supports AJAX partial rendering and embedded flow mode. This enables updating part of a page or embedding a subflow inside a larger page. However, the client must preserve the exact flow execution URL, session/cookies, CSRF tokens, and event contract. Never treat a flow endpoint as a stateless REST API simply because the client calls it with `fetch`/Axios.

If the application requires a completely decoupled SPA frontend, clarify who owns state and navigation:

- To let SWF own state: the client must adhere to the flow's execution lifecycle, events, and persistence.
- To let the SPA own state: build stateless or stateful business APIs under a dedicated contract; do not build a wrapper layer pretending SWF is a WebFlux/REST engine.

The `spring-js-resources` module is legacy and optional only for backward compatibility; do not choose it as a modern JavaScript foundation.

## 5. UI Technology Selection Matrix

| Need | Option to evaluate | Conditions |
|---|---|---|
| Traditional MVC app, heavy JSP | JSP/JSTL | Servlet container and packaging support JSP |
| New Spring MVC project, server-rendered | Thymeleaf | Configure Thymeleaf `ViewResolver` for SWF |
| Existing FTL templates | FreeMarker | Configure resolver and proper event forms |
| Component-based UI, existing JSF | JSF/Facelets + Spring Faces | Use exact JSF version matching SWF line |
| SPA needing a few embedded flow steps | React/Vue/Angular + embedded/AJAX integration | Manage execution URL, session, CSRF, and events |
| Stateless or reactive-first API | Separate Spring MVC/WebFlux API | Re-evaluate whether SWF is truly needed for the use case |

No view technology alters SWF's Servlet/Java/Spring baseline. A Thymeleaf template cannot make SWF 2.5 run on Spring 7; a JSF app cannot bypass its version's namespace requirements.

## 6. Configuring a Minimal Servlet Application

In a traditional Servlet app, flow requests pass through Spring's `DispatcherServlet`. In `web.xml`, the servlet can be mapped to a URL prefix:

~~~xml
<servlet>
    <servlet-name>app</servlet-name>
    <servlet-class>
        org.springframework.web.servlet.DispatcherServlet
    </servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>app</servlet-name>
    <url-pattern>/app/*</url-pattern>
</servlet-mapping>
~~~

Then register the flow registry, executor, mapping, and adapter in the Spring MVC context:

~~~xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern value="**/*-flow.xml"/>
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry"/>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry"/>
    <property name="order" value="0"/>
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
</bean>
~~~

This example is an MVC integration skeleton; declare full XML namespaces/schemas, view resolvers, and business beans in a real application. If using Java configuration, SWF provides `AbstractFlowConfiguration` along with builders for `FlowDefinitionRegistry` and `FlowExecutor`.

### 6.1. Wiring an Existing ViewResolver

Suppose the application already has a Thymeleaf `ViewResolver`. You can configure SWF to use the same resolver:

~~~xml
<webflow:flow-builder-services
        id="flowBuilderServices"
        view-factory-creator="mvcViewFactoryCreator"/>

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern value="**/*-flow.xml"/>
</webflow:flow-registry>

<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers" ref="viewResolvers"/>
</bean>
~~~

`viewResolvers` is the application's list of resolvers, configured for the active template engine. When a flow declares:

~~~xml
<view-state id="review"
            view="booking/review"
            model="booking"/>
~~~

SWF asks Spring MVC to resolve view ID `booking/review`. The actual template may be JSP, FTL, or Thymeleaf depending on your resolvers and application configuration.

### 6.2. Checking Flow and View Paths Independently

Flow definitions and view templates can live in separate directories. For instance, flows might live in `/WEB-INF/flows/booking/booking-flow.xml`, while views live in `/WEB-INF/views/booking/review.html`.

Do not assume a view ID is always a direct file path. Check which prefix/suffix your resolver uses, and verify every state's view ID resolves cleanly.

## 7. Choosing Dependencies by Generation

SWF's primary artifact is:

~~~xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow</artifactId>
    <version>4.0.2</version>
</dependency>
~~~

If using JSF integration, add the Spring Faces module at the matching version:

~~~xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-faces</artifactId>
    <version>4.0.2</version>
</dependency>
~~~

Adjust dependency versions to match your chosen SWF line. Do not copy version `4.0.2` into a Spring 6 or Java EE `javax.*` project.

### 7.1. Spring Boot Does Not Replace Dependency Verification

Spring Boot simplifies packaging and manages dependencies via its BOM, yet does not eliminate SWF's compatibility requirements. Before locking a Boot version:

1. Identify which Spring Framework version Boot manages.
2. Identify which Spring Security version is used if security is enabled.
3. Verify the SWF release is built/tested against that Framework line.
4. Confirm the embedded Servlet container provides the right Servlet API.
5. Run a dependency tree check to catch multiple Spring versions or mixed `javax`/`jakarta` APIs.

Generation alignment guide:

| Application platform | SWF line to evaluate |
|---|---|
| Spring Boot 2.x / Spring 5 / `javax.*` | SWF 2.5.x |
| Spring Boot 3.x / Spring 6 / `jakarta.*` | SWF 3.0.x |
| Spring Boot 4.x / Spring 7 / Jakarta EE 11 | SWF 4.0.x |

This is a generation-level guide, not a guarantee that every Boot patch and SWF patch are binary-compatible. Cross-check dependency management for specific releases. SWF 4.0.2 was released with Spring Framework 7.0.11 and Spring Security 7.0.9; do not force a different version merely because your project BOM specifies it without running integration tests.

## 8. Configuring JSF to Match the Version

If you choose JSF, you need both dependencies and lifecycle configuration. The example below illustrates configuration for Spring Web Flow 4.x and Jakarta Faces:

~~~xml
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="facesContextListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices"
                       base-path="/WEB-INF">
    <webflow:flow-location-pattern value="**/*-flow.xml"/>
</webflow:flow-registry>

<faces:flow-builder-services id="flowBuilderServices"/>

<bean id="facesContextListener"
      class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener"/>

<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
</bean>
~~~

With JSF, configure `FacesServlet` so JSF initializes. However, Web Flow–controlled requests normally route through Spring's `DispatcherServlet`; `JsfFlowHandlerAdapter` replaces the standard MVC adapter and uses `JsfAjaxHandler`.

Do not apply JSF 2.x `javax.faces.*` configuration to JSF 4.x. In the Jakarta generation, context parameters and classes all move to `jakarta.faces.*`.

## 9. Signs You Chose the Wrong Platform

| Symptom | Common cause | Where to check |
|---|---|---|
| `ClassNotFoundException: javax.servlet...` | `javax` code/library running on Jakarta container | Check SWF, Spring, and dependency generations |
| `ClassNotFoundException: jakarta.servlet...` | Jakarta library running on legacy Java EE container | Upgrade container/framework or use matching legacy SWF |
| `NoSuchMethodError` in Spring | Mixing mismatched Spring module versions | Inspect dependency tree and BOM |
| Flow URL returns 404 | `FlowHandlerMapping` mismatch or flow unregistered | Check path, registry, and handler order |
| Flow runs but view returns 404 | `ViewResolver` cannot resolve view ID | Check prefix/suffix, resolver, and `viewFactoryCreator` |
| JSP fails to render in executable JAR | Spring Boot packaging limitation for JSP | Use WAR with Tomcat/Jetty or pick another template engine |
| JSF lacks `FacesContext` | Missing JSF bootstrap/lifecycle listener or wrong adapter | Check `spring-faces`, `FacesServlet`, and `FlowFacesContextLifecycleListener` |
| JSF classes fail to load | JSF uses wrong `javax`/`jakarta` generation | Match JSF version against SWF version |
| Flow runs on MVC but not on WebFlux | SWF integrates Servlet MVC, not reactive adapters | Use Servlet/MVC for flows or pick another approach |

### 9.1. Inspecting the Dependency Tree

With Maven, inspect which Spring and Servlet API dependencies are resolved:

~~~bash
mvn dependency:tree
~~~

Look for these artifacts:

- `org.springframework:spring-webmvc`
- `org.springframework:spring-context`
- `org.springframework.webflow:spring-webflow`
- `org.springframework.webflow:spring-faces` if using JSF
- `jakarta.servlet:jakarta.servlet-api` or `javax.servlet:javax.servlet-api`
- JSF implementation and component libraries if present

Do not package the Servlet API in a way that causes the container and application to load two incompatible API versions. When deploying a WAR to a container, verify dependency scopes and how the container provides the Servlet API.

## 10. Process for Selecting a Stack for a New Project

Follow this sequence to avoid picking UI tech before confirming the platform:

~~~mermaid
flowchart TD
    A["Multi-step workflow needing server-managed state?"] -->|"No"| X["Use standard MVC/API"]
    A -->|"Yes"| B["Can the app run Servlet + Spring MVC?"]
    B -->|"No"| Y["Split a Servlet app or pick another solution"]
    B -->|"Yes"| C["Choose Java / Spring / Servlet generation"]
    C --> D{"Target namespace"}
    D -->|"javax / Spring 5"| E["Evaluate SWF 2.5.x for legacy"]
    D -->|"jakarta EE 9/10 / Spring 6"| F["Evaluate SWF 3.0.x"]
    D -->|"jakarta EE 11 / Spring 7"| G["Evaluate SWF 4.0.x"]
    E --> H["Select matching ViewResolver or JSF version"]
    F --> H
    G --> H
    H --> I["Verify container, packaging, and dependency tree"]
    I --> J["Run HTTP integration tests"]
~~~

For new projects at the time of this lesson, the first configuration to evaluate is SWF 4.0.2 on Java 17+, Spring Framework 7.0.x, and Servlet 6.1. For server-rendered UIs, choose Thymeleaf or FreeMarker; if the organization already has a JSF component library and wants to keep the component model, verify JSF 4.1+ with Spring Faces.

## 11. Selection Scenario: Upgrading a Booking System

Suppose an existing booking application currently runs:

- Java 11.
- Spring Framework 5.3.
- Tomcat 9.
- Spring MVC and JSP/JSTL.
- Booking flow on Spring Web Flow 2.5.x.

The project team wants to upgrade the runtime to Java 21 and move to Jakarta EE.

### Option A: Keep the Current Stack Short-Term

Keep SWF 2.5.x and JSP while preparing a migration plan. This reduces simultaneous change, yet requires checking Java/Spring 5 support status and security plans. Do not treat this as a default long-term target.

### Option B: Upgrade to SWF 3.0.x

Upgrade Java to 17+, move to Spring Framework 6, move the container to Servlet 5/6, and migrate `javax.*` libraries to `jakarta.*`. You may keep JSP if the container/packaging supports it, or switch views to Thymeleaf. JSF, if present, must upgrade to 4.0+.

### Option C: Upgrade Directly to SWF 4.0.x

Choose Java 17+, Spring Framework 7.0.x, Servlet 6.1, and Jakarta EE 11. This line fits a newer platform target yet has a wider migration scope, especially if the app retains libraries supporting only `javax.*` or Tiles.

Before picking Option C, inventory:

- Servlet filters, listeners, and custom tags.
- Security, persistence, validation, and file upload libraries.
- JSF component libraries if used.
- JSP/JSTL and layout frameworks.
- Third-party libraries importing `javax.*`.
- Spring Security and authorization configuration.

Do not upgrade the container first only to discover an old library cannot load on a Jakarta runtime. Migration must be validated from compile time through real HTTP requests.

## 12. Compatibility Testing After Choosing a Stack

An application starting up does not prove flows work. Test both request routing and view rendering:

1. Start the target Servlet container and Spring application context.
2. Verify `DispatcherServlet` receives the flow URL.
3. Verify `FlowHandlerMapping` resolves the right flow ID.
4. Verify `FlowHandlerAdapter` invokes `FlowExecutor` properly.
5. Open the flow and confirm the first `view-state` renders.
6. Submit an event and verify transition to the next state.
7. Verify form binding, validation, and error messages.
8. Verify redirects/PRG, Back/Refresh, and execution URLs.
9. If using AJAX, test partial rendering and embedded mode.
10. If using JSF, verify `FacesContext`, event lifecycle, and component libraries.
11. If deploying a WAR, run on the target container rather than only an embedded server.
12. Inspect the dependency tree for two Servlet API generations or conflicting Spring modules.

### 12.1. Testing the View Technology Specifically

For JSP, test rendering inside the actual WAR packaging. For Thymeleaf/FreeMarker, verify `ViewResolver` receives view IDs and model attributes correctly. For JSF, verify requests dispatch through the SWF adapter and initialize the Faces lifecycle properly.

Testing the flow engine with mocks does not replace HTTP tests with a container and view rendering. Include at least one integration test running through `DispatcherServlet` to catch broken mappings, resolvers, or Servlet APIs.

## 13. Architectural Mistakes to Avoid

- Choosing SWF merely because the app uses Spring Boot, without verifying whether a guided flow is truly needed.
- Choosing SWF 4 while retaining `javax.*` Servlet libraries.
- Upgrading Spring Framework while forgetting Spring Security, Spring Faces, or dependent libraries.
- Using WebFlux as the web stack and expecting `FlowHandlerAdapter` to run on the reactive dispatcher.
- Choosing JSP for an executable JAR without checking packaging restrictions.
- Pairing JSF 2.x with SWF 3/4.
- Keeping Tiles during Jakarta migration without verifying compatibility.
- Treating React/Vue as a Spring MVC `ViewResolver`.
- Exposing a flow URL while letting controllers and an SPA mutate state independently without a clear contract.
- Testing only context startup without testing event submission and view rendering.
- Forcing Spring versions via dependency overrides without checking which version the SWF release was built against.

## 14. Practice Exercise: Choosing a Stack for a Room-Booking Workflow

A development team is preparing a room-booking application with these steps:

~~~text
search → selectRoom → guestDetails → payment → confirmation
~~~

Propose a stack and justify each choice:

**Requirements:**

1. Determine whether the app fits Servlet + Spring MVC + SWF.
2. Choose an SWF line and specify Java, Spring Framework, Servlet API, and namespace.
3. Select a compatible Tomcat/Jetty/container.
4. Choose JSP, Thymeleaf, FreeMarker, or JSF; explain why.
5. If choosing JSF, specify the JSF version and Spring Faces configuration.
6. If using Spring Boot, confirm the BOM and packaging.
7. If using JSP, verify executable JAR/WAR and container compatibility.
8. Configure `FlowRegistry`, `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter`.
9. Configure `ViewResolver` for `view-state` rendering.
10. Write an integration test opening the flow, submitting events, rendering the next state, and verifying PRG.

**Migration verification tasks:**

- Attempt to compile a class using `javax.servlet` on a Jakarta stack.
- Attempt to run a flow with an incorrect view resolver prefix/suffix.
- Attempt to package JSP inside an executable JAR.
- Test firing events over AJAX and inspect the execution URL.
- Inspect the dependency tree to confirm there are no duplicate Spring/Servlet API versions.

### Self-Check Questions

**1. Which web stack does Spring Web Flow integrate with directly?** Servlet-based Spring MVC, via `DispatcherServlet`, `FlowHandlerMapping`, and `FlowHandlerAdapter`.

**2. Why isn't SWF a WebFlux library?** SWF relies on Servlet request/response and Spring MVC flow adapters; WebFlux has a reactive dispatcher and a different contract.

**3. What is the key difference between SWF 2.5 and 3/4?** SWF 2.5 belongs to the `javax.*` generation; SWF 3/4 belong to the `jakarta.*` generation with newer Java/Spring/Servlet baselines.

**4. Which Servlet API does SWF 4.0.2 require?** Servlet 6.1, along with Java 17+ and the Spring Framework 7.0 baseline.

**5. What is the minimum JSF version required by SWF 4.0?** JSF 4.1 or higher.

**6. Can Thymeleaf be used with SWF?** Yes, by configuring a Thymeleaf `ViewResolver` and `MvcViewFactoryCreator` so `view-state` views use that resolver.

**7. Why might JSP fail to run in a Spring Boot executable JAR?** Embedded Tomcat/Jetty only support JSP in WAR packaging; Undertow does not support JSP.

**8. When should subflow input/output be used instead of sharing objects through the UI?** When a clear data contract is needed between parent flow and subflow; the UI does not dictate the data mapping mechanism.

**9. Is Tiles a safe choice for SWF 3/4?** Do not assume so; Tiles was not migrated to Jakarta during the SWF 3 migration.

**10. What test proves the integration truly works?** An integration test through the Servlet container/`DispatcherServlet` that opens the flow, submits events, renders views, and checks dependency/runtime compatibility.

## 15. Pre-Project Checklist

- [ ] The use case genuinely requires a guided, stateful flow.
- [ ] The application can run on Servlet and Spring MVC.
- [ ] Selected the right SWF line matching Java and Spring Framework.
- [ ] Servlet container supports the required Servlet API baseline.
- [ ] `javax.*` or `jakarta.*` namespace is consistent.
- [ ] Spring Security and Spring modules use compatible versions.
- [ ] Selected a view technology with a compatible `ViewResolver`/adapter.
- [ ] If using JSF, JSF version matches SWF and Spring Faces is configured.
- [ ] If using JSP, packaging and container support JSP.
- [ ] Not relying on Tiles for a new Jakarta stack.
- [ ] If using an SPA, flow execution URL, session, CSRF, and event contract are clearly defined.
- [ ] Registered `FlowRegistry`, `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter`.
- [ ] Configured `MvcViewFactoryCreator` with the actual `ViewResolver`.
- [ ] Dependency tree does not mix Servlet/Spring generations.
- [ ] Integration tests exist covering HTTP and real view rendering.
- [ ] Migration plan exists if currently on Spring 5 or Java EE `javax.*`.

**Remember:** Spring Web Flow requires a compatible Servlet platform and is typically orchestrated through Spring MVC. Align Java, Spring Framework, Servlet API, and namespace first; only then choose JSP, Thymeleaf, FreeMarker, or JSF. For a modern Jakarta EE 11 stack, SWF 4.0.2 uses a Java 17+, Spring Framework 7.0, and Servlet 6.1 baseline. If using Boot, JSF, or an SPA, verify packaging, adapters, resolvers, and lifecycle with integration tests over real requests.

### References

- [Spring Web Flow 4.0.2 Reference — Web Flow 4.0 Baseline](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/)
- [Spring Web Flow 4.0.2 Reference — Spring MVC Integration and View Resolution](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/)
- [Spring Web Flow 3.0.2 Reference — Requirements and JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/)
- [Spring Web Flow 2.5.1 Reference — Requirements and What’s New](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/)
- [Spring Web Flow 3.0.0 Released — Jakarta EE migration and Tiles removal](https://spring.io/blog/2023/07/13/spring-web-flow-3-0-0-released/)
- [Spring Web Flow Releases — dependency upgrades for 3.0.2 and 4.0.2](https://github.com/spring-projects/spring-webflow/releases)
- [Spring Framework Versions — JDK and Jakarta EE support ranges](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions)
- [Spring Framework — View Technologies in Spring MVC](https://docs.spring.io/spring/reference/web/webmvc-view.html)
- [Spring Boot — JSP Limitations](https://docs.spring.io/spring-boot/3.5/reference/web/servlet.html)
