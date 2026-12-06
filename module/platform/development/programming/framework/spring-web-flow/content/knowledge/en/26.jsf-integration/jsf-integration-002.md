# Checking Faces, Servlet, and Component Library Versions for Spring Web Flow Integration

## 1. Objectives and scope

An application using **Spring Web Flow (SWF)** together with **Jakarta Faces / JavaServer Faces (JSF)** requires components across multiple layers to work compatibly: Spring Framework, `spring-webflow`, `spring-faces`, the Faces API, the Faces implementation, the Servlet container, and UI libraries such as PrimeFaces or OmniFaces. These layers collaborate to process multi-step forms, from rendering a `view-state` to the user firing an event, JSF converting and validating values, Web Flow selecting a `transition`, and returning to a view or ending the flow.

For example, an appointment scheduling screen uses `<h:form>`, `<h:inputText>`, `<h:commandButton>`, and a calendar component from a UI library. The application may **compile successfully** yet fail at startup if `javax.faces.*` and `jakarta.faces.*` APIs are mixed; it may also start up yet fail during Ajax rendering or JSF view state restoration due to an incompatible component library.

This lesson belongs to the **JSF Integration** chapter and focuses on **checking Faces, Servlet, and component library versions** before configuring or upgrading a Spring Web Flow application. It guides you through identifying the current stack, cross-checking version requirements, analyzing dependencies, and verifying a flow with a JSF UI.

After this lesson, you will be able to:

1. Distinguish **Faces specification/API**, **Faces implementation**, **Spring Faces integration**, **Servlet API/container**, and **component library**.
2. Read the baseline compatibility matrix for Spring Web Flow 2.5, 3.0, and 4.0 with JSF/Jakarta Faces and Java/Servlet environments.
3. Verify declared versions, resolved dependency versions, packaged JARs, and what actually runs at runtime.
4. Detect `javax.*`/`jakarta.*` mismatches, duplicate implementations, missing CDI/EL, and UI library version mismatches.
5. Design smoke tests for Facelets rendering, data conversion, JSF validation, SWF navigation, Ajax, and session/view-state recovery.

## 2. Decomposing the stack: all called "JSF", but not a single library

```mermaid
flowchart TB
    U["Browser: HTML, JavaScript, Ajax"] --> SV["Servlet container: Tomcat / Jetty / Application Server"]
    SV --> MVC["Spring MVC DispatcherServlet"]
    MVC --> SWF["Spring Web Flow: FlowExecutor, states, transitions"]
    SWF --> SF["Spring Faces: JSF view factory, context listener, adapter"]
    SF --> JSF["Jakarta Faces API + implementation"]
    JSF --> UI["Facelets XHTML, h:/f:/ui:, component library"]
    JSF --> EL["Jakarta EL + CDI + validation (feature-dependent)"]
    UI --> U
```

| Component | Function | Examples to inventory |
|---|---|---|
| **Spring Web Flow** | Manages flow execution, states, events, transitions, subflows, and scopes. | `org.springframework.webflow:spring-webflow`, version 3.x/4.x. |
| **Spring Faces integration** | Connects the JSF lifecycle/views with Web Flow and Spring MVC. | `org.springframework.webflow:spring-faces`, same release line as Web Flow. |
| **Faces API** | Interfaces, annotations, lifecycle, and component contracts defined by the specification. | `jakarta.faces-api` or server-provided API. |
| **Faces implementation** | Runtime code implementing the spec and rendering components. | Mojarra or Apache MyFaces (depending on environment). |
| **Servlet API/container** | HTTP requests/sessions, servlets/filters, classloaders, and web resources. | Servlet 6.0 with Tomcat 10.1; Servlet 6.1 with Tomcat 11. |
| **EL/CDI/Validation** | Evaluates `#{...}`, manages beans/contexts, and performs validation. | Jakarta EL, CDI, Bean Validation provider when needed. |
| **UI component library** | Provides extended components, themes, resource bundles, and Ajax clients. | PrimeFaces, OmniFaces, BootsFaces, or internal libraries. |
| **Facelets/view resources** | Defines templates and how the component tree is composed. | `*.xhtml`, `ui:composition`, `faces-config.xml`, JavaScript/CSS. |

**Do not equate the Faces API with the Faces implementation.** An application may compile because `jakarta.faces-api` is present, yet when deployed to Tomcat still lack a Faces implementation to build the component tree and execute the lifecycle. Conversely, an application server may ship with a built-in Faces implementation; packaging another implementation inside the WAR can cause classloader conflicts or initialize two sets of factories.

Spring Faces is a bridge dedicated to SWF/JSF integration; the presence of `spring-webflow` **does not by itself prove** that the project has properly installed `spring-faces` or is using the right JSF adapter.

## 3. Published baselines for Spring Web Flow generations

The following table states only **notable official baseline requirements** and their relationship to adjacent technologies. It does **not** certify that every patch release of third-party products is mutually compatible.

| SWF Line | Java and Spring | Faces requirement when using JSF | Servlet/container to consider |
|---|---|---|---|
| **SWF 2.5.x** | Upgraded baseline to Spring Framework 5, Java 8 or higher. | **JSF 2.2 or higher** per SWF 2.5 documentation. | The Spring 5 line has a Servlet 3.1 baseline; applications of this generation typically use `javax.servlet.*` APIs. |
| **SWF 3.0.x** | **Java 17+**, **Spring Framework 6.0+** per 3.0 reference. | **Jakarta Faces (JSF) 4.0+**. | Requires a Servlet/Jakarta stack compatible with Spring 6 and Faces 4; e.g., one candidate is Tomcat 10.1 with Servlet 6.0. |
| **SWF 4.0.x** | **Java 17+**, **Spring Framework 7.0 baseline**. | **Jakarta Faces (JSF) 4.1+**. | Reference 4.0 requires **Servlet 6.1**; an example container meeting this baseline is Tomcat 11. |

Reference sources: [SWF 2.5 Reference](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/whatsnew.html), [SWF 3.0 Reference](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/), [SWF 4.0 Reference](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/).

Two important caveats:

- "JSF 2.2 or higher" in the **SWF 2.5** docs was written for an older library generation; you cannot infer from version-number comparison alone that SWF 2.5 automatically runs with Faces 4. The `javax.*` to `jakarta.*` namespace transition changes API and binary compatibility.
- "SWF 3.0 requires Spring 6.0 or higher" is the baseline statement of the 3.0 documentation. When targeting Spring Framework 7, check the **supported SWF line** and actual patch releases; SWF 4.0 is the line with a published Spring 7 baseline.

### 3.1. A Servlet container does not provide everything in Jakarta EE

According to the Apache Tomcat version table:

| Tomcat | Servlet | Jakarta Pages/JSP | EL | Minimum container Java | Key point to remember |
|---|---|---|---|---|---|
| **Tomcat 9.0.x** | Servlet 4.0 | JSP 2.3 | EL 3.0 | Java 8 | Java EE/`javax.servlet.*` foundation. |
| **Tomcat 10.1.x** | Servlet 6.0 | Jakarta Pages 3.1 | EL 5.0 | Java 11 | Jakarta EE 10 web stack line; when using SWF 3/Jakarta Faces 4, app Java must meet the **Java 17+** baseline. |
| **Tomcat 11.0.x** | Servlet 6.1 | Jakarta Pages 4.0 | EL 6.0 | Java 17 | Jakarta EE 11 web stack line, satisfying SWF 4's Servlet 6.1 requirement. |

Tomcat is a **Servlet container**, not a full Jakarta EE application server. Therefore Tomcat includes Servlet/JSP/EL, but you cannot assume it bundles a JSF implementation, a CDI container, or all Bean Validation features. With Mojarra or MyFaces, check separately for missing companion runtimes and how they are packaged.

On WildFly, Open Liberty, Payara, or similar application servers, some APIs/implementations may already be provided by the server. In that case, cross-check enabled server features, classloader policies, and actual versions; do not mechanically copy all dependencies from a Tomcat example into your WAR.

Source: [Apache Tomcat — Which Version](https://tomcat.apache.org/whichversion).

### 3.2. Faces implementation requirements must also be checked

For example, **Eclipse Mojarra 4.0** publishes runtime requirements such as Jakarta Servlet 6.0, EL 5.0, and CDI 4.0; **Mojarra 4.1** requires Java 17, Jakarta Servlet 6.1, EL 6.0, and CDI 4.1. Some supporting libraries, such as WebSocket/JSON Processing/Bean Validation, are only needed when the corresponding features are used; do not assume all of them are mandatory in every application.

**Mojarra is not another name for the spec.** Faces 4.1 is a specification level; Mojarra 4.1 is one implementation. If you use Apache MyFaces, check **MyFaces' release notes and support matrix** rather than applying Mojarra's dependency table verbatim.

Sources: [Mojarra runtime requirements](https://eclipse-ee4j.github.io/mojarra/), [Mojarra 4.1](https://github.com/eclipse-ee4j/mojarra), [Jakarta Faces 4.1](https://jakarta.ee/specifications/faces/4.1/).

## 4. Understanding the `javax.faces` to `jakarta.faces` transition

The biggest change between Java EE-era JSF and modern Jakarta EE JSF is the **namespace**. For example:

```java
// Legacy application using JSF 2.x:
import javax.faces.context.FacesContext;
import javax.faces.component.UIComponent;
import javax.servlet.http.HttpServletRequest;

// Modern Jakarta Faces 4.x + Servlet stack:
import jakarta.faces.context.FacesContext;
import jakarta.faces.component.UIComponent;
import jakarta.servlet.http.HttpServletRequest;
```

Both groups may share identical class names yet are **different binary types**. A custom converter compiled to implement `javax.faces.convert.Converter` does not automatically become a valid converter for `jakarta.faces.convert.Converter`.

When taking inventory, classify at least:

1. **Java imports**: `javax.faces.*`/`jakarta.faces.*`, `javax.servlet.*`/`jakarta.servlet.*`, `javax.validation.*`/`jakarta.validation.*`.
2. **Dependencies**: Whether APIs/implementations belong to the Java EE or Jakarta EE era, including transitive dependencies pulled in by component libraries.
3. **View config**: `web.xml`, `faces-config.xml`, context-params, taglib URIs, and EL namespaces in Facelets.
4. **Runtime**: Which APIs the server provides; which APIs/implementations the WAR contains; whether any classloader overrides exist.
5. **Custom extensions**: `Converter`, `Validator`, `PhaseListener`, `ExceptionHandler`, `ResourceHandler`, custom JSF components/renderers, and JavaScript assets.

With modern Facelets, namespaces can be declared as follows:

```xhtml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core"
      xmlns:ui="jakarta.faces.facelets">
    <h:head />
    <h:body>
        <h:outputText value="Checking that Faces is working" />
    </h:body>
</html>
```

This is an example for the Jakarta Faces 4.x stack. JSF 2.x projects typically use URIs like `http://xmlns.jcp.org/jsf/html` or older URIs; whether legacy URIs remain supported depends on the library version. When migrating, follow your Faces implementation's documentation instead of blindly running find-and-replace on every `javax` string.

### Common conflict symptoms

| Symptom | Suspected cause | How to verify |
|---|---|---|
| `NoClassDefFoundError: javax/faces/...` on Jakarta Faces 4 | A library or custom class still references legacy JSF. | Inspect the dependency tree and the failing class's bytecode/stack trace. |
| `ClassNotFoundException: jakarta/faces/...` | Missing compatible Jakarta Faces API/implementation or misconfigured server classpath. | Check the WAR, server modules, and startup logs. |
| `NoSuchMethodError` or `ClassCastException` when rendering components | API and implementation or component library belong to different generations. | Cross-check source JARs, actually loaded versions, and the compatibility matrix. |
| Server starts but pages throw `TagException`/taglib errors | Taglib URI or view library version mismatch. | Check XHTML files, Facelets libraries, and migration guides. |
| Multiple `FactoryFinder`/factory registrations or JSF startup failure | Possibly two implementations loaded or missing CDI/EL. | Inspect classloaders, WAR contents, and boot logs. |

**Not every error above has only a single cause.** This table helps narrow down testable hypotheses instead of debugging by swapping JARs at random.

## 5. Four-level evidence inventory model

Reporting "the app is using JSF 4" is too vague. Separate four levels:

| Level | Question | Evidence |
|---|---|---|
| **Declared** | What versions do the build file/BOM declare? | `pom.xml`, version catalogs, `build.gradle`, BOMs. |
| **Resolved** | Which versions does the dependency manager choose after transitive resolution? | Maven dependency tree, Gradle dependencies/dependencyInsight. |
| **Packaged** | Which JARs are actually inside the WAR/JAR? | `WEB-INF/lib`, `BOOT-INF/lib`, deployed artifact. |
| **Running** | Which implementation is the process/server actually loading? | Startup logs, server features/modules, classloader evidence, image digest. |

Never assume **running = declared**. For instance, a POM declares Mojarra, yet the WAR excludes the implementation with `provided` scope and the application server loads server-provided MyFaces. In that situation, actual behavior is governed by the runtime classpath.

### 5.1. Minimum inventory sheet

| Field to record | Illustrative example | Why it is needed |
|---|---|---|
| Application, environment, timestamp | `portal-booking / staging / 2026-11-25` | Avoids confusing test with production. |
| Running JDK | `Temurin 17.x` | Establishes Java baseline; if different from build JDK, record both. |
| Spring Framework + SWF | `spring-webmvc 6.x / spring-webflow 3.x` | Identifies Spring and Web Flow lines. |
| Spring Faces | `spring-faces 3.x` | Verifies the integration module matches the SWF line. |
| Faces API | `Jakarta Faces 4.0 API` | Identifies the specification level. |
| Faces implementation | `Mojarra 4.0.x` or `MyFaces 4.0.x` | Identifies the actual running engine. |
| Servlet + container | `Tomcat 10.1.x / Servlet 6.0` | Cross-checks runtime requirements. |
| EL/CDI/Validation | Version and provider | Detects missing integration in servlet-only containers. |
| Component library | Name, artifact, version, classifier | Establishes compatibility with the Faces API. |
| UI templates and resources | Facelets `*.xhtml`, Ajax resources | Gauges screen coverage needing tests. |
| Evidence sources | Dependency tree, WAR, startup log | Enables auditability and reproducibility. |
| Owner, verification status | `Verified / Resolved / Unknown` | Highlights remaining gaps. |

*All values in the example column are hypothetical data, not an audit of an existing project.*

A version line shown in `pom.xml` counts only as **Declared**. If the API and implementation modules belong to different version families, mark the status as **Needs investigation** rather than jumping to a root-cause conclusion.

## 6. Inspecting dependencies with Maven

For Maven projects, run these commands in the **repository of the application being inventoried**:

```bash
# Check Java and Maven used for the build
java -version
mvn -version

# Aggregate parent, BOM, and active profiles
mvn help:effective-pom -Doutput=effective-pom.xml

# List resolved dependency graph
mvn dependency:tree -Dverbose -DoutputFile=dependency-tree.txt

# Trace Spring Web Flow / Spring Faces modules
mvn dependency:tree -Dincludes=org.springframework.webflow:*

# Trace JSF implementation and libraries; exact groupIds depend on products used
mvn dependency:tree -Dincludes=jakarta.platform:*,org.glassfish:*,org.apache.myfaces.core:*,org.primefaces:*
```

These commands are **inventory instructions**, not tests already run in this lesson. In multi-module Maven builds, run them on the WAR-producing module and account for the actual reactor and profiles. Some plugin versions differ in `-Dverbose` behavior; inspect the output and adjust filters for your actual dependencies.

Look for at least the following coordinates in the tree:

```text
org.springframework.webflow:spring-webflow
org.springframework.webflow:spring-faces
org.springframework:spring-webmvc
jakarta.faces:jakarta.faces-api
org.glassfish:jakarta.faces
org.apache.myfaces.core:myfaces-impl
org.apache.myfaces.core:myfaces-api
org.primefaces:primefaces
org.omnifaces:omnifaces
jakarta.servlet:jakarta.servlet-api
jakarta.enterprise:jakarta.enterprise.cdi-api
jakarta.el:jakarta.el-api
jakarta.validation:jakarta.validation-api
```

These are **common artifact IDs to search for**, not a mandatory dependency list, nor a guarantee that every runtime uses these exact names. The Faces implementation, CDI, and EL may be supplied by the server under different module names. Similarly, UI libraries may be published with dedicated Jakarta artifacts or classifiers.

If Maven shows the Faces implementation declared with `provided` scope, verify whether the server actually supplies a compatible version. On Tomcat, do not automatically assume `provided` makes sense just because Tomcat includes Servlet and EL.

### 6.1. Finding conflicting transitive dependencies

Suppose `primefaces` version A pulls in an older JSF-related library while the application targets Faces 4.1. Determine:

1. Which parent dependency pulls in that library.
2. Whether it is in `compile`, `runtime`, `test`, or `provided`.
3. Which version the resolver actually selects when multiple constraints exist.
4. Which JAR is packaged and which Java package it uses.
5. Whether a better UI library release exists or whether the conflicting dependency should be excluded.

**Do not fix this by adding even more API versions to the classpath.** Coexisting `javax.faces.*` and `jakarta.faces.*` generations usually indicate an incomplete migration; adding JARs may mask compile errors while causing runtime failures.

## 7. Inspecting dependencies with Gradle and actual artifacts

With Gradle:

```bash
# Linux/macOS - use the project wrapper
./gradlew --version

# Summarize runtime dependencies
./gradlew dependencies --configuration runtimeClasspath

# Who brings spring-faces onto the classpath?
./gradlew dependencyInsight --dependency spring-faces --configuration runtimeClasspath

# Who resolves PrimeFaces and Jakarta Faces API?
./gradlew dependencyInsight --dependency primefaces --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.faces --configuration runtimeClasspath
```

On Windows, use `.\gradlew.bat`. For WAR/enterprise apps, also inspect `providedCompile`, `providedRuntime`, or plugin-specific dependency configurations; a single `runtimeClasspath` graph alone does not prove the full production classpath.

Inspecting the built WAR:

```bash
# Inspect libraries and configuration files inside the WAR
jar tf booking.war

# Inspect MANIFEST if you want to identify build metadata
unzip -p booking.war META-INF/MANIFEST.MF
```

Inside `WEB-INF/lib`, focus on:

- How many Faces implementations (Mojarra/MyFaces) are present, or are there none at all?
- Are the Faces API and implementation compatible, and are they also provided by the server?
- Is there a `spring-faces` JAR matching the `spring-webflow` release line?
- Are there legacy JSF libraries whose bytecode references `javax.faces.*`?
- Are there multiple versions of PrimeFaces/OmniFaces or duplicate versions of the same module?
- Are EL/CDI/Bean Validation implementations present when the runtime requires them?

For executable JARs, inspect `BOOT-INF/lib`; for application servers, examine server modules and classloaders. JAR inspection results from a build machine must be cross-checked against the **actually deployed artifact** to avoid mistaking an unreleased build's version.

## 8. Runtime inspection: container, API, and implementation

### 8.1. Collecting information from startup

For a running application, record clearly:

1. The application process JVM (vendor, major version, build).
2. Container/server version and actual Servlet API.
3. Bootstrapped Faces implementation/version, plus any CDI/EL warnings.
4. Loaded Spring Web Flow, Spring Faces, and component libraries.
5. List of server-provided libraries and classloader policy.
6. Container image/tag/digest if deployed via containers; application artifact SHA/commit.
7. Environment: development, CI, staging, or production, and timestamp of log capture.

Common collection commands:

```bash
# Terminal Java version, only a clue; must match the actual process Java.
java -version

# Standalone Tomcat (run inside the installation's bin directory)
./version.sh
# Windows: version.bat or catalina.bat version
```

Do not assume `java -version` on a laptop is the Java that Tomcat runs with. For container images, prefer image digests, startup banners, and process metadata. For enterprise servers, use the CLI or admin console to read **enabled Faces/Servlet/EL/CDI features**, then cross-check against the WAR.

### 8.2. Evidence-based verification of the implementation

If startup logs report Mojarra/MyFaces and its version, record the verbatim details in the inventory. When deeper inspection is needed, you can check class loading locations/source JARs in a test environment; separate **JSF API classes** from **implementation classes**, because they can come from two different artifacts.

Do not rely solely on `faces-config.xml version="4.0"` or the API dependency version: those values do not prove the runtime implementation version. Likewise, `Package.getImplementationVersion()` can return `null` if manifest metadata is missing; that result means *no evidence*, not a specific version.

## 9. Checking Spring Web Flow – JSF integration points

Even a stack with seemingly valid versions can be wired incorrectly at the request-handling layer.

### 9.1. Components that must appear in the right place

In an XML-style SWF/JSF configuration, the key components include:

- `FlowExecutor` managing execution of the web journey.
- `FlowDefinitionRegistry` and `flow-builder-services` tailored for the Faces environment.
- `FlowFacesContextLifecycleListener` maintaining the appropriate `FacesContext` during Web Flow requests.
- `JsfFlowHandlerAdapter` replacing the standard adapter used in plain Web Flow MVC environments.
- A handler for JSF resources to serve JavaScript/CSS/images generated by Faces and component libraries.
- `DispatcherServlet` receiving flow requests; `FacesServlet` declared to bootstrap JSF per the SWF guide.

**Abbreviated** configuration example, assuming Spring XML namespaces are already declared in the beans file:

```xml
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="facesContextListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="facesFlowBuilderServices">
    <webflow:flow-location-pattern value="/WEB-INF/flows/**/*-flow.xml" />
</webflow:flow-registry>

<faces:flow-builder-services id="facesFlowBuilderServices" />

<bean id="facesContextListener"
      class="org.springframework.faces.webflow.FlowFacesContextLifecycleListener" />

<faces:resources />

<bean class="org.springframework.faces.webflow.JsfFlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

This is a **learning snippet**, omitting full `beans`/`xsi:schemaLocation`, Spring MVC handler mapping, security, and flow files. In Java configuration, SWF provides `AbstractFacesFlowConfiguration` with matching beans and resource handler support; use the configuration style appropriate to your chosen version.

Servlet configuration for the Jakarta generation may contain:

```xml
<servlet>
    <servlet-name>Faces Servlet</servlet-name>
    <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
<servlet-mapping>
    <servlet-name>Faces Servlet</servlet-name>
    <url-pattern>*.faces</url-pattern>
</servlet-mapping>
<context-param>
    <param-name>jakarta.faces.DEFAULT_SUFFIX</param-name>
    <param-value>.xhtml</param-value>
</context-param>
```

Per the SWF 3/4 reference, when flows are served through `DispatcherServlet`, `FacesServlet` is normally declared to initialize JSF and is **not the primary endpoint for flow requests**. The `/spring/*` path or specific `DispatcherServlet` mapping must be checked separately in the project.

**Dangerous pitfall:** an administrator sees `FacesServlet` not directly receiving flow requests and deletes it. JSF bootstrapping can break, causing rendering or resource registration errors. Do not remove servlets/configs merely because flow URLs run through MVC.

### 9.2. Comparing lifecycles before choosing tests

With regular Spring MVC forms, postback data is bound into the model by Web Flow in `view-state`. In JSF integration, the **Faces lifecycle** also manages the component tree, conversion, validation, updating model values, and JSF action events. SWF receives those events to decide transitions.

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant Browser as Browser
    participant MVC as DispatcherServlet / SWF adapter
    participant JSF as Faces lifecycle
    participant Flow as Web Flow execution
    User->>Browser: Open booking screen
    Browser->>MVC: Request to start flow
    MVC->>Flow: Start flow, enter view-state
    Flow->>JSF: Render Facelets/component tree
    JSF-->>Browser: HTML, JS/CSS, view state
    User->>Browser: Fill form and click Continue
    Browser->>MVC: Postback with JSF view state + action
    MVC->>JSF: Restore view, decode, convert, validate
    alt Conversion or validation error
        JSF-->>Browser: Re-render form and h:messages
    else Valid input
        JSF->>Flow: Action outcome = next
        Flow->>Flow: transition next
        Flow->>JSF: Render next state
        JSF-->>Browser: New view or appropriate response
    end
```

The diagram shows the major steps, omitting fine-grained JSF lifecycle phases. SWF navigation rules may also include model-level validation/actions and permission checks before changing state; for sensitive business operations, do not rely solely on JSF field validation.

## 10. Checking component libraries: PrimeFaces, OmniFaces, and other extensions

### 10.1. "Component library supports Faces 4" can mean several things

A component library version may:

- Be compiled against the right `jakarta.faces.*` API.
- Support the required Faces specification level.
- Work with **Mojarra** yet remain unverified by its maintainers on **MyFaces**, or vice versa.
- Have runtime dependencies on EL/CDI/Bean Validation or another Jakarta specification.
- Require resources/JavaScript/stylesheets that match the exact component library build.
- Ship a separate Jakarta classifier/artifact depending on the product and release line.

Therefore, each inventory row should include **groupId:artifactId:version[:classifier]**, version source, release notes/support matrix, and tested scenarios. Reading a marketing page that says "Jakarta supported" is not enough to lock down a specific Faces/Servlet combination.

### 10.2. Questions to answer for each library

| Question | Required evidence | Action if unclear |
|---|---|---|
| Does the artifact use the target JSF namespace? | Release notes, JAR bytecode, dependency tree. | Pick the compatible artifact/classifier or mark as a blocker. |
| Does it support Faces 4.0 or 4.1? | Vendor compatibility matrix. | Check the specific version; do not guess from version numbers. |
| Are there differences between Mojarra and MyFaces? | Documentation, issue tracker, or supported test matrix. | Run smoke tests on the actual implementation in use. |
| Which CDI/EL/Validation specs does it depend on? | Dependency metadata and documentation. | Add the right runtime or configure server features. |
| Are Ajax resources served through SWF? | Browser network tab, `JsfResourceRequestHandler`, or `faces:resources`. | Check handlers, URL paths, and security filters. |
| Do themes and static assets match the version? | Browser network, JS console, resource names. | Upgrade bundles together and clear caches during testing. |
| Do custom components/renderers use legacy APIs? | Source code, bytecode, stack traces. | Migrate source and rebuild against Jakarta. |

### 10.3. Do not check only the Maven version of PrimeFaces

For UI libraries with JavaScript and CSS, bugs may surface only in the browser:

- The page renders, yet the calendar widget fails to initialize.
- Clicking a button triggers an Ajax request, yet the server returns full HTML instead of a JSF partial-response.
- JS or CSS resources return `404` or are blocked by a Spring Security filter.
- Ajax updates the wrong client ID due to a JSF naming container.
- Validation shows errors, yet the fragment does not update.
- Session timeout invalidates the view-state token.

To diagnose, inspect the **network tab**, response content types, request parameters, console errors, and server logs. Remember that `Faces/JSF view state` and `Web Flow execution state` are **two distinct layers**: Faces manages the component tree and view state, while Web Flow manages the state of the multi-step journey. Check both when errors occur on repeated requests.

## 11. Mini example for testing events and views

A flow illustrating an email entry screen followed by a review page:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterEmail">

    <var name="registration"
         class="com.example.registration.RegistrationForm" />

    <view-state id="enterEmail" view="enterEmail.xhtml">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review" view="review.xhtml">
        <transition on="back" to="enterEmail" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

`RegistrationForm` is a sample JavaBean with a `String` `email` property and getter/setter, stored in `flowScope` via the `<var>` lifecycle. The Facelets view uses EL to access the model:

```xhtml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core">
    <h:head />
    <h:body>
        <h:form id="registerForm">
            <h:outputLabel for="email" value="Email" />
            <h:inputText id="email"
                         value="#{registration.email}"
                         required="true"
                         requiredMessage="Please enter your email">
                <f:validateRegex pattern=".+@.+\..+" />
            </h:inputText>

            <h:message for="email" />
            <h:commandButton value="Continue" action="next" />
            <h:commandButton value="Cancel" action="cancel" immediate="true" />
        </h:form>
    </h:body>
</html>
```

Key observations:

- `value="#{registration.email}"` is JSF EL referencing a model managed by Web Flow.
- `action="next"` emits the `next` event to transition to `review` per the flow definition.
- `required="true"` and `<f:validateRegex>` run in the **Faces component lifecycle**; on error, `h:message` displays the error and the user normally remains on the view.
- `immediate="true"` on the Cancel button is a JSF mechanism for early action execution, suited when cancelling should bypass input validation errors. End-to-end testing is needed: SWF transitions and business actions must still satisfy system requirements.
- The example intentionally omits `model` on `view-state`: in JSF integration, JSF EL and the component lifecycle handle form values; understand how this differs from the Spring MVC data binder mechanism.
- `review.xhtml`, security configuration, JSF resources, CDI/EL, and Servlet mappings must be provided by a real application; the snippet above focuses on **runtime compatibility and JSF events**.

Many real applications replace `h:inputText` with a component library widget. Run smoke tests first with core JSF components, then test again with the library widget. If core components work while the widget fails, shift investigation from basic Web Flow/Faces to **the component library, theme, and Ajax resources**.

## 12. Checklist matrix before selecting a version combination

### 12.1. Matrix template

Create one column per target stack. For example:

| Item | Stack A: SWF 3.x | Stack B: SWF 4.x |
|---|---|---|
| JDK | 17+ | 17+ |
| Spring Framework | 6.x per SWF 3 baseline | 7.x per SWF 4 baseline |
| Spring Web Flow / Faces | `spring-webflow 3.x` + `spring-faces 3.x` | `spring-webflow 4.x` + `spring-faces 4.x` |
| Faces API | Jakarta Faces 4.0+ per SWF 3 | Jakarta Faces 4.1+ per SWF 4 |
| Example Faces implementation | Mojarra 4.0.x / corresponding MyFaces | Mojarra 4.1.x / corresponding MyFaces |
| Candidate Servlet container | Servlet 6.0 (e.g., Tomcat 10.1) | Servlet 6.1 (e.g., Tomcat 11) |
| EL / CDI / Validator | Verify per implementation + server | Verify per implementation + server |
| PrimeFaces/OmniFaces | Version with evidence supporting Faces 4.0 and chosen stack | Version with evidence supporting Faces 4.1 and chosen stack |
| Mandatory smoke tests | Facelets, JSF validation, events, Ajax, session | All prior items, plus impacts of Faces 4.1/Servlet 6.1 changes |

This matrix is a **selection framework**, not a blanket compatibility certification for every PrimeFaces/OmniFaces version. Do not mark a UI library version as "PASS" without checking the release notes for the exact artifact and running tests.

### 12.2. Classifying each cell's result

Use one of four statuses:

- **PASS:** compatibility documentation and matching tests exist on the chosen stack.
- **VERIFY:** preliminary evidence exists, but runtime behavior or packaging has not been verified.
- **BLOCKED:** fails a mandatory baseline or an incompatibility error has been reproduced.
- **NOT USED:** the application does not use that component/feature, with confirmed evidence.

For example, Tomcat 10.1 + SWF 4.0 is **BLOCKED at the Servlet baseline** because Tomcat 10.1 provides Servlet 6.0 whereas SWF 4.0 requires Servlet 6.1. If an application does not use JSF, do not pull in a Faces implementation just to make the matrix look complete; however, this lesson applies to applications **with JSF integration**.

## 13. Practical inspection workflow on a real application

### Step 1 — Freeze the baseline

Record the **commit SHA**, build tool/version, profiles, BOMs, artifact type, environment, container image digest, and collection timestamp. The goal is to make the exact evaluated state reproducible.

### Step 2 — Build the dependency inventory

Capture the effective POM/dependency graph or Gradle runtime graph. Cross-check `spring-webflow`, `spring-faces`, `spring-webmvc`, Faces API, implementation, EL, CDI, Bean Validation, PrimeFaces/OmniFaces, and custom JSF extensions.

### Step 3 — Verify artifacts and server

Unpack the WAR/JAR and inspect packaged JARs. Collect server/Servlet versions, process JVM, server-provided Faces/CDI features, startup logs, and loaded library sources. Clearly mark which details are only at the declared level.

### Step 4 — Classify namespaces and classloaders

Search for `javax.faces.*`/`jakarta.faces.*`, `javax.servlet.*`/`jakarta.servlet.*`, legacy taglibs, and internal library bytecode. Resolve duplicate or missing APIs/implementations.

### Step 5 — Verify Web Flow integration wiring

Check `FlowFacesContextLifecycleListener`, `faces:flow-builder-services`, `JsfFlowHandlerAdapter`, `DispatcherServlet` mapping, `FacesServlet` bootstrap, and resource handlers. Identify which endpoints the test suite exercises.

### Step 6 — Layer-by-layer smoke tests

1. **Bootstrap:** application starts, Faces implementation loads, no `BeanCreationException` or `FactoryFinder` errors.
2. **Static Facelets:** open a page with `h:outputText` and `h:form`; verify the response does not fail from missing EL/CDI.
3. **Model binding and field validation:** submit valid/invalid emails; verify converter/validator, `h:message`, model, and state.
4. **Web Flow navigation:** trigger `next`, `back`, `cancel`; verify transitions, scopes, and target pages.
5. **JSF component library:** swap in an in-use PrimeFaces/OmniFaces widget; check CSS/JS resources and browser console.
6. **Ajax:** trigger `f:ajax` or an Ajax widget; inspect partial responses, update targets, validation errors, and flow events.
7. **View state/session:** refresh, browser back, multiple tabs, session timeout, app redeploy; confirm safe error handling/recovery.
8. **Security:** check CSRF, flow access permissions, direct POSTs, and resource URLs against actual configuration.

### Step 7 — Finalize the matrix

Mark each combination `PASS`/`VERIFY`/`BLOCKED`/`NOT USED`, recording evidence and owners for gaps. Only then decide target versions and upgrade scope.

## 14. Common error table and root-cause tracing

| Symptom | Priority layer to check | Investigation path |
|---|---|---|
| Startup failure: missing `jakarta.faces.context.FacesContext` | Faces API/implementation, runtime classpath | Check versions, packaging, and server modules. |
| Faces factory initialization failure | Faces implementation, CDI/EL, duplicate JARs | Check startup logs, providers, server classloaders. |
| SWF fails to render Facelets | Spring Faces, view factory, servlet mapping | Inspect listener, flow builder services, adapter, and view ID. |
| JSF page renders but form does not change state | JSF action event, flow execution URL, transition | Inspect postback, action outcome, flow logs. |
| Page throws JSF tag or EL error | XHTML namespace, EL, JSF spec | Cross-check Facelets URIs, converters, and JSF implementation. |
| Component library throws `NoSuchMethodError` | API and UI library versions | Check release notes, loaded JARs, artifact classifiers. |
| Ajax requests return `404` for resources | JSF resource handler, Spring MVC/security mappings | Check JS/CSS URLs and `faces:resources`. |
| Ajax fails to update fragment | Partial-response, naming container, client ID | Inspect Network tab, request parameters, render targets. |
| Error restoring view after session timeout | JSF view state + SWF flow execution | Check session, flow repository, expiration handling. |
| CI tests pass, production fails | Different runtime or server-provided libraries | Compare JVM, server, image digest, WAR, and modules. |

Do not fix `NoSuchMethodError` by arbitrarily adding a newer Faces API JAR to the WAR; identify which class loaded the method or is calling an incompatible API.

## 15. Exercises: analyzing three configurations

### Case A — Tomcat 9 and legacy JSF libraries

An application currently runs Spring Web Flow 2.5, Spring Framework 5, Tomcat 9, Mojarra 2.3, and a library referencing `javax.faces.*`.

Tasks:

1. Build an inventory with declared/resolved/packaged/running columns.
2. Identify which elements belong to the Java EE generation.
3. List the minimum changes to investigate if migrating to SWF 3 and Jakarta Faces 4.
4. Explain why changing `spring-webflow` to 3.x in the POM **is not enough**.

### Case B — SWF 4 on Tomcat 10.1

A team upgraded to Java 17, Spring Framework 7, SWF 4.0, and Faces 4.1, but kept Tomcat 10.1.

Question: which layer fails the baseline? State Tomcat 10.1's Servlet version, SWF 4's requirement, and a candidate container satisfying Servlet 6.1. Then describe the remaining components that must still be checked, including Faces implementation, CDI/EL, component library, and runtime packaging.

### Case C — UI library fails even though h:inputText works

A flow with `h:form`, `h:inputText`, and `h:commandButton action="next"` works on staging. However, when replaced with a PrimeFaces calendar widget, the page renders only the label, the calendar does not appear, and the browser console reports JavaScript errors.

Choose the investigation order across: PrimeFaces version/classifier, JSF resource URLs, Network 404/403, JavaScript/CSS conflicts, Facelets namespaces, Ajax naming containers, and exact Faces implementation details. Explain why you should not alter Web Flow `transition` configuration when events in the basic form already work.

### Completion criteria

A satisfactory inventory must:

- Record **exact** Java, Spring, Web Flow, Spring Faces, Faces API, implementation, Servlet API, and server/container versions.
- State component libraries, versions, artifacts/classifiers, and corresponding Faces support sources.
- Distinguish declared, resolved, packaged, and running information.
- Identify `javax.*`/`jakarta.*` namespaces and conflicting libraries if any.
- Include at least one test suite covering **Facelets render, postback/validation, event transitions, Ajax/resources, and session/view-state**.
- Attach evidence or `Unknown/VERIFY` status for unconfirmed items.

## 16. Summary

For stable JSF integration in Spring Web Flow, you must verify **the entire compatibility chain**: Java → Spring Framework → Spring Web Flow + Spring Faces → Servlet/container → Faces API + implementation → EL/CDI/validation → UI component library → Facelets/JSF resources. A single component meeting its own requirements does not prove the whole combination works properly.

Key milestones to remember are **SWF 3.0 requires Faces 4.0+**, and **SWF 4.0 requires Faces 4.1+ and Servlet 6.1**. When upgrading applications from the `javax.*` generation to `jakarta.*`, always collect evidence across the dependency tree, actual artifacts, and runtime, then smoke-test forms, events, Ajax, and sessions. Only once all layers align does the team have a sound basis to upgrade or resolve integration issues.

## 17. References

1. [Spring Web Flow 2.5.x Reference — JSF Integration](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/spring-faces.html) — JSF 2.2+ milestone and legacy Spring Faces mechanics.
2. [Spring Web Flow 3.0.x Reference — JSF Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — Faces 4.0+ requirement, `FlowFacesContextLifecycleListener`, `JsfFlowHandlerAdapter`, and JSF event handling.
3. [Spring Web Flow 4.0.x Reference — Baseline and JSF Integration](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/) — Spring 7, Servlet 6.1, Faces 4.1+, and JSF resources.
4. [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion) — Tomcat 9/10.1/11 and Servlet, Pages/JSP, EL, Java versions.
5. [Eclipse Mojarra — Runtime Requirements](https://eclipse-ee4j.github.io/mojarra/) — requirements for Faces 4.0 implementations and earlier lines.
6. [Eclipse Mojarra 4.1](https://github.com/eclipse-ee4j/mojarra) — Java 17, Servlet 6.1, EL 6.0, CDI 4.1, and feature-dependent APIs.
7. [Jakarta Faces 4.1 Specification](https://jakarta.ee/specifications/faces/4.1/) — specification and Faces 4.1 changes.
