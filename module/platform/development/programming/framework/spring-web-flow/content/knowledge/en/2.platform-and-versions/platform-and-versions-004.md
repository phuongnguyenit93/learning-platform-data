# Distinguishing the javax and Jakarta Ecosystems

When migrating a **Spring Web Flow (SWF)** application from Spring Framework 5 to Spring Framework 6 or 7, you frequently encounter errors involving `javax.servlet`, `jakarta.servlet`, `javax.validation`, or `jakarta.validation`. At first glance, the classes look identical in name and purpose, yet the JVM treats them as **completely different types**. A filter, validator, or JSF component written for the old namespace does not automatically become a Jakarta component merely by switching the JDK.

This lesson belongs to the **Platform and Versions** chapter of the `SPRING_WEB_FLOW` module. You will learn the origin of the two ecosystems, how to identify which packages need migration, their impact on Spring MVC and multi-step flows (`state`, `event`, `transition`, `subflow`), and then practice checking the classpath, binding, validation, sessions, and integrations during an upgrade.

> **Reference checkpoint: November 25, 2026.** The platform selection examples illustrate Web Flow 2.5.1.RELEASE, 3.0.2, and 4.0.2 per their respective references. Before upgrading a real project, cross-check dependency management, documentation for the versions in use, and current security advisories.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **Java EE**, **Jakarta EE**, and **Java SE**; point out why **Jakarta EE 8 still uses `javax.*` packages**.
2. Distinguish **API specification**, **implementation**, **servlet container**, **framework**, and **JDK**.
3. Identify the group of imports that migrate from `javax.*` to `jakarta.*` versus the Java SE `javax.*` packages that **stay unchanged**.
4. Select a compatible combination of Spring Web Flow, Spring Framework, Java, and Servlet API.
5. Detect incompatibilities at compile time, during dependency resolution, at bean initialization, and during request processing.
6. Plan upgrades for form binding/validation, Spring MVC, JSF, JPA, and security while preserving correct flow behavior.
7. Design tests verifying transitions, scopes, sessions, form errors, and business actions after migration.

## 2. History: Java EE Handed Over to Jakarta EE

**Java SE (Standard Edition)** provides the language platform and standard Java libraries such as collections, I/O, JDBC, concurrency, and security primitives. **Java EE (Enterprise Edition)** previously added enterprise application specifications: Servlet, JPA, Bean Validation, JSF, CDI, JAX-RS, etc.

After Java EE technologies were transferred to the Eclipse Foundation, the enterprise platform was renamed **Jakarta EE**. The organization name and specification changed before the Java package names actually changed:

| Era | Platform name | Enterprise API namespace | Key takeaway |
| --- | --- | --- | --- |
| Java EE 7/8 | Java EE | `javax.servlet`, `javax.persistence`, `javax.validation`, ... | Foundation of many Spring Framework 5 applications |
| **Jakarta EE 8** (2019) | Jakarta EE | **Still `javax.*`** | Governance/specification transferred; package names not yet changed |
| **Jakarta EE 9** (2020) | Jakarta EE | **`jakarta.*`** for Jakarta EE APIs | Namespace change causing a major binary break |
| Jakarta EE 10 | Jakarta EE | `jakarta.*` | APIs continue evolving in the new namespace |
| Jakarta EE 11 | Jakarta EE | `jakarta.*` | Foundation of Spring Framework 7 / Servlet 6.1 |

Therefore, claiming "**Jakarta means every import starts with `jakarta`**" is false for **Jakarta EE 8**. Always inspect the **specification version** and the **actual class package**, rather than relying on the word "Jakarta" in a product name.

~~~mermaid
timeline
    title Enterprise Namespace Evolution
    Java EE 8 : javax.*
    Jakarta EE 8 : javax.* retained
    Jakarta EE 9 : jakarta.* for Jakarta EE APIs
    Jakarta EE 10 : jakarta.*
    Jakarta EE 11 : jakarta.*
~~~

The history behind the namespace change is documented in [Eclipse Foundation — Javax to Jakarta Namespace Ecosystem Progress](https://jakarta.ee/blogs/javax-jakartaee-namespace-ecosystem-progress/). This explains why older guides targeting "Jakarta EE 8" contain `javax.servlet.http.HttpServletRequest` while remaining accurate in their historical context.

## 3. Distinguishing Java SE, Jakarta EE, Spring, and Web Flow

A class starting with `javax.*` **does not automatically belong to Java EE**. Java SE still contains packages beginning with `javax`, such as `javax.crypto`, `javax.net.ssl`, `javax.sql`, `javax.naming`, and `javax.xml.parsers`. Those Java SE packages retain their old names even when the application uses Jakarta EE.

| Component | Belongs to | Relation to Web Flow |
| --- | --- | --- |
| **JDK/Java SE** | Java platform | Executes bytecode, `LocalDate`, JDBC, XML parsers, TLS |
| **Jakarta EE specification** | Enterprise API contract | `jakarta.servlet`, `jakarta.validation`, `jakarta.persistence`, `jakarta.faces` |
| **Implementation** | Library implementing the specification | Bean Validation provider, JPA provider, JSF implementation |
| **Servlet container** | Tomcat/Jetty or application server | Manages requests/responses, filters, `HttpSession` |
| **Spring Framework/MVC** | Application framework | IoC, `DispatcherServlet`, data binding, converters, validators |
| **Spring Web Flow** | Library layered on Spring MVC | State machine, events/transitions, scopes, subflows |
| **Spring Boot** (if used) | Configuration/BOM/starters | Selects a matching set of Spring and server dependencies |

**Java 17 does not imply Jakarta EE 9.** An application running on JDK 17 can still use Spring 5 and `javax` Servlets. Conversely, a Spring 6/7 application requires not only a sufficiently new JDK, but also compatible enterprise APIs and container.

## 4. Namespace Migration Table for Common APIs

| Capability | Java EE / Jakarta EE 8 | Jakarta EE 9+ | Additional checks needed |
| --- | --- | --- | --- |
| Servlet HTTP request | `javax.servlet.http.HttpServletRequest` | `jakarta.servlet.http.HttpServletRequest` | Servlet container, filters, MVC |
| Servlet filter | `javax.servlet.Filter` | `jakarta.servlet.Filter` | Spring Security and custom filters |
| HTTP session | `javax.servlet.http.HttpSession` | `jakarta.servlet.http.HttpSession` | Session store, listeners, serialization |
| Bean Validation | `javax.validation.Valid` / `javax.validation.constraints.NotNull` | `jakarta.validation.Valid` / `jakarta.validation.constraints.NotNull` | Validation provider and binding |
| JPA | `javax.persistence.Entity` / `EntityManager` | `jakarta.persistence.Entity` / `EntityManager` | Hibernate/EclipseLink and entity mappings |
| JSF | `javax.faces.context.FacesContext` | `jakarta.faces.context.FacesContext` | JSF implementation, Spring Faces |
| EL | `javax.el.ExpressionFactory` | `jakarta.el.ExpressionFactory` | EL parser, view expressions |
| CDI/Inject | `javax.inject.Inject` | `jakarta.inject.Inject` | CDI and legacy `javax.inject` libraries |
| Lifecycle annotations | `javax.annotation.PostConstruct` | `jakarta.annotation.PostConstruct` | Annotation API dependency |
| WebSocket | `javax.websocket.Session` | `jakarta.websocket.Session` | Endpoint/container |
| JAXB | `javax.xml.bind.JAXBContext` | `jakarta.xml.bind.JAXBContext` | JAXB implementation, XML serialization |
| JAX-RS | `javax.ws.rs.Path` | `jakarta.ws.rs.Path` | REST runtime/Jersey/RESTEasy if used |

You do not necessarily use all of these APIs in an SWF app. A Thymeleaf/Spring MVC flow only needs to inspect what is **present in the dependency tree**, especially Servlet, validation, security, and persistence. If the application uses JSF/Spring Faces, you must also inspect Faces, EL, and component libraries.

### 4.1. `javax.*` Packages That Must Not Be Bulk-Replaced

These are examples of **Java SE** packages, not renamed enterprise APIs:

~~~java
import javax.crypto.Cipher;
import javax.net.ssl.SSLContext;
import javax.sql.DataSource;
import javax.naming.InitialContext;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.stream.XMLInputFactory;
import javax.annotation.processing.Processor;
~~~

If a script replaces every `javax.` string with `jakarta.`, it will create non-existent imports like `jakarta.crypto.Cipher` or `jakarta.sql.DataSource`. Always **classify by specification group**, check the artifact supplying each class, and review diffs.

Conversely, names like `javax.annotation.PostConstruct` or `javax.validation.Valid` belong to former enterprise/lifecycle APIs and do have `jakarta.annotation.PostConstruct` and `jakarta.validation.Valid` counterparts. **The `javax` prefix alone is not enough to decide**.

## 5. Why Two Packages with Identical Class Names Are Incompatible

Consider two definitions:

~~~java
// Legacy source: Spring Framework 5 / Java EE Servlet
import javax.servlet.http.HttpServletRequest;

void handleLegacy(HttpServletRequest request) {
    // ...
}
~~~

~~~java
// Jakarta source: Spring Framework 6+ / Jakarta Servlet
import jakarta.servlet.http.HttpServletRequest;

void handleJakarta(HttpServletRequest request) {
    // ...
}
~~~

At the JVM level, the binary name `javax.servlet.http.HttpServletRequest` differs from `jakarta.servlet.http.HttpServletRequest`. Even though both interfaces describe an HTTP request and share similar methods, they **cannot be cast to each other**. A filter compiled against `javax.servlet.Filter` does not automatically become the `jakarta.servlet.Filter` expected by Tomcat 10/11.

~~~mermaid
flowchart LR
    A["javax.servlet.http.HttpServletRequest"] --> B{"Same Java type?"}
    C["jakarta.servlet.http.HttpServletRequest"] --> B
    B -->|"No"| D["Requires code and dependencies in matching namespace"]
~~~

Consequences can surface at multiple stages:

| Stage | Symptom | Typical cause |
| --- | --- | --- |
| Compilation | `package javax.servlet does not exist` | Only Jakarta API present, but source still uses old imports |
| Packaging/startup | `ClassNotFoundException` / `NoClassDefFoundError` | Legacy JAR expects `javax`, classpath only has `jakarta` |
| Spring bean creation | Bean type mismatch / `BeanCreationException` | Filter/validator/integration belongs to the wrong generation |
| Method invocation | `NoSuchMethodError` / `AbstractMethodError` | API implementation/class compiled against a different generation |
| Request handling | HTTP 404/500 or filter never runs | Incompatible servlet container, handler, or framework integration |

**Merely adding both `javax.servlet-api` and `jakarta.servlet-api` dependencies usually does not fix the issue.** It may allow code to compile, yet the servlet container/framework still uses one namespace and rejects objects from the other generation. You must move the **entire web integration path** onto the same platform.

## 6. Matrix of Spring Web Flow, Spring Framework, and Jakarta

For the `SPRING_WEB_FLOW` module, here is the quick selection table by **platform generation**:

| Axis | SWF **2.5.x** | SWF **3.0.x** | SWF **4.0.x** |
| --- | --- | --- | --- |
| Recommended Spring Framework | **5.x** | **6.x** | **7.0 baseline** |
| Minimum JDK per reference | **8** | **17** | **17** |
| Servlet/EE level | Servlet **3.1+**, `javax.servlet` | Jakarta EE 9+ / `jakarta.servlet` per Spring 6 | **Servlet 6.1**, Jakarta EE 11 baseline |
| Typical Spring Boot line | **Boot 2.x** | **Boot 3.x** | **Boot 4.x** |
| JSF if used | **JSF 2.2+** | **JSF 4.0+** | **JSF 4.1+** |
| Application API | Java EE / Jakarta EE 8 `javax.*` | Jakarta EE `jakarta.*` | Jakarta EE `jakarta.*` |
| Documentation reference release | `2.5.1.RELEASE` | `3.0.2` | `4.0.2` |

**Note on 2.x versions:** Web Flow 2.0–2.4 predate 2.5 and have different platform baselines. Do not apply **2.5**'s Spring 5/Java 8 requirements backward to all 2.x releases.

**Note on Spring 6/7:** the Web Flow 3.0.2 reference states "Spring Framework 6.0 or higher", yet Web Flow 4.0 introduced its own baseline for Spring 7/Servlet 6.1. When an app uses Spring 7, evaluate the **SWF 4.x** line first and verify experimentally, rather than assuming every SWF 3 + Spring 7 combination is validated.

Values are cross-checked against [Web Flow 2.5.1 Reference](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/), [Web Flow 3.0.2 Reference](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/), and [Web Flow 4.0.2 Reference](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/).

### 6.1. Four Scenarios for Self-Selecting a Platform

| Scenario | Initial assessment | Why |
| --- | --- | --- |
| Java 8 + Spring 5.3 + SWF 2.5 + Tomcat 9 | Legacy on `javax` | Generation-consistent, but check patches and support |
| Java 17 + Spring 6 + SWF 3 + Tomcat 10.1 | Suitable Jakarta platform | Servlet/Jakarta match generation; integration tests still required |
| Java 17 + Spring 7 + SWF 4 + Tomcat 11 | Suitable Jakarta EE 11 platform | Tomcat 11 supports Servlet 6.1 |
| Java 17 + Spring 6 + SWF 2.5 + Tomcat 10 | **Platform mismatch** | SWF 2.5 is tied to Spring 5/`javax`, while Spring 6/Tomcat 10 use Jakarta |

All assessments must still rely on the versions **resolved in the build and deployed at runtime**. Spring Boot BOM, JDK, Security, JSF, and third-party dependencies also participate.

## 7. Concrete Impact on Spring MVC and HTTP Session

Spring MVC provides `DispatcherServlet`, handler mappings/adapters, request binding, validation, and rendering. Spring Web Flow uses MVC to route requests into `FlowExecutor`. **The navigation mechanism remains state/event/transition**; the parts affected by migration live mainly in **the Java types inside the integration layer**.

Example of a session-probing controller in Spring 5:

~~~java
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionProbeController {
    @GetMapping("/debug/has-session")
    String hasSession(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        return session == null ? "No session" : "Has session";
    }
}
~~~

With Spring 6+, **the same logic** switches imports to Jakarta:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
// Spring @RestController/@GetMapping imports remain unchanged.
~~~

`HttpSession` still represents the HTTP session, and `getSession(false)` still does not create a new session; **changing namespaces does not change session semantics**. However, session listeners, filters, session storage libraries, or custom serialization classes still must be compatible with the new API/container.

### 7.1. Do Not Confuse Session with Web Flow Scopes

| State | Lifecycle | Example |
| --- | --- | --- |
| HTTP request | Single request | Form parameters, `requestScope` |
| HTTP session | Multiple requests until timeout/logout | Login status or session-shared data |
| `viewScope` | Active view-state | State of a single screen |
| `flowScope` | Single flow execution | Booking draft |
| `conversationScope` | Conversation including root flow and subflows | Shared journey context |
| Database | Persistent per transactions and retention policy | Confirmed booking |

Web Flow scopes **do not rename to `jakarta.flowScope`**. They are abstractions owned by the Web Flow library. When upgrading the platform, you must test repository/session timeouts, which cannot be solved by renaming a few packages in XML.

### 7.2. How a Multi-Step Flow Breaks When Namespaces Are Mixed

~~~mermaid
flowchart TD
    A["POST view-state details"] --> B["Servlet container creates jakarta.servlet request"]
    B --> C["Jakarta Spring Security filter chain"]
    C --> D["Spring MVC 6 DispatcherServlet"]
    D --> E["FlowHandlerAdapter and FlowExecutor 3.x"]
    E --> F["Bind + validate model"]
    F --> G["Transition next -> review"]
    X["Legacy filter using javax.servlet.Filter"] -.->|"No compatible API contract"| B
~~~

In a proper setup, the request passes through Jakarta Servlet, the filter chain, MVC, and Web Flow within one ecosystem. A custom filter using `javax.servlet.Filter` can halt bootstrapping/deployment before the user ever sends a `next` event. If forms/validation remain on `javax.validation`, the request may enter the flow without running validation as expected.

## 8. Must Flow XML and Spring XML Namespaces Change to `jakarta`?

**Do not blindly replace every `http://www.springframework.org/schema/...` string with `jakarta`.** These are XML namespaces for **Spring** configuration documents, not Servlet/Jakarta EE package names.

For example, the header of flow XML still follows Spring Web Flow:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="details" view="booking/details" model="booking">
        <transition on="next" to="review"/>
    </view-state>
    <view-state id="review" view="booking/review">
        <transition on="back" to="details"/>
        <transition on="confirm" to="finished"/>
    </view-state>
    <end-state id="finished" view="booking/finished"/>
</flow>
~~~

Elements like `view-state`, `transition`, and `end-state` are not Java EE/Jakarta EE components. Likewise, Spring `<beans>` and `webflow-config` configurations retain Spring namespaces matching the schema of the framework version in use.

However, **class names referenced inside XML may need updating**. If a flow has `<var class="...">` pointing to a custom class implementing `javax.servlet.Filter` or an expression referencing a legacy JSF/EL implementation, replace it with a compatible class and dependency or redesign the boundary. Jakarta EE schema URLs in **web.xml**, **persistence.xml**, **faces-config.xml**, and Jakarta EE descriptors are the places that may need updating.

## 9. Servlet Container and WAR: Checking Beyond the Build Scope

In a WAR application, the Servlet API may be supplied by the **application server**. You can build successfully because Gradle/Maven has the Jakarta dependency, yet when deployed to a server that only supports `javax.servlet`, the application will still fail.

| Representative container | Servlet API | Namespace | Typical matching platform |
| --- | --- | --- | --- |
| Tomcat 9 | Servlet 4.0 | `javax.servlet` | Spring Framework 5 / Web Flow 2.5 |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet` | Jakarta EE 9, some Spring 6 combinations |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet` | Spring Framework 6 / Web Flow 3 |
| Tomcat 11 | Servlet 6.1 | `jakarta.servlet` | Spring Framework 7 / Web Flow 4 |

The table uses **Tomcat purely as an example**, not an exhaustive list of compatible versions/branches. When using Jetty, Undertow, or another application server, verify the exact Servlet API level of the deployed server version.

For legacy WARs with `web.xml`, Java EE 8 descriptors commonly use namespace `http://xmlns.jcp.org/xml/ns/javaee`; newer Jakarta Servlet descriptors use the Jakarta specification namespace. Example Servlet 6.0 skeleton:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <!-- Servlet/filter/listener declarations per Jakarta API -->
</web-app>
~~~

This is only a **descriptor** example for Servlet 6.0; Spring 7/Web Flow 4 requires **Servlet 6.1**, so pick the appropriate descriptor/server. With Spring Boot using an embedded server and Java Config, you may not need `web.xml` at all; do not create a descriptor solely to "fix" a namespace.

## 10. How Do Form Binding and Bean Validation Change?

In a booking journey, a form might submit `visitDate=2027-02-20` and `attendeeCount=2`. **Binding** converts strings into `LocalDate` and `Integer`, while **validation** checks dates, counts, and constraints. When upgrading from Spring 5 to Spring 6, **Spring MVC binder/formatter** classes remain in `org.springframework.*`, whereas **Bean Validation** APIs move from `javax.validation` to `jakarta.validation`.

Example DTO for **Spring Framework 6/Web Flow 3**:

~~~java
package com.example.booking;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;

public class BookingForm {
    @NotNull
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate visitDate;

    @Min(1)
    private int attendeeCount = 1;

    @NotBlank
    @Email
    private String email;

    public LocalDate getVisitDate() { return visitDate; }
    public void setVisitDate(LocalDate date) { this.visitDate = date; }

    public int getAttendeeCount() { return attendeeCount; }
    public void setAttendeeCount(int count) { this.attendeeCount = count; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

In Spring 5, equivalent constraints are normally imported from `javax.validation.constraints.*`. **Identical annotation names do not make them the same annotation**: a Jakarta Validation provider looks for the corresponding `jakarta.validation.*` annotations. If an older provider does not understand new metadata or a newer provider ignores old metadata, some validations may **fail to execute** even though the app compiles.

A simple binding flow:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.BookingForm"/>
    <view-state id="details" view="booking/details" model="booking">
        <binder>
            <binding property="visitDate" required="true"/>
            <binding property="attendeeCount" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="review"/>
    </view-state>
    <view-state id="review" view="booking/review">
        <transition on="back" to="details"/>
        <transition on="confirm" to="finished"/>
    </view-state>
    <end-state id="finished" view="booking/finished"/>
</flow>
~~~

This is an **illustrative flow**: you need Spring MVC/Web Flow configuration, view templates, a Bean Validation provider, and business rules before running it. Properties `visitDate`/`email` are permitted to bind; this does not allow the client to modify `ownerId`, `price`, or `status`. **Migrating from `javax.validation` to `jakarta.validation` does not replace binding whitelists, CSRF protection, or authorization**.

### 10.1. Do Not Confuse Validation with Conversion

| Case | Primary mechanism | Expectation |
| --- | --- | --- |
| `visitDate=not-a-date` | Conversion/formatting | Date type error reported before transitioning |
| `attendeeCount=abc` | Conversion | Error converting `String` to number |
| `attendeeCount=0` | Jakarta Bean Validation | Violates `@Min(1)` |
| Blank `email` | Jakarta Bean Validation | Violates `@NotBlank` |
| Service sold out | Business service/database | Does not commit even if form is valid |

An upgrade verified only by "the app starts up" can miss cases where **validation annotations are no longer processed**. Submit invalid form data in real integration tests and verify the flow does not advance to the confirmation state.

## 11. JPA, Transactions, and Flow Persistence Context

If the application uses Hibernate/JPA, `javax.persistence.*` changes to `jakarta.persistence.*`:

~~~java
// Java EE / Spring Framework 5 source:
// import javax.persistence.Entity;
// import javax.persistence.Id;

// Jakarta / Spring Framework 6+ source:
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class BookingEntity {
    @Id
    private Long id;

    protected BookingEntity() {}

    public Long getId() { return id; }
}
~~~

This namespace shift brings along related components: Hibernate/EclipseLink versions, metadata APIs, `persistence.xml` if used, custom converters/listeners, JPA Criteria, and entity-processing libraries. **Changing `@Entity` in one file is not enough** if the runtime still provides a `javax`-generation JPA provider.

Web Flow can coordinate with persistence across a long-running journey, but a multi-step HTTP flow **should not hold an open database transaction while the user is thinking**. Data can reside in `flowScope`/persistence context as designed; the decisive business transaction should execute inside the service and re-verify data at commit time.

Specific precautions:

- An entity loaded at `details` may be stale by the time the user reaches `review`; verify versions and business invariants.
- `JpaTransactionManager` is a Spring class and does not change to a Jakarta package, yet the JPA objects it integrates with must come from the compatible generation.
- Custom transaction exceptions or annotations must be checked for their providing package. Do not mechanically replace Java SE's `javax.transaction.xa.*` with `jakarta.transaction.xa.*`.
- When resuming a flow after a session timeout/restart, do not assume entities remain attached or that an old persistence context is still valid.

## 12. When the Application Uses Spring Faces / JSF

Spring Web Flow supports **JSF** integration via `spring-faces`; this branch requires separate attention compared to Web Flow using Thymeleaf or JSP.

| Combination | Reference JSF | Faces API |
| --- | --- | --- |
| Web Flow 2.5 / Spring 5 | JSF 2.2+ | `javax.faces.*` |
| Web Flow 3.0 / Spring 6 | JSF 4.0+ | `jakarta.faces.*` |
| Web Flow 4.0 / Spring 7 | JSF 4.1+ | `jakarta.faces.*` |

Example Jakarta-generation JSF bootstrap:

~~~xml
<servlet>
    <servlet-name>Faces Servlet</servlet-name>
    <servlet-class>jakarta.faces.webapp.FacesServlet</servlet-class>
</servlet>
~~~

In prior JSF generations, the class name was `javax.faces.webapp.FacesServlet`. When upgrading, also evaluate **Facelets/tag libraries**, component libraries (such as PrimeFaces), the JSF implementation, Ajax requests, `FacesContext` lifecycle, and `JsfFlowHandlerAdapter`. When pages rely on a component library available only for `javax.faces.*`, changing imports in business code will not resolve that dependency.

In an application that **does not use JSF**, there is no need to add `spring-faces` or a JSF implementation just because Web Flow supports it. A Thymeleaf/Spring MVC setup is simpler along this axis, though you must still handle Servlet, Validation, and Security under Jakarta.

## 13. Controlled Upgrade Workflow from javax to Jakarta

A practical plan can be rolled out in stages:

~~~mermaid
flowchart TD
    A["Record legacy baseline: Java, Spring, SWF, server"] --> B["Inventory where javax.* is used"]
    B --> C["Separate Java SE from EE/Jakarta"]
    C --> D["Select new Spring + SWF + Servlet container"]
    D --> E["Upgrade dependencies/BOM and selectively update source"]
    E --> F["Update web/JPA/JSF/validation config"]
    F --> G["Build + dependency tree"]
    G --> H{"Classpath and runtime aligned?"}
    H -->|"No"| E
    H -->|"Yes"| I["Run MVC + Web Flow integration tests"]
    I --> J["Test security, scopes, sessions, commit, and recovery"]
~~~

### Step 1 — Record the Running System Baseline

Record **build JDK**, **production JDK**, Spring Framework/Boot, SWF, Servlet container, Bean Validation provider, JPA provider, JSF if present, Spring Security, and whether the app deploys via embedded server or WAR.

Also establish business scenarios as a baseline: opening the flow, next/back/cancel, validation errors, subflows, refresh, login/logout, session timeout, and successful confirmation. The goal is to separate migration regressions from pre-existing bugs.

### Step 2 — Classify Every `javax` Import

Search source code and configuration files:

~~~bash
rg -n "javax\." src
rg -n "javax/" src
rg -n "javax" pom.xml build.gradle
~~~

The `rg` commands illustrate how to inventory, and were not executed for this lesson. If the project uses Gradle Kotlin DSL, replace `build.gradle` with `build.gradle.kts` or search the corresponding config files. Classify every match:

- **Java SE (keep unchanged):** `javax.crypto`, `javax.sql`, `javax.net.ssl`, `javax.naming`, `javax.xml.parsers`...
- **Java EE/Jakarta (change namespace):** `javax.servlet`, `javax.persistence`, `javax.validation`, `javax.faces`, `javax.el`, `javax.annotation.PostConstruct`...
- **Unclear origin:** identify the artifact and specification, and check the library's own release notes before modifying.

Also check XML descriptors, `META-INF/services`, reflective class names, string literals, annotation processing plugins, generated sources, and third-party libraries. Do not blindly replace inside comments/variable names, certain XML schema URLs, or Java SE packages.

### Step 3 — Upgrade the Platform Synchronously

For example, for a Spring 5/SWF 2.5 application targeting Spring 6:

1. Use JDK **17+**.
2. Use **Spring Framework 6.x**; if using Boot, pick the corresponding **Boot 3.x** line.
3. Choose **Spring Web Flow 3.0.x** with an appropriate patch.
4. Use a **Jakarta** Servlet container/runtime, such as Tomcat 10.1 for Spring 6 pairings.
5. Upgrade the Bean Validation provider, JPA provider, Spring Security, JSF/component libraries, template engine, and integrations still using the old namespace.

If the target is Spring Framework **7**, follow **Web Flow 4.x + Servlet 6.1/Jakarta EE 11**, while verifying Boot 4/JDK and related dependencies. Treat 5→6 and 6→7 migrations as two separate test waves for large systems.

### Step 4 — Verify the Dependency Tree

Maven:

~~~bash
mvn dependency:tree
mvn help:effective-pom
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-webflow
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-webmvc
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jakarta.servlet-api
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jakarta.validation-api
~~~

These are **commands learners can run in their project**, not executed outputs. When using a WAR, the Servlet API may be in `providedCompile`/`providedRuntime` or supplied by the server. Therefore, inspect **both the build classpath and the actual libraries loaded inside the server**.

### Step 5 — Update Configuration Layer by Layer

| Layer | Items to verify |
| --- | --- |
| Servlet | `Filter`, `ServletContextListener`, request/response/session types, dispatcher registration |
| Spring MVC | `DispatcherServlet`, handler mappings, conversion service, view resolvers |
| Spring Security | Filter chain, authentication, CSRF, session fixation/logout, method security |
| Spring Web Flow | Registry/executor, `FlowHandlerMapping`/`FlowHandlerAdapter`, listeners, EL, scopes |
| Binding/Validation | Allowed fields, Jakarta Validation provider, custom validators, message bundles |
| JPA/DB | `jakarta.persistence`, ORM provider, entity mappings, transactions, migrations |
| JSF (if used) | `jakarta.faces`, component libraries, Facelets, JSF config |
| Deploy | Servlet container and descriptor namespaces matching the generation |

### Step 6 — Re-run the Journey from HTTP to Database

Only once dependency resolution and the application context are stable should you run flow integration tests. Tests must not stop at compilation; send **real HTTP requests**, fire real events, bind data, validate, inspect sessions, and verify the service/database does not bypass business rules.

## 14. Migration Test Matrix for Web Flow

A hypothetical booking flow has three screens `details → review → finished` and a subflow adding contact details.

| Test | Action | Expectation |
| --- | --- | --- |
| T01 | Start app on new servlet container | Creates `DispatcherServlet` and Web Flow beans |
| T02 | GET flow start URL | Displays `details` properly |
| T03 | POST `_eventId=next` with valid date | Binds `LocalDate`, transitions to `review` |
| T04 | POST unparseable date | Reports conversion error, stays on input screen |
| T05 | POST blank email | Jakarta Bean Validation actually runs; does not transition |
| T06 | POST field outside whitelist like `ownerId` | Privileged property is not modified |
| T07 | Event not valid in current state | Does not transition to unauthorized state |
| T08 | Go back from review | Retains draft in execution scope |
| T09 | Enter subflow, pass input/output | Correct types, scopes, and outcome |
| T10 | Two flows in the same session | Drafts do not mix between executions |
| T11 | Session timeout before confirm | Does not commit; clean restart path |
| T12 | Logout then login as different account | Old flow cannot reveal or mutate cross-privilege data |
| T13 | POST missing CSRF token | Spring Security blocks per policy |
| T14 | Valid confirm | Service verifies permissions and commits accurately |
| T15 | Two concurrent confirm POSTs | Database/idempotency prevents duplicate writes |
| T16 | WAR deployed to server below Servlet requirement | Caught as config error, not declared compatible |
| T17 | JSF forms/Ajax if used | `jakarta.faces`/`spring-faces` operate consistently |
| T18 | Reopen stale execution key | Safely handles expired execution |

**Separate test layers:** Unit tests for converters/validators; flow state tests for events/transitions; MVC integration tests for requests, Spring Security, and templates; database integration tests for transactions and idempotency. A flow passing with mocked services **does not prove persistence is compatible**.

## 15. Failure Scenarios and Diagnostic Approach

| Symptom | Possible cause | First place to check |
| --- | --- | --- |
| `javax.servlet.Filter` not recognized | Custom filter or legacy JAR | Source, artifact version, and container |
| `jakarta.servlet.http.HttpServletRequest` not found | Runtime only has Java EE/`javax` | Actual running servlet container |
| `NoClassDefFoundError: javax/validation/...` | Legacy validation implementation/integration | Dependency tree and imports |
| `@NotNull` not triggered in form | Wrong generation annotation/provider or unconfigured | Bean Validation provider and view-state validation |
| `ClassCastException` between javax/jakarta | Attempting to cast two different-namespace types | Method signatures and originating library classes |
| Flow URL returns 404 | FlowRegistry/FlowHandlerMapping unregistered or mis-mapped | Startup logs, MVC mapping |
| Form accepts data but `next` fails | Conversion, validation, or wrong event | Binder/MessageContext, error codes |
| JSF fails to start | Wrong Faces API/implementation/component lib | `spring-faces`, FacesServlet, and JSF version |
| `EntityManager` fails to create | Wrong JPA API/provider/class mapping | JPA provider and Spring transaction config |
| Tests pass but WAR deploy fails | Embedded/test container mismatch with production | Runtime container, `provided` dependencies |
| Session lost after upgrade | Cookies, reverse proxy, session store, or repository | HTTP cookies, timeout, node routing |

**Isolate root causes:** missing classes point to classpath/API; failed bean creation points to integration; binding errors point to converters/validators; wrong branches point to flow config; authorization or duplicate commits point to service/database. Never fix missing dependencies by randomly loading both javax and Jakarta generations into the same runtime.

## 16. Practice Exercises with Answers

### Exercise A — Which Imports Should Change?

Classify the following imports when migrating from Spring 5/Web Flow 2.5 to Spring 6/Web Flow 3:

~~~java
import javax.servlet.http.HttpServletRequest;
import javax.validation.constraints.NotBlank;
import javax.persistence.Entity;
import javax.faces.context.FacesContext;
import javax.crypto.Cipher;
import javax.sql.DataSource;
import javax.xml.parsers.DocumentBuilderFactory;
~~~

**Answer:** the first four lines belong to Servlet, Bean Validation, JPA, and JSF and must change to `jakarta.servlet...`, `jakarta.validation...`, `jakarta.persistence...`, and `jakarta.faces...` if the project actually uses them; the last three lines belong to Java SE and must keep `javax.crypto`, `javax.sql`, and `javax.xml.parsers`.

### Exercise B — Find Conflicts in Dependencies

Suppose the dependency tree shows:

~~~text
Java: 17
Spring Framework: 6.2.x
Spring Web Flow: 2.5.1.RELEASE
Servlet API: jakarta.servlet 6.x
Validation: javax.validation 2.x
~~~

**Question:** What are the blockers?

**Answer:** Web Flow 2.5 belongs to the Spring 5/`javax` stack while Spring 6 and Servlet are already on Jakarta; Bean Validation is also still on the old namespace. You must upgrade SWF to an appropriate 3.x release, upgrade validation/provider and other integrations, re-verify the classpath, and then run tests. Java 17 alone does not resolve these conflicts.

### Exercise C — Evaluate True/False Statements

1. "Once upgraded to Java 17, all `javax` imports can be replaced with `jakarta`." — **False**: Java SE still has `javax` packages; you also must upgrade the framework and container.
2. "Jakarta EE 8 already renamed all classes to `jakarta.*`." — **False**: the namespace rename began in Jakarta EE 9.
3. "Spring Web Flow `flowScope` changes its name after moving to Jakarta." — **False**: it is a scope concept owned by Web Flow itself.
4. "If the app compiles cleanly, all validators are working." — **False**: you must test binding/validation with real requests and the proper provider.
5. "Tomcat 11 satisfies Servlet 6.1 for the Spring 7/SWF 4 baseline." — **True at the Servlet level**, though you still need to check dependencies and application configuration.

### Exercise D — Design a Recovery Test

In a `details → review → confirm` flow, a user logs out while on `review` and logs back in with another account. Write a test verifying that continuing with the old execution URL cannot view the draft or commit under the old privileges. Specify the responsibilities of Spring Security, the Web Flow execution repository, service authorization, and the database. Note that session/cookies and expiration alone do not guarantee ownership if the service does not check permissions.

## 17. Pre-Signoff Migration Checklist

- [ ] Clearly identified whether the project uses Java EE 8, Jakarta EE 8, Jakarta EE 9/10, or 11.
- [ ] Did not confuse Jakarta EE 8 with the `jakarta.*` namespace switch.
- [ ] Separated Java SE `javax.*` packages from enterprise APIs that require migration.
- [ ] Build/runtime JDK, Spring Framework, SWF, and Servlet container are compatible.
- [ ] Spring MVC, filter chain, and Web Flow integration use the same Servlet namespace.
- [ ] No legacy JARs referencing `javax.servlet`/`javax.validation` remain on the Jakarta code path.
- [ ] Spring Boot BOM or dependency management checked on the runtime classpath.
- [ ] Web Flow XML retains Spring schemas; referenced classes reviewed.
- [ ] `web.xml`, `persistence.xml`, Faces configs, and ServiceLoader files (if any) inspected.
- [ ] Bean Validation provider, JPA implementation, JSF, and Security belong to the same generation.
- [ ] Binding whitelist, validation, CSRF, and object-level authorization still work.
- [ ] `flowScope`/`conversationScope` and HTTP session neither lose nor leak data on back/timeout.
- [ ] Flow integration tests cover events, transitions, subflows, and recovery errors.
- [ ] Service/database tests guarantee correct business behavior before and after upgrading.
- [ ] Checked patches and security advisories for current dependencies.

## 18. Official References

1. [Eclipse Foundation — Javax to Jakarta Namespace Ecosystem Progress](https://jakarta.ee/blogs/javax-jakartaee-namespace-ecosystem-progress/) — history of Jakarta EE 8/9 and package changes.
2. [Spring Framework — Spring Framework Versions](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-Versions) — JDK and Java EE/Jakarta EE matrix.
3. [Spring Framework — Spring 6.0 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-6.0-Release-Notes) — Java 17/Jakarta EE 9+ baseline and APIs requiring updates.
4. [Spring Framework — Upgrading to Spring 6.x](https://github.com/spring-projects/spring-framework/wiki/Upgrading-to-Spring-Framework-6.x) — Servlet, validation, and JPA migration.
5. [Spring Web Flow 2.5.1 Reference](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/) — Web Flow on the Spring 5 stack.
6. [Spring Web Flow 3.0.2 Reference](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — Web Flow on Java 17/Spring 6 and Jakarta.
7. [Spring Web Flow 4.0.2 Reference](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/) — Spring 7, Servlet 6.1, JSF 4.1 integration.
8. [Spring Framework 7.0 Release Notes](https://github.com/spring-projects/spring-framework/wiki/Spring-Framework-7.0-Release-Notes) — Servlet 6.1 and Jakarta EE 11 baseline.

**Key takeaway:** **Jakarta EE 8 still uses `javax.*`**, whereas **Jakarta EE 9 is where enterprise APIs moved to `jakarta.*`**; Java SE `javax.*` packages stay unchanged. With Spring Web Flow, pick a consistent generation: **Spring 5 + SWF 2.5 + javax**, **Spring 6 + SWF 3 + Jakarta**, or **Spring 7 + SWF 4 + Servlet 6.1**. When upgrading, migrate Servlet/validation/persistence/JSF consistently and re-test the entire journey, because clean compilation does not prove flows, sessions, and business actions are compatible.
