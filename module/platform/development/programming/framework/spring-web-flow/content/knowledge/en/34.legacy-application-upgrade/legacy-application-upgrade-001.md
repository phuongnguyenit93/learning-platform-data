# Inventorying Framework Versions, Containers, and View Technologies When Upgrading a Legacy Spring Web Flow Application

## 1. Why Does the Inventory Step Determine Upgrade Success?

In **Spring Web Flow (SWF)**, a multi-step web journey is controlled by **states, events, transitions, and subflows**. An application can retain form data across multiple requests using `flowScope`, bind and validate models in a `view-state`, render views through Spring MVC or JSF, and handle recovery when an execution expires. These capabilities depend simultaneously on **library versions**, the **Servlet environment**, and the **view technology**.

This is the core challenge of upgrading a legacy system: merely bumping the `spring-webflow` version in the build file will not guarantee that the application runs. For example, a WAR using Web Flow 2.x, Spring Framework 5, `javax.servlet.*`, Tomcat 9, and JSP/Tiles may fail to run when moved to a Spring Framework 6/Jakarta environment without inspecting all related parts. A JSF application also brings additional dependencies on the JSF version, Spring Faces integration, component libraries, and the rendering lifecycle.

**An inventory aims to produce an accurate snapshot of the current system before deciding on an upgrade target.** This lesson belongs to the **Legacy Application Upgrade** chapter and guides you through cataloging and gathering technical evidence for three critical groups:

1. **Framework:** Java, Spring Web Flow, Spring Framework/MVC, Spring Security, Spring Boot (if present), and supporting modules.
2. **Container:** Servlet API, Tomcat/Jetty/Undertow or another application server, WAR/JAR packaging layout, the actual running Java version, and deployment configuration.
3. **View:** JSP/JSTL, Tiles, Thymeleaf, FreeMarker, JSF/Facelets, and any component/Ajax libraries present in each flow.

The output is not a guess like "it looks like it uses Spring 5," but **a table with specific versions, evidence sources, deployment locations, confidence levels, and compatibility risk ratings**. Only then can the team choose the upgrade path, scope of changes, and required test suite.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish between versions **declared at build time**, **resolved in the dependency graph**, **packaged**, and **actually running**.
- Collect information on Web Flow, Spring MVC, Servlet container, JDK, build tool, view technologies, and integrations that risk breaking compatibility.
- Read a dependency tree/BOM and cross-check it against the WAR or runtime to detect duplicate versions, transitive dependencies, or environment differences.
- Build a **compatibility matrix** from vendor documentation and explicitly record support status rather than inferring from version numbers alone.
- Prioritize migration experiments based on evidence and define completion criteria for the inventory step.

## 2. What Layers Make Up a Spring Web Flow System?

```mermaid
flowchart TB
    U["Browser: form, cookie, JS, Ajax"] --> P["Proxy / ingress / load balancer"]
    P --> C["Servlet container: Tomcat, Jetty, Undertow, or app server"]
    C --> S["Servlet API, filter chain, DispatcherServlet"]
    S --> W["Spring MVC + Web Flow: FlowHandlerMapping, FlowHandlerAdapter, FlowExecutor"]
    W --> D["Flow definitions XML: state / event / transition / subflow"]
    W --> V["ViewResolver / JSF integration"]
    V --> T["JSP, Thymeleaf, Tiles, Facelets, component libraries"]
    D --> B["Business services, Spring Security, persistence, validation"]
    T --> U
```

Because there are multiple layers, an upgrade error can surface somewhere different from the part just modified. For example:

- Switching from Tomcat 9 to Tomcat 10.1 changes the **Servlet namespace from `javax.servlet` to `jakarta.servlet`**, affecting filters, listeners, tag libraries, and related libraries alike.
- Upgrading from Spring Framework 5 to 6 changes the Java/Jakarta baseline and several view integrations; legacy applications using Tiles need to evaluate replacement options.
- Keeping the same Flow XML while changing the `ViewResolver` or Thymeleaf version can break view paths, model attribute names, or Ajax fragments.
- Changing the JSF version without inventorying Spring Faces and component libraries can break lifecycle, conversion, and validation even though the flow definition still parses successfully.
- Running a WAR in a different container than the one used during testing can cause deployment, session, or redirect errors.

The inventory must cover **both the dependency graph and the runtime environment**. What is "present in `pom.xml`" is not necessarily what gets loaded when the application runs.

## 3. Key Baselines to Know Before Comparing

The following table lists **requirements published by project/technology documentation**, helping learners see the major transition boundaries. This is not a matrix claiming all combinations are compatible; actual runtime compatibility depends on specific minor versions, component libraries, Java, server, and project configuration.

| Technology Line | Baseline or Notable Requirement | Significance During Inventory |
|---|---|---|
| **Spring Web Flow 2.5** | Developed to integrate with Spring Framework 5; 2.5 documentation states Java 8+, Servlet 3.1, and JSF 2.2+ if using JSF. | Identifies the `javax.*` generation and legacy view dependencies. |
| **Spring Web Flow 3.0.x** | Reference guide 3.0.2 states Java 17+, Spring Framework 6.0+; Jakarta EE ecosystem; if using JSF, documentation requires JSF 4.0+. | Upgrade step requires checking Java, Spring 6, and `jakarta.*` together. |
| **Spring Web Flow 4.0.x** | Reference guide 4.0.1 states Java 17+, **Spring Framework 7.0 baseline**, **Servlet 6.1**; if using JSF, **JSF 4.1+**. | Do not choose Web Flow 4 just because it is the newest line when runtime/container does not meet the baseline. |
| **Apache Tomcat 9.0.x** | Servlet 4.0, JSP 2.3, `javax.servlet.*` ecosystem. | Often where Java EE-era WARs run. |
| **Apache Tomcat 10.1.x** | Jakarta Servlet 6.0, Jakarta Pages (JSP) 3.1. | Requires evaluating the Jakarta namespace for the application and its dependencies. |
| **Apache Tomcat 11.0.x** | Jakarta Servlet 6.1, Jakarta Pages 4.0; Java 17+. | A suitable container candidate to examine when targeting the Servlet 6.1 baseline. |

**Note:** "Spring Web Flow 3.0.x supports Spring Framework 6.0+" is a baseline description in the documentation. It does **not** allow automatically concluding that every newer Spring Framework version is compatible with every Web Flow 3 patch release. Always cross-check the corresponding release notes, dependency management, APIs, and tests.

The upgrade target must be chosen according to the **feasible intersection** of the entire stack. If the application is required to stay on Java 8 or uses a JSF component library that is not yet Jakarta-compatible, you cannot simply swap in Web Flow 3/4 and expect the whole stack to work.

Official references:

- [Spring Web Flow 2.5 — What's New](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/whatsnew.html).
- [Spring Web Flow 3.0.x — Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/).
- [Spring Web Flow 4.0.x — Reference Guide](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/).
- [Apache Tomcat — Which Version](https://tomcat.apache.org/whichversion).
- [Spring Framework 6 — Upgrade Guide](https://github.com/spring-projects/spring-framework/wiki/Upgrading-to-Spring-Framework-6.x).

## 4. Inventorying Across Four Layers of Evidence

You should not record just a single `version` column. For each component, answer four questions:

| Evidence Layer | Example | Meaning |
|---|---|---|
| **Declared** — declared configuration | `pom.xml` specifies `spring-webflow:2.5.1.RELEASE`; BOM manages `spring-core`. | Reflects the project's intent, though not necessarily the final version. |
| **Resolved** — selected dependency | Maven dependency tree shows `spring-webmvc:5.x`; Gradle resolution reveals a version conflict. | Shows which library the build actually selected. |
| **Packaged** — artifact contents | WAR contains `WEB-INF/lib/spring-webflow-...jar`; server does not receive `provided` jars in the WAR. | Shows what will be delivered to the runtime. |
| **Running** — in the operating environment | Service's `java -version`, Tomcat startup log, container image digest, actual loaded class. | Proves what the application is running with; this is the key source when diagnosing production issues. |

For example, Maven may declare `spring-webmvc` version 5 in a parent POM, yet the WAR packages a different library in `WEB-INF/lib` or the server uses a shared classloader containing an older jar. Reading only `pom.xml` would make the inventory inaccurate.

**Recommended confidence levels:**

- **Verified:** backed by actual runtime/logs or binary artifacts, with date and environment clearly recorded.
- **Resolved:** backed by a reproducible build lock/dependency tree, though not yet verified at runtime.
- **Declared:** observed only in declared configuration.
- **Unknown:** no evidence collected yet; must be marked unknown rather than filled in by inference.

An application with multiple environments must record **local, CI, staging, and production** separately, because the same WAR may be deployed while running on different Java or container versions.

## 5. Inventorying the Framework and Dependency Graph

### 5.1. What Needs to Be Recorded?

At a minimum, collect:

1. **JDK:** version, vendor, build, architecture, and environment variables/configurations specifying the JDK for build and runtime.
2. **Build tool:** Maven/Gradle version, Maven Wrapper/Gradle Wrapper, compiler plugin, WAR/Boot plugin, dependency management/BOM.
3. **Web framework:** `spring-webflow`; `spring-binding`/`spring-faces` if present; Spring Framework core, beans, context, web, webmvc, expression; Spring Boot if used.
4. **Security:** `spring-security-web`, `spring-security-config`, filter chain, URL/flow protection mechanisms.
5. **Validation & binding:** Bean Validation API, Hibernate Validator or another provider, custom `Converter`, `Formatter`, custom `Validator`.
6. **Persistence:** Hibernate/JPA, transaction manager, DB driver, `HibernateFlowExecutionListener`, or entity/persistence context management tied to flows.
7. **View dependencies:** JSP/JSTL, Tiles, Thymeleaf, JSF implementation, PrimeFaces or component library, Spring Faces, JS/Ajax bundles.
8. **Custom integration:** classes extending `FlowHandlerAdapter`/`FlowExecutor`, custom `FlowExecutionRepository`, listeners, exception handlers, expression parsers, legacy `FormAction`.

Record the **full** artifact name. Libraries with the same display name but a different groupId or servlet namespace may not be interchangeable.

### 5.2. If the Project Uses Maven

The following commands are run in the **target project directory being inventoried** and are examples for learners only, not operations already run on this lesson module:

```bash
# Check the tool and Java used for building
java -version
mvn -version

# Generate effective POM to see parent, profile, BOM, and final versions
mvn help:effective-pom -Doutput=effective-pom.xml

# Full graph, including transitive dependencies and scope
mvn dependency:tree -Dverbose -DoutputFile=dependency-tree.txt

# Filter by library family during analysis (depending on Maven plugin version)
mvn dependency:tree -Dincludes=org.springframework:*,org.springframework.webflow:*
```

**How to read it:** `effective-pom.xml` reflects the Maven configuration aggregated for the active profile; `dependency-tree.txt` shows the resolution graph. If the project uses a `prod` profile, repeat using that exact profile. Files exported by these example commands should be saved in the evidence directory of the actual audited project; within the scope of this lesson, no extra files are generated.

Search for relevant keywords in the output:

```text
org.springframework.webflow:spring-webflow
org.springframework.webflow:spring-faces
org.springframework:spring-webmvc
org.springframework:spring-core
org.springframework.security:spring-security-web
jakarta.servlet:jakarta.servlet-api
javax.servlet:javax.servlet-api
org.thymeleaf:thymeleaf-spring5 / thymeleaf-spring6
org.apache.tiles:tiles-*
```

Names like `thymeleaf-spring5` or `thymeleaf-spring6` indicate integration with the corresponding Spring line, but actual versions and compatibility must still be verified. The presence of both `javax.servlet` and `jakarta.servlet` families in the graph must be investigated to prevent old libraries from leaking into runtime.

### 5.3. If the Project Uses Gradle

```bash
# Prefer the wrapper as it is pinned to the project
./gradlew --version

# Dependency graph of the runtime application
./gradlew dependencies --configuration runtimeClasspath

# Explain what pulls Spring Web MVC into the graph
./gradlew dependencyInsight --dependency spring-webmvc --configuration runtimeClasspath

# Check the exact Web Flow dependency selected
./gradlew dependencyInsight --dependency spring-webflow --configuration runtimeClasspath
```

On Windows PowerShell, `.\gradlew.bat` is commonly invoked instead of `./gradlew`. If the project uses a configuration other than `runtimeClasspath`—for example, a WAR/Boot plugin with its own configuration—specify the configuration that actually participates in packaging. For application servers providing libraries under `provided` scope, also inspect the server's classpath layer.

For both Maven and Gradle, always record the **profile/variant**, source commit, lockfile, BOM version, and timestamp of the command run. The dependency graph of one build can differ from another when version ranges or dynamic versions are used.

### 5.4. Do Not Overlook Transitive Dependencies and Conflicting Jars

```mermaid
flowchart LR
    A["WAR Application"] --> B["spring-webflow"]
    A --> C["spring-webmvc"]
    A --> D["legacy-view-library"]
    D --> E["Legacy javax.* libraries"]
    C --> F["Spring Framework libs"]
    B --> F
    E -. "may conflict on namespace" .-> F
```

Example scenario: the POM declares the right version of `spring-webflow`, but a legacy UI library pulls `javax.servlet-api` or a Spring 5 integration into a WAR intended to run on Jakarta. The inventory should identify the **source pulling the dependency**, its scope, options for exclusion/replacement, and the level of testing needed.

Do not automatically delete every dependency containing `javax`: packages that did not change namespaces in the same wave or are only used by tools/build may be unrelated. Cross-check the **APIs actually used at runtime** and each library's migration documentation.

## 6. Inventorying the Servlet Container, Java Runtime, and Packaging

### 6.1. Identify the Deployment Model

There are at least three common patterns:

| Model | Example | Where to Find the Version |
|---|---|---|
| **WAR deployed to an external server** | WAR into a pre-installed Tomcat | The staging/production server determines the Servlet API, classloader, session configuration, and actual Java version running. |
| **Executable JAR with embedded server** | Spring Boot JAR | The BOM/starter and JAR contents determine most of the container; runtime still depends on JDK/image/deployment. |
| **WAR on an enterprise application server** | WildFly, WebSphere/Liberty, Payara... | Requires server version, Jakarta EE profile, server-provided modules, and classloading policy. |

**Do not equate "Tomcat on a developer's machine" with the Tomcat serving production.** A WAR may be tested on an embedded server in CI yet deployed to an external Tomcat with a different API and classpath.

### 6.2. Runtime Environment Checklist

Record at least the following items:

- Container name, version, and patch level; Java vendor, major version, and actual running build.
- Packaging type, context path, base image/tag **and digest** if deployed in containers.
- Servlet API, JSP/Jakarta Pages, EL, JSF runtime (if any) provided by the server.
- `web.xml` configuration, Servlet initializer, `DispatcherServlet` mapping, `FacesServlet` mapping when using JSF.
- Filter chain, session cookie, session timeout, session replication/sticky session, proxy headers.
- Reverse proxy paths and redirect URLs, HTTPS termination, domain names, and rewrite rules.
- Server shared library configuration, module classloader, and actual runtime dependencies loaded.
- Reload/rolling deployment approach and its impact on open flow executions.

A common collection approach:

```bash
# Current shell Java (not necessarily the service's Java)
java -version

# For directly installed Apache Tomcat: from the CATALINA_HOME/bin directory
./version.sh
# On Windows use version.bat or catalina.bat version
```

With Docker/Kubernetes, obtain the version from the **image digest**, startup logs, running command/process, and actual container environment variables. Do not infer the container version solely from a tag like `latest`, because tags can change. For servers other than Tomcat, use the vendor-supported commands/consoles.

If you only have access to the WAR and source code, mark the container version as **Unknown** until information is obtained from operations. Do not guess by copying the development environment's version.

### 6.3. Servlet Namespace: A Critical Classification Step

Example Java EE-era Filter class:

```java
import javax.servlet.Filter;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;
```

Corresponding example on the modern Jakarta EE line:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
```

These are **two distinct Java types at the binary level**, not a display-only package rename. If a library is compiled against `javax.servlet.Filter` while the container expects `jakarta.servlet.Filter`, you may encounter `ClassNotFoundException`, `NoClassDefFoundError`, or type incompatibility errors.

During the inventory, search for namespaces across **source code, dependency graph, and binaries**. You may need to replace servlet filters, listeners, JSP/JSTL libraries, Bean Validation API, JSF API, JPA, and other corresponding libraries. Automated `javax → jakarta` migration tools can help partially, but they do not prove behavioral compatibility of every integration.

### 6.4. Container and Flow Execution

Web Flow typically stores execution data across requests. Therefore, upgrading the container also touches:

- Cookie/URL session tracking, timeout, and session fixation protection.
- Mechanisms for preserving state in the session and serializability requirements.
- Whether cluster nodes use shared session storage or sticky routing.
- Flow execution keys and the ability to resume when users refresh, hit back, or open multiple tabs.
- Deploying a new version while older active sessions still hold objects/classes from the previous version.

The inventory table must record actual operational policies. Do not assume that serialized flows/sessions from an old version can be deserialized after upgrading libraries; create explicit tests or proactively design a safe expiration/re-initialization policy for flows.

## 7. Inventorying View Technologies Per Flow

### 7.1. Signals to Look For

| View Technology | Signals in the Project | Upgrade Risks to Verify |
|---|---|---|
| **JSP / JSTL / Spring form tags** | `*.jsp`, `<%@ taglib ... %>`, `InternalResourceViewResolver`, `<form:form>` | Namespace-matched Servlet/JSP/JSTL APIs, JSP location, form binding, EL, and taglibs. |
| **Apache Tiles** | `tiles.xml`, `TilesViewResolver`, `AjaxTilesView`, `tiles-*.jar` | Spring Framework 6 removed prior Tiles integration; layout replacement options must be assessed. |
| **Thymeleaf** | `*.html`, `ThymeleafViewResolver`, `SpringTemplateEngine`, `thymeleaf-spring*` | Integration module matching the Spring line, expressions/fragments, and form/Ajax handling. |
| **JSF / Facelets** | `*.xhtml`, `h:form`, `f:ajax`, `FacesServlet`, `spring-faces` | JSF version, Spring Faces, lifecycle, state saving, component libraries, and Jakarta namespace. |
| **FreeMarker or other view engines** | `*.ftl`, specific view resolver | Support level in the target Spring version, APIs, and custom extensions. |
| **Legacy Front-end JS/Ajax** | `Spring.js`, Dojo, jQuery plugins, HTML fragment renderers | Event submission, fragment IDs, CSRF tokens, and compatibility on modern browsers. |

The Spring Framework 6 migration documentation notes the removal of several legacy Servlet integrations, including **Tiles** and **FreeMarker JSP support** (distinct from regular FreeMarker template views). Therefore, it is crucial to identify the exact current technology: not all FreeMarker usages are removed equally.

### 7.2. Record View Technology **Per State**, Not Just App-Wide

A single application might use JSP for forms, Thymeleaf for confirmation screens, and JSF for another flow. Important signals appear in:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <view-state id="enterBookingDetails" view="booking/form" />
    <view-state id="reviewBooking" view="booking/review" />
</flow>
```

These `view` names do not reveal the physical files on their own. You must inspect the **view resolver chain** and prefix/suffix configurations. For example, the same `view="booking/form"` can be mapped by a resolver to `/WEB-INF/jsp/booking/form.jsp` or to a Thymeleaf template, depending on configuration.

For views using flow-relative paths, record the **flow definition path** and resolver configuration because they affect template lookup. For JSF, also inspect the lifecycle, `FacesServlet`, `JsfFlowHandlerAdapter`, `FlowFacesContextLifecycleListener`, and how JSF resources are served.

**Sample table per flow:**

| Flow ID | State | View logical ID | Actual Template | Resolver/integration | Ajax/JSF specifics |
|---|---|---|---|---|---|
| `checkout` | `enterDetails` | `checkout/form` | `/WEB-INF/jsp/checkout/form.jsp` | `InternalResourceViewResolver` | Spring form tags |
| `checkout` | `review` | `checkout/review` | `templates/checkout/review.html` | `ThymeleafViewResolver` | fragment `orderSummary` |
| `support` | `enterRequest` | `support/request` | `/WEB-INF/views/support/request.xhtml` | JSF + Spring Faces | `h:form`, `f:ajax` |

*This is hypothetical data to illustrate the table structure, not the audit result of a real project.*

### 7.3. Required View Details to Record

For each technology/flow, clearly document:

1. Module and version of the renderer and integration (e.g., JSF API/implementation, Spring Faces, `thymeleaf-spring6`).
2. Template paths, `ViewResolver` names, resolver order, prefixes/suffixes, and context path.
3. Event submission rules: `_eventId_next`, `_eventId`, JSF action outcomes, or JS libraries generating requests.
4. How `flowExecutionUrl`, hidden execution keys, and CSRF tokens are passed through forms.
5. Binding/validation mechanisms: Spring binding/formatters or JSF lifecycle; custom converters and validators.
6. Fragments/Ajax: target element IDs, template fragments, JavaScript libraries, resource handlers.
7. Layout dependencies: Tiles definitions, JSP includes, Thymeleaf layouts, Facelets template inheritance.
8. Encoding compatibility, locale, date/number formatters, and error message handling.

At the same time, count screens by technology to estimate modification effort: for example, **18 JSPs, 12 Tiles definitions, 5 Facelets pages**. Counts are only reliable after classifying *views actually used by flows*, rather than counting every file in the repository.

## 8. Web Flow Configuration That Must Be Included in the Inventory

Framework versions are necessary but not sufficient. A project may use extensions or deprecated mechanisms at the flow layer.

### 8.1. Common Extension Points

| Component | What to Record |
|---|---|
| `FlowExecutor` | Number of retained snapshots/executions; repository and conversation manager configuration; listeners. |
| `FlowDefinitionRegistry` | Flow IDs, paths/patterns, registry hierarchy, builder services. |
| `FlowHandlerMapping`, `FlowHandlerAdapter` | URL mappings, handler ordering, forwarding/redirect conventions. |
| `FlowBuilderServices` | Expression parser, conversion service, validator, view factory creator. |
| `FlowExecutionListener` | Security, Hibernate/JPA, auditing, exception handling; custom classes. |
| `view-state model` and `binder` | Field allowlists, required flags, conversion, validation hints. |
| `subflow-state` | Input/output mappings, outcome mappings, and data scopes. |
| `exception-handler` | Exception types, fallback states, notification and retry behavior. |
| Spring Security integration | Filter chain, method security, CSRF, URL/flow security rules. |

Example configuration snippet you might encounter:

```xml
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="securityFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location-pattern value="/WEB-INF/flows/**/*-flow.xml" />
</webflow:flow-registry>
```

This is an illustrative snippet: during the audit, check which actual bean `securityFlowExecutionListener` is, its library version, and the semantics of the configuration in use. An XML attribute that still parses does not mean every custom class or resolver works as before.

### 8.2. Distinguishing Spring MVC Binding from JSF Binding

In Web Flow integrated with Spring MVC, `view-state` model binding typically goes through data binding orchestrated by Web Flow, connecting input names to configured properties and validators. When using JSF/Facelets, the **JSF lifecycle** handles component values, conversion, and validation; the execution path is not fully identical.

Therefore, the inventory table should include a **"Form lifecycle owner"** column:

- `Web Flow + Spring MVC`.
- `JSF lifecycle + Spring Faces/Web Flow integration`.
- `Custom component/Ajax layer` with its own intermediate steps.

Without this column, teams easily upgrade converters/validators in the wrong layer and only discover issues when users enter dates, numbers, or invalid data.

## 9. Complete Inventory Template

### 9.1. Recommended Table Structure

Use one table per **application and environment** (or a spreadsheet with an environment column). Sample structure:

| Column | Meaning |
|---|---|
| `Application / Environment` | App name, prod/staging/CI, and the audited environment. |
| `Category` | JDK, build tool, SWF, Spring, container, view, security, persistence, custom plugin... |
| `Component` | Product name or Maven/Gradle artifact. |
| `Declared version` | Version in build configuration (may be blank). |
| `Resolved version` | Final version chosen by dependency resolution. |
| `Packaged / Running version` | Version in artifact and at runtime, specifying which has been proven. |
| `Namespace / API` | `javax.*`, `jakarta.*`, Servlet/JSF/EL API version. |
| `Evidence` | Logs, dependency tree, image digest, file path/version, verifier. |
| `Confidence` | `Verified`, `Resolved`, `Declared`, `Unknown`. |
| `Compatibility / Risk` | Compatibility level with target, issues requiring investigation. |
| `Owner / Action` | Responsible team, next verification step. |

### 9.2. Filled Example for a Hypothetical Application

Suppose the team owns `booking-portal` packaged as a WAR, currently serving in staging. The table below is an **educational example**, never an inventory result of the reader's application:

| Group | Current Component & Version | Hypothetical Evidence | Assessment |
|---|---|---|---|
| Java | Temurin JDK 8u382 | Staging startup log | Does not meet SWF 3/4 baseline. |
| Build | Maven 3.6.3, WAR plugin | `mvn -version` and effective POM | Need to verify plugin compatibility with target JDK. |
| Web Flow | `spring-webflow:2.5.1.RELEASE` | Dependency tree and WAR | Need to examine Java EE/Jakarta transition. |
| Spring Framework | `spring-webmvc:5.3.x` | Dependency tree | Uses Spring 5 baseline. |
| Server | Tomcat 9.0.x | Startup log | Servlet 4.0, `javax.servlet.*`. |
| View | JSP + Tiles 3 | ViewResolver and runtime | Tiles needs a replacement plan for Spring 6. |
| Security | Spring Security 5.x | Dependency graph and filter config | Need to verify upgrade configuration and CSRF. |
| Validation | `javax.validation` + legacy provider | Imports/classpath | Need to check Jakarta namespace and provider. |

From this table, you can derive **issues to verify**, but you cannot yet conclude that "just upgrading JDK, Tomcat, and Web Flow is enough." You still must inspect views, custom extensions, SQL/persistence, sessions, conversion, authorization, and tests for active flows.

### 9.3. Recording a Specific Component With Full Evidence

```yaml
# ILLUSTRATIVE record from an inventory pass, not lesson metadata.
application: booking-portal
environment: staging
component: org.springframework.webflow:spring-webflow
declaredVersion: 2.5.1.RELEASE
resolvedVersion: 2.5.1.RELEASE
packagedVersion: 2.5.1.RELEASE
runningVersion: unknown
namespace: javax-era
evidence:
  - "mvn dependency:tree in staging build"
  - "WEB-INF/lib inside deployed WAR"
confidence: Resolved
risk: "Jakarta compatibility and custom extensions not yet evaluated"
action: "Cross-check startup classpath before locking baseline"
```

Distinguish the `unknown` string in `runningVersion` from the `2.5.1.RELEASE` version backed by build evidence. Matching numbers across declared/resolved/packaged still do not prove runtime if the server uses a shared library or a different image.

## 10. Methods for Inspecting Artifacts and Runtime

### 10.1. Inspecting Packaged WAR/JAR Files

A traditional WAR application typically places libraries in `WEB-INF/lib` and classes in `WEB-INF/classes`. In a Spring Boot executable JAR, dependencies may reside under `BOOT-INF/lib`. Inspection commands depend on the artifact type:

```bash
# List WAR/JAR contents, filtering for libraries to inventory
jar tf booking.war
jar tf booking.jar

# Example: view MANIFEST when build info is needed
unzip -p booking.war META-INF/MANIFEST.MF
```

`unzip` depends on the operating system; on Windows you can use a suitable ZIP tool or build API. Do not confuse a filename like `spring-core-5.3.x.jar` with the class actually chosen by the container if a shared classloader overrides classloading order.

In addition to libraries, inventory:

- `WEB-INF/web.xml` or Servlet initializers.
- Spring application context XML and Java configuration.
- `*-flow.xml` flow definitions, resource bundles, converter/validator beans.
- Actual templates and accompanying layout/fragment files.
- Profiles, system properties, and environment variables affecting configuration.

### 10.2. Comparing Startup Logs Against Artifacts

In staging/production, cross-check:

- Build SHA/version of the deployed artifact.
- Java runtime of the process; avoid checking shell `java -version` and assuming it is the service's version.
- Container startup banner and API level; verify the image digest.
- Whether `FlowDefinitionRegistry`, `FlowExecutor`, and `ViewResolver` load successfully.
- Whether `NoClassDefFoundError`, `ClassCastException`, `NoSuchMethodError`, or `BeanCreationException` occurs.
- Any warnings about duplicate classes, missing views, invalid XML namespaces, or outdated libraries.

If production access is unavailable, clearly note the limitation: evidence exists for staging only. Do not "round off" versions or extrapolate staging data to production.

## 11. Detecting Conflicts and Prioritizing Investigation

### 11.1. Signals That Must Be Flagged

| Signal | Cause to Investigate | Initial Action |
|---|---|---|
| `spring-webflow 2.x` with Spring Framework 6 | May exceed the integration baseline guaranteed by documentation. | Verify compatibility support; plan upgrading Web Flow alongside Spring. |
| WAR contains both `javax.servlet-api` and `jakarta.servlet-api` | Mixed dependencies from two namespace generations. | Find what pulls them in; distinguish compile/runtime scope. |
| Tomcat 9 while app already switched filters to `jakarta.servlet.*` | Servlet namespace mismatches the container. | Choose a container/API matching the target. |
| SWF 4 while server lacks Servlet 6.1 | Fails to meet Web Flow 4.0 baseline. | Evaluate a newer container or select a different target. |
| JSP + Tiles with Spring Framework 6 | Legacy Tiles integration is no longer in Spring 6. | Assess layout replacement and migration effort. |
| Legacy JSF + newer Spring Faces | JSF API/lifecycle/component versions are incompatible. | Check JSF baseline and ecosystem libraries. |
| Multiple Spring Framework jar versions | Risk of missing methods or classloader loading the wrong version. | Inspect dependency tree and WAR/server classpath. |
| Server uses different Java than CI | Runtime runs incompatible bytecode or APIs. | Read process Java and compiler target. |
| Dependencies with `+` or `LATEST` versions | Build is non-reproducible. | Pin versions/lockfiles and record release baseline. |
| Unclear ViewResolver fallback | Wrong template returned when multiple view technologies coexist. | Record resolver order; test logical view IDs. |

Not every flag proves the system is broken. They are **evidence-backed questions** that must be resolved before locking the roadmap.

### 11.2. Prioritizing by Impact

To avoid getting bogged down listing hundreds of unrelated JARs, use these tiers:

1. **Critical:** Cannot start up or fails baseline requirements (Java, Spring, Web Flow, Servlet API/container, namespace).
2. **High:** Incompatible UI/forms, security, JSF/Tiles/Ajax, converters, or session persistence.
3. **Medium:** Business/integration dependencies with replacement paths that still need regression testing.
4. **Low:** Auxiliary libraries unrelated to flows or proven unused at runtime.

This priority scheme is only a **classification framework**; a dependency invoked during a payment/approval step can be Critical for a specific application, even if technically it is a small helper.

## 12. From Inventory to Compatibility Matrix

Once current versions are confirmed, you can create a matrix to guide the upgrade decision. For example, suppose the team is considering two targets:

| Condition | Target A: Web Flow 3.0.x | Target B: Web Flow 4.0.x |
|---|---|---|
| Java baseline | Java 17+ | Java 17+ |
| Spring Framework baseline | 6.0+ per 3.0.x docs | Spring Framework 7.0 |
| Servlet baseline | Must be compatible with chosen Spring/Jakarta stack | Servlet 6.1 per 4.0.x reference |
| A candidate container | Tomcat 10.1 has Servlet 6.0; still must verify full stack | Tomcat 11 has Servlet 6.1; still must verify full stack |
| If using JSF | JSF 4.0+ per 3.0.x reference | JSF 4.1+ per 4.0.x reference |
| If using Tiles 3 | Must replace Spring Framework 6 Tiles integration | Must replace legacy Tiles integration and check view layer on Spring 7 |
| Testing focus | Javax→Jakarta, MVC, forms, views, session | All relevant items, plus Spring 7/Servlet 6.1 baseline |

This is an **initial screening matrix**, not an instruction to lock production versions. The team must check specific release notes of each version, support/security-patch status, and ecosystem libraries.

You should not change everything at once without a baseline measurement. A typical engineering roadmap includes:

1. **Baseline:** create the inventory and tests for current flows (happy path, validation error, back/cancel, session timeout).
2. **Lock target stack:** select mutually compatible versions of Java, Spring, Web Flow, container, security, and views.
3. **Run a minimal spike:** deploy a small flow on the target stack, exercising form postback and redirect.
4. **Categorize changes:** dependencies/APIs, web.xml/filters, views/layouts, JSF, persistence/session, and custom extensions.
5. **Upgrade incrementally with verification:** keep core behavioral tests passing, record results, resolve failures from version mismatches.
6. **Staging trial:** test multi-step journeys, concurrent users, errors/recovery, CSRF, authorization, and deploy/rollback.

This lesson stops at producing **verified inputs for the upgrade decision**. Actual migration execution and refactoring require dedicated plans and documentation for each stack.

## 13. Hands-On Exercise: Inventory a Legacy Web Flow Application

### Context

You are taking over a service registration application containing these flows:

- `register`: enter details → verify → complete.
- `booking`: pick schedule → fill form → review → confirm.
- `support`: submit request → view result.

The application was verbally described as "old Spring," packaged as a WAR. Operations wants to move to a modern Spring line, but does not yet know which JDK, Tomcat, and JSF/Thymeleaf versions production is running.

### Tasks

**Part A — Collection:**

1. Read the actual build configuration and profiles; obtain versions of Java, Spring Web Flow, Spring MVC, Spring Security, Servlet API, and view dependencies.
2. Generate the dependency tree under the production profile and flag duplicate or mixed-namespace jars.
3. Inspect the actual WAR to cross-check `WEB-INF/lib` and XML/Java config files.
4. Obtain runtime Java/container details from startup logs or administrators; if unavailable, record `Unknown` and identify who should verify it.
5. Locate every `view-state` and map logical view ID → view template → resolver; classify JSP, Tiles, Thymeleaf, JSF.
6. Record flow-specific integrations such as `FlowExecutionListener`, JSF adapters, converters/validators, and session/repository configs.

**Part B — Analysis:**

- Build an inventory using the template in Section 9, with each row having at least one piece of evidence or an `Unknown` status.
- Build a compatibility matrix with at least two viable targets.
- Pick three priority experiments: **application startup**, **POST form + validation**, and **view/fragment rendering**.
- Document all assumptions that must be verified before upgrading.

**Part C — Explain the Results:**

Explain why a three-line report saying "Spring 5, Tomcat 9, JSP" is insufficient for decision-making. Address at least the dependency graph, Java runtime, Web Flow/Spring MVC integration, view resolvers, namespaces, sessions, and security.

### Completion Criteria

The exercise is complete when the inventory table:

- Accurately reflects the **environment** being audited; does not mix production with staging.
- Distinguishes **declared, resolved, packaged, and running**.
- Includes **flow-to-view mapping** for key journeys.
- Identifies proven incompatibilities as well as undetermined items.
- Assigns **source, owner, and next action** for each gap.
- Provides a prioritized list of initial test cases and the dependencies that constrain the target stack.

## 14. Short Checklist Before Locking Upgrade Scope

| Question | Required Status |
|---|---|
| Is the build reproducible from the recorded commit/profile? | Evidence of build tool, JDK, and dependency resolution exists. |
| Are Web Flow/Spring/MVC/Security versions verified? | At least from resolved graph + packaged artifact. |
| Are runtime Java and container verified? | Process/startup logs or equivalent operational evidence exists. |
| Are Servlet/JSP/JSF APIs and namespaces clear? | Clear which classes are app-provided vs container-provided. |
| Does every view-state have a clear rendering technology? | Logical view ID, resolver, and template are recorded. |
| Are Tiles/JSF/Ajax/legacy integrations recorded? | Version, usage count, and compatibility warnings are captured. |
| Are custom Web Flow extensions and converters listed? | Owner and test points are identified. |
| Have artifacts been cross-checked with production? | If not, gaps and confidence levels are explicitly documented. |
| Are a target matrix and testing order defined? | Prerequisites are defined rather than picking the highest version numbers. |

**Key takeaway:** Inventorying for a Spring Web Flow upgrade means inventorying **a running web system**, not just a Maven/Gradle dependency list. Framework versions, Servlet containers, and view technologies directly govern how flows receive events, bind forms, validate, maintain executions, and render states. An evidence-backed inventory moves a legacy project from "not knowing what is running" to an upgrade roadmap that can be tested and risk-assessed.

## 15. Official References

1. [Spring Web Flow 2.5.1 Reference Guide](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/) — framework/view requirements and integrations of the legacy line.
2. [Spring Web Flow 3.0.x Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — Java/Spring baseline, JSF integration, and flow configuration.
3. [Spring Web Flow 4.0.x Reference Guide](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/) — Spring 7, Servlet 6.1, and JSF 4.1 baselines.
4. [Spring Framework 6.x Upgrade Guide](https://github.com/spring-projects/spring-framework/wiki/Upgrading-to-Spring-Framework-6.x) — Jakarta changes, view integrations, and APIs to review.
5. [Apache Tomcat — Which Version](https://tomcat.apache.org/whichversion) — matching Tomcat versions to Servlet/Pages/EL and Java.
6. [Apache Tomcat 11 Migration Guide](https://tomcat.apache.org/migration-11.0.html) — differences when moving to Servlet 6.1/Java 17.
7. [Spring Boot 3.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide) — reference if the application uses Boot, BOM, starters, and an embedded server.
